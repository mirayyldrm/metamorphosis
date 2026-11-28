# Çalışma Notları — Metamorphosis (COMP 4360)

Bu dosya her aşamadan sonra güncellenir. Amaç: demoda her özelliği kendi cümlelerinle anlatabilmen.

**İçindekiler**
1. Mimari
2. İşlemler (A–F)
3. Satır satır: beş temel algoritma
4. Olası demo soruları

---

## 1. Mimari

```
src/
├── main.py            giriş noktası; --selftest ile pencere açmadan test
├── selftest.py        donmuş exe'yi doğrulayan başsız test
├── core/              Qt YOK — saf Python/numpy/OpenCV
│   ├── registry.py    Param, Section, Operation + register() / run()
│   ├── state.py       Original + Result zaman çizelgesi (undo/redo/history)
│   ├── io.py          Türkçe karakterli yollarda güvenli okuma/yazma
│   ├── samples.py     kodla üretilen 7 örnek görüntü (sabit seed)
│   ├── pipeline.py    History adımları → JSON, başka görüntüye / klasöre uygulama
│   ├── quality.py     MSE, PSNR, filtre karşılaştırması (shoot-out)
│   └── utils.py       ensure_gray, is_binary, to_uint8, describe, pixel_text
├── ops/               saf işlemler: fn(img, **params) -> yeni görüntü
│   ├── basics.py      A · Basics
│   ├── affine.py      B · Affine Transforms
│   ├── intensity.py   C · Negative, Gamma, Contrast Stretching
│   ├── filters.py     D · Mean, Gaussian, Median, Laplacian, Sobel
│   ├── histogram.py   E · histogram, istatistik, Equalization
│   ├── morphology.py  F · Threshold, Erode, Dilate, Open, Close
│   ├── caravaggio.py  Caravaggio Lab: log, dilimleme, bit düzlemleri, quantization, unsharp
│   ├── noise.py       Caravaggio Lab: gürültü ekleme
│   ├── escher.py      Escher Lab: morfolojik algoritmalar (fill_holes, iskelet, sayım …)
│   ├── mondrian.py    Mondrian Lab: segmentasyon (adaptive, kenarlar, Hough, region growing, watershed)
│   ├── color.py       elle yazılmış BGR ↔ HSI dönüşümü
│   ├── matisse.py     Matisse Lab: renk uzayları ve renk işlemleri
│   └── botticelli.py  Botticelli Atelier: sanat efektleri
└── app/               Qt arayüzü — registry'den otomatik üretilir
    ├── main_window.py pencere, menüler, araç çubuğu, dock'lar
    ├── op_flow.py     önizle / uygula / undo / redo / history akışı
    ├── op_panel.py    sol panel: ağaç + parametre formu
    ├── param_form.py  Param'lardan slider, spin box, combo üretir
    ├── image_view.py  zoom/pan görünümü, piksel ızgarası + ViewSync (ortak ölçek)
    ├── compare.py     Side by side / Split (wipe) / Difference görünümleri
    ├── worker.py      ağır işlemler için arka plan iş parçacığı
    ├── pipeline_actions.py  File → Pipeline menüsü
    ├── dialogs/       Filter Shoot-out penceresi
    └── docks/         histogram, history, theory (+ eğri/çekirdek grafiği), inspector
```

**Registry fikri.** Her işlem tek bir yerde, bir `Operation` olarak tanımlanır. Tanımda şunlar bulunur: ad, bölüm, formül (mathtext), açıklama, parametreler (`Param`), saf fonksiyon (`fn`), eşdeğer kod (`code`) ve çalıştıktan sonra gösterilecek bilgiler (`info`: affine matrisi, Otsu'nun T'si…). Arayüz geri kalan her şeyi buradan üretir. Yeni işlem eklemek üç şey demek: saf fonksiyon, bir `register(...)` çağrısı ve bir test.

**Neden `core/` Qt'siz?** Görüntü işleme mantığı arayüzden bağımsız olunca pytest ile hızlıca test edilir ve selftest pencere açmadan çalışır. "Algoritma nerede?" sorusunun cevabı da nettir: `ops/`.

**`registry.run()` ne yapar?**
1. Parametreleri doğrular: aralığa sıkıştırır, çekirdek boyutunu tek sayıya çevirir.
2. İşlem gri görüntü istiyorsa girişi griye çevirir ve bunu not eder.
3. Morfolojide giriş ikili (yalnız 0/255) değilse "önce threshold uygula" ipucunu ekler.
4. Fonksiyonu çalıştırır, süresini ölçer ve `info`'yu hesaplar.
5. Sonucu her zaman `uint8` olarak döndürür.

Girdi görüntüsü **asla değiştirilmez**.

**Parametreler akıllı.**
- `active_when`: bir parametre ancak başka bir parametre belirli bir değerdeyken etkin olur. Örnekler: Shear'de mod X iken `shy` soluk; Threshold'da yöntem Otsu iken T soluk.
- `bound`: aralık görüntüye göre ayarlanır. Translate'te `dx ∈ [−W, W]`, `dy ∈ [−H, H]`.
- `scale="log"`: γ ve Scale gibi çarpımsal parametrelerde 1 değeri slider'ın ortasına yakın durur.

### Original, Result ve zaman çizelgesi (`core/state.py`)
- `original` yüklendikten sonra değişmez. Tek istisna Edit → **Use Result as Original**: o zaman geçmiş de yeniden başlar.
- Result bir **zaman çizelgesidir**: her adım (işlem sonrası görüntü + `HistoryEntry`) bir listede durur; bir işaretçi (`index`) o an hangi adımda olduğumuzu gösterir.
  - **Undo** işaretçiyi bir geri, **Redo** bir ileri alır.
  - **History**'de bir satıra tıklamak işaretçiyi o adıma taşır.
  - Geri gidip yeni bir işlem uygulayınca işaretçiden sonraki adımlar (redo kısmı) silinir; editörlerin çoğu böyle çalışır.
  - **Reset to Original** de bir adımdır, yani geri alınabilir.
  - Görüntüler ~1 GB'ı aşarsa en eski adımlar silinir.
- İşlemler Result üzerinde **zincirlenir**: Grayscale → Threshold → Open gibi akışlar bu sayede çalışır.

**Canlı önizleme.** Parametreli işlemlerde slider oynadıkça sonuç ~100 ms gecikmeyle (debounce) **hep aynı taban görüntüden** (o anki Result) yeniden hesaplanır; etkiler üst üste binmez. **Apply** sonucu yeni bir adım olarak kaydeder, **Cancel** önizlemeyi atar.

### "Bulunan" değerler (Phase 1 düzeltmesi)
- Bazı parametreleri işlemin kendisi hesaplar: Otsu ve Iterative'in T'si, kontrast germe presetlerinin r1/s1/r2/s2 noktaları. Bu parametreler `found=True` diye işaretli.
- Parametre devre dışıyken (ör. yöntem Otsu iken T), uygulama bulunan değeri kutuya yazar ve etikete "found 141" ekler. Iterative'de iterasyon sayısı da yazılır.
- Durum satırı ve History de bulunan değeri gösterir. Böylece histogramdaki T çizgisi ile kutudaki sayı hiçbir zaman çelişmez.
- Threshold'un formülü seçilen yönteme göre değişir (`formula_for`).

### Ağır işler arka planda (`app/worker.py`)
- Küçük görüntülerde işlem anında ve aynı iş parçacığında çalışır; kod basit kalır.
- Görüntü ~4 MP'den büyükse işlem `QThreadPool`'daki bir işçide çalışır; durum çubuğunda "çalışıyor" çubuğu döner, arayüz donmaz.
- **Nesil sayacı (generation):** her yeni istek sayacı bir artırır. Slider tekrar oynadığında eski önizlemenin sonucu gelirse, numarası eski olduğu için atılır. Yeni görüntü açmak, undo/redo ve Cancel de bekleyen işleri geçersiz kılar.

### "Show code" artık gerçek kaynak (Phase 3)
- Lab işlemlerinin kod örneği, uygulamanın çalıştırdığı **fonksiyonun kendi kaynağıdır** (`registry.source` → `inspect.getsource`), ardından parametrelerle bir çağrı satırı gelir. Gösterilen kod ile çalışan kod tanım gereği aynıdır.
- Exe'de bu kaynakların bulunması için `ops/*.py` dosyaları veri olarak pakete eklenir. Selftest bunu kontrol eder.

### Yeni parametre türleri (Phase 3)
- **matrix:** tıklanan hücrelerden oluşan ızgara. Hit-or-miss'te 1 / · / −1, özel SE'de 1 / ·.
- **Görüntüye tıklama:** region growing'in seed noktası, Original ya da Result'a tıklayarak seçilir (`Operation.click`). Koordinat kutularının aralığı 0..W−1 ve 0..H−1'dir.

### Zincirleme artık görünür (Mac testi sonrası)
- İşlemler Result üzerine zincirlenir; threshold → erode gibi akışlar bunun için gerekli. Ama bunu fark etmemek yanıltıcıydı: bir kez Grayscale uygulayınca sonraki her şey gri çıkıyordu.
- Artık **Result başlığı** Original'dan bu yana yapılan adımları gösteriyor ("Grayscale → Rotation 30° → Scale ×2"; uzunsa "5 steps"; tam liste ipucunda). Yanında **↺ Start from Original** düğmesi var. Reset ile aynı iş, geri alınabilir.
- Result'ta adım varken bir işlem seçilince **Apply'ın üstünde** "Applies to the current Result (3 steps since the Original)" yazıyor; aynı düğme orada da var.
- **Senkron zoom:** boyutlar aynıysa ortak ölçek. Farklıysa (döndürme, büyütme sonrası) her panel kendine sığar; zoom ve pan göreli eşlenir. Büyük bir Result artık Original'ı nokta kadar küçültmez.
- **Samples ▾ düğmesi:** araç çubuğunda Open'ın yanında; 7 örneği listeler, seçileni yükler (File → Open Sample ile aynı menü, aynı `load_sample`). Mac'te menü çubuğu ekranın en üstünde olduğu için örnek değiştirmek gözden kaçıyordu. Yeni örnek yüklemek dosya açmak gibidir: Original değişir, History baştan başlar.
- **Saturation & Brightness** float HSV'de hesaplanıyor. OpenCV'nin 8-bit HSV'si renk tonunu 0–179'a yuvarladığı için a = b = 1 bile renkleri 2–3 seviye kaydırıyordu; artık birebir aynı kalıyor.

### Mac testi 2 (25 Kasım) — neler değişti, neden
- **Durum satırı artık kesilmiyor:** sol taraf tek bir satır (`app/status_bar.py`). Uzun metin "…" ile kısalıyor, tam metin ipucunda (tooltip). Sağdaki alanlar (Result boyutu, imleç, zoom, PSNR) onu ezemiyor. Önceden mesaj bu alanların altında kalıp yarım görünüyordu.
- **Panel notu:** Apply'ın üstündeki kutu son çalıştırmanın bulduklarını (T, nesne sayısı, aralıktaki piksel yüzdesi) ve ipuçlarını ("Tip: threshold first …") gösterir. Başka işlem seçilince ya da Cancel'da kaybolur (`run_note` in `app/op_flow.py`).
- **Cancel:** önizlemeyi atar ve kontrolleri son Apply'daki (ya da varsayılan) değerlere döndürür; History'ye hiçbir şey eklenmez. Ayrıca Result'ı hiç değiştirmeyen bir Apply (ör. γ = 1) History'ye adım eklemez, durum satırı "the Result did not change" der. Senin gördüğün "gamma=1" adımı büyük olasılıkla böyle bir Apply'dı.
- **İkili görüntü isteyen şekil algoritmaları** (Hole Filling, Connected Components, Convex Hull, Hit-or-Miss, Thinning, Skeleton): girdi 0/255 değilse önce eşiklenir (`binarize` in `ops/escher.py`). Yöntem (Otsu / Iterative / Manual T) ve Invert seçilebilir; kullanılan T, T kutusunda, panel notunda ("Input thresholded: Otsu, T = 121") ve histogramda çizgi olarak görünür. Önceden gri görüntüde sıfır olmayan her piksel "nesne" sayıldığı için her şey tek nesne oluyordu. Erode/Dilate/Open/Close ise gri görüntüde de anlamlı (yerel min/maks) olduğu için eşiklemez, ipucunu gösterir.
- **Intensity-Level Slicing:** siyah ekran bir hata değildi. Low-contrast still life'ın seviyeleri ~89–154 aralığında. A'yı 140'a çekince [140, 180] aralığında pikselin %2.6'sı kalıyor, gerisi siyah oluyordu. Artık aralık histogramda gölgeli, yüzdesi panelde yazıyor. Binary modda arka plan slayttaki gibi **50** (`intensity_slice_binary(..., background=50)`).
- **Hough Lines gerçek bir hataydı:** OpenCV 5'te `HoughLinesP` çıktısı (N, 1, 4) yerine (N, 4). Çizgi bulununca kod çöküyor, hata da kesik durum satırında görünmüyordu. `lines.reshape(-1, 4)` iki sürümde de çalışır. Tiling örneğinde varsayılanlarla 30 çizgi; 0 bulunursa "try lower line votes" ipucu çıkar.
- **Region Growing renkte Lab ΔE kullanır:** renkli görüntüde benzerlik, Lab uzayındaki Öklid uzaklığı ΔE = √(ΔL² + Δa² + Δb²). Low-contrast still life'ta kırmızı üçgen ile kahverengi arka planın gri seviyeleri çok yakın (gri ile τ = 20'de görüntünün %90'ı), ama renkleri farklı: ΔE ile τ = 12'de yalnızca üçgen (%7.6). Gri görüntüde kural aynı: |f − f(seed)| ≤ τ. Bölge = benzer piksellerin seed'e bağlı olan bileşeni (`connectedComponents`).
- **Top-hat / Black-hat:** top-hat B'den **küçük** parlak ayrıntıları bırakır; büyük şekiller arka plan sayılır, bu yüzden "Shapes with holes"ta büyük şekiller kaybolur (doğru davranış). Değerler küçük (0–58 gibi) olduğu için sonuç simsiyah görünüyordu. Varsayılan B artık slayttaki pirinç örneğindeki gibi 41×41 dikdörtgen; sonuç gösterim için 0–255'e geriliyor (Raw ve Equalize seçenekleri de var). Gradient küçük B (3) kullanır.
- **Hue şeridi:** Hue Segmentation'ın kaydırıcılarının altında OpenCV'nin 0–179 ton ölçeği; seçili aralık parlak, gerisi soluk. Sarı ~30'da olduğu için 35–85 aralığı yeşilleri alır, sarıları dışarıda bırakır.
- **Color Slicing'de renk seçme:** görüntüye tıklayınca o pikselin rengi prototip olur (`Operation.pick`), küçük kutuda RGB değeriyle görünür. Renk, işlemin girdisi olan Result'tan okunur.
- **Webcam düğmesi (28 Kasım):** araç çubuğunda Samples ▾'ın yanında; Tools → Webcam Live Mode ile aynı `open_webcam`'ı çağırır. Simgesi `app/icon.py`'de QPainter ile çiziliyor (emoji değil, Windows'ta da aynı görünür) ve temanın yazı rengini alıyor. Kamera yoksa menü öğesi eskisi gibi devre dışı kalır, düğme kalmaz: her tıklamada açıklayıcı mesaj çıkar.
- **Kamera mesajı platforma göre:** Windows'ta Settings → Privacy & security → Camera; macOS'ta System Settings → Privacy & Security → Camera. Mac'te izin, uygulamayı başlatan programa verilir (Terminal'den çalıştırırsan Terminal'e).

### Phase 4 notları
- **Durum satırı önce sonucu söyler:** "Hough Lines & Circles: 15 circles · 3.1 ms · mode=Circles, …". Bulunan T ya da sayı en başta, sonra süre, en son parametreler; satır kesilse bile sonuç görünür. Tam metin ipucunda (tooltip).
- **Parametre formu yalnızca seçili modun kontrollerini gösterir** (Hough'ta Circles iken çizgi ayarları gizli). Bulunan değerler (Otsu T) gizlenmez, devre dışı görünür.
- **Ondalık ayraç:** sistem Türkçe olsa da arayüz "0.70" gösterir. Pencere ve alt widget'lar İngilizce sayı biçimiyle oluşturulur.
- **Watershed:** su baskını gürültüsü bastırılmış (Gaussian σ = 2.5) bir kopya üzerinde yapılır. OpenCV'nin watershed'i komşu pikseller arasındaki renk farkına göre ilerler; ham fotoğraftaki gürültü çentikli sınırlar yaratıyordu.
- **Kamera:** açılamazsa ya da kare gelmezse Windows'taki izin ayarının yerini adım adım söyleyen bir mesaj çıkar.
- **Menüler:** File → Recent, File → Export Comparison (Original | Result tek görüntü), Help → Quick Start (F1), Help → Keyboard Shortcuts.
- **Teslim:** `tools/make_submission.py --from-ci` exe'yi HEAD commit'inin yeşil Windows build'inden indirir, README.pdf'in en fazla 2 sayfa olduğunu ve zip yapısını kontrol eder.

### Dock'lar
- **Histogram:** aktif paneli izler; Original'a tıklarsan Original'ın, Result'a tıklarsan Result'ın histogramı görünür (PDF'teki "Show histogram of current panel").
  - Y ekseni "% of pixels". Gri görüntüde tek eğri, renklide B/G/R eğrileri çizilir.
  - CDF kutusu birikimli dağılımı sağ eksende (%) gösterir.
  - Alt satırda min, max, ortalama, standart sapma ve entropi var. Entropi: $H = -\sum p \log_2 p$ (bit).
  - **Eşitleme** seçilince Original + Result parlaklık histogramlarına ve CDF'ye geçer.
  - **Threshold** önizlenirken, eşiklenen gri girdinin histogramını T çizgisiyle gösterir. Sonucun histogramı sadece 0 ve 255'te iki çubuktan ibaret olurdu.
- **Pixel Inspector:** imlecin altındaki pikselin iki paneldeki değeri ve çevresindeki 5×5 komşuluk; hücreler kendi gri tonlarıyla boyanır. Kanal seçilebilir: Intensity (renklide luminance), R, G, B.
- **Theory:** bölüm, formül, açıklama, parametreler ve "LAST RUN" kutusu (affine matrisi M ve 3×3 hâli, Otsu/iteratif T ve iterasyon sayısı, kontrast germede kullanılan noktalar). **Show code** bu gerçek değerlerle üretilen OpenCV kodunu gösterir.
- **Theory grafiği** (sağ üst):
  - **Nokta işlemlerinde** canlı s = T(r) eğrisi; kesikli çizgi özdeşlik (s = r). Kontrast germede iki nokta sürüklenebilir; sürükleyince preset Manual'a geçer.
  - **Filtrelerde** çekirdek ızgarası, değerleriyle. Yumuşatma çekirdeklerinin toplamı 1'dir, ortalama parlaklık korunur. Türev çekirdeklerinin (Laplacian, Sobel) toplamı 0'dır, düz bölgede sonuç 0 olur.
  - **Median'da** "Neighbourhood k×k" gösterilir, hücrelere değer yazılmaz: median doğrusal değil, ağırlığı yoktur.
  - 5×5'ten büyük çekirdeklerde sayı yazılmaz, ısı haritası çizilir; fareyle bir hücrenin üstüne gelince değeri başlıkta görünür.
  - **Morfolojide** yapısal eleman B (1 = B'nin parçası).
- **History:** tüm adımlar; mevcut adım kalın, redo kısmı soluk.

### Görüntü = sayı matrisi (Ch.1)
- Renkli görüntü numpy'da `H×W×3`, gri görüntü `H×W` dizisidir. Değerler `uint8`, yani 0–255 arasıdır.
- **OpenCV kanal sırası BGR'dir**, RGB değil. Ekrana basmadan önce `cvtColor(BGR2RGB)` yapılır (`image_view.to_qimage`).
- numpy → QImage dönüşümünde satır başına bayt sayısı (`strides[0]`) verilir ve `.copy()` ile Qt görüntüsü numpy belleğinden ayrılır. Yoksa numpy dizisi silinince görüntü bozulur.

### Dosya okuma/yazma (`core/io.py`)
- `cv2.imread`, Windows'ta Türkçe karakter içeren yollarda (ör. `görüntü.png`) **başarısız olur**. Bu yüzden dosya önce `np.fromfile` ile bayt olarak okunur, sonra `cv2.imdecode` ile bellekte çözülür. Yazarken `cv2.imencode` + `tofile` kullanılır.
- Alfa kanalı beyaz zemine bindirilir, 16-bit görüntü 8-bit'e indirilir ve kullanıcıya not olarak bildirilir.
- JPEG'lerde EXIF yönü uygulanır; telefon fotoğrafları yan yatmaz.
- WebP'de kalite 100 = kayıpsız. OpenCV kayıpsız modu ancak 100'ün üstünde açtığı için kod 100'ü 101'e çeviriyor.

### Karşılaştırma: aynı ölçek, senkron zoom
- Original ve Result panelleri her zaman eşit genişlikte (50/50). **Sync Zoom & Pan** varsayılan olarak açık.
- Senkron açıkken "Fit" **tek bir ortak ölçek** kullanır: iki panelin sığdırma ölçeklerinden küçük olanı. Böylece aynı görüntü iki panelde birebir aynı boyutta görünür; bir panelde zoom ya da pan yapınca diğeri aynı piksel merkezine gider (`image_view.ViewSync`).
- **Neden önemli?** Ölçekler farklıysa göz, büyük görünen görüntüyü "daha keskin" ya da "daha parlak" algılayabilir. Rotation ya da Scale sonrası Result büyüse bile pikseller iki panelde aynı boyutta kalır.

### Karşılaştırma modları (`app/compare.py`)
- **Side by side:** iki panel yan yana (varsayılan).
- **Split (wipe):** tek panel. Kaydırıcının solunda Original, sağında Result; aradaki çizgiyi kaydırarak aynı bölgeyi önce/sonra görürsün.
- **Difference |O − R|:** `cv2.absdiff` ile piksel piksel mutlak fark (Ch.2 görüntü çıkarma). Değişmeyen yerler siyah, işlemin dokunduğu yerler parlak.
- **Piksel ızgarası:** 16× zoom'dan itibaren piksel sınırları, 32×'ten itibaren her pikselin değeri çizilir. Gri görüntüde tek sayı, renklide R, G, B alt alta. Ch.1'deki "görüntü bir sayı matrisidir" fikri gözle görülür.
- **PSNR / MSE:** durum çubuğunda Result, Original ile karşılaştırılır (boyutlar aynıysa).
  - $MSE = \frac{1}{N}\sum (O - R)^2$
  - $PSNR = 10\log_{10}(255^2 / MSE)$ dB
  - Yüksek PSNR, Original'a daha yakın demek; aynı görüntüde sonsuzdur.

### Pipeline'lar (`core/pipeline.py`)
- Pipeline, History'deki son Reset'ten sonraki adımların listesidir: her adım bir işlem adı ve parametreleri.
- **Export** bunu JSON olarak kaydeder:

  ```json
  {"format": "metamorphosis-pipeline", "version": 1, "steps": [{"op": "intensity.gamma", "params": {"gamma": 0.5}}]}
  ```
- **Import** dosyayı doğrular (bilinmeyen işlem ya da hatalı parametre adım numarasıyla raporlanır) ve adımları mevcut Result'a uygular; her adım History'ye ayrı girer.
- **Apply to Another Image** başka bir görüntü açıp aynı adımları tekrar oynatır.
- **Batch** bir klasördeki bütün görüntülere uygular ve sonuçları aynı adlarla başka bir klasöre yazar.

### Logaritmik slider (γ, Scale)
- γ **çarpımsal** bir parametre: γ = 0.5 ile γ = 2 birbirinin tersi gibi etki eder. Doğrusal bir slider'da 0.1–1 aralığı (bütün aydınlatma tarafı) çubuğun ilk ~%18'ine sıkışıyordu.
- Log slider log γ'yı eşit aralıklara böler: γ = 1 çubuğun ~%59'unda, slider'ın tam ortası γ = √(0.1·5) ≈ 0.71 (geometrik ortalama).

### "Show code" kuralı
- Theory'deki kod örnekleri yalnızca OpenCV **4.x**'te de var olan çağrıları kullanır, çünkü slaytlar 4.x. Uygulamanın kendisi OpenCV 5.1 ile çalışıyor.
- `tests/test_code_snippets.py` her işlemin **her modu** için örneği gerçekten çalıştırır ve sonucun uygulamanın sonucuyla **birebir** aynı olduğunu kontrol eder. Yani gösterilen kod, uygulamanın yaptığının ta kendisi.

### Paketleme (exe)
- PyInstaller çapraz derleme yapamaz: Windows exe'si Windows'ta derlenir. Mac'te aynı spec ile bir "smoke build" yapıp selftest'i donmuş programda çalıştırıyoruz.
- GitHub'daki private repoya her push'ta Windows exe'si bulutta derlenip selftest'ten geçiriliyor.
- PyInstaller her açılışta matplotlib'e yeni bir geçici klasör verip font önbelleğini baştan kurduruyordu (~10 sn). `main.py` önbelleği kalıcı bir kullanıcı klasörüne yönlendiriyor.

---

## 2. İşlemler

### A · Basics (Ch.1–2) — `src/ops/basics.py`

| İşlem | Formül (r = satır, c = sütun, H×W görüntü) | OpenCV | Görünen etki |
|---|---|---|---|
| Grayscale | $Y = 0.299R + 0.587G + 0.114B$ | `cvtColor(BGR2GRAY)` | Tek kanal; yeşil en ağır çünkü göz yeşile en duyarlı |
| Flip H ↕ | $g(r,c) = f(H-1-r,\ c)$ | `flip(img, 0)` | Baş aşağı (yatay eksene göre) |
| Flip V ↔ | $g(r,c) = f(r,\ W-1-c)$ | `flip(img, 1)` | Ayna görüntüsü (dikey eksene göre) |
| Flip both | $g(r,c) = f(H-1-r,\ W-1-c)$ | `flip(img, -1)` | 180° dönüşle aynı |
| Rotate 90° CW | $g(r,c) = f(H-1-c,\ r)$ | `rotate(ROTATE_90_CLOCKWISE)` | Genişlik ve yükseklik yer değiştirir |
| Rotate 90° CCW | $g(r,c) = f(c,\ W-1-r)$ | `rotate(ROTATE_90_COUNTERCLOCKWISE)` | Aynı, ters yönde |
| Rotate 180° | $g(r,c) = f(H-1-r,\ W-1-c)$ | `rotate(ROTATE_180)` | Flip both ile aynı |
| Reset to Original | — | `original.copy()` | Geri alınabilir bir adım |

**Ana fikir.** Flip ve 90° döndürmeler yalnızca piksellerin **yerini değiştirir** (indeks permütasyonu). Yeni değer hesaplanmadığı için interpolasyon gerekmez ve bilgi kaybolmaz: iki kez flip ya da dört kez 90° döndürme orijinali birebir geri verir (testlerde var).

**İsimlendirme notu.** "Flip horizontal" farklı kaynaklarda zıt anlamlarda kullanılıyor. Uygulama **slaytların** kuralını izliyor (Flip H = `flip(img, 0)`); butonda eksen ve ok gösteriliyor, README'de de belirtilecek.

### B · Affine Transforms (Ch.2) — `src/ops/affine.py`

Hepsi bir 2×3 matris M kurar: $[x', y']^T = M \cdot [x, y, 1]^T$. Bu, 3×3 homojen matrisin son satırı (0, 0, 1) atılmış hâlidir. Theory'deki "LAST RUN" iki hâli de gösterir. Ortak parametreler:
- **Interpolation:** Nearest / Bilinear / Bicubic. Yeni piksel kaynakta tam sayı olmayan bir konuma düştüğünde değerinin nasıl hesaplanacağı. Nearest blok blok, Bilinear yumuşak, Bicubic en keskin.
- **Border:** Black / White / Replicate / Reflect. Kaynak görüntünün dışından gelen alan neyle dolacak.

**`fit_matrix` (warp_fit) fikri.** Döndürme ya da shear görüntüyü kaydırıp büyütür; çıktı boyutu sabit kalırsa köşeler kesilir.
1. Görüntünün 4 köşesini M ile dönüştür.
2. Bu noktaların sınır kutusunun sol üst köşesi (x0, y0) kadar M'yi geri kaydır: `M[:, 2] -= (x0, y0)`.
3. Çıktı boyutu = sınır kutusunun boyutu.

| İşlem | Parametreler | Formül / M | Not |
|---|---|---|---|
| Rotation | θ ∈ [−180, 180], 0.5° adım; Expand canvas | `getRotationMatrix2D((w/2, h/2), θ, 1)`; α = cos θ, β = sin θ | Pozitif θ = saat yönünün **tersine**. Expand kapalıyken slayttaki gibi aynı tuval ve kesik köşeler. |
| Scale | sx, sy ∈ [0.1, 5] (log slider); Uniform | $M = [[s_x, 0, 0], [0, s_y, 0]]$ | Çıktı (w·sx, h·sy). 100 MP üstü reddedilir. |
| Translate | dx ∈ [−W, W], dy ∈ [−H, H] | $M = [[1, 0, d_x], [0, 1, d_y]]$ | Tuval aynı; içerik bir taraftan çıkar, diğer taraf kenar rengiyle dolar. |
| Shear | X / Y / Both; shx, shy ∈ [−1, 1] | $M = [[1, sh_x, 0], [sh_y, 1, 0]]$ | Mod X'te shy = 0, mod Y'de shx = 0. `fit_matrix` negatif shear'i de kesmeden gösterir. |

**Neden 3×3 homojen matris?** Öteleme (translation) 2×2 bir matrisle yazılamaz. Üçüncü koordinatı 1 yapınca öteleme de matris çarpımı olur ve dönüşümler çarpılarak birleştirilebilir (döndür-sonra-ötele = $M_2 M_1$).

### C · Intensity Transformations (Ch.3) — `src/ops/intensity.py`

Hepsi **nokta işlemi**: çıktı yalnızca pikselin kendi değerine bağlı, s = T(r). Bu yüzden 256 elemanlı bir tablo (LUT) bir kez hesaplanıp `cv2.LUT` ile bütün görüntüye uygulanır.

| İşlem | Formül | Parametre | Etki |
|---|---|---|---|
| Negative | $s = L - 1 - r$ | — | Siyah ↔ beyaz; iki kez uygulamak orijinali verir. |
| Gamma | $s = c\,r^{\gamma}$ (r ∈ [0,1], c = 1) | γ ∈ [0.1, 5], log slider | γ < 1 açar, γ > 1 koyulaştırır. |
| Contrast Stretching | Üç parçalı doğru (§3.1) | Preset, r1, s1, r2, s2, renk modu | Dar bir aralıktaki değerleri geniş aralığa yayar. |

**Contrast Stretching presetleri.**
- **Auto (min–max):** (r_min, 0) ve (r_max, 255).
- **Percentile 2–98 %:** uçlardaki %2'lik aykırı değerleri yok sayar.
- **Threshold at mean:** r1 = r2 = ortalama, s1 = 0, s2 = 255. Slayttaki özel durum: sonuç ikili (siyah-beyaz) olur.
- **Manual:** slider'lar.

**Renkli görüntüde iki seçenek var.**
- **Luminance (Lab L):** sadece parlaklık kanalı gerilir, renk tonu (hue) korunur.
- **Per channel:** B, G, R ayrı ayrı gerilir; renkler kayabilir.

### D · Spatial Filters (Ch.3) — `src/ops/filters.py`

Doğrusal filtreler bir çekirdeği (kernel) görüntü üzerinde kaydırır ve her pikseli komşularının ağırlıklı toplamıyla değiştirir. k tek sayıdır, çünkü çekirdeğin bir merkezi olmalı.

| İşlem | Formül | Parametreler | Etki |
|---|---|---|---|
| Mean / Box | $g = \frac{1}{k^2}\sum f$ | k ∈ 1–31 (tek), varsayılan 5 | Gürültüyü azaltır ama kenarları da bulanıklaştırır. |
| Gaussian | $G(x,y) = \frac{1}{2\pi\sigma^2}e^{-\frac{x^2+y^2}{2\sigma^2}}$ | k, σ ∈ [0, 10] (0 = k'den türet) | Yakın komşular daha ağır; box'tan daha yumuşak bulanıklık. |
| Median | $g = \mathrm{median}\{f(s,t)\}$ | k ∈ 3–31 (tek) | **Doğrusal değil** (sıralama istatistiği). Tuz-biber noktaları ortanca değere hiç ulaşamaz, bu yüzden yok olur; kenarlar keskin kalır. |
| Laplacian | $\nabla^2 f = f_{xx} + f_{yy}$, $g = f - c\nabla^2 f$ | 5×5 Gaussian ön-yumuşatma, ksize ∈ {1,3,5,7}, çıktı modu, c | İkinci türev: düz bölgede 0, kenarın iki yanında güçlü. ksize = 1, slayttaki 4-komşu çekirdeği [[0,1,0],[1,−4,1],[0,1,0]]. |
| Sobel (X / Y) | $G_x = \partial f/\partial x$, $G_y = \partial f/\partial y$, $\lvert\nabla f\rvert = \sqrt{G_x^2+G_y^2}$ | çıktı (X, Y, Magnitude, Direction), ön-yumuşatma, ksize | X dikey kenarları, Y yatay kenarları bulur. Direction modunda kenar yönü renk tonuyla (HSV) gösterilir. |

**Neden `CV_64F`?** Türevler negatif olabilir (koyudan açığa ve açıktan koyuya kenarlar). Sonuç doğrudan `uint8` olarak hesaplansaydı negatifler 0'a kesilir, kenarların yarısı kaybolurdu. Önce 64-bit float hesaplanıyor, sonra `convertScaleAbs` ile |G| gösteriliyor.

**Neden ön-yumuşatma?** Türev gürültüyü büyütür. Önce 5×5 Gaussian uygulamak sahte kenarları azaltır.

### E · Histogram Operations (Ch.3) — `src/ops/histogram.py`
- **Histogramı göster:** Histogram sekmesi (yukarıda anlatıldı).
- **Histogram Equalization:**
  - Formül: $s_k = (L-1)\sum_{j=0}^{k} p_r(r_j)$, yani her seviye birikimli histograma (CDF) göre eşlenir.
  - Yöntem: `cv2.equalizeHist` ya da elle yazılmış CDF eşlemesi (§3.3).
  - Renkli görüntüde **yalnızca parlaklık** eşitlenir: YCrCb'nin Y'si ya da HSV'nin V'si. B, G, R ayrı ayrı eşitlenseydi renkler kayardı.
  - **Etki:** histogram yayılır, CDF yaklaşık bir doğruya döner, kontrast artar.

### F · Thresholding (Ch.5) & Morphology (Ch.4) — `src/ops/morphology.py`

**Threshold (binary):** $g = 255$ eğer $f > T$, aksi hâlde 0. Gri giriş ister; renkli görüntü otomatik griye çevrilir.
- **Manual:** sabit T (0–255, varsayılan 128).
- **Iterative (Ch.5):** T = (μ1 + μ2)/2 tekrarı (§3.2). T ve iterasyon sayısı Theory'de görünür.
- **Otsu:** bütün T'leri dener ve iki sınıfı en iyi ayıranı seçer: $T^* = \arg\max_T \sigma_B^2(T)$, $\sigma_B^2 = P_1 P_2 (\mu_1 - \mu_2)^2$.
  - $P_1, P_2$: sınıflardaki piksel oranları; $\mu_1, \mu_2$: sınıfların ortalamaları.
  - Sınıflar hem kalabalık hem birbirinden uzaksa $\sigma_B^2$ büyüktür.
- **Invert:** nesne arka plandan koyuysa siyah-beyazı değiştirir (`THRESH_BINARY_INV` gibi).
- T, histogramda dikey çizgi olarak görünür.
- **Uneven light örneği:** tek bir global T, aydınlatması eşit olmayan bir sayfada başarısız olur. Bu, Mondrian Lab'deki adaptive thresholding'e iyi bir giriş.

**Yapısal eleman (SE) B:**
- Şekil: Rect, Ellipse (disk), Cross, Line (horizontal), Line (vertical).
- Boyut 1–51 (tek), iterasyon 1–10.

| İşlem | Formül | Etki |
|---|---|---|
| Erode | $A \ominus B = \{z \mid (B)_z \subseteq A\}$ | B nesnenin içine tamamen sığıyorsa piksel kalır: nesneler küçülür, ince kısımlar ve noktalar kaybolur. Gri görüntüde yerel minimum. |
| Dilate | $A \oplus B = \{z \mid (\hat B)_z \cap A \neq \emptyset\}$ | B nesneye değiyorsa piksel beyaz olur: nesneler büyür, küçük boşluklar kapanır. Gri görüntüde yerel maksimum. |
| Open | $A \circ B = (A \ominus B) \oplus B$ | Küçük parlak gürültüyü siler, ince köprüleri koparır; büyük nesnelerin boyutu korunur. |
| Close | $A \bullet B = (A \oplus B) \ominus B$ | Küçük delikleri doldurur, dar boşlukları birleştirir. |

**Idempotent:** Open ya da Close'u ikinci kez uygulamak hiçbir şeyi değiştirmez (testlerde var). Morfolojiye ikili olmayan bir görüntü gelirse durum çubuğu "önce threshold uygula" der.

### Caravaggio Lab (Ch.2–3 ekstraları) — *"Reveal what the shadows hide."*

`src/ops/caravaggio.py` ve `src/ops/noise.py`. Nokta işlemleri burada da LUT ile yapılıyor ve hepsinin T(r) eğrisi Theory'de canlı görünüyor.

| İşlem | Formül | Parametreler | Etki |
|---|---|---|---|
| Log Transform | $s = c\log(1+r)$, $c = 255/\log(1 + r_{max})$ | — | Koyu değerleri açar, parlakları sıkıştırır: gölgedeki ayrıntı görünür. En parlak piksel 255'te kalır. |
| Intensity-Level Slicing | [A, B] içinde $s = L_h$; dışında $L_b$ (50) ya da r | A, B, mod, $L_h$, $L_b$ | Bir yoğunluk aralığını öne çıkarır. Binary modu slayttaki `intensity_slice_binary` (arka plan 50), Retain background `intensity_slice_retain`. Aralık histogramda gölgeli. |
| Bit-Plane Slicing | $r = \sum_{k=0}^{7} b_k 2^k$ | Single plane (k), All 8 planes (ızgara), Reconstruct (ilk n düzlem) | Üst düzlemler şekli taşır, alt düzlemler gürültü gibidir. |
| Quantization (Ch.2) | $s = \lfloor r/\Delta \rfloor \cdot \Delta$, $\Delta = 2^{8-b}$ | b = 1–8 bit | 2^b seviye kalır. Az seviyede yumuşak geçişler bantlara bölünür (false contouring). Eğri bir merdiven. |
| Unsharp / High-Boost | $g = f + k(f - \bar f)$ | k (miktar), bulanıklık k×k, σ | Bulanık kopyayı çıkarınca kenarlar kalır (maske); geri eklemek kenarları vurgular. k = 1 unsharp masking, k > 1 high-boost. |
| Add Noise | $g = f + \eta$ | Gaussian σ / tuz-biber yoğunluğu, seed | Filtreleri denemek için gürültü. Seed sabit, böylece önizleme titremez ve aynı gürültü tekrar üretilebilir. |

**Bit düzlemi = quantization bağlantısı.** İlk n düzlemi tutmak (`img & 0b11110000`), görüntüyü n bit'e quantize etmekle aynı şey. İki işlem de aynı merdiven eğrisini çizer.

**Unsharp masking tek bir çekirdektir.** $f + k(f - G*f) = ((1+k)\delta - k\,G) * f$. Yani keskinleştirme de doğrusal bir filtre: merkezi büyük ve pozitif, çevresi negatif. Theory'deki ızgara bu eşdeğer çekirdeği gösterir; toplamı 1, bu yüzden ortalama parlaklık değişmez.

**Gaussian ve tuz-biber gürültüsü.**
- Gaussian gürültü her pikseli biraz oynatır; mean ve Gaussian filtreleri bunu ortalamayla azaltır.
- Tuz-biber gürültüsü birkaç pikseli tamamen 0 ya da 255 yapar. Ortalama bu aşırı değeri komşularına yayar; **median** ise onu tamamen atar.
- **Tools → Filter Shoot-out** üçünü aynı k ile yan yana koyar ve her birinin Original'a göre PSNR'ını yazar. Örnek (tiling, %10 tuz-biber, k = 5): girdi 14.4 dB, mean 23.1 dB, Gaussian 23.1 dB, **median 33.1 dB**.

### Escher Lab (Ch.4) — *"Where one shape ends, another begins."* — `src/ops/escher.py`

| İşlem | Formül | Etki |
|---|---|---|
| Gradient / Top-hat / Black-hat | $(A\oplus B)-(A\ominus B)$, $A-(A\circ B)$, $(A\bullet B)-A$ | Kenar çizgisi (küçük B); opening'in sildiği, B'den küçük parlak ayrıntılar; closing'in doldurduğu küçük koyu ayrıntılar. Hat'lerde B varsayılanı 41×41 dikdörtgen, sonuç gösterim için gerilir. Formül seçime göre değişir. |
| Illumination Correction | $A + T_{hat} - B_{hat}$ | Küçük ayrıntıların kontrastı artar, yavaş değişen arka plan azalır. B ayrıntılardan büyük olmalı (31). |
| Boundary Extraction | $A - (A\ominus B)$ | Erozyonun sildiği pikseller = sınır. |
| Hole Filling | §3.4 | Dışarıdan ulaşılamayan arka plan = delik; doldurulur. |
| Connected Components (count) | — | Her bağlı beyaz bölgeye renk ve numara verir; **minimum alanın altındakiler** koyu gri kalır ve sayılmaz (Assignment 1'deki hücre sayımı gibi). Sayı görüntünün sol üstünde, durum satırında ve Theory'de yazar. "Shapes with holes" örneğinde min alan 50 ile **7 nesne**, filtresiz 41. |
| Convex Hull | — | Her nesneyi içine alan en küçük dışbükey şekil; aradaki alan girintileri gösterir. |
| Hit-or-Miss | $A \circledast B$ | 3×3 desenin tam eşleşmesi: 1 = ön plan, −1 = arka plan, · = fark etmez. Varsayılan desen sol üst köşeleri bulur. |
| Thinning | — | Bağlantıyı bozmadan kenar piksellerini soyar; tek piksellik çizgi kalır (Zhang–Suen / Guo–Hall). |
| Morphological Skeleton | §3.5 | Lantuéjoul iskeleti: kopuk olabilir, ama şekil ondan geri kurulabilir. |
| Custom SE | — | B'yi 5×5 ızgarada çiz; yatay bir çubuk sadece yatayda etki eder. |

### Mondrian Lab (Ch.5) — *"Divide the canvas, find the order."* — `src/ops/mondrian.py`
- **Adaptive Threshold:** her pikselin eşiği, çevresinin (Gaussian ağırlıklı) ortalaması eksi C. Eşit olmayan ışıkta Otsu'nun karanlık köşeyi tamamen siyah yaptığı yazı örneğinde köşe de doğru ayrılıyor (testte Otsu ortalaması < 20, adaptive > 230).
- **Niblack / Sauvola:**
  - $T = m + k\,s$ (Niblack)
  - $T = m[1 + k(s/R - 1)]$ (Sauvola)

  m ve s yerel ortalama ve standart sapma. Sauvola, Niblack'in arka plandaki gürültüyü büyütmesini frenler.
- **Multi-Level Threshold:** iki eşik, üç sınıf (0 / 128 / 255). İki seviyeli Otsu bütün t1 < t2 çiftlerini dener ve $\sum \omega_k \mu_k^2$'yi en büyük yapanı seçer. Bu, sınıflar arası varyansı en büyük yapmakla aynıdır, çünkü $\mu_T$ sabit.
- **Edge Detectors:**
  - Roberts (2×2 köşegen), Prewitt (eşit ağırlık), Sobel ve Scharr (orta satıra daha çok ağırlık): $\sqrt{G_x^2+G_y^2}$.
  - LoG: önce Gaussian, sonra Laplacian.
  - Canny: kenar inceltme (non-maximum suppression) ve iki eşikli histerezis (T1 < T2).
- **Hough:** her kenar pikseli, kendinden geçen bütün doğrulara (ρ, θ) ya da çemberlere (a, b, r) oy verir; çok oy alanlar çizilir. Diskler örneğinde **15 çember**.
- **Region Growing:** görüntüye tıklanan seed'den başlar; seed'e τ'dan yakın olan **4- ya da 8-komşulara** yayılır (Ch.2 komşuluk). Gri görüntüde yakınlık |f − f(seed)|, renkli görüntüde Lab renk farkı ΔE. 8-komşulukta köşeden değen bölgeler de birleşir.
- **Watershed:**
  1. Eşiklemeden sonra birbirine değen diskler tek bir leke olur.
  2. Mesafe dönüşümü (distance transform) her diskin merkezinde tepe yapar.
  3. $D > \alpha \max D$ olan tepeler işaretçi (marker) olur.
  4. Su baskını bu işaretçilerden başlar; baskınların buluştuğu yerler beyaz çizgilerdir.

  Diskler örneğinde α = 0.65–0.80 arası **15 nesne** verir (varsayılan 0.7).

### Matisse Lab (Ch.6) — *"Let color do the drawing."* — `src/ops/matisse.py`, `src/ops/color.py`
- **HSI elle yazıldı** (OpenCV'de yok):
  - $I = (R+G+B)/3$
  - $S = 1 - 3\min(R,G,B)/(R+G+B)$
  - $\theta = \arccos\frac{\frac12[(R-G)+(R-B)]}{\sqrt{(R-G)^2+(R-B)(G-B)}}$, $H = \theta$ eğer $B \le G$, değilse $360^\circ - \theta$
  - Geri dönüş 120°'lik sektörlerle yapılır (RG, GB, BR). Gidiş-dönüş hatası 0; kırmızı 0°, yeşil 120°, mavi 240°.
- **Channel Viewer:** RGB, HSV, HSI, Lab, YCrCb kanallarını 2×2 ızgarada gösterir. V, I, L, Y gri bir fotoğraf gibidir; H, a/b, Cr/Cb rengi taşır.
- **Pseudo-Color:** gri seviyeleri renge çevirir. Colormap üç pürüzsüz transfer fonksiyonudur (eğride R, G, B çizgileri); intensity slicing aralığı eşit bantlara böler.
- **Hue Segmentation:** renk tonuna göre seçim; ışık değişse de H pek değişmez. OpenCV'de H 0–179 aralığındadır (derece ÷ 2). "From" değeri "to"dan büyükse seçim kırmızının etrafından dolanır (wrap-around).
- **Color Slicing:** bir prototip renge (R, G, B) küp ya da küre mesafesinde olan renkler kalır, diğerleri nötr gri olur. Prototip, görüntüye tıklanarak seçilir.
- **k-Means:** pikselleri Lab uzayında K kümeye ayırır; her pikseli kümesinin ortalama rengine boyar. Lab'da mesafe, gözün algısına RGB'den daha yakındır. Seed sabit, sonuç tekrarlanabilir.
- **Gray-World:** sahnenin ortalamasının gri olduğunu varsayar; her kanalı, ortalaması genel ortalamaya eşit olacak şekilde ölçekler. Renk kaymasını (cast) giderir.
- **Saturation & Brightness:** HSV'de S ve V çarpılır, H korunur.
- **Skin Detection:** YCrCb'de $133 \le C_r \le 173$, $77 \le C_b \le 127$ kutusu. Parlaklık (Y) dikkate alınmaz; farklı parlaklıktaki ten aynı kutuya düşer.
- **Equalization'da "I of HSI":** sadece I eşitlenir, H ve S korunur (Ch.6 slaytı).

### Botticelli Atelier — *"Where operations become art."* — `src/ops/botticelli.py`
- **Pencil Sketch:**
  1. Gri.
  2. Negatif.
  3. Gaussian bulanıklık.
  4. **Bölme:** gri / (255 − bulanık negatif), yani color dodge (Ch.2 görüntü bölme).

  Düz yerlerde oran ~1, yani beyaz kâğıt; kenarlarda oran düşer, kalem çizgisi oluşur. "Show the steps" dört adımı 2×2 gösterir.
- **Cartoon:** median (düz bölgeler, keskin kenarlar) → k-means ile K renk → adaptive eşikle kenarlar → maske ile birleştirme (AND).
- **Pop-Art 2×2:** quantization (Ch.2) ve dört farklı colormap (pseudo-color, Ch.6).
- **Emboss:** yönlü bir türev çekirdeği (ışığa doğru negatif, ters yönde pozitif) ve 128 gri taban. Işığa bakan kenarlar kabarık, diğerleri çökük görünür.

### Webcam canlı modu (Tier 3)
- Tools → Webcam Live Mode: seçili işlem kamera görüntüsüne ~30 kare/sn uygulanır (kareler en fazla 640 px genişliğe küçültülür).
- Ağır işlemler (k-means, cartoon) canlıda çalıştırılmaz; **Snapshot → Original** ile kare ana pencereye alınır.
- Kamera açılamazsa mesaj çıkar ve menü öğesi devre dışı kalır.

---

## 3. Satır satır: beş temel algoritma

Bu beş fonksiyon kursun elle yazılan çekirdek algoritmaları (SPEC §9). Her satırın ne yaptığını ve formülün hangi terimine karşılık geldiğini bil.

### 3.1 `contrast_stretch` — `src/ops/intensity.py`

**Slayttaki formül:**

| Aralık | Çıktı |
|---|---|
| r < r1 | s = (s1 / r1) · r |
| r1 ≤ r ≤ r2 | s = (s2 − s1)/(r2 − r1) · (r − r1) + s1 |
| r > r2 | s = (255 − s2)/(255 − r2) · (r − r2) + s2 |

Üç doğru parçası (0, 0) → (r1, s1) → (r2, s2) → (255, 255) noktalarını birleştirir.

```python
def stretch_value(r, r1, s1, r2, s2):                       # (1)
    if r < r1:                                              # (2)
        return s1 / r1 * r                                  # (3)
    if r <= r2:                                             # (4)
        if r2 == r1:                                        # (5)
            return s1                                       # (6)
        return (s2 - s1) / (r2 - r1) * (r - r1) + s1        # (7)
    return (255 - s2) / (255 - r2) * (r - r2) + s2          # (8)

def contrast_stretch(img, r1, s1, r2, s2):                  # (9)
    if r1 > r2:                                             # (10)
        r1, s1, r2, s2 = r2, s2, r1, s1                     # (11)
    lut = np.array([stretch_value(r, r1, s1, r2, s2) for r in range(256)])   # (12)
    lut = np.clip(np.round(lut), 0, 255).astype(np.uint8)  # (13)
    return cv2.LUT(img, lut)                                # (14)
```

1. **(1)** `stretch_value` tek bir giriş seviyesi r için T(r)'yi döndürür. Formülü tek bir r üzerinde yazmak, slayttaki tabloyu birebir koda çevirmek demek.
2. **(2)–(3)** **Birinci parça**, r < r1: (0, 0)'dan (r1, s1)'e giden doğru; eğim s1/r1. r1 = 0 ise bu koşul hiç doğru olmaz (r negatif olamaz), sıfıra bölme de olmaz.
3. **(4)** **İkinci parça**, r1 ≤ r ≤ r2. Önceki `if` geçmediği için burada r ≥ r1 olduğu zaten biliniyor.
4. **(5)–(6)** **Özel durum r1 = r2.** Orta parça dikey bir çizgiye döner ve eğim (s2 − s1)/0 tanımsız olur. Bu, slayttaki "Threshold at mean" durumu: r = r1 olan seviye s1'e (0) gider, büyükleri (8). satıra düşüp 255 olur. Sonuç ikili bir görüntü.
5. **(7)** Orta parçanın doğru denklemi: eğim (s2 − s1)/(r2 − r1), (r1, s1) noktasından geçiyor. r = r1'de s1, r = r2'de s2 verir.
6. **(8)** **Üçüncü parça**, r > r2: (r2, s2)'den (255, 255)'e. r2 = 255 ise bu satıra hiç gelinmez, sıfıra bölme olmaz.
7. **(10)–(11)** Kullanıcı Manual modda noktaları ters sırayla verirse (r1 > r2) iki nokta yer değiştirir; böylece fonksiyon hep soldan sağa çizilir.
8. **(12)** **LUT'u kur:** 0'dan 255'e her olası r için T(r) hesaplanır. 256 değer, görüntü boyutundan bağımsız.
9. **(13)** Değerler yuvarlanır, [0, 255]'e sıkıştırılır ve `uint8` yapılır, çünkü görüntü piksellerinin türü bu.
10. **(14)** `cv2.LUT` her pikseli tablodan geçirir: `çıktı[y, x] = lut[img[y, x]]`. Renkli görüntüde her kanala aynı tablo uygulanır. Uygulama Luminance modunda bunu sadece Lab'ın L kanalına yapar.

**Sayısal örnek:** (r1, s1) = (70, 0), (r2, s2) = (160, 255).
- r = 50 → birinci parça: 0/70 · 50 = **0**.
- r = 100 → orta parça: 255/90 · (100 − 70) + 0 = **85**.
- r = 160 → **255**.
- r = 200 → üçüncü parça: 0/95 · 40 + 255 = **255**.

[70, 160] aralığı [0, 255]'e yayılıyor; düşük kontrastlı örnekte tam olarak Auto preset'inin yaptığı şey.

### 3.2 `iterative_global_threshold` — `src/ops/morphology.py`

**Ch.5 algoritması:**
1. T₀ = ortalama.
2. Pikselleri ikiye ayır: G1 (f > T) ve G2 (f ≤ T).
3. μ1 ve μ2'yi hesapla.
4. T = (μ1 + μ2)/2.
5. |ΔT| < 0.5 olana kadar tekrarla.

```python
def iterative_global_threshold(gray, eps=0.5, max_iter=100):   # (1)
    T = float(gray.mean())                                     # (2)
    iterations = 0                                             # (3)
    while iterations < max_iter:                               # (4)
        iterations += 1                                        # (5)
        g1 = gray[gray > T]                                    # (6)
        g2 = gray[gray <= T]                                   # (7)
        mu1 = float(g1.mean()) if g1.size else T               # (8)
        mu2 = float(g2.mean()) if g2.size else T               # (9)
        T_new = (mu1 + mu2) / 2                                # (10)
        converged = abs(T_new - T) < eps                       # (11)
        T = T_new                                              # (12)
        if converged:                                          # (13)
            break                                              # (14)
    binary = np.where(gray > T, 255, 0).astype(np.uint8)       # (15)
    return T, iterations, binary                               # (16)
```

1. **(1)** `eps = 0.5` slayttaki durma ölçütü ΔT < 0.5. `max_iter` bir güvenlik sınırı: algoritma pratikte birkaç adımda yakınsar, ama döngünün asla sonsuza gitmeyeceğini garanti eder.
2. **(2)** **T₀ = ortalama yoğunluk.** Slayttaki başlangıç tahmini. `float` ile numpy sayısı düz bir Python sayısına çevrilir.
3. **(3)–(5)** Kaç tur döndüğünü sayarız; uygulama bu sayıyı Theory'de "Iterations" olarak gösterir.
4. **(6)** **G1 = T'den büyük pikseller.** `gray > T` bir True/False maskesi; `gray[maske]` sadece o piksellerin değerlerini verir.
5. **(7)** **G2 = T'ye eşit ya da küçük pikseller.** İki grup birlikte görüntünün tamamı.
6. **(8)–(9)** **μ1 ve μ2:** iki grubun ortalamaları. Bir grup boşsa (ör. tekdüze görüntü) ortalaması tanımsız olur; o zaman T'yi kullanırız, böylece T değişmez ve döngü durur.
7. **(10)** **Güncelleme kuralı:** yeni eşik, iki grup ortalamasının tam ortası.
8. **(11)** **Durma ölçütü:** T ne kadar değişti? 0.5'ten az değiştiyse yeterince kararlı.
9. **(12)–(14)** T'yi her durumda güncelleriz (son hesaplanan değer en iyisi), sonra yakınsadıysa döngüden çıkarız.
10. **(15)** **İkili görüntü:** T'den büyükler 255 (beyaz), diğerleri 0 (siyah). `cv2.threshold(..., THRESH_BINARY)` ile aynı kural.
11. **(16)** T (ondalıklı), tur sayısı ve ikili görüntü döner.

**Sayısal örnek:** pikseller [10, 20, 30, 40, 50, 60, 200, 240].
- **1. tur:** T₀ = ortalama = 81.25. G1 = {200, 240}, μ1 = 220; G2 = {10…60}, μ2 = 35. T = (220 + 35)/2 = **127.5**. ΔT = 46.25, devam.
- **2. tur:** gruplar aynı kalır, T = 127.5, ΔT = 0 < 0.5, **dur**.
- Sonuç: T = 127.5, 2 iterasyon. Siyah-beyaz: [0, 0, 0, 0, 0, 0, 255, 255].

Ortalama (81.25), parlak piksellerin azlığı yüzünden koyu tarafa kaymıştı. Algoritma eşiği iki grubun tam ortasına taşıdı.

**Otsu ile farkı:** İkisi de global tek bir T bulur. Iteratif yöntem grup ortalamalarının orta noktasını arar; Otsu bütün T'leri deneyip sınıflar arası varyansı en büyük yapanı seçer. İki tepeli (bimodal) histogramlarda genelde çok yakın sonuç verirler (testte ikisi de iki tepenin arasına düşüyor).

### 3.3 `equalize_hist_manual` — `src/ops/histogram.py`

**Formül:** $s_k = (L-1)\sum_{j=0}^{k} p_r(r_j)$, burada $p_r(r_j) = n_j / MN$ (j seviyesindeki piksel oranı).

```python
def equalize_hist_manual(gray):                        # (1)
    n_k = np.bincount(gray.ravel(), minlength=256)     # (2)
    p_r = n_k / gray.size                              # (3)
    cdf = np.cumsum(p_r)                               # (4)
    lut = np.round(255 * cdf).astype(np.uint8)         # (5)
    return cv2.LUT(gray, lut)                          # (6)
```

1. **(1)** Gri bir görüntü alır; renkli görüntüde uygulama bunu Y (ya da V) kanalına uygular.
2. **(2)** **Histogram, n_k:** `ravel()` görüntüyü tek boyutlu bir diziye açar; `bincount` her değerden kaç tane olduğunu sayar. `minlength=256` hiç görünmeyen seviyeler için de 0 yazar, böylece dizi her zaman 256 uzunlukta olur.
3. **(3)** **Normalize histogram, p_r(r_k) = n_k / MN:** `gray.size` = M·N, toplam piksel sayısı. Artık her değer bir olasılık ve toplamları 1.
4. **(4)** **Birikimli toplam, Σ_{j≤k} p_r(r_j):** `cumsum` her k için 0'dan k'ya kadar olan olasılıkları toplar. Bu CDF: "k'dan küçük ya da eşit piksellerin oranı". Hep artar ve 1'de biter.
5. **(5)** **s_k = (L − 1) · CDF:** L = 256 seviye, yani 255 ile çarpılıp en yakın tam sayıya yuvarlanır. Bu dizi eşleme tablosu: k seviyesi s_k'ya gider.
6. **(6)** Her piksel tablodan geçirilir (Contrast Stretching'deki gibi bir LUT). CDF hep arttığı için eşleme sırayı bozmaz: koyu piksel koyuluğunu korur, sadece seviyeler aralığa yayılır.

**Sayısal örnek:** 16 pikselli bir görüntü: 8 tane 50, 4 tane 100, 4 tane 200.

| Seviye | p_r | CDF | s_k |
|---|---|---|---|
| 50 | 8/16 = 0.5 | 0.5 | round(127.5) = **128** (numpy .5'i çift sayıya yuvarlar) |
| 100 | 0.25 | 0.75 | round(191.25) = **191** |
| 200 | 0.25 | 1.0 | **255** |

Seviyeler artık aralığa yayıldı; en çok bulunan seviye (50) aralığın ortasına taşındı.

**OpenCV'nin `equalizeHist`'iyle farkı:** OpenCV CDF'yi, görüntüdeki en küçük seviye 0'a gidecek şekilde yeniden ölçekler: $(cdf - cdf_{min})/(MN - cdf_{min})$. Kitaptaki formülde en küçük seviye $255 \cdot p_r(r_{min})$'e gider. Sonuçlar çok yakın (testte ortalama fark 3 seviyenin altında); fark en çok karanlık uçta görülür.

### 3.4 `fill_holes` — `src/ops/escher.py`

**Fikir (Ch.4):** Delik, nesnenin içinde kalan ve **dışarıdan ulaşılamayan** arka plandır. Arka planı görüntünün kenarından su gibi doldurursak (flood fill) ulaşılamayan her yer bir deliktir. Slayttaki $X_k = (X_{k-1} \oplus B) \cap A^c$ yinelemesi de aynı şeyi yapar: bir noktadan başlayıp sadece arka plan içinde genişleyen bir küme. `floodFill` bu genişlemeyi tek seferde yapar.

```python
def fill_holes(binary):                                                        # (1)
    h, w = binary.shape                                                        # (2)
    padded = cv2.copyMakeBorder(binary, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)   # (3)
    flood = padded.copy()                                                      # (4)
    mask = np.zeros((h + 4, w + 4), np.uint8)                                  # (5)
    cv2.floodFill(flood, mask, (0, 0), 255)                                    # (6)
    holes = cv2.bitwise_not(flood)                                             # (7)
    filled = cv2.bitwise_or(padded, holes)                                     # (8)
    return filled[1:-1, 1:-1]                                                  # (9)
```

1. **(1)** Giriş ikili bir görüntü A: nesne 255, arka plan 0.
2. **(2)** Boyutları alırız; maske boyutunu hesaplamak için lazım.
3. **(3)** **1 piksellik siyah çerçeve ekleriz.** Neden: dolguyu (0, 0) köşesinden başlatacağız. Nesne o köşeye değiyorsa dolgu başlayamaz ve yanlış sonuç çıkar. Çerçeve, köşenin her zaman arka plan olmasını ve dış arka planın tek parça olmasını garanti eder.
4. **(4)** `floodFill` görüntüyü yerinde değiştirir; asıl görüntü bozulmasın diye kopya üzerinde çalışırız.
5. **(5)** OpenCV'nin `floodFill`'i, görüntüden her yönde 1 piksel büyük bir maske ister. Çerçeveli görüntü (h+2)×(w+2) olduğu için maske (h+4)×(w+4).
6. **(6)** **Dış arka planı doldur:** (0, 0)'dan başlayıp birbirine bağlı bütün 0 pikselleri 255 yapar. Artık `flood`'da nesne de dış arka plan da beyaz; **sadece delikler siyah** kaldı.
7. **(7)** **Tersini al:** delikler beyaz, geri kalan her şey siyah olur. Bu, deliklerin maskesi.
8. **(8)** **Nesne VEYA delikler:** $A \cup \text{holes}$. Delikler artık nesnenin parçası.
9. **(9)** Eklediğimiz çerçeveyi kırparız; çıktı girişle aynı boyutta.

**Örnek:** halka şeklinde bir nesne (ortası boş çember). Dış dolgu halkanın içine giremez, çünkü halka duvar gibidir. Tersini alınca sadece iç daire beyaz kalır; OR ile halka dolu bir diske döner. Testte hem bu durum hem de köşeye değen bir nesne doğrulanıyor.

### 3.5 `morph_skeleton` (Lantuéjoul) — `src/ops/escher.py`

**Formül:** $S(A) = \bigcup_{k=0}^{K} S_k(A)$, $S_k(A) = (A \ominus kB) - (A \ominus kB) \circ B$. Burada $A \ominus kB$, A'nın B ile **k kez** aşındırılmış hâli; K, küme boşalmadan önceki son adım.

```python
def morph_skeleton(binary, se):                                              # (1)
    skeleton = np.zeros_like(binary)                                         # (2)
    eroded = binary.copy()                                                   # (3)
    while cv2.countNonZero(eroded) > 0:                                      # (4)
        opened = cv2.morphologyEx(eroded, cv2.MORPH_OPEN, se)                # (5)
        skeleton = cv2.bitwise_or(skeleton, cv2.subtract(eroded, opened))    # (6)
        smaller = cv2.erode(eroded, se)                                      # (7)
        if np.array_equal(smaller, eroded):                                  # (8)
            break                                                            # (9)
        eroded = smaller                                                     # (10)
    return skeleton                                                          # (11)
```

1. **(1)** A ikili görüntü, `se` yapısal eleman B (ör. 3×3 çarpı).
2. **(2)** İskelet boş başlar (hepsi 0); her turda bir parça eklenecek ($\bigcup$).
3. **(3)** `eroded` = $A \ominus kB$. k = 0'da A'nın kendisi; kopya üzerinde çalışırız.
4. **(4)** Küme boşalana kadar dön ($A \ominus kB = \emptyset$ olunca K'yı geçtik demektir).
5. **(5)** **Opening:** $(A \ominus kB) \circ B$. Açma, B'nin sığdığı "kalın" kısımları korur, B'nin sığmadığı ince uçları ve köşeleri siler.
6. **(6)** **$S_k$ = aşınmış küme − onun açılmışı:** açmanın sildiği pikseller, o kalınlıktaki şeklin "orta çizgisi" ve uçlarıdır. `subtract` doymalıdır (negatif çıkmaz). Bunları iskelete OR ile ekleriz: $\bigcup$.
7. **(7)** Bir sonraki k için kümeyi bir kez daha aşındır: $A \ominus (k+1)B$.
8. **(8)–(9)** **Güvenlik kontrolü:** OpenCV erozyonda görüntünün dışını "sonsuz parlak" sayar. Bu yüzden tüm görüntüyü kaplayan bir küme hiç küçülmez ve döngü sonsuza gider. Erozyon hiçbir şeyi değiştirmediyse dururuz. Bu hatayı testler yakaladı; tekdüze bir görüntü ile deneniyor.
9. **(10)** Kümeyi güncelle ve devam et.
10. **(11)** Bütün $S_k$'ların birleşimi = iskelet.

**Sayısal örnek:** 5×7'lik bir dikdörtgen, B = 3×3 çarpı.

| k | $\lvert A \ominus kB \rvert$ | İskelete eklenen |
|---|---|---|
| 0 | 35 px | 4 px (köşeler) |
| 1 | 15 px | 4 px |
| 2 | 3 px | 3 px (orta çizgi) |

Sonuç, köşegenlerle orta çizgiden oluşan klasik "X" şekli. Dikdörtgenin orta ekseni (medial axis) budur.

**Thinning ile farkı:** Thinning her zaman bağlı ve tek piksel kalınlığında bir çizgi verir. Lantuéjoul iskeleti kopuk olabilir, ama $S_k$'lar ve k değerleri saklanırsa şekil ondan geri kurulabilir: $A = \bigcup_k S_k \oplus kB$.

---

## 4. Olası demo soruları (kısa cevaplar)

**Temeller (Phase 0)**
1. **"OpenCV neden BGR kullanıyor, ekranda renkler neden ters çıkmıyor?"** — OpenCV tarihsel nedenlerle BGR sırası kullanıyor. Ekrana basmadan önce `cvtColor(BGR2RGB)` ile çeviriyoruz (`to_qimage`).
2. **"Grayscale'de neden yeşilin ağırlığı en büyük?"** — İnsan gözü yeşile en duyarlı; ağırlıklar algılanan parlaklığı (luminance) taklit ediyor.
3. **"90° döndürmede interpolasyon gerekir mi?"** — Hayır. Pikseller sadece yer değiştiriyor; dört kez döndürünce orijinali birebir geri alırız. 30° döndürmede ise hedef pikseller kaynakta tam sayı olmayan konumlara düşer, interpolasyon gerekir.
4. **"Gamma'yı neden LUT ile yaptın?"** — Nokta işlemi olduğu için çıktı sadece giriş değerine bağlı. 256 değeri bir kez hesaplamak, her piksel için `pow` çağırmaktan çok daha hızlı.
5. **"Türkçe karakterli dosya adında neden hata almıyorsun?"** — `imread` yerine `np.fromfile` + `imdecode` kullanıyorum; Windows'taki unicode yol sorununu aşıyor.

**Affine**

6. **"Döndürdüğünde köşeler neden kesilmiyor?"** — `fit_matrix` köşeleri M ile dönüştürüp sınır kutusunu buluyor, M'yi kutunun sol üstüne kaydırıyor ve çıktıyı kutu boyutunda yapıyor. Expand canvas kapalıyken slayttaki gibi kesiliyor.
7. **"Neden 3×3 homojen matris?"** — Öteleme 2×2 matrisle yazılamaz. Homojen koordinatla öteleme de çarpım olur ve dönüşümler çarpılarak birleştirilir. Sıra önemli: döndür-sonra-ötele ≠ ötele-sonra-döndür.
8. **"Nearest ile Bicubic farkı?"** — Nearest en yakın kaynak pikseli kopyalar (büyütmede blok blok görünür), Bilinear 4 komşunun, Bicubic 16 komşunun ağırlıklı ortalamasını alır; daha yumuşak ve keskin sonuç verir.

**Yoğunluk ve histogram**

9. **"Contrast stretching ile histogram eşitleme arasındaki fark?"** — Germe doğrusal (parçalı); seviyeler arasındaki oranlar korunur. Eşitleme CDF'ye göre doğrusal olmayan bir eşleme; histogramı düzleştirmeye çalışır ve kalabalık seviyeleri birbirinden uzaklaştırır.
10. **"Renkli görüntüyü neden B, G, R ayrı ayrı eşitlemiyorsun?"** — Her kanal farklı miktarda değişir ve renk tonu kayar. Parlaklık kanalını (Y ya da V) eşitleyince renkler korunur.
11. **"Eşitlenmiş histogram neden tam düz değil?"** — Seviyeler ayrık. Aynı seviyedeki pikseller bölünemez, hep birlikte tek bir yeni seviyeye gider. Bu yüzden histogramda boşluklar ve tepeler kalır; düz olan CDF'dir (yaklaşık bir doğru).

**Filtreler**

12. **"Tuz-biber gürültüsünde neden median?"** — Tek bir aşırı piksel sıralamada uca düşer, ortanca değer olamaz; bu yüzden tamamen yok olur. Mean ise onu ortalamaya katar ve gri bir leke bırakır.
13. **"Sobel'i neden `CV_64F` ile hesapladın?"** — Türev negatif olabilir. `uint8` negatifleri 0'a keser, kenarların yarısı kaybolur. Float hesaplayıp `convertScaleAbs` ile |G| gösteriyoruz.
14. **"Laplacian ile keskinleştirme nasıl oluyor?"** — Laplacian kenarlarda büyük. Çekirdeğin merkezi negatif olduğu için $g = f - c\nabla^2 f$ kenarın iki yanındaki farkı büyütüyor, görüntü keskin görünüyor.

**Threshold ve morfoloji**

15. **"Iteratif eşik nasıl çalışıyor?"** — T₀ = ortalama; iki gruba ayır; grup ortalamalarının orta noktası yeni T; T 0.5'ten az değişene kadar tekrar. (§3.2'deki örnek.)
16. **"Otsu neden yazı örneğinde başarısız?"** — Aydınlatma eşit değil. Sağ alt köşedeki "beyaz" kâğıt yaklaşık 70 seviyesinde, yani Otsu'nun bulduğu T'nin (~141) çok altında, bu yüzden siyah çıkıyor. Tek bir global T hem aydınlık hem karanlık bölgeyi ayıramaz; bölgesel (adaptive) eşik ya da önce top-hat ile aydınlatmayı düzeltmek gerekir.
17. **"Opening ile closing farkı?"** — Opening önce aşındırır, sonra genişletir: küçük beyaz noktaları siler. Closing önce genişletir, sonra aşındırır: küçük siyah delikleri doldurur. İkisi de idempotent.
18. **"Yapısal elemanın şekli neyi değiştirir?"** — Sonuç, B'nin şekline benzer. Disk köşeleri yuvarlar, kare köşeleri korur, yatay çizgi sadece yatay yönde etki eder (ör. yatay boşlukları kapatır).

**Phase 2 araçları ve Caravaggio Lab**

19. **"Log dönüşümünde c neden 255 / log(1 + r_max)?"** — En parlak piksel tam 255'e gitsin, çıktı aralığı taşmasın ve boşa gitmesin diye.
20. **"Bit düzlemlerinden hangisi daha önemli?"** — Üst düzlemler (7, 6, 5): değerin büyük kısmını taşırlar ve şekli gösterirler. Alt düzlemler gürültü gibidir; atılınca görüntü neredeyse aynı kalır. Bu yüzden ilk n düzlemi tutmak, n bit quantization'la aynı.
21. **"Quantization'da bantlar neden oluşuyor?"** — 2^b seviyeye inince komşu değerler aynı basamağa düşer. Yumuşak bir geçiş, merdivenin basamakları kadar düz bölgeye bölünür (false contouring).
22. **"Unsharp masking doğrusal mı?"** — Evet. $f + k(f - G*f) = ((1+k)\delta - kG) * f$, tek bir çekirdek; Theory'de bu çekirdek görünüyor.
23. **"PSNR neyi ölçer?"** — Original'a ne kadar yakın olduğunu: $10\log_{10}(255^2/MSE)$. Fark küçüldükçe PSNR büyür; aynı görüntüde sonsuzdur.
24. **"Çekirdeklerin toplamı neden bazen 1, bazen 0?"** — Yumuşatma (mean, Gaussian) ağırlıklı ortalamadır, toplam 1 parlaklığı korur. Türev çekirdeklerinde (Laplacian, Sobel) toplam 0'dır, böylece düz bölgede cevap 0 olur.
25. **"Arayüz büyük görüntüde neden donmuyor?"** — 4 MP üstü işler arka plandaki bir iş parçacığında çalışıyor. Nesil sayacı, slider tekrar oynayınca gelen eski sonuçları atıyor.
26. **"Pipeline dosyası ne içeriyor?"** — İşlem adları ve parametreleri (JSON). Görüntü içermiyor; aynı adımlar başka görüntülere ya da bir klasördeki bütün görüntülere uygulanabiliyor.

**Phase 3: Lab'lar**

27. **"Delik doldurmada neden önce 1 piksel çerçeve ekliyorsun?"** — Dolguyu (0, 0) köşesinden başlatıyorum. Nesne köşeye değiyorsa dolgu başlayamaz; çerçeve köşenin hep arka plan olmasını sağlar.
28. **"İskelet ile thinning arasındaki fark ne?"** — Thinning bağlı, tek piksellik bir çizgi verir. Lantuéjoul iskeleti kopuk olabilir ama şekil ondan geri kurulabilir.
29. **"Bağlı bileşen sayımında minimum alan neden gerekli?"** — Eşiklemeden kalan tek tük gürültü noktaları da birer "nesne" sayılır. Örnekte filtresiz 41, min alan 50 ile 7 nesne.
30. **"4- ve 8-komşuluk farkı?"** — 8-komşulukta köşeden değen pikseller de bağlı sayılır. Region growing ve bağlı bileşenlerde sonucu değiştirir (testte 25 piksel yerine 50).
31. **"Watershed değen nesneleri nasıl ayırıyor?"** — Mesafe dönüşümü her nesnenin merkezinde tepe yapar; tepeler işaretçi olur, su baskını bu işaretçilerden başlar ve baskınların buluştuğu yer sınır çizgisidir.
32. **"Adaptive eşik neden yazı örneğinde çalışıyor?"** — Eşik her piksel için kendi çevresinden hesaplanıyor; karanlık köşede eşik de düşüyor.
33. **"Canny neden Sobel'den temiz?"** — Kenar inceltme (non-maximum suppression) tek piksel kalınlık verir; iki eşikli histerezis zayıf kenarları sadece güçlü kenarlara bağlıysa tutar.
34. **"HSI'yi neden elle yazdın?"** — OpenCV'de HSI dönüşümü yok; slayttaki formülleri (θ, S, I ve 120°'lik sektörlerle geri dönüş) uyguladım. Gidiş-dönüş hatası 0.
35. **"Renkli görüntüde neden Lab'da k-means?"** — Lab'da iki renk arasındaki mesafe, gözün algıladığı farka RGB'den daha yakın; kümeler daha anlamlı oluyor.
36. **"OpenCV'de hue neden 0–179?"** — 8 bit 255'e kadar sayabilir; 360 derece sığmadığı için açı ikiye bölünür.
37. **"Pencil sketch'te bölme ne işe yarıyor?"** — gri / (255 − bulanık negatif). Düz yerlerde oran ~1 (beyaz kâğıt), kenarlarda oran düşer, kalem çizgisi oluşur.

**Phase 4**

38. **"Watershed'i neden bulanık bir kopya üzerinde çalıştırdın?"** — OpenCV'nin watershed'i komşu pikseller arasındaki farkla ilerliyor. Gürültü bu farkları rastgele büyütüp sınırları çentikli yapıyordu. Bulanıklık gürültüyü bastırıyor, gerçek kenarlar ise kalıyor; sayı yine 15.
39. **"Histogramda 0 ve 255 neden çubuk olarak çiziliyor?"** — İkili bir görüntüde sadece iki seviye var. İnce bir çizgi eksen kenarıyla üst üste biniyordu; eksene pay verip az seviyeli histogramları çubuk olarak çiziyorum.
40. **"Bir işlemi uyguladım, sonraki işlemler neden hep o sonucun üstünde çalışıyor?"** — Bilerek: zincirleme, threshold → opening gibi akışlar için gerekli. Result başlığı hangi adımların uygulandığını gösteriyor; "Start from Original" tek tıkla baştan başlatıyor (Ctrl+Z ile geri alınabilir).

**Mac testi 2**

41. **"Renkli görüntüde region growing neden Lab'da?"** — Gri seviyeler aynı olan iki farklı renk (kırmızı üçgen, kahverengi arka plan) gride tek bölge olur. Lab'da ΔE, gözün gördüğü renk farkına yakın; slayt da renk benzerliğini bölge büyütme kriterleri arasında sayıyor.
42. **"Top-hat sonucu neden önce simsiyahtı?"** — Top-hat = A − (A ∘ B) küçük değerler verir (burada 0–58). Görmek için gerdim (min–maks → 0–255) ya da slayttaki gibi eşitledim; sonra Otsu ile eşiklenebilir. B, ayrıntılardan büyük olmalı (pirinçte 40×40).
43. **"Connected Components gri görüntüde ne yapıyor?"** — Bağlı bileşen ikili görüntü ister. Girdi 0/255 değilse önce Otsu (ya da seçilen yöntem) ile eşikliyorum; kullanılan T panelde ve histogramda görünüyor.
