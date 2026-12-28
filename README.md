# trpii

**Türkçe metinlerdeki kişisel verileri tespit eden hibrit (kural + ince ayarlı model) motor.**
*Hybrid Turkish PII detection: checksum-validated rules plus a fine-tuned BERTurk token classifier.*

> 🚧 Erken geliştirme. Tespit katmanı ve değerlendirme altyapısı çalışıyor.
> Maskeleme/geri yükleme (takma ad kasası), konuşma dökümü desteği ve sunucu henüz yazılmadı.

## Ne yapıyor

Bir metindeki 14 türde kişisel veriyi karakter konumlarıyla bulur:

`KISI` · `KURUM` · `ADRES` · `TCKN` · `VKN` · `IBAN` · `KART` · `TELEFON` · `EPOSTA` · `PLAKA` · `IP` · `DOGUM_TARIHI` · `PASAPORT` · `OZEL`

İki katman birlikte çalışır:

- **Kurallar** (`src/trpii/detect/rules`): yapısal türler için düzenli ifade + doğrulama.
  TCKN, VKN ve IBAN sağlaması, kartta Luhn ve kart ağı öneki, bağlam şartı
  (ör. "sipariş no" sonrasındaki 11 haneli sayı TCKN sayılmaz).
- **Model** (`src/trpii/model`): BERTurk (`dbmdz/bert-base-turkish-cased`) üzerine ince ayarlı
  token sınıflandırıcı. Kuralların yakalayamadığı `KISI`, `KURUM`, `ADRES` için kullanılır.
- **Çözümleme** (`src/trpii/resolve`): çakışan adaylar tür önceliğine göre birleştirilir;
  yapısal türlerde kurallar kazanır.

## Sonuçlar

250 örneklik test seti ([etiketleme rehberi v1.3](data/ANNOTATION_GUIDELINES.md)), model `berturk-v4`.
Sağlaması tutmayan numaralar (`gecersiz`) değerlendirme dışı. Köşeli parantez içi: bootstrap %95 güven aralığı.

| | yalnız kurallar (250) | kurallar + model (250) | kurallar + model, yalnız yeni 130 |
|---|---|---|---|
| micro F1 (tam eşleşme) | 0.510 | **0.974** [0.959, 0.986] | 0.979 [0.958, 0.996] |
| karakter maskeleme recall | 0.336 | **0.985** [0.973, 0.994] | 0.988 [0.972, 0.998] |
| belge sızıntı oranı ↓ | 0.926 | **0.068** [0.033, 0.109] | 0.046 [0.011, 0.093] |

Belge sızıntı oranı: en az bir kişisel verisi kaçırılan belgelerin, kişisel veri içeren belgelere oranı.
Son sütun, kurallar yazılırken ve model seçilirken hiç kullanılmamış örneklerdir.

Tür bazında F1 (kurallar + model, 250 örnek):

| tür | F1 | destek | | tür | F1 | destek |
|---|---|---|---|---|---|---|
| `KISI` | 0.98 | 184 | | `DOGUM_TARIHI` | 1.00 | 14 |
| `KURUM` | 0.91 | 73 | | `PLAKA` | 1.00 | 14 |
| `TELEFON` | 0.98 | 33 | | `KART` | 0.92 | 7 |
| `ADRES` | 1.00 | 28 | | `VKN` | 1.00 | 7 |
| `EPOSTA` | 1.00 | 26 | | `PASAPORT` | 1.00 | 5 |
| `TCKN` | 1.00 | 23 | | `IP` | 1.00 | 4 |
| `IBAN` | 0.97 | 20 | | | | |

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
