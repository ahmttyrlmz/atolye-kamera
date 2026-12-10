"""EfficientAD'nin üç yayımlanmış ağını seçilmiş kablo bölgesine uygular."""
from pathlib import Path
import numpy as np

REVISION="5d57c8b11dc73f10c5c888f3b00706836238f8e7"
FILES=("teacher","student","autoencoder")

class Cable:
    def __init__(self,folder):
        import torch
        from torch import nn
        self.torch=torch
        self.device="cuda" if torch.cuda.is_available() else "cpu"
        allowed=[set,nn.Sequential,nn.Conv2d,nn.ReLU,nn.AvgPool2d,nn.Upsample,nn.Dropout]
        with torch.serialization.safe_globals(allowed):
            self.networks=[torch.load(Path(folder)/(k+".pth"),weights_only=True,map_location=self.device).eval()
                           for k in FILES]
        self.samples=[]
        self.calibration=None
        self.collecting=False

    def start(self):
        self.samples.clear()
        self.calibration=None
        self.collecting=True

    def observe(self,crop):
        if not self.collecting and self.calibration is None:
            return None
        import cv2
        t=self.torch
        im=cv2.resize(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB),(256,256))
        arr=(im.astype(np.float32)/255-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
        x=t.from_numpy(arr.transpose(2,0,1)).unsqueeze(0).to(self.device)
        with t.inference_mode():
            teacher,student,ae=[m(x) for m in self.networks]
            n=teacher.shape[1]
            if student.shape[1]!=2*n or ae.shape!=teacher.shape or student.shape[2:]!=teacher.shape[2:]:
                raise ValueError("EfficientAD ağlarının çıkış boyutları uyuşmuyor.")
            errors=[(teacher-student[:,:n]).square(),(ae-student[:,n:]).square()]
            peaks=np.array([np.quantile(v.mean(dim=1).cpu().numpy(),.995) for v in errors])
        if not np.isfinite(peaks).all():
            raise ValueError("Kablo modelinin puanı geçersiz.")
        if self.collecting:
            self.samples.append(peaks)
            if len(self.samples)>=30:
                self.calibration=np.maximum(np.max(self.samples,axis=0),1e-8)
                self.collecting=False
        if self.calibration is None:
            return None
        return float(np.max(peaks/self.calibration))
