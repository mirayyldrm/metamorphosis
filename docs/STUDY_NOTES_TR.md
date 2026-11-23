# Çalışma Notları — Metamorphosis (COMP 4360)

Bu dosya her aşamadan sonra güncellenir. Amaç: demoda her özelliği kendi cümlelerinle anlatabilmen.

---

## 1. Mimari (Phase 0)

```
src/
├── main.py          giriş noktası; --selftest ile pencere açmadan test
├── selftest.py      donmuş exe'yi doğrulayan başsız test
├── core/            Qt YOK — saf Python/numpy/OpenCV
│   ├── registry.py  Param, Section, Operation + register() / run()
│   ├── io.py        Türkçe karakterli yollarda güvenli okuma/yazma
│   ├── state.py     original / current (Result) + reset
│   ├── samples.py   kodla üretilen 7 örnek görüntü (sabit seed)
│   └── utils.py     ensure_gray, to_uint8, describe, pixel_text
├── ops/             saf işlemler: fn(img, **params) -> yeni görüntü
│   ├── basics.py    A · Basics
│   └── intensity.py C · Gamma (Phase 1'de negatif ve kontrast germe)
└── app/             Qt arayüzü — registry'den otomatik üretilir
```

**Registry fikri.** Her işlem tek bir yerde, bir `Operation` olarak tanımlanır. Bu tanımda adı, bölümü, formülü (mathtext), açıklaması, parametreleri (`Param`), saf fonksiyonu (`fn`) ve eşdeğer kod parçası bulunur. Arayüz geri kalan her şeyi buradan üretir: sol ağaçtaki satırı, parametre kontrollerini (slider, spin box), Theory panelindeki formül ve açıklamayı. Yeni işlem eklemek üç şey demek: saf fonksiyon, bir `register(...)` çağrısı ve bir test.

**Neden `core/` Qt'siz?** Görüntü işleme mantığı arayüzden bağımsız olunca pytest ile hızlıca test edilir ve selftest pencere açmadan çalışır. Ayrıca kod okunurken "algoritma nerede?" sorusunun cevabı nettir.

**`registry.run()` ne yapar?**
1. Parametreleri doğrular: aralığa sıkıştırır, çekirdek boyutunu tek sayıya çevirir.
2. İşlem gri görüntü istiyorsa girişi griye çevirir ve bunu not eder.
3. Fonksiyonu çalıştırır ve süresini ölçer.
4. Sonucu her zaman `uint8` olarak döndürür.

Girdi görüntüsü **asla değiştirilmez**.

**Original / Result.** `original` yüklendikten sonra değişmez. İşlemler `current` (Result) üzerinde **zincirlenir**: grayscale → threshold → opening gibi akışlar bu sayede çalışır. Reset, Result'ı Original'ın kopyasına döndürür. Undo/redo Phase 1'de eklenecek.

**Canlı önizleme.** Parametreli işlemlerde (ör. Gamma) slider oynadıkça sonuç ~100 ms gecikmeyle (debounce) **hep aynı taban görüntüden** yeniden hesaplanır. Böylece etkiler üst üste binmez. **Apply** sonucu kalıcı yapar, **Cancel** önceki Result'a döner.

### Görüntü = sayı matrisi (Ch.1)
- Renkli görüntü numpy'da `H×W×3`, gri görüntü `H×W` dizisidir. Değerler `uint8`, yani 0–255 arasıdır.
- **OpenCV kanal sırası BGR'dir**, RGB değil. Ekrana basmadan önce `cvtColor(BGR2RGB)` yapılır (`image_view.to_qimage`).
- numpy → QImage dönüşümünde satır başına bayt sayısı (`strides[0]`) verilir ve `.copy()` ile Qt görüntüsü numpy belleğinden ayrılır. Yoksa numpy dizisi silinince görüntü bozulur.

### Dosya okuma/yazma (`core/io.py`)
- `cv2.imread`, Windows'ta Türkçe karakter içeren yollarda (ör. `görüntü.png`) **başarısız olur**. Bu yüzden dosya önce `np.fromfile` ile bayt olarak okunur, sonra `cv2.imdecode` ile bellekte çözülür. Yazarken `cv2.imencode` + `tofile` kullanılır.
- Alfa kanalı beyaz zemine bindirilir, 16-bit görüntü 8-bit'e indirilir ve kullanıcıya not olarak bildirilir.
- JPEG'lerde EXIF yönü uygulanır; telefon fotoğrafları yan yatmaz.
- WebP'de kalite 100 = kayıpsız. OpenCV kayıpsız modu ancak 100'ün üstünde açtığı için kod 100'ü 101'e çeviriyor.

### Paketleme (exe)
- PyInstaller çapraz derleme yapamaz: Windows exe'si Windows'ta derlenir. Mac'te aynı spec ile bir "smoke build" yapıp selftest'i donmuş (frozen) programda çalıştırıyoruz; paketleme sorunları ilk günden görünüyor.
- PyInstaller her açılışta matplotlib'e yeni bir geçici ayar klasörü veriyor, bu da font önbelleğini her seferinde baştan kurduruyordu (~10 sn). `main.py` önbelleği kalıcı bir kullanıcı klasörüne yönlendiriyor; ikinci açılıştan itibaren bu maliyet yok.

### Karşılaştırma: aynı ölçek, senkron zoom (Phase 0 düzeltmesi)
- Original ve Result panelleri her zaman eşit genişlikte (50/50). **Sync Zoom & Pan** varsayılan olarak açık.
- Senkron açıkken "Fit" her panele ayrı ayrı sığdırmaz. **Tek bir ortak ölçek** kullanır: iki panelin sığdırma ölçeklerinden küçük olanı. Böylece aynı 640×480 görüntü iki panelde birebir aynı boyutta görünür. Bir panelde zoom ya da pan yapınca diğeri aynı piksel merkezine gider (`image_view.ViewSync`).
- **Neden önemli?** Ölçekler farklıysa göz, büyük görünen görüntüyü "daha keskin" ya da "daha parlak" algılayabilir; karşılaştırma yanıltıcı olur. 90° döndürmede Result 480×640 olur. Ortak ölçek sayesinde pikseller yine aynı boyutta kalır.

### Logaritmik γ slider'ı
- γ **çarpımsal** bir parametre: γ = 0.5 ile γ = 2 birbirinin tersi gibi etki eder (s = r^0.5 ile s = r^2). Doğrusal bir slider'da 0.1–1 aralığı (bütün aydınlatma tarafı) çubuğun ilk ~%18'ine sıkışıyordu.
- Artık slider log₁₀ γ'yı eşit aralıklara bölüyor. γ = 1 çubuğun ~%59'unda, slider'ın tam ortası ise γ = √(0.1·5) ≈ 0.71 (geometrik ortalama). Yanındaki sayı kutusu aynı (0.01 adım).

### "Show code" kuralı
- Theory'deki kod örnekleri yalnızca OpenCV **4.x**'te de var olan çağrıları kullanıyor, çünkü slaytlar 4.x. Uygulamanın kendisi OpenCV 5.1 ile çalışıyor.
- `tests/test_code_snippets.py` her örneği gerçekten çalıştırıyor ve sonucun uygulamanın sonucuyla **birebir** aynı olduğunu kontrol ediyor. Yani gösterilen kod, uygulamanın yaptığı şeyin ta kendisi.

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

**Ana fikir.** Flip ve 90° döndürmeler yalnızca piksellerin **yerini değiştirir** (indeks permütasyonu). Yeni değer hesaplanmadığı için interpolasyon gerekmez ve bilgi kaybolmaz: iki kez flip ya da dört kez 90° döndürme orijinali birebir geri verir (testlerde var). Keyfi açıyla döndürmede (B · Rotation) durum farklıdır: hedef pikseller kaynakta tam sayı olmayan konumlara düşer, interpolasyon gerekir.

**İsimlendirme notu.** "Flip horizontal" farklı kaynaklarda zıt anlamlarda kullanılıyor. Uygulama **slaytların** kuralını izliyor (Flip H = `flip(img, 0)`); butonda eksen ve ok gösteriliyor, README'de de belirtilecek.

### C · Gamma Correction (Ch.3) — `src/ops/intensity.py`
- **Formül:** $s = c\,r^{\gamma}$. r, [0, 1]'e normalize edilir, c = 1 alınır, sonuç ×255 ile geri ölçeklenir.
- **Parametre:** γ, 0.10–5.00 aralığında bir slider (varsayılan 1.00).
- **Etki:** γ < 1 koyu tonları açar (eğri köşegenin üstünde), γ > 1 koyulaştırır, γ = 1 hiçbir şeyi değiştirmez.
- **Uygulama:** Bir **nokta işlemi** (point operation) olduğu için çıktı yalnızca pikselin kendi değerine bağlıdır. O yüzden 256 elemanlı bir tablo (LUT) bir kez hesaplanır, sonra `cv2.LUT` ile her piksele uygulanır. Görüntü boyutundan bağımsız olarak sadece 256 kez `pow` hesaplanır.

---

## 3. Olası demo soruları (kısa cevaplar)

1. **"OpenCV neden BGR kullanıyor, ekranda renkler neden ters çıkmıyor?"** — OpenCV tarihsel nedenlerle BGR sırası kullanıyor. Ekrana basmadan önce `cvtColor(BGR2RGB)` ile çeviriyoruz (`to_qimage`).
2. **"Grayscale'de neden yeşilin ağırlığı en büyük?"** — İnsan gözü yeşile en duyarlı; ağırlıklar algılanan parlaklığı (luminance) taklit ediyor.
3. **"90° döndürmede interpolasyon gerekir mi?"** — Hayır. Pikseller sadece yer değiştiriyor; dört kez döndürünce orijinali birebir geri alırız.
4. **"Gamma'yı neden LUT ile yaptın?"** — Nokta işlemi olduğu için çıktı sadece giriş değerine bağlı. 256 değeri bir kez hesaplamak, her piksel için `pow` çağırmaktan çok daha hızlı.
5. **"γ = 0.5 ne yapar?"** — $s = r^{0.5}$, köşegenin üstünde bir eğri; koyu tonları açar. Örneğin r = 64 → s ≈ 128.
6. **"Türkçe karakterli dosya adında neden hata almıyorsun?"** — `imread` yerine `np.fromfile` + `imdecode` kullanıyorum; Windows'taki unicode yol sorununu aşıyor.
