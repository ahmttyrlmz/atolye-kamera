import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from rules import AlarmGate, Detection, MESSAGES, evaluate, normalize

ROOT = Path(__file__).resolve().parent

class Sound:
    def __init__(self):
        for key in MESSAGES:
            if not (ROOT/"ses"/(key+".wav")).is_file():
                raise RuntimeError("Ses dosyaları eksik. Önce prepare.py çalıştırın.")
        self.player = shutil.which("afplay") or shutil.which("aplay") or shutil.which("ffplay")
        if sys.platform != "win32" and not self.player:
            raise RuntimeError("Ses için ffplay, afplay veya aplay gerekli.")
        self.pending = queue.Queue()
        self.valid = set()
        self.error = None
        threading.Thread(target=self.worker, daemon=True).start()

    def play(self, key):
        path=str(ROOT/"ses"/(key+".wav"))
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(path,winsound.SND_FILENAME)
        else:
            options = ["-nodisp","-autoexit","-loglevel","error"] if self.player.endswith("ffplay") else []
            subprocess.run([self.player,*options,path],check=True)

    def worker(self):
        while True:
            key=self.pending.get()
            if key in self.valid:
                try:
                    self.play(key)
                except Exception as exc:
                    self.error=str(exc)

    def update(self, confirmed, phrases):
        if self.error:
            raise RuntimeError("Ses çıkışı başarısız: "+self.error)
        self.valid = {rule for _,rule in confirmed}
        for key in phrases:
            self.pending.put(key)

def boxes(result):
    if result.boxes is None:
        return []
    b=result.boxes.cpu()
    ids=b.id.tolist() if b.id is not None else [None]*len(b)
    return [Detection(normalize(result.names[int(cls)]),tuple(rect),int(t) if t is not None else None)
            for cls,rect,t in zip(b.cls.tolist(),b.xyxy.tolist(),ids)]

class Models:
    def __init__(self,args):
        from ultralytics import YOLO
        self.ppe=YOLO(str(ROOT/"models/ppe.pt"))
        self.pose=YOLO(str(ROOT/"models/yolo11n-pose.pt"))
        self.coat_label="apron" if args.onluk=="askili" else "labcoat"
        self.client=None
        self.apron=None
        self.coat_classes=None
        if args.onluk_modeli=="yerel":
            from ultralytics import YOLOE
            self.apron=YOLOE(str(ROOT/"models/yoloe-11s-seg-pf.pt"))
            self.coat_classes=[i for i,n in self.apron.names.items() if normalize(n)==self.coat_label]
            if not self.coat_classes:
                raise RuntimeError("Önlük etiketi yerel modelde bulunamadı.")
        elif args.onluk=="uzun":
            self.apron=YOLO(str(ROOT/"models/labcoat.pt"))
        else:
            from inference_sdk import InferenceHTTPClient
            key=os.environ.get("ROBOFLOW_API_KEY")
            if not key:
                raise RuntimeError("SPPE_SNUAI için yerel Roboflow sunucusu ve ROBOFLOW_API_KEY gerekli.")
            self.client=InferenceHTTPClient(api_url="http://127.0.0.1:9001",api_key=key)
        from cable import Cable
        self.cable=Cable(ROOT/"models")
        self.threshold=args.esik

    def remote(self,frame,model):
        from PIL import Image
        import cv2
        result=self.client.infer(Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)),model_id=model)
        preds=result["predictions"]
        out=[]
        for p in preds:
            if p["confidence"] >= 0.5:
                x,y,w,h=(p[k] for k in ("x","y","width","height"))
                out.append(Detection(normalize(p["class"]),(x-w/2,y-h/2,x+w/2,y+h/2)))
        return out

    def run(self,frame,zone,cable_box):
        import cv2
        ppe=boxes(self.ppe.track(frame,persist=True,tracker="bytetrack.yaml",conf=.45,verbose=False)[0])
        poses=self.pose(frame,conf=.5,verbose=False)[0].keypoints
        torsos=[]
        if poses is not None:
            for person in poses.data.cpu().tolist():
                pts=[person[i] for i in (5,6,11,12)]
                if all(len(p)==3 and p[2]>=.65 for p in pts):
                    torsos.append([p[:2] for p in pts])
        coats=(boxes(self.apron(frame,conf=.35,classes=self.coat_classes,verbose=False)[0]) if self.apron is not None
               else self.remote(frame,"sppe_snuai/7"))
        det=ppe+[c for c in coats if c.label in {"labcoat","apron"}]
        active=evaluate(det,torsos,zone)
        a,b,c,d=cable_box
        crop=frame[b:d,a:c]
        score=self.cable.observe(crop)
        suspect=score is not None and score>=self.threshold
        if score is None:
            detail=(f"Kablo referansi: {len(self.cable.samples)}/30" if self.cable.collecting
                    else "Kablo bekliyor: saglam referans icin K")
        else:
            detail=f"Kablo puani: {score:.2f}"
        if suspect:
            active.add(("alan","kablo"))
        return active,det,detail

class Camera:
    """Tek okuyucu ve bir karelik tampon ile eski karelerin birikmesini önler."""
    def __init__(self, source):
        self.source=source
        self.events=queue.Queue(maxsize=1)
        self.stop=threading.Event()
        self.file=None
        if isinstance(source,str) and "://" not in source:
            import cv2
            self.file=cv2.VideoCapture(source)
            if not self.file.isOpened():
                raise RuntimeError("Video dosyası açılamadı.")
            return
        threading.Thread(target=self.read,daemon=True).start()

    def next(self):
        if self.file is None:
            return self.events.get(timeout=.2)
        import cv2
        ok,frame=self.file.read()
        if not ok:
            return "end",None
        return self.file.get(cv2.CAP_PROP_POS_MSEC)/1000,frame

    def close(self):
        self.stop.set()
        if self.file is not None:
            self.file.release()

    def put(self,event):
        try:
            self.events.get_nowait()
        except queue.Empty:
            pass
        self.events.put_nowait(event)

    def read(self):
        import cv2
        while not self.stop.is_set():
            cap=None
            try:
                if isinstance(self.source,str) and "://" in self.source:
                    cap=cv2.VideoCapture(self.source,cv2.CAP_FFMPEG,[
                        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,5000,cv2.CAP_PROP_READ_TIMEOUT_MSEC,5000])
                else:
                    cap=cv2.VideoCapture(self.source)
                while not self.stop.is_set():
                    ok,frame=cap.read()
                    if not ok:
                        break
                    self.put((time.monotonic(),frame))
            except Exception:
                pass
            finally:
                if cap is not None:
                    cap.release()
            self.put(("lost",None))
            self.stop.wait(2)

def zones(frame,choose):
    import cv2
    path=ROOT/"bolgeler.json"
    h,w=frame.shape[:2]
    if choose or not path.exists():
        regions=[]
        for title in ["Atolye kurallarinin uygulandigi alan","Kablonun yakin gorundugu alan"]:
            scale=min(1,1100/w,700/h)
            preview=cv2.resize(frame,(round(w*scale),round(h*scale)))
            x,y,dx,dy=cv2.selectROI(title,preview,False,False)
            cv2.destroyWindow(title)
            if not dx or not dy:
                raise SystemExit("Bölge seçimi iptal edildi.")
            ph,pw=preview.shape[:2]
            regions.append([x/pw,y/ph,(x+dx)/pw,(y+dy)/ph])
        path.write_text(json.dumps(regions))
    regions=json.loads(path.read_text())
    if len(regions)!=2 or any(not(0<=a<c<=1 and 0<=b<d<=1) for a,b,c,d in regions):
        raise ValueError("Bölge dosyası geçersiz. --bolge-sec ile tekrar seçin.")
    return [tuple(round(v*n) for v,n in zip(box,(w,h,w,h))) for box in regions]

def live(args):
    import cv2
    import numpy as np
    source=os.environ.get("ATOLYE_KAMERA") or args.kaynak
    if source is None:
        from getpass import getpass
        source=getpass("RTSP adresi (gizli), video yolu veya kamera numarası: ").strip()
    if not source:
        raise SystemExit("Kamera adresi boş.")
    models=Models(args)
    sound=Sound()
    camera=Camera(int(source) if source.isdecimal() else source)
    gate=AlarmGate()
    regions=None
    last_banner=""
    last_shape=None
    title="Atolye Kamerasi | Q: Cikis"
    cv2.namedWindow(title,cv2.WINDOW_NORMAL)
    cv2.resizeWindow(title,1000,650)
    try:
        while True:
            key=cv2.waitKey(10)&255
            if key==ord("b"):
                regions=None
                args.bolge_sec=True
                gate=AlarmGate()
                sound.update(set(),[])
            if key==ord("k") and regions is not None:
                models.cable.start()
            if key in (27,ord("q")):
                break
            try:
                stamp,frame=camera.next()
            except queue.Empty:
                continue
            if frame is None:
                if stamp=="end":
                    break
                gate=AlarmGate()
                models.cable.calibration=None
                models.cable.collecting=False
                for tracker in getattr(getattr(models.ppe,"predictor",None),"trackers",[]):
                    tracker.reset()
                sound.update(set(),[])
                panel=np.zeros((300,850,3),np.uint8)
                cv2.putText(panel,"Yayin kesildi. Tekrar baglaniliyor.",(24,150),0,.9,(200,200,255),2)
                cv2.imshow(title,panel)
                continue
            if regions is None or frame.shape[:2]!=last_shape:
                models.cable.calibration=None
                models.cable.collecting=False
                regions=zones(frame,args.bolge_sec)
                last_shape=frame.shape[:2]
            active,det,detail=models.run(frame,*regions)
            confirmed,phrases=gate.update(active,stamp)
            sound.update(confirmed,phrases)
            for label,rect in zip(("Atolye","Kablo"),regions):
                a,b,c,d=rect
                cv2.rectangle(frame,(a,b),(c-1,d-1),(255,190,50),2)
                cv2.putText(frame,label,(a+4,b+22),0,.65,(255,190,50),2)
            for item in det:
                if item.label=="person":
                    a,b,c,d=map(int,item.box)
                    missing=sorted(rule for who,rule in confirmed if who==item.track)
                    color=(45,50,255) if missing else (200,200,180)
                    cv2.rectangle(frame,(a,b),(c,d),color,2)
                    cv2.putText(frame,f"#{item.track} {' '.join(missing)}",(a,max(20,b-4)),0,.65,color,2)
            banner=detail+" | "+(", ".join(sorted({r for _,r in confirmed})) or "Aktif uyari yok")
            cv2.rectangle(frame,(0,0),(frame.shape[1],36),(25,25,25),-1)
            cv2.putText(frame,banner,(8,25),0,.65,(255,255,255),2)
            if phrases and banner!=last_banner:
                print(" • ".join(MESSAGES[k] for k in phrases),flush=True)
            last_banner=banner
            cv2.imshow(title,frame)
    finally:
        sound.valid=set()
        camera.close()
        cv2.destroyAllWindows()

def main():
    p=argparse.ArgumentParser(description="Atölye kamerası ve Türkçe anons")
    p.add_argument("--onluk",choices=["askili","uzun"],default="askili")
    p.add_argument("--onluk-modeli",choices=["yerel","ozel"],default="yerel")
    p.add_argument("--esik",type=float,default=1.25)
    p.add_argument("--kaynak",help="Video yolu veya kamera numarası. RTSP için gizli istemi kullanın.")
    p.add_argument("--bolge-sec",action="store_true")
    p.add_argument("--ses-test",action="store_true")
    args=p.parse_args()
    if not 1 < args.esik < float("inf"):
        p.error("--esik 1 değerinden büyük, sonlu olmalı.")
    if args.ses_test:
        Sound().play("kask")
    else:
        live(args)

if __name__=="__main__":
    main()
