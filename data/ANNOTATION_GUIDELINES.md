# trpii — Etiketleme rehberi

**Sürüm:** v1.3 · 2026-12-14
**Kapsam:** Türkçe düz metin, sohbet mesajları ve ASR (konuşmadan metne) dökümleri

Bu rehberin amacı tek bir şey: **aynı metni iki farklı kişi (ya da iki hafta arayla aynı kişi) etiketlediğinde aynı sonuç çıksın.** Rehberde cevabı olmayan bir durumla karşılaşırsan, örneği `data/belirsiz.md` dosyasına yaz, rehbere bir kural ekle, sürüm numarasını artır ve aşağıdaki değişiklik günlüğüne not düş.

---

## 1. Temel ilkeler

1. **Kişiyi tanımlayabilen ya da ona ulaşmayı sağlayan bilgiyi etiketle.** Ölçüt şu: "Bu bilgi sızarsa belirli bir kişi bulunabilir ya da bu kişiyle ilişkilendirilebilir mi?"
2. **Niyete göre etiketle, geçerliliğe göre değil.** Metin bir şeyi TCKN olarak sunuyorsa, sağlaması tutmasa bile `TCKN` olarak etiketle ve `gecersiz: true` özelliğini ekle (bkz. 4.1).
3. **Span'ler çakışmaz ve iç içe geçmez.** Her karakter en fazla bir varlığa aittir. Çakışma olduğunda bölüm 5'teki öncelik sırası uygulanır.
4. **En küçük yeterli span'i seç.** Etiket sözcükleri (`TC:`, `Tel:`), unvanlar (`Sayın`, `Dr.`), hitaplar (`Bey`, `Hanım`) ve ekler span'e dahil edilmez.
5. **Emin değilsen etiketle ve `belirsiz: true` ekle.** Atlamak yerine işaretlemek daha iyidir. Belirsiz örnekler metriklerde ayrıca raporlanır.
6. **Gerçek kişisel veri kullanılmaz.** Bir örnekte gerçek olabilecek bir veri görürsen (ör. gerçek bir kişinin numarası), örneği sil ve kaynağını kontrol et.

---

## 2. Varlık türleri

| Etiket | Tanım | Etiketlenir | Etiketlenmez |
|---|---|---|---|
| `TCKN` | T.C. Kimlik Numarası | 11 haneli kimlik numarası; boşluklu, tireli ya da yazıyla söylenmiş hali | "TC", "kimlik no" gibi etiket sözcükleri |
| `VKN` | Vergi Kimlik Numarası | 10 haneli vergi numarası | Vergi dairesi adı (bu `KURUM` olur) |
| `IBAN` | Banka hesap numarası | `TR` ile başlayan tam IBAN, boşluklu ya da bitişik | Banka adı (`KURUM`); IBAN'ın sadece son 4 hanesi (bkz. 4.3) |
| `TELEFON` | Telefon numarası | Cep, sabit hat, 0850/0444; `+90`, `0090`, parantez dahil | `Tel:`, `numaram` gibi etiketler; 155/112 gibi acil hatlar |
| `KART` | Banka veya kredi kartı numarası | 15-16 haneli kart numarası | Son kullanma tarihi, CVV (v0.1'de yok, `belirsiz.md`'ye yaz) |
| `EPOSTA` | E-posta adresi | Adresin tamamı | `info@`, `destek@` gibi kuruma ait genel adresler (bkz. 4.4) |
| `PLAKA` | Araç plakası | `34 ABC 123` gibi tam plaka | Tek başına il kodu |
| `IP` | IP adresi | IPv4 ve IPv6 | Sürüm numarası (`1.2.3.4` bağlamı sürüm ise), saat |
| `DOGUM_TARIHI` | Doğum tarihi | Bağlamdan doğum tarihi olduğu açık olan tarih | Diğer bütün tarihler (randevu, sipariş, olay tarihi) |
| `PASAPORT` | Pasaport numarası | Bağlamdan pasaport olduğu açık olan numara | — |
| `KISI` | Gerçek ya da gerçek gibi sunulan bir kişinin adı | Ad, soyad, ad+soyad, tek başına ad ya da soyad (kişiyi işaret ediyorsa), lakap | Unvan, hitap, ek; sokak/okul/şirket adının içindeki kişi adı |
| `ADRES` | Posta adresi | Mahalle/sokak/cadde düzeyinden başlayan adres; kapı no, daire, posta kodu, ilçe/il dahil | Tek başına il veya ilçe adı (bkz. 4.5) |
| `KURUM` | Adı belli tek bir şirket, kurum, okul, hastane, banka, mahkeme ya da kamu sistemi | Adın tamamı (`Akdeniz Üniversitesi Hastanesi`, `Kepez Belediyesi`, `MHRS`) | Kurumun türünü belirten genel ifadeler (`bankanız`, `hastane`, `belediye`, `nüfus müdürlüğü`) |
| `OZEL` | Kuruma özel terim | Yalnızca o örneğin `meta.ozel_terimler` listesinde verilen terimler | Listede olmayan her şey |

---

## 3. Span sınırları

### 3.1 Ekler ve kesme işareti

Kesme işareti ve ardından gelen ek span'e **dahil edilmez**:

- `[Yılmaz]'ın` · `[0532 123 45 67]'yi` · `[Akbank]'tan`

Kesme işareti yoksa (yazım hatası, küçük harf ya da ASR dökümü) ekin başladığı yerde span'i kes:

- `[yılmaz]ın dosyası` · `[ahmet]e söyledim`

Ekin nerede başladığı belirsizse (`[Ayşegül]e` mi, `[Ayşegüle]` mi?) kelimenin tamamını etiketle ve `belirsiz: true` ekle.

### 3.2 Unvan, hitap ve etiket sözcükleri

Bunlar span'in **dışında** kalır:

- `Sayın [Mehmet Demir]` · `Prof. Dr. [Elif Kaya]` · `[Ahmet] Bey` · `[Zeynep] Hanım` · `[Ali] Usta`
- `TC: [10000000146]` · `Tel: [0532 123 45 67]` · `Ad Soyad: [Can Öztürk]`

### 3.3 Boşluk, noktalama ve biçim

- Numaranın içindeki boşluk, tire, nokta ve parantez span'e **dahildir**: `[(0532) 123-45-67]`, `[TR33 0006 1005 1978 6457 8413 26]`.
- Baştaki ve sondaki boşluklar ile cümle sonu noktalama işaretleri span'e **dahil değildir**: `numaram [0532 123 45 67].`
- `+90` ve `0090` telefonun parçasıdır: `[+90 532 123 45 67]`.

### 3.4 Ad ve soyad

- Ad ve soyad yan yanaysa **tek bir span** olur: `[Ahmet Yılmaz]`. Üç parçalı adlar da öyle: `[Ayşe Nur Kaya Demir]`.
- Arada başka bir sözcük varsa iki ayrı span olur: `[Ahmet] ve eşi [Elif Yılmaz]`.
- Tek başına ad ya da soyad, metinde belirli bir kişiyi işaret ediyorsa etiketlenir: `[Kaya] dosyayı gönderdi`.

### 3.5 Adres

Adres tek bir span'dir ve en küçük birimden (mahalle, sokak ya da cadde) il adına kadar uzanır. Kapı numarası, daire, blok ve posta kodu içine dahildir:

- `[Hüsnü Karakaş Mah. 1234 Sk. No:5 D:3 Kepez/Antalya]`
- `[Çiçek Sokak 12 numara, Çankaya]`

Adresin içindeki kişi ya da kurum adı (`Atatürk Cad.`) ayrıca etiketlenmez; o kısım ADRES span'inin içinde kalır.

---

## 4. Özel durumlar ve özellikler (attrs)

Her span'e isteğe bağlı olarak şu özellikler eklenebilir:

| Özellik | Değer | Ne zaman |
|---|---|---|
| `gecersiz` | `true` | Sağlaması tutmayan TCKN, VKN, IBAN veya kart |
| `kamu` | `true` | Kamu figürü, tarihi ya da kurgusal kişi |
| `belirsiz` | `true` | Rehber bu durumu net olarak çözmüyorsa |
| `kismi` | `true` | Numaranın sadece bir kısmı verilmişse |

### 4.1 Geçersiz numaralar

`TC kimlik numaram 12345678901` cümlesindeki numaranın sağlaması tutmaz, ama kişi onu kimlik numarası olarak sunuyor. Bu durumda `[12345678901]` → `TCKN`, `gecersiz: true` olarak etiketlenir. Benchmark iki şekilde raporlanır: geçersizler dahil ve hariç.

Bağlam olmadan duran ve sağlaması tutmayan 11 haneli bir sayı (`Sipariş no 12345678901`) **etiketlenmez**. Bu tür örnekler zor negatif olarak kullanılır.

### 4.2 Kamu figürleri

`[Atatürk]`, `[Recep Tayyip Erdoğan]`, `[Sezen Aksu]`, bir romandaki karakter: bunların hepsi `KISI`, `kamu: true` olarak etiketlenir. Maskelenip maskelenmeyecekleri tespit kalitesinin değil, policy'nin kararıdır.

### 4.3 Kısmi numaralar

`Kartınızın son dört hanesi 4417` ya da `05** *** 45 67` gibi kısmi numaralar ilgili türle etiketlenir ve `kismi: true` eklenir.

### 4.4 Kuruma ait iletişim bilgileri

`destek@firma.com`, `0850 222 00 00` (çağrı merkezi) ve `444 0 444` gibi kuruma ait iletişim bilgileri de etiketlenir. Model bunları ayırt edemeyebilir; ayrımı policy yapar. Kişisel olmadıkları belliyse `belirsiz: true` eklenir.

### 4.5 Tek başına yer adları

`İstanbul'da yaşıyorum` ya da `Kadıköy'deyim` cümlelerindeki yer adları v0.1'de **etiketlenmez**. Tek başına bir il ya da ilçe kişiyi tanımlamaya yetmez. Adres ancak mahalle, sokak ya da bina düzeyinde bilgi içeriyorsa etiketlenir.

### 4.6 Kapsam dışı (v0.1)

Şunlar v0.1'de etiketlenmez, ama karşılaştığında `belirsiz.md`'ye örnek olarak yazılır:

- Kullanıcı adları ve sosyal medya hesapları (`@ahmet_yilmaz`)
- Sağlık, din, siyasi görüş gibi özel nitelikli veriler (v0.2'de cümle düzeyinde sınıflandırılacak)
- Araç şasi numarası, SGK sicil numarası, ehliyet numarası
- Yüz ya da ses gibi biyometrik verilere yapılan atıflar

---

## 5. Çakışma önceliği

Bir metin parçası birden fazla türe uyuyorsa şu sıra uygulanır:

1. `IBAN` > `KART` > `TCKN` > `VKN` > `TELEFON` (en uzun ve en spesifik yapısal tür kazanır)
2. `ADRES` > `KISI` ve `KURUM` (adresin içindeki adlar adresin parçası sayılır)
3. `EPOSTA` > `KISI` (`ahmet.yilmaz@...` tek bir EPOSTA span'idir)
4. `OZEL` > diğer bütün türler (kullanıcının kendi listesi her zaman önceliklidir)

---

## 6. ASR dökümleri

- Yazıyla söylenmiş sayılar, sözcük olarak etiketlenir. Span ilk sayı sözcüğünden son sayı sözcüğüne kadar uzanır:
  `numaram [sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi]`
- Sayıların arasındaki dolgu sözcükleri (`ııı`, `şey`, `yani`) span'in içinde kalır. Numaranın başındaki ya da sonundaki dolgular span'in dışında kalır.
- ASR'nin yanlış yazdığı adlar da, kastedilen kişi adı olduğu bağlamdan anlaşılıyorsa etiketlenir: `[ayşe gül kaya]`, `[mehmet yılmazla]` (ek için 3.1'e bak).
- Harf harf söylenen e-postalar ve plakalar (`a be ce et işareti gmail nokta com`) tek span olarak etiketlenir.
- Konuşmacının kendini düzelttiği durumlarda (`beş yüz otuz iki, pardon otuz üç...`) sadece son, düzeltilmiş numara etiketlenir. Düzeltilmeden önceki kısım `belirsiz: true` ile ayrı bir span olarak işaretlenir.

---

## 7. Zor örnekler (karar kılavuzu)

Köşeli parantez etiketlenen span'i gösterir. `✗` işaretli satırlarda hiçbir şey etiketlenmez.

| # | Metin | Etiket | Gerekçe |
|---|---|---|---|
| 1 | `Ahmet Dağı'na tırmandık.` | ✗ | Yer adı, kişi değil |
| 2 | `Atatürk Caddesi'nde buluşalım.` | ✗ | Tek başına cadde adı; adres değil, kişi de değil |
| 3 | `Atatürk Cad. No:12 Konyaaltı/Antalya` | `ADRES` | Kapı numarası ve ilçe ile birlikte adres olur |
| 4 | `Koç Holding'den aradılar.` | `[Koç Holding]` KURUM | Şirket adı; içindeki "Koç" kişi sayılmaz |
| 5 | `Koç Bey aradı.` | `[Koç]` KISI | Hitap, bunun bir kişi olduğunu gösteriyor |
| 6 | `Sipariş no: 10000000146` | ✗ | Sağlaması tutsa bile bağlam sipariş numarası diyor; zor negatif |
| 7 | `TC'm 12345678901` | `TCKN`, `gecersiz` | Niyet kimlik numarası |
| 8 | `Fiyat 1.250,00 TL` | ✗ | Para tutarı |
| 9 | `v2.10.3.1 sürümüne geçtik` | ✗ | Sürüm numarası, IP değil |
| 10 | `Sunucu 192.168.1.10'da` | `[192.168.1.10]` IP | Özel ağ IP'si de etiketlenir |
| 11 | `Toplantı 05.03.1990'da yapıldı` | ✗ | Doğum tarihi değil |
| 12 | `05.03.1990 doğumluyum` | `DOGUM_TARIHI` | Bağlam doğum tarihi diyor |
| 13 | `Gül hanım geldi` | `[Gül]` KISI | Hitap ile birlikte ad |
| 14 | `Bahçede güller açtı` | ✗ | Cins isim |
| 15 | `Umut'a söyle` | `[Umut]` KISI | Kesme işareti ve büyük harf; bağlamda kişi |
| 16 | `Umut etmek lazım` | ✗ | Cins isim |
| 17 | `Doğan bey ile Doğan Holding'e gittik` | `[Doğan]` KISI, `[Doğan Holding]` KURUM | Aynı sözcük, iki farklı varlık |
| 18 | `Mustafa Kemal Atatürk'ün sözleri` | `[Mustafa Kemal Atatürk]` KISI, `kamu` | Kamu figürü |
| 19 | `Harry Potter'ı okudum` | `[Harry Potter]` KISI, `kamu` | Kurgusal karakter |
| 20 | `Ziraat'ten para çektim` | `[Ziraat]` KURUM | Banka adının kısaltması |
| 21 | `34 ABC 123 plakalı araç` | `PLAKA` | Tam plaka |
| 22 | `12 TL 500 kuruş` | ✗ | Para birimi; plaka kalıbına benziyor, zor negatif |
| 23 | `Kartımın son 4 hanesi 4417` | `[4417]` KART, `kismi` | Kısmi numara |
| 24 | `0850 222 00 00'ı aradım` | `TELEFON`, `belirsiz` | Kuruma ait numara olabilir |
| 25 | `112'yi aradım` | ✗ | Acil durum hattı |
| 26 | `İstanbul'da oturuyorum` | ✗ | Tek başına il adı |
| 27 | `Bağdat Caddesi 345/7, Kadıköy` | `ADRES` | Kapı ve daire numarası ile birlikte |
| 28 | `ahmetyilmaz1990@gmail.com` | `EPOSTA` (tek span) | E-postanın içindeki ad ayrıca etiketlenmez |
| 29 | `numaram sıfır beş yüz otuz iki ııı yüz yirmi üç` | span `sıfır…yirmi üç` | Aradaki dolgu dahil |
| 30 | `Dr. Ayşe Kaya'nın hastası` | `[Ayşe Kaya]` KISI | Unvan ve ek hariç |
| 31 | `pazar kahvaltıya gül de gelir belki` | `[gül]` KISI | Bağlam (gelmek, söylemek, aramak gibi bir eylemin öznesi ya da nesnesi olmak) sözcüğü kişiye çeviriyor; küçük harf olması fark etmez |
| 32 | `gül pastası yapmıştı` | ✗ | Aynı sözcük bu bağlamda cins isim |
| 33 | `[Deniz]'le deniz kenarında buluşacağız` | yalnız ilki KISI | Aynı cümlede iki anlam |
| 34 | `barış manço şarkıları` | `[barış manço]` KISI, `kamu` | Küçük harfle yazılmış kamu figürü |
| 35 | `Kepez Belediyesi'ne başvurdum` | `[Kepez Belediyesi]` KURUM | Adı belli tek kurum; ek hariç |
| 36 | `nüfus müdürlüğüne gittim` | ✗ | Kurum türü, belli bir kurum değil |
| 37 | `Mustafa Kemal Paşa Lisesi'nin kayıtları` | `[Mustafa Kemal Paşa Lisesi]` KURUM | İçindeki kişi adı ayrıca etiketlenmez |
| 38 | `Atatürk Kültür Merkezi'nde konser var` | ✗ | Mekân adı (salon, stadyum, park); kurum olarak değil yer olarak geçiyor |
| 39 | `Yargıtay'a temyiz başvurusu yaptık` | `[Yargıtay]` KURUM | Ülke çapında tek olan kurum ve sistemler de (SGK, e-Devlet, UYAP) adı belli tek kurumdur; maskelenip maskelenmeyeceği policy kararıdır |
| 40 | `Yavuz Sultan Selim Köprüsü'nde trafik var` | ✗ | Kişi adı içeren yer adı (köprü, cadde, havalimanı) |

---

## 8. Veri biçimi

Her örnek bir satırdır (JSONL). Ofsetler orijinal metindeki **Python karakter indeksleridir**, yani `text[start:end]` her zaman span'in metnini verir.

```json
{
  "id": "gm-000123",
  "text": "Sayın Ahmet Yılmaz, TC 10000000146 için başvurunuz alındı.",
  "spans": [
    {"start": 6, "end": 18, "label": "KISI", "attrs": {}},
    {"start": 23, "end": 34, "label": "TCKN", "attrs": {}}
  ],
  "meta": {
    "split": "test",
    "subset": "gercekci",
    "domain": "kamu_hizmeti",
    "style": "resmi",
    "source": "llm-uretim+insan-duzeltme",
    "guideline_version": "1.0",
    "ozel_terimler": []
  }
}
```

`subset` değerleri: `gercekci`, `konusma`, `zor_negatif`, `sablon`.

---

## 9. Süreç

1. **Ön etiket:** Mevcut araçlar ve bir LLM ön etiket üretir. Ön etiket sadece öneridir; her span'i elle kontrol et.
2. **Etiketleme:** Label Studio ya da Argilla kullanılır. Her örnek için ortalama süreyi kaydet; ilk 200 örnekten sonra takvim buna göre güncellenir.
3. **Tutarlılık kontrolü:** Örneklerin %10'u ikinci bir kişiye etiketletilir. Bu mümkün değilse aynı örnekler 2 hafta sonra yeniden etiketlenir. Span düzeyinde F1 uyumu hesaplanır; hedef ≥ 0,90.
4. **Anlaşmazlıklar:** Her anlaşmazlık `data/belirsiz.md`'ye yazılır. Aynı tür anlaşmazlık iki kez tekrarlanırsa rehbere yeni bir kural eklenir.
5. **Dondurma:** Test seti 3. haftanın sonunda dondurulur. Bundan sonra test setinde değişiklik yapılırsa sürüm numarası artırılır ve bütün sonuçlar yeniden hesaplanır.

---

## Değişiklik günlüğü

| Sürüm | Tarih | Değişiklik |
|---|---|---|
| 1.0 | 2026-12-08 | İlk sürüm: 14 tür, sınır kuralları, özellikler, ASR kuralları, 30 zor örnek, JSONL biçimi |
| 1.1 | 2026-12-08 | İlk 60 örneğin incelemesinden: bağlama göre kişi adına dönüşen cins isimler (örnek 31-34) |
| 1.2 | 2026-12-08 | KURUM: adı belli tek kurum etiketlenir, kurum türü ifadeleri ve mekân adları etiketlenmez (örnek 35-38). Test setinde 1 düzeltme (test-c00048) |
| 1.3 | 2026-12-14 | dev v3 hata incelemesinden: ülke çapındaki kurumlar da KURUM (örnek 39), kişi adı içeren yer adları (örnek 40). Kural değişikliği yok, test setinde değişiklik yok |
