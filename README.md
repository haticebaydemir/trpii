# trpii

**Türkçe metinlerdeki kişisel verileri tespit eden hibrit (kural + ince ayarlı model) motor.**
*Hybrid Turkish PII detection: checksum-validated rules plus a fine-tuned BERTurk token classifier.*

> 🚧 Erken sürüm. Tespit, maskeleme ve geri yükleme çalışıyor.
> Konuşma dökümleri için ayrı bir mod var; başarısı yazılı metinden düşük
> ([ölçüm](#konuşma-dökümü)).

## Ne yapıyor

Bir metindeki 14 türde kişisel veriyi karakter konumlarıyla bulur:

`KISI` · `KURUM` · `ADRES` · `TCKN` · `VKN` · `IBAN` · `KART` · `TELEFON` · `EPOSTA` · `PLAKA` · `IP` · `DOGUM_TARIHI` · `PASAPORT` · `OZEL`

Üç katman birlikte çalışır:

- **Kurallar** (`src/trpii/detect/rules`): yapısal türler için düzenli ifade + doğrulama.
  TCKN, VKN ve IBAN sağlaması, kartta Luhn ve kart ağı öneki, bağlam şartı
  (ör. "sipariş no" sonrasındaki 11 haneli sayı TCKN sayılmaz).
- **Model** (`src/trpii/model`): BERTurk (`dbmdz/bert-base-turkish-cased`) üzerine ince ayarlı
  token sınıflandırıcı. Kuralların yakalayamadığı `KISI`, `KURUM`, `ADRES` için kullanılır.
- **Yazıyla söylenen numaralar** (`src/trpii/detect/rules/spoken.py`): konuşma dökümündeki
  "sıfır beş yüz otuz iki…" rakama çevrilip aynı kurallardan geçer (telefon, TCKN, VKN, IBAN,
  kart, doğum tarihi, "ali et gmail nokta com"). Maskelenen yer orijinal metindeki yeridir.
- **Konuşma modu** (`src/trpii/detect/rules/transcript.py`, isteğe bağlı): konuşma tanımanın
  böldüğü ya da yanlış biçimde yazdığı numara ve e-postaları toparlar.
- **Sözlük** (`src/trpii/detect/lexicon`): bankalar, operatörler, büyük kargo firmaları ve
  ülke çapındaki kamu sistemleri. Modelin kaçırabildiği kısa adlar (`Akbank`, `TEB`) için.
- **Çözümleme** (`src/trpii/resolve`): çakışan adaylar tür önceliğine göre birleştirilir;
  yapısal türlerde kurallar kazanır.

## Kullanım

```python
from trpii import Session

session = Session("models/berturk-v4")
prompt = session.mask("Ben Ahmet Yılmaz, numaram 0532 123 45 67")
# "Ben [KISI_1], numaram [TELEFON_1]"        -> dil modeline bu gider
answer = session.restore("Merhaba [KISI_1]!")
# "Merhaba Ahmet Yılmaz!"
```

- Aynı değer, oturum boyunca aynı yer tutucuyu alır. Gerçek değerler yalnızca bellekte tutulur.
- Ekler geri yüklenen değere uyar: dil modeli adı bilmeden `[KISI_1]'a` yazar, sonuç `Ayşe'a` değil
  `Ayşe'ye` olur. `Ahmet'e`, `SGK'ya`, `Sağlık Bakanlığı'na`, `0532 123 45 67'ye` de aynı şekilde.
- `session.stream()`: parça parça gelen cevapta ortadan bölünmüş yer tutucuları da geri yükler.
- `session.audit(cevap)`: dil modelinin cevabında açıkta kalan kişisel veriyi bulur.
- `Session(..., labels=[...], allow=[...])`: yalnız seçilen türleri maskeler, verilen değerleri atlar.
- `Session(..., terms=["Proje Atlas"])`: kendi terimlerini `OZEL` olarak maskeler.
- `Session(..., speech=True)`: metin bir konuşma dökümüyse (ör. Whisper çıktısı). Yazılı metinde
  kullanmayın.
- `Session.instructions(maskeli_metin)`: dil modeline yer tutucuları nasıl kullanacağını anlatan
  sistem metni. Metin yazanını söylüyorsa ("ben ...", imza) onu da ekler.

Komut satırı ve yerel demo:

```bash
trpii mask "Akbank'tan aradılar" --model models/berturk-v4
trpii demo --model models/berturk-v4
```

Model verilmezse yalnızca yapısal türler ve sözlükteki kurumlar bulunur; kişi adları ve adresler kaçar.
HTTP servisi (`trpii serve`) ve LiteLLM guardrail'i: [docs/integrations.md](docs/integrations.md).

### Aynı kişi, tek numara

| Metin | Yer tutucu |
|---|---|
| `Ahmet Yılmaz` | `[KISI_1]` |
| `Ahmet` Bey | `[KISI_1_AD]` |
| `Yılmaz` | `[KISI_1_SOYAD]` |
| `AHMET YILMAZ` | `[KISI_1_V2]` |

Dil modeli böylece aynı kişiden söz edildiğini anlar, geri yüklemede her yazım kendi haline döner.
İki kişi birden uyuyorsa (`Ahmet Yılmaz` ve `Ahmet Kaya` varken `Ahmet`) tahmin yapılmaz, ayrı numara
verilir. Eşleştirme yalnızca adlara bakar: aynı adlı iki farklı kişiden sadece birinin tam adı
geçiyorsa yanlış birleşebilir. Bu, geri yüklenen değeri değiştirmez. Kapatmak için `link_people=False`.

## Sonuçlar

250 örneklik test seti ([etiketleme rehberi v1.3](data/ANNOTATION_GUIDELINES.md)), model `berturk-v4`.
Sağlaması tutmayan numaralar (`gecersiz`) değerlendirme dışı. Köşeli parantez içi: bootstrap %95 güven aralığı.

| 250 örnek | yalnız kurallar | kurallar + model | kurallar + model + sözlük (varsayılan) |
|---|---|---|---|
| micro F1 (tam eşleşme) | 0.510 | 0.974 [0.959, 0.986] | **0.973** [0.958, 0.986] |
| karakter maskeleme recall | 0.336 | 0.985 [0.973, 0.994] | **0.985** [0.973, 0.995] |
| belge sızıntı oranı ↓ | 0.926 | 0.068 [0.033, 0.109] | **0.062** [0.029, 0.101] |

Belge sızıntı oranı: en az bir kişisel verisi kaçırılan belgelerin, kişisel veri içeren belgelere oranı.
Kurallar yazılırken ve model seçilirken hiç kullanılmamış 130 örnekte (sözlüksüz): micro F1 0.979
[0.958, 0.996], belge sızıntı oranı 0.046 [0.011, 0.093].

Sözlük, dev setindeki sonuca göre eklendi (F1 0.980 → 0.982). Test setinde F1 neredeyse aynı kalıyor;
`KURUM` recall'ünü 0.93'ten 0.95'e çıkarıyor, precision'ı 0.89'dan 0.87'ye indiriyor.

Tür bazında F1 (varsayılan ayar, 250 örnek):

| tür | F1 | destek | | tür | F1 | destek |
|---|---|---|---|---|---|---|
| `KISI` | 0.98 | 184 | | `DOGUM_TARIHI` | 1.00 | 14 |
| `KURUM` | 0.91 | 73 | | `PLAKA` | 1.00 | 14 |
| `TELEFON` | 0.98 | 33 | | `KART` | 0.92 | 7 |
| `ADRES` | 1.00 | 28 | | `VKN` | 1.00 | 7 |
| `EPOSTA` | 1.00 | 26 | | `PASAPORT` | 1.00 | 5 |
| `TCKN` | 1.00 | 23 | | `IP` | 1.00 | 4 |
| `IBAN` | 0.97 | 20 | | | | |

### Konuşma dökümü

Test metinleri sesli okunuşa çevrildi, Piper ile seslendirildi, `faster-whisper` (`large-v3-turbo`) ile
yeniden yazıya döküldü. Kayıtların yarısına telefon hattı efekti uygulandı. 208 kayıt, test seti:

| | yazı modu | konuşma modu |
|---|---|---|
| tam yakalanan kişisel veri | 0.688 [0.640, 0.732] | **0.881** [0.848, 0.912] |
| yalnız numaralar ve e-postalar | 20/109 | **89/109** |
| temiz ses | 0.735 | **0.892** |
| telefon efekti | 0.635 | **0.868** |
| fazladan işaret (toplam) | 20 | 23 |

Konuşma modunda en zayıf türler `EPOSTA` (0.68) ve `TELEFON` (0.77); `TCKN` ve `IBAN` 0.94. Kurallar dev
kayıtlarına bakılarak yazıldı, orada sonuç 0.945'ti. Whisper'ın hiç yazmadığı değerler (5 adet) hesaba
katılmadı. Yeniden üretmek için: `python -m trpii.eval.speech` ve `scripts/speech_run.py`.

### ONNX ve küçük model

Model, PyTorch olmadan ONNX Runtime ile de çalışır (`onnx` ek paketi). `scripts/export_onnx.py` iki
klasör üretir; `--model` ve `Session(...)` bu klasörleri doğrudan kabul eder.

| dev seti, 194 örnek | boyut | micro F1 | belge sızıntı oranı ↓ |
|---|---|---|---|
| tam model (varsayılan) | 442 MB | **0.982** | **0.038** |
| INT8 | 112 MB | 0.982 | 0.045 |

Tam modelin ONNX çıktısı PyTorch ile aynıdır. INT8 test setinde ölçülmedi.

### Hız

Her şey yerel çalışır, süre yalnızca donanıma bağlıdır. Aşağıdakiler günlük kullanımdaki bir laptopta
(i7-9750H, GTX 1650) alınmış yaklaşık değerlerdir; tipik süre (p50), parantez içi p95.

| ayar | 1 KB metin | 10 KB metin |
|---|---|---|
| yalnız kurallar ve sözlük | 1 ms (1) | 10 ms (10) |
| tam model, GPU | 34 ms (38) | 0,5 sn (0,5) |
| tam model, CPU, PyTorch | 183 ms (306) | 2,5 sn (2,7) |
| tam model, CPU, ONNX | 164 ms (238) | 2,4 sn (2,8) |
| INT8, CPU | 165 ms (256) | 2,1 sn (2,9) |

INT8'in kazancı hız değil boyuttur. Kendi bilgisayarınızda ölçmek için: `python -m trpii.eval.speed`.

### Sınırlamalar

- **Test metinleri sentetik**: LLM'in yazdığı şablonlar, kodla doldurulmuş değerler. Gerçek kullanıcı
  metinlerinde sonuçların daha düşük olması beklenir.
- **Etiketler şablondan otomatik gelir**, ardından tek kişi tarafından gözden geçirilmiştir;
  ikinci etiketleyici ve uyum skoru yok.
- **Test seti küçük** (250 örnek). `KART`, `VKN`, `PASAPORT` ve `IP` gibi türlerde 10'dan az örnek var;
  bu türlerin skorları kesin sayılmamalı.
- İlk 120 test örneği kural katmanı yazılırken görüldü; bu yüzden yeni 130 örnek ayrıca raporlanıyor.
- En zayıf tür `KURUM`. Kargo, eğitim ve kamu sistemi kurumlarında test havuzunda yalnızca 1-2 farklı ad var.
- Kısmi yazılmış kart ve IBAN numaraları kaçabiliyor.
- **Konuşma testi sentetik sesle yapıldı**: tek bir seslendirme modeli, üç farklı ses perdesi. Gerçek
  telefon görüşmelerinde (gürültü, ağız farkı, üst üste konuşma) sonucun daha düşük olması beklenir.

## Veri

Eğitim verisi şablonla üretilir: LLM kişisel veri yerine yer tutucu yazar
(`Sayın {KISI_1}, {IBAN_1} hesabınıza…`), kod bunları sahte ama geçerli değerlerle doldurur.
Böylece etiketler birebir doğrudur ve gerçek kişisel veri hiç kullanılmaz.

- İsim ve kurum havuzları train/dev/test olarak ayrılır (70/10/20); test setindeki adlar eğitimde görülmez.
- Doğrulama payı **şablona göre** ayrılır; aynı şablonun kopyaları iki tarafa düşmez.
- Kurala uymayan şablonlar (yer tutucusuz yazılmış numara ya da ad) otomatik elenir.
- Stil dönüşümleri: ASCII yazım, küçük harf, günlük dil, yazım hatası; ünlü uyumuna göre ek düzeltme.

## Kullanım

```bash
uv sync --group dev

# yalnız kurallar
uv run python -m trpii.predict girdi.jsonl tahmin.jsonl

# değerlendirme ve hata listesi
uv run python -m trpii.eval.run --gold data/reviewed/test_c1c2.jsonl --pred tahmin.jsonl
uv run python -m trpii.eval.errors --gold data/reviewed/test_c1c2.jsonl --pred tahmin.jsonl --only leak
```

Model eğitimi (GPU önerilir; 4 GB GTX 1650'de ~20 dk):

```bash
uv pip install torch --index-url https://download.pytorch.org/whl/cu126
uv pip install "transformers>=4.44" accelerate
uv run --no-sync python -m trpii.dataset.clean data/generated/train_raw.jsonl \
    --out data/generated/train_clean.jsonl --refill 4
uv run --no-sync python -m trpii.model.train data/generated/train_clean.jsonl --out models/berturk-v1
uv run --no-sync python -m trpii.predict girdi.jsonl tahmin.jsonl --model models/berturk-v1
```

## Geliştirme

```bash
make install   # uv sync + pre-commit
make test      # pytest + hypothesis
make lint      # ruff + mypy --strict
```

Tasarım kararları: [docs/adr](docs/adr).

## Lisans

Kod: Apache-2.0 · Değerlendirme seti: CC BY 4.0
