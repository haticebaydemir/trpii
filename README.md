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

Elle incelenmiş test seti v1 (120 örnek, [etiketleme rehberi v1.2](data/ANNOTATION_GUIDELINES.md)).
Sağlaması tutmayan numaralar (`gecersiz`) değerlendirme dışı. Parantez içi: bootstrap %95 güven aralığı.

| | yalnız kurallar | kurallar + model |
|---|---|---|
| micro F1 (tam eşleşme) | 0.502 | **0.943** [0.912, 0.971] |
| karakter maskeleme recall | 0.298 | **0.962** [0.929, 0.985] |
| belge sızıntı oranı ↓ | 0.899 | **0.157** [0.079, 0.241] |

Belge sızıntı oranı: en az bir kişisel verisi kaçırılan belgelerin, kişisel veri içeren belgelere oranı.

Tür bazında (kurallar + model): `KISI` 0.93 · `KURUM` 0.85 · `ADRES` 0.97 · yapısal türlerin
çoğu 1.00; `IBAN` 0.91 ve `KART` 0.86 (kaçanlar kısmi numaralar).

Kamu figürlerini (`kamu`: tarihi kişi, sanatçı) maskelemek bir politika kararıdır;
onlar da dışarıda bırakılınca micro F1 0.940, belge sızıntısı 0.125.

### Sınırlamalar

- **Test seti küçük** (120 örnek); güven aralıkları geniş.
- **Test metinleri de sentetik**: LLM'in yazdığı şablonlar, elle incelenmiş. Gerçek kullanıcı
  metinlerinde sonuçların daha düşük olması beklenir.
- Kural katmanı yazılırken test seti görüldü; bundan sonraki ayarlar ayrı bir dev setinde yapılacak.
- Bilinen zayıf noktalar: ad olarak da kullanılan sözcükler (`gül`, `umut`) küçük harfle
  yazıldığında, kişi adı içeren okul adları, kısmi kart/IBAN numaraları.

## Veri

Eğitim verisi şablonla üretilir: LLM kişisel veri yerine yer tutucu yazar
(`Sayın {KISI_1}, {IBAN_1} hesabınıza…`), kod bunları sahte ama geçerli değerlerle doldurur.
Böylece etiketler birebir doğrudur ve gerçek kişisel veri hiç kullanılmaz.

- İsim ve kurum havuzları train/test olarak ayrılır; test setindeki adlar eğitimde görülmez.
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
