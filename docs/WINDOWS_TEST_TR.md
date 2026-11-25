# Windows elle test listesi (10–15 dakika)

Amaç: arkadaşının Windows bilgisayarında `DIP_Midterm.exe`'nin hocanın göreceği şekilde çalıştığını kendi gözünle doğrulamak. Her adımda **ne yapacağın** ve **ne görmen gerektiği** yazıyor. Bir şey farklıysa satırın yanına not al, ekran görüntüsü çek ve devam et.

> Sayılar örnek görüntülere göre testlerde doğrulandı. Aynı çıkmalılar.

---

## 0. Hazırlık (2 dk)

Exe'yi iki yoldan biriyle al:

- [ ] **A — Bilgisayarda derle:**
  - `DIP_Midterm_build_kit.zip`'i aç ve `build_windows.bat`'a çift tıkla.
  - Sonda **`SUCCESS: dist\DIP_Midterm.exe is ready.`** ve raporda **`result ALL PASSED`** görmelisin.
  - Python yoksa bat dosyası "Install Python 3.14 (64-bit) … not 3.15" der.
- [ ] **B — GitHub'dan indir:** reponun Actions sekmesinde son yeşil çalışma → `DIP_Midterm-windows` artifact'ı → zip'ten `DIP_Midterm.exe`.
- [ ] **İlk açılış:**
  - SmartScreen uyarısı çıkarsa: **More info → Run anyway**.
  - Önce splash görünür (kare → altıgen şeridi ve "Metamorphosis"), sonra pencere açılır. İlk açılış ~10 saniye sürebilir, sonrakiler daha hızlı.

## 1. Açılış (1 dk)

- [ ] Pencere başlığı **"Metamorphosis — COMP 4360 Image Lab"**; görev çubuğunda iç içe kare/altıgen ikonu.
- [ ] Koyu tema; ORIGINAL panelinde "Drop an image here or press Ctrl+O" ve **Load sample image ▾**.
- [ ] Araç çubuğunda Open'ın yanında **Samples ▾** var; tıklayınca 7 örnek listelenir.
- [ ] Help → About: Miray Yıldırım, COMP 4360 · Fall 2026, Python ve OpenCV sürümleri, şerit motifi.
- [ ] **Load sample image ▾ → Low-contrast still life**: iki panel **aynı genişlikte ve aynı ölçekte**; durum çubuğunda "PSNR vs Original: identical".

## 2. A · Basics (1 dk)

- [ ] **Grayscale:** Result gri olur; panel başlığı "640×480 · Gray".
- [ ] **Flip H ↕:** Result **baş aşağı**. **Flip V ↔:** **ayna** görüntüsü.
- [ ] **Rotate 90° CW ↻:** Result "480×640" olur; iki panel hâlâ aynı ölçekte.
- [ ] **Ctrl+Z** iki kez (geri al), **Ctrl+Y** bir kez (yinele); History sekmesinde adımlar kalın/soluk değişir.
- [ ] **Ctrl+R (Reset):** Result, Original'a döner; History'de "Reset to Original" adımı görünür ve geri alınabilir.

## 3. B · Affine (2 dk)

- [ ] **Rotation:** angle 30.
  - **Expand canvas** açıkken köşeler kesilmez.
  - Kapatınca aynı boyutta kalır, köşeler kesilir.
  - Theory'de "LAST RUN" altında **M (2×3)** ve **3×3** matris görünür.
- [ ] **Scale:**
  - sx = 2 (Uniform açık) → Result **1280×960**.
  - Uniform'u kapat, sy = 0.5 → **1280×240**.
- [ ] **Translate:** dx = 100, Border = **White** → sol tarafta beyaz şerit, boyut aynı.
- [ ] **Shear:** Mode = Both, shx = 0.3, shy = −0.2 → tuval büyür, hiçbir yer kesilmez.
- [ ] Interpolation **Nearest** ↔ **Bicubic**, **1** tuşuyla (100 %) yakınlaştırınca fark görünür.

## 4. C · Intensity (1.5 dk)

- [ ] **Negative:** siyah ↔ beyaz; Theory'deki eğri ters köşegen.
- [ ] **Gamma:**
  - Slider'ın ortası ~0.71, γ = 1 biraz sağında.
  - γ = 0.5 → Result aydınlanır; sağdaki T(r) eğrisi köşegenin **üstünde**.
- [ ] **Contrast Stretching:**
  - Preset Auto → r1/r2 kutuları kullanılan değerleri gösterir ve etiketlerinde **"found"** yazar.
  - Theory'deki eğri üzerindeki noktayı fareyle **sürükle** → preset **Manual**'a geçer, sonuç canlı değişir.

## 5. D · Spatial filters (1.5 dk) — örnek: **Noisy checkerboard**

- [ ] **Mean** k = 7: bulanıklaşır; Theory'de "Kernel 7×7 (sum = 1)" ısı haritası, sayı yok. Bir hücrenin üstüne gel → başlıkta değeri görünür.
- [ ] **Gaussian** k = 5: hücrelerde sayılar görünür (5×5).
- [ ] **Median** k = 5: tuz-biber noktaları kaybolur; Theory'de **"Neighbourhood 5×5"**, hücrelerde ağırlık yok.
- [ ] **Laplacian:** Output = Sharpened → kenarlar keskinleşir.
- [ ] **Sobel:** Output X → dikey kenarlar; Y → yatay kenarlar; Direction → renkli kenarlar.

## 6. E · Histogram (1 dk)

- [ ] Original paneline tıkla → histogram Original'a geçer; Result'a tıkla → Result'a. Alt satırda min/max/mean/std/entropy.
- [ ] **CDF** kutusunu işaretle → sağ eksende birikimli eğri.
- [ ] **Histogram Equalization** seç:
  - Histogram kendiliğinden **Original + Result** ve CDF'ye geçer.
  - Result'ın CDF'si neredeyse düz bir çizgidir.
  - Color images = **I of HSI** de çalışır.

## 7. F · Threshold & morphology (1.5 dk)

- [ ] Örnek **Text under uneven light**, **Threshold (binary)**:
  - Method **Otsu** → T kutusunda ve durum satırında aynı T (~141), etikette "found". Histogramda T çizgisi, formül arg max σ_B².
  - Method **Iterative** → "found 142.04 · 2 iterations"; formül değişir.
  - Method **Manual** → T slider'ı etkinleşir.
- [ ] Örnek **Shapes with holes**: **Erode / Dilate / Open / Close**.
  - Open noktaları siler, Close çizgi boşluğunu kapatır.
  - SE şekli değişince Theory'deki B ızgarası değişir.
  - **"threshold first" ipucu çıkmaz** (örnek tam ikili).

## 8. Ekstralar (3 dk)

- [ ] **Caravaggio Lab:**
  - Bit-Plane Slicing → "All 8 planes (grid)" 2×4 ızgara.
  - Quantization b = 3 → merdiven eğrisi.
  - Add Noise (Salt & pepper) → durum çubuğunda **"PSNR vs Original … dB"**.
- [ ] **Tools → Filter Shoot-out:** önce **Square → hexagon tiling** + Add Noise (Salt & pepper, density 10). Pencerede **Median ★ best** (~33 dB, mean/Gaussian ~23 dB).
- [ ] **Escher Lab:**
  - Hole Filling → Apply → delikler dolar; Apply'ın üstündeki notta "Input already binary".
  - **Connected Components (count)** → **7 objects** (min area 50); min area'yı 0 yap → sayı artar (gürültü noktaları).
  - **Touching discs** (gri) → Connected Components → notta "Input thresholded: Otsu, T = 121", histogramda T çizgisi.
  - Low-contrast still life → Gradient / Top-hat / Black-hat → Apply → simsiyah değil; notta "values 0–58 stretched to 0–255".
- [ ] **Mondrian Lab:**
  - **Touching discs** → Watershed → **15 objects**; Hough Circles → **15 circles**.
  - Region Growing → görüntüye **tıkla**, seed oraya taşınır. Low-contrast still life'ta kırmızı üçgene tıkla → yalnızca üçgen boyanır (~%7.6).
  - **Square → hexagon tiling** → Hough (Lines) → Apply → sol üstte **"30 lines"**, altın çizgiler.
  - Text örneğinde Adaptive Threshold → sağ alt köşe de okunur.
- [ ] **Matisse Lab:**
  - Channel Viewer (HSI) → 2×2 ızgara.
  - **Color wheel** → Hue Segmentation → sadece yeşiller renkli kalır; kaydırıcıların altında ton şeridi (35–85 parlak).
  - Color Slicing → bir renk karesine **tıkla** → R, G, B o renge döner, küçük kutuda görünür.
- [ ] **Durum satırı ve Cancel:**
  - Low-contrast still life → Erode → Apply → Apply'ın üstündeki notta "Tip: threshold first …"; alttaki durum satırı "…" ile biter, kesilmez.
  - Gamma'yı oynat → **Cancel** → History'ye adım eklenmez, γ kutusu eski değerine döner.
  - Caravaggio Lab → Intensity-Level Slicing → A'yı 140 yap → histogramda [140, 180] gölgeli ve "%2.6"; arka plan koyu gri (50).
- [ ] **Botticelli Atelier:** Pencil Sketch → "Show the steps" 4 adımı gösterir.
- [ ] **Görünüm:**
  - Araç çubuğunda **Split (wipe)** → kaydırıcıyla Original/Result geçişi; **Difference** → |O − R|.
  - Fare tekerleğiyle 32×'ten fazla yakınlaştır → pikselin içinde sayılar görünür.
  - **Pixel Inspector** sekmesinde 5×5 tablo.
- [ ] **File → Pipeline:**
  - Export → .json kaydet.
  - Başka bir örnek aç → Import → aynı adımlar History'ye eklenir.
- [ ] Sağ üstteki **☀ Light** ile açık tema; tekrar basınca koyu.

## 9. Dosyalar ve Türkçe karakterler (1 dk)

- [ ] **Save Result As** → adı `sonuç_görüntü.png`, klasör adında da Türkçe karakter olsun (ör. `Masaüstü\çalışma`). Kayıt olur.
- [ ] Aynı dosyayı **Open** ile ve **sürükle-bırak** ile tekrar aç → açılır.
- [ ] `.jpg` olarak kaydet → kalite sorulur (1–100).

## 10. Gerçek kamera (2 dk) — ayrı test

Otomatik testler webcam'i yalnızca **sahte bir kamerayla** denedi. Gerçek kamerayı ve Windows'un izin ayarını sadece bu adım doğrular.

- [ ] **Kamera varsa:**
  - Main pencerede **Edge Detectors** (Canny) seçiliyken **Tools → Webcam Live Mode**.
  - Solda kamera görüntüsü, sağda canlı Canny kenarları; alt satırda "Edge Detectors · … ms per frame".
  - Main penceredeki parametreyi değiştir (ör. T1) → sağdaki görüntü anında değişir.
  - **Snapshot → Original** → kare ana pencereye "Webcam snapshot" olarak gelir. Close → kamera ışığı söner.
- [ ] **Windows izni kapalıysa** (Ayarlar → Gizlilik ve güvenlik → Kamera → "Masaüstü uygulamalarının kameraya erişmesine izin ver" kapalı):
  - **"Camera not available"** mesajı çıkar ve **Windows'taki** ayarın yerini adım adım söyler (Mac'te macOS adımlarını söyler). Uygulama kapanmaz.
  - Ayarı aç, uygulamayı yeniden başlat → canlı mod çalışır.
- [ ] **Kamera hiç yoksa:** mesaj çıkar, menü öğesi "Webcam Live Mode (no camera found)" olur ve devre dışı kalır.

## 11. Dayanıklılık (1 dk)

- [ ] Bir `.txt` dosyasının uzantısını `.png` yap ve aç → "Can't open image" mesajı, uygulama **kapanmaz**.
- [ ] Büyük bir fotoğraf (ör. 12 MP) aç → Median k = 15 → durum çubuğunda kısa süre dönen çubuk, arayüz donmaz.
- [ ] Scale ile sx = 5 (büyük fotoğrafta) → "reduce the scale" mesajı, çökme yok.

---

## Bana geri getir

- Bu listede işaretlemediğin ya da farklı çıkan satırlar (satır + kısa not).
- Sorunların ekran görüntüleri.
- `selftest_report.txt` (A yolunu kullandıysan) ve Windows sürümü (Ayarlar → Sistem → Hakkında).
- Hata çıktıysa log dosyası: `%LOCALAPPDATA%\COMP4360\Metamorphosis\metamorphosis.log`.
