"""Name parts for organisations and addresses that the first pools did not cover.

The first lists had no hotel, restaurant, shopping centre, nursery, course, association or
clinic, and companies were made of 15 words. The names here are put together from parts, or are
well-known ones; which of them the model sees in training is decided in ``fake.org_in_split``.

The address names are for training only. The names in ``fake.MAHALLE_KOK`` and
``fake.SOKAK_KOK`` stay with the development and test data, so an address found there was
recognised as an address and not remembered.
"""

from __future__ import annotations

import random


def _words(text: str) -> list[str]:
    return [w.strip() for w in text.replace("\n", "|").split("|") if w.strip()]


ROOTS = _words("""
Akasya | Altın Başak | Anka | Arya | Ayışığı | Bade | Beyaz Köşk | Bizim Ev | Boğaz | Can Dostlar | Ceviz
Çamlıca | Çekirdek | Çiçekli | Dalga | Derin | Dünya | Ela | Elmas | Erguvan | Filiz | Fener | Gökkuşağı
Gökçe | Gümüş | Hanımeli | Harman | Hazar | Hisar | Işık | İnci | İskele | Kale | Karanfil | Kervan | Kırmızı
Konak | Kule | Kuzey Yıldızı | Leylak | Liman | Lotus | Manolya | Martı | Meltem | Mercan | Mimoza | Mutlu
Neşe | Nilüfer | Orkide | Palmiye | Pamuk | Petek | Portakal | Poyraz | Safir | Samanyolu | Sarmaşık | Sedef
Serin | Simge | Süzme | Tan | Tarçın | Taş Konak | Turkuaz | Turna | Uçurtma | Vadi | Yakamoz | Yasemin
Yelken | Yeşil Vadi | Yonca | Zeytin | Zümrüt
""")

# {r}: one of ROOTS
TYPES: dict[str, list[str]] = {
    "otel": _words("""{r} Otel | {r} Butik Otel | Hotel {r} | {r} Hotel | Grand {r} Otel | {r} Pansiyon
        {r} Resort | {r} Apart | {r} Suites | {r} Termal Otel"""),
    "yeme": _words("""{r} Kafe | {r} Cafe | {r} Restoran | {r} Lokantası | {r} Kahvesi | {r} Bistro
        {r} Pizza | {r} Dürüm | {r} Köftecisi | {r} Balık | {r} Bar | {r} Ocakbaşı | {r} Kahvaltı Evi
        {r} Pastanesi | {r} Fırını | {r} Mutfak"""),
    "avm": _words("{r} AVM | {r} Park AVM | {r} Çarşı | {r} Outlet | {r} Center | {r} Alışveriş Merkezi"),
    "cocuk": _words("""{r} Anaokulu | {r} Kreşi | Özel {r} Anaokulu | {r} Gündüz Bakımevi | {r} Etüt Merkezi
        {r} Çocuk Akademisi"""),
    "kurs": _words("""{r} Sürücü Kursu | {r} Dershanesi | {r} Dil Kursu | {r} Dans Okulu
        {r} Yüzme Kursu | {r} Müzik Merkezi"""),
    "dernek": _words("""{r} Vakfı | {r} Derneği | {r} Yardımlaşma Derneği | {r} Spor Kulübü
        {r} Eğitim Vakfı | {r} Kooperatifi | {r} Sendikası | {r} Hayvan Hakları Derneği"""),
    "klinik": _words("""{r} Polikliniği | {r} Diş Kliniği | {r} Veteriner Kliniği | {r} Tıp Merkezi
        {r} Fizik Tedavi Merkezi | {r} Laboratuvarı | {r} Görüntüleme Merkezi | {r} Estetik Kliniği
        {r} Psikolojik Danışmanlık Merkezi | {r} Aile Sağlığı Merkezi | {r} Göz Merkezi"""),
}  # fmt: skip

KNOWN: dict[str, list[str]] = {
    "platform": _words("""
        Trendyol | Hepsiburada | Getir | Yemeksepeti | Amazon | N11 | Çiçeksepeti | Sahibinden | Letgo
        Migros | BİM | A101 | CarrefourSA | ŞOK Market | Metro Market | File Market | Macrocenter
        LC Waikiki | DeFacto | Koton | Boyner | Mavi Jeans | Zara | Penti | FLO | Decathlon | Adidas
        IKEA | Koçtaş | Bauhaus | Teknosa | MediaMarkt | Vatan Bilgisayar | Gratis | Watsons | Rossmann
        Netflix | Spotify | YouTube | Facebook | Instagram | Twitter | WhatsApp | TikTok | LinkedIn
        Booking | Airbnb | Uber | BiTaksi | Martı TAG | Obilet | Pegasus | SunExpress | AnadoluJet
        Türk Hava Yolları | Kamil Koç | Pamukkale Turizm | Metro Turizm | Starbucks | Burger King
        McDonald's | Domino's | Kahve Dünyası | Mado | Simit Sarayı | Papara | iyzico | PayTR
        """),
    "ulusal": _words("""
        TCDD | THY | TRT | DSİ | AFAD | Kızılay | Yeşilay | TÜBİTAK | KOSGEB | BDDK | BOTAŞ | TEDAŞ | TEİAŞ
        TOKİ | EPDK | SPK | RTÜK | KYK | MEB | TSE | MTA | BTK | KVKK | ASELSAN | TUSAŞ | ROKETSAN | TPAO
        ETİ Maden | Çaykur | Merkez Bankası | Borsa İstanbul | Emniyet Genel Müdürlüğü
        Karayolları Genel Müdürlüğü | Meteoroloji Genel Müdürlüğü | Diyanet İşleri Başkanlığı
        Adalet Bakanlığı | Milli Eğitim Bakanlığı | Ticaret Bakanlığı | TEMA | LÖSEV | Darüşşafaka | AKUT
        """),
}  # fmt: skip

# Short everyday forms of names that people do not write in full.
SHORT: dict[str, list[str]] = {
    "egitim": _words("ODTÜ | İTÜ | Boğaziçi | Hacettepe | Bilkent | Koç Üniversitesi | Sabancı Üniversitesi | YTÜ | KTÜ | Cerrahpaşa"),
    "hastane": _words("Acıbadem | Memorial | Medicana | Medical Park | Medipol | Liv Hospital | Florence Nightingale | Bayındır | Koru Hastanesi | Güven Hastanesi"),
    "sigorta": _words("Allianz | AXA | Mapfre | Sompo | Zurich Sigorta | Generali | Groupama | Bupa Acıbadem | Neova | Doğa Sigorta | Unico Sigorta"),
}  # fmt: skip

SECTORS = _words("""
Teknoloji | Mobilya | Makine | Elektrik | Kimya | Plastik | Ambalaj | Mimarlık | Medya | Reklam | Matbaa
Kozmetik | Tarım | Hayvancılık | Madencilik | Kırtasiye | Güvenlik | Temizlik | Catering | Organizasyon
Muhasebe | Hukuk Bürosu | Emlak | Finans | Yapı | Isıtma Sistemleri | Asansör | Oto Kiralama | Medikal
Bilişim | Savunma | Denizcilik | Havacılık | Ajans | Dağıtım | Pazarlama
""")

_START = [
    "ar",
    "bel",
    "cor",
    "dex",
    "el",
    "fin",
    "gen",
    "hel",
    "in",
    "kar",
    "lum",
    "mer",
    "nov",
    "or",
    "pri",
    "ram",
    "sol",
    "tek",
    "ul",
    "vek",
    "yen",
    "zen",
]
_MIDDLE = ["a", "e", "i", "o", "u", "ta", "ri", "lo", "ne", "mi", "va"]
_END = [
    "sa",
    "tek",
    "ra",
    "na",
    "nix",
    "pay",
    "soft",
    "med",
    "gen",
    "lab",
    "port",
    "max",
    "ka",
    "len",
    "vis",
    "tron",
    "so",
    "ya",
]


def brand(rng: random.Random) -> str:
    """An invented company name of one word: "Novatek", "Belinsa"."""
    word = rng.choice(_START) + rng.choice(_MIDDLE) + rng.choice(_END)
    return word[0].upper().replace("I", "İ") + word[1:]


# ---------------------------------------------------------------- addresses, training only

NEIGHBOURHOODS = _words("""
Adnan Menderes | Akşemsettin | Aşağı Pazarcı | Ata | Aydınlıkevler | Bağlarbaşı | Balıkçılar | Belediye Evleri
Beyazıt | Boztepe | Camikebir | Cemal Gürsel | Çarşı | Çaybaşı | Çeşme | Demirciler | Dere | Doğantepe
Dumlupınar | Ergenekon | Fidanlık | Gazipaşa | Göztepe | Güneşli | Hacı Bayram | Hisarönü
Hocacihan | İstasyon | Kale | Karaağaç | Karşıyaka | Kavaklı | Kazım Karabekir | Kemalpaşa | Kocatepe | Köprübaşı
Kurtuluş | Kuşçular | Maltepe | Mevlana | Mimar Sinan | Namık Kemal | Orta | Örnek | Pınarbaşı | Reşatbey
Sakarya | Selçuk | Selimiye | Siteler | Soğuksu | Şirinevler | Şehit Kerim | Tepecik | Topçular | Toroslar
Turgut Özal | Ulus | Yavuz Selim | Yeşilyurt | Yukarı | Yunus Emre | Ziya Gökalp
""")  # fmt: skip
STREETS = _words("""
Adnan Kahveci | Akarsu | Ali Çetinkaya | Barbaros | Bestekâr | Ceviz | Çağlayan | Çavuşoğlu | Çeşme | Değirmen
Dere Boyu | Doktor Sadık Ahmet | Dut | Fabrika | Fener | Fırın | General Asım Gündüz | Güvercin | Hacı Halil
Hastane | Hatboyu | Işık | İkbal | Kâzım Karabekir | Karanfil | Kestane | Kızılcık | Kumru
Leylak | Mahmut Şevket Paşa | Manolya | Meşrutiyet | Mithat Paşa | Müftü | Nar | Okul | Ordu | Orkide
Öğretmen | Palmiye | Pamuk | Rıhtım | Sahil | Selvi | Serçe | Söğüt | Şafak | Şehit Ali Kaya | Şehit Mehmet Ak
Tepebaşı | Turna | Turunç | Uğur | Üzüm | Vatan | Yasemin | Yayla | Zambak | Zeytin | Ziya Paşa
""")  # fmt: skip
BUILDINGS = _words("Apt. | Apartmanı | Sitesi | Konutları | Rezidans | Evleri")
CITIES: dict[str, list[str]] = {
    "Adana": ["Seyhan", "Çukurova", "Yüreğir"], "Aydın": ["Efeler", "Kuşadası", "Didim"],
    "Balıkesir": ["Altıeylül", "Edremit", "Bandırma"], "Denizli": ["Pamukkale", "Merkezefendi"],
    "Edirne": ["Keşan", "Uzunköprü"], "Elazığ": ["Kovancılar"], "Erzurum": ["Yakutiye", "Palandöken"],
    "Gaziantep": ["Şahinbey", "Şehitkamil"], "Hatay": ["Antakya", "İskenderun"],
    "İstanbul": ["Maltepe", "Ataşehir", "Şişli", "Beylikdüzü", "Sarıyer"],
    "Kayseri": ["Melikgazi", "Kocasinan"], "Kocaeli": ["İzmit", "Gebze", "Darıca"],
    "Konya": ["Selçuklu", "Meram", "Karatay"], "Malatya": ["Battalgazi"], "Manisa": ["Yunusemre", "Akhisar"],
    "Mardin": ["Artuklu", "Midyat"], "Mersin": ["Yenişehir", "Mezitli", "Tarsus"],
    "Muğla": ["Bodrum", "Menteşe", "Fethiye"], "Ordu": ["Altınordu", "Fatsa"], "Rize": ["Çayeli", "Pazar"],
    "Sakarya": ["Adapazarı", "Serdivan"], "Samsun": ["Atakum", "İlkadım"], "Sivas": ["Şarkışla"],
    "Şanlıurfa": ["Haliliye", "Siverek"], "Tekirdağ": ["Çorlu", "Süleymanpaşa"], "Zonguldak": ["Ereğli"],
}  # fmt: skip


def training_address(rng: random.Random) -> tuple[str, str, str]:
    """(text, province, district), in more shapes than the test data has."""
    il = rng.choice(sorted(CITIES))
    ilce = rng.choice(CITIES[il])
    parts = []
    if rng.random() < 0.75:
        name = rng.choice(NEIGHBOURHOODS)
        parts.append(name + rng.choice([" Mah.", " Mahallesi", " mah.", " Mh."]))
    if rng.random() < 0.4:
        street = f"{rng.randint(10, 9999)}{rng.choice(['.', ''])}"
        street += rng.choice([" Sk.", " Sokak", " sok.", " Cad."])
    else:
        street = rng.choice(STREETS)
        street += rng.choice([" Sk.", " Sokak", " Sokağı", " Cad.", " Caddesi", " Cd.", " Bulvarı"])
    parts.append(street)
    if rng.random() < 0.25:
        parts.append(f"{rng.choice(ROOTS)} {rng.choice(BUILDINGS)}")
        if rng.random() < 0.4:
            parts.append(f"{rng.choice('ABCD')} Blok")
    n = rng.randint(1, 250)
    door = [f"No:{n}", f"No {n}", f"no: {n}", f"{n}", f"{n}/{rng.randint(1, 40)}", f"{n} numara",
            f"No:{n}/{rng.choice('ABC')}", f"No: {n}"]  # fmt: skip
    parts.append(rng.choice(door))
    if rng.random() < 0.45:
        k, d = rng.randint(1, 12), rng.randint(1, 60)
        parts.append(rng.choice([f"D:{d}", f"Daire {d}", f"Kat:{k} D:{d}", f"kat {k} daire {d}"]))
    if rng.random() < 0.2:
        parts.append(f"{rng.randint(1, 81):02d}{rng.randint(0, 999):03d}")
    end = [f"{ilce}/{il}", f"{ilce} / {il}", f"{ilce}, {il}", f"{ilce} {il}", ilce, f"{il}"]
    parts.append(rng.choice(end))
    separator = rng.choice([" ", " ", ", "])
    return separator.join(parts), il, ilce
