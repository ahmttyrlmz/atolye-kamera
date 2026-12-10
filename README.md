# Atölye Kamerası

Mevcut sabit kameranın tek yayınında kask, eldiven, gözlük, önlük ve kablo alanını izleyen yerel Python uygulaması. Görüntü, çıkarım ve anons aynı bilgisayarda işlenir. Varsayılan profilde API anahtarı gerekmez. Anons bilgisayarın ses çıkışından gelir. Atölyede duyulması için bu çıkışa atölye hoparlörünü bağlayın.

## Windows ile ilk çalıştırma

1. 64 bit Python 3.11 ve Python Launcher yüklü olsun. ZIP içindeki klasörü çıkartın.
2. **Baslat.bat** dosyasına çift tıklayın. İlk çalıştırmada Python paketlerini ve altı model dosyasını indirir. Model dosyalarının bütünlüğünü denetler. Daha sonra indirilmiş dosyaları kullanır.
3. Askılı veya uzun kollu önlüğü seçin. Kamera ya da kayıt cihazının verdiği RTSP adresini girin. Giriş ekranda görünmez. Deneme için yerel bir video dosyasının tam yolunu veya USB kamera numarasını da girebilirsiniz.
4. İlk görüntüde sürükleyerek **atölye kural alanını** seçin ve Enter tuşuna basın. İkinci görüntüde sabit kablonun seçilebildiği yakın alanı işaretleyip Enter tuşuna basın. Bu iki dikdörtgen sonraki açılış için kaydedilir. Bölge seçimi iptal edilirse uygulama kapanır.
5. Seçili bölgede sağlam olduğu önceden bilinen kablo görünürken izleme penceresinde **K** tuşuna basın. Uygulama 30 işlenmiş kareden görüntü referansı çıkarır. O zamana kadar ekranda kablonun beklediği gösterilir, ekipman kuralları çalışır. Kamera kesilip yeniden bağlandığında referansı yenileyin. İnce kesik görüntüde seçilemiyorsa o bölgeye kablo alarmı için güvenmeyin.
6. **Q** veya **Esc** ile çıkın. Farklı kamera ya da tezgâh için **B** ile yeniden bölge seçin.

## Terminalden çalıştırma

Uygulama klasöründe, Windows PowerShell ile:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe app.py --ses-test
.\.venv\Scripts\python.exe app.py --onluk uzun --bolge-sec
```

Linux veya macOS'ta aynı komutları bir Python 3.11 sanal ortamında çalıştırın. Ses için Linux'ta ffplay veya aplay, macOS'ta afplay kullanılır. Video ile örnek: `python app.py --kaynak ornek.mp4 --onluk askili`. Ortam değişkeniyle bağlantı için `ATOLYE_KAMERA` desteklenir. Yayın adresi ayar dosyasına yazılmaz.

## Model ve alarm davranışı

| Kontrol | Model ve uygulamadaki davranış |
|---|---|
| Kask, gözlük, eldiven | PPE YOLOv8m'nin doğrudan eksiklik etiketleri kullanılır. Eksiklik kutusunun merkezi yalnızca bir izlenen kişiye aitse ve kişinin ayak noktası kural alanındaysa değerlendirilir. |
| Önlük | Varsayılan yerel YOLOE-11s modeli seçiminize göre apron veya lab coat etiketini arar. Omuzları ve kalçaları seçilebilen kişide önlük algısı yoksa “Lütfen iş önlüğünüzü kontrol edin” der. Gövde görünürlüğü YOLO11n-pose ile değerlendirilir. |
| Kablo | MSherbinii EfficientAD öğretmen, öğrenci ve oto-kodlayıcı ağları yalnızca seçili kablo görüntüsünü işler. İki hata haritasının üst yüzde 0,5 sınırını sağlam referansla karşılaştırır. Varsayılan başlangıç eşiği referansın 1,25 katıdır. Işık değişimi, bir el veya yerinden oynatılmış kablo da puanı yükseltebilir. |
| Anons | Aynı kişi ve kural için 3 saniye boyunca gözlem gerekir. Aynı kuralın anonsları arasında en az 20 saniye vardır. Gözlemler arasında 2 saniyeden uzun boşluk varsa doğrulama yeniden başlar. Yavaş makinelerde hız ölçülmelidir. |

Ekrandaki “Aktif uyarı yok”, doğrulanmış bir alarm bulunmadığı anlamına gelir. Sistem elektriksel süreklilik ölçmez. İlk saha kontrolünde farklı kişiler, mesafeler ve aydınlatmalarla yanlış uyarıları ve kaçırılan ihlalleri kaydedin. Kablo için güvenli şekilde önceden çekilmiş sağlam ve hasarlı örneklerle değerlendirin. Referans katsayısı örneğin `--esik 1.4` ile değiştirilebilir.

### Önceden seçilen özel önlük modelleri

Varsayılan deneyim her iki önlük tipinde de bilgisayarda çalışır. Model notundaki özel seçeneklere geçmek için:

- **Askılı / SPPE_SNUAI** — aynı bilgisayarda Roboflow Inference sunucusunu 9001 numaralı portta başlatın, sanal ortama `pip install inference-sdk` ile istemciyi kurun ve `ROBOFLOW_API_KEY` tanımlayın. `python app.py --onluk askili --onluk-modeli ozel` komutu yerel sunucudaki `sppe_snuai/7` modelini çağırır. Sunucu kurulumu: https://inference.roboflow.com/quickstart/run_a_model/
- **Uzun kollu / laboratuvar modeli** — EAlnahari/GraduationProject ekibinin eğitilmiş best.pt dosyasını models/labcoat.pt olarak yerleştirin. Sonra `python app.py --onluk uzun --onluk-modeli ozel` çalıştırın. Yayımlanan Drive adresinden dosya bu hazırlıkta alınamadı. Yerel YOLOE seçeneği bu dosyayı gerektirmez.

## Kaynaklar

- PPE ağırlıkları: https://huggingface.co/jashwanthpeddisetty0712/ppe-detection-yolov8m
- Kablo ağırlıkları: https://huggingface.co/MSherbinii/efficientad-cable
- YOLOE: https://docs.ultralytics.com/models/yoloe/
- Önlük modelleri: https://universe.roboflow.com/yolov8-hbk5q/sppe_snuai ve https://github.com/EAlnahari/GraduationProject
- Türkçe anonslar Piper tr_TR-dfki-medium ile oluşturulmuştur: https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR/dfki/medium
- Model indirme adresleri ve SHA-256 değerleri models.json içindedir. Python 3.11 veya 3.12 ile çalıştırın.

## Kontroller

Kural testleri: `python -m unittest -v test_rules`. Ses sınaması: `python app.py --ses-test`. Gerçek ağırlıklarla tek karede iki önlük modu ve kablo çıkarımı ayrıca sınandı. Atölyenin kamerası, gerçek tespit doğruluğu ve fiziksel hoparlör teslim öncesi denenmedi.
