"""Fake-but-valid Turkish PII values for synthetic data generation.

Every generator takes a `random.Random` so output is reproducible from a seed.
Values pass their real checksums, so rule-based detectors cannot tell them from
real ones. They are NOT guaranteed to be unassigned in the real world (Türkiye
has no reserved fictional ranges for IDs or phone numbers); never publish them
outside the benchmark context, and never treat a generated value as real.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

from trpii.dataset import pools
from trpii.dataset.names import FEMALE, MALE, SURNAMES, UNISEX
from trpii.detect.rules.checksums import iban_check_digits

# --------------------------------------------------------------------------- IDs


def tckn(rng: random.Random) -> str:
    d = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(8)]
    odd = d[0] + d[2] + d[4] + d[6] + d[8]
    even = d[1] + d[3] + d[5] + d[7]
    d.append((odd * 7 - even) % 10)
    d.append(sum(d) % 10)
    return "".join(map(str, d))


def tckn_invalid(rng: random.Random) -> str:
    """11 digits that look like a TCKN but fail the checksum."""
    v = tckn(rng)
    return v[:10] + str((int(v[10]) + rng.randint(1, 9)) % 10)


def vkn(rng: random.Random) -> str:
    d = [rng.randint(0, 9) for _ in range(9)]
    total = 0
    for i in range(9):
        tmp = (d[i] + 9 - i) % 10
        tmp2 = (tmp * 2 ** (9 - i)) % 9
        if tmp != 0 and tmp2 == 0:
            tmp2 = 9
        total += tmp2
    d.append((10 - total % 10) % 10)
    return "".join(map(str, d))


BANK_CODES = {
    "00010": "Ziraat Bankası",
    "00012": "Halkbank",
    "00015": "VakıfBank",
    "00046": "Akbank",
    "00062": "Garanti BBVA",
    "00064": "İş Bankası",
    "00067": "Yapı Kredi",
    "00111": "QNB",
    "00134": "DenizBank",
}


def iban(rng: random.Random, spaced: bool | None = None) -> str:
    bank = rng.choice(sorted(BANK_CODES))
    bban = bank + "0" + "".join(str(rng.randint(0, 9)) for _ in range(16))
    raw = "TR" + iban_check_digits("TR", bban) + bban
    if spaced is None:
        spaced = rng.random() < 0.6
    return " ".join(raw[i : i + 4] for i in range(0, 26, 4)) if spaced else raw


def card(rng: random.Random) -> str:
    prefix = rng.choice(["4", "51", "52", "53", "54", "55", "9792"])
    body = [int(c) for c in prefix] + [rng.randint(0, 9) for _ in range(15 - len(prefix))]
    total = 0
    for i, dgt in enumerate(reversed(body)):
        x = dgt * 2 if i % 2 == 0 else dgt
        total += x - 9 if x > 9 else x
    body.append((10 - total % 10) % 10)
    s = "".join(map(str, body))
    style = rng.random()
    if style < 0.5:
        return " ".join(s[i : i + 4] for i in range(0, 16, 4))
    if style < 0.7:
        return "-".join(s[i : i + 4] for i in range(0, 16, 4))
    return s


# ------------------------------------------------------------------ phone, plate

MOBILE_PREFIXES = ["501", "505", "506", "507", "530", "531", "532", "533", "534", "535",
                   "536", "537", "538", "539", "541", "542", "543", "544", "545", "546",
                   "549", "551", "552", "553", "554", "555", "559"]  # fmt: skip
LANDLINE_PREFIXES = ["212", "216", "232", "242", "312", "322", "324", "332", "352", "362"]


def phone(rng: random.Random, mobile: bool | None = None) -> str:
    if mobile is None:
        mobile = rng.random() < 0.85
    area = rng.choice(MOBILE_PREFIXES if mobile else LANDLINE_PREFIXES)
    n = f"{rng.randint(100, 999)}{rng.randint(0, 99):02d}{rng.randint(0, 99):02d}"
    a, b, c = n[:3], n[3:5], n[5:]
    fmt = rng.choice(
        [
            f"0{area} {a} {b} {c}",
            f"0{area} {a} {b} {c}",
            f"+90 {area} {a} {b} {c}",
            f"0{area}{n}",
            f"({area}) {a} {b} {c}",
            f"(0{area}) {a}-{b}-{c}",
            f"{area} {a} {b} {c}",
            f"{area}.{a}.{b}.{c}",
            f"0090{area}{n}",
        ]
    )
    return fmt


PLATE_LETTERS = "ABCDEFGHIJKLMNOPRSTUVYZ"  # no Ç Ğ İ Ö Ş Ü Q W X


def plate(rng: random.Random) -> str:
    il = rng.randint(1, 81)
    n_letters = rng.choice([1, 2, 3])
    letters = "".join(rng.choice(PLATE_LETTERS) for _ in range(n_letters))
    if n_letters == 1:
        digits = str(rng.randint(1000, 9999))
    elif n_letters == 2:
        digits = str(rng.randint(100, 9999))
    else:
        digits = str(rng.randint(10, 999))
    sep = rng.choice([" ", " ", ""])
    return f"{il:02d}{sep}{letters}{sep}{digits}"


def passport(rng: random.Random) -> str:
    return (
        rng.choice("ABCDEFGHJKLMNPRSTUVYZ")
        + str(rng.randint(10_000_000, 99_999_999))[: rng.choice([7, 8])]
    )


def ip(rng: random.Random) -> str:
    if rng.random() < 0.85:
        return ".".join(str(rng.randint(1, 254)) for _ in range(4))
    return ":".join(f"{rng.randint(0, 0xFFFF):x}" for _ in range(8))


# --------------------------------------------------------------------- dates

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]  # fmt: skip


def birth_date(rng: random.Random) -> str:
    y, m = rng.randint(1945, 2006), rng.randint(1, 12)
    d = rng.randint(1, 28)
    return rng.choice(
        [
            f"{d:02d}.{m:02d}.{y}",
            f"{d:02d}/{m:02d}/{y}",
            f"{y}-{m:02d}-{d:02d}",
            f"{d} {AYLAR[m - 1]} {y}",
            f"{d}.{m}.{y}",
        ]
    )


# --------------------------------------------------------------------- names

FIRST_NAMES = MALE + FEMALE + UNISEX


def _in_split(name: str, split: str) -> bool:
    """Deterministic ~70/10/20 train/dev/test split of a pool (by hash, not order).

    h < 2 -> test (same bucket as the old 80/20 split, so existing test data stays valid),
    h == 2 -> dev bucket, otherwise train. The dev split draws from dev + test buckets.
    """
    h = int(hashlib.sha1(name.encode("utf-8")).hexdigest(), 16) % 10
    if split not in ("train", "dev", "test"):
        raise ValueError(f"unknown split: {split!r}")
    bucket = "test" if h < 2 else "dev" if h == 2 else "train"
    if split == "dev":
        # dev/test buckets are too small to split further (some org kinds have 1-3 entries),
        # so dev uses every value train never sees; test stays test-only.
        return bucket in ("dev", "test")
    return bucket == split


def first_names(split: str, gender: str | None = None) -> list[str]:
    pool = {"m": MALE + UNISEX, "f": FEMALE + UNISEX}.get(gender or "", FIRST_NAMES)
    return [n for n in pool if _in_split(n, split)]


def surnames(split: str) -> list[str]:
    return [n for n in SURNAMES if _in_split(n, split)]


def person_parts(
    rng: random.Random, split: str = "train", gender: str | None = None
) -> tuple[str, str]:
    """(first name(s), surname). gender: "m", "f" or None (any)."""
    if gender is None:
        gender = rng.choice(["m", "f"])
    pool = first_names(split, gender)
    first = rng.choice(pool)
    if rng.random() < 0.12:
        second = rng.choice(pool)
        if second != first:
            first = f"{first} {second}"
    return first, rng.choice(surnames(split))


def person(rng: random.Random, split: str = "train") -> str:
    first, last = person_parts(rng, split)
    return f"{first} {last}"


ORG_ROOTS = ["Akdeniz", "Yıldız", "Anadolu", "Toros", "Ege", "Marmara", "Kuzey", "Doruk",
             "Mavi", "Atlas", "Bereket", "Güven", "Pusula", "Zirve", "Çınar"]  # fmt: skip
ORG_SECTORS = ["Lojistik", "Yazılım", "Gıda", "İnşaat", "Tekstil", "Enerji", "Sigorta",
               "Sağlık Hizmetleri", "Turizm", "Danışmanlık", "Otomotiv", "Eğitim Kurumları"]  # fmt: skip
ORG_SUFFIX = ["A.Ş.", "Ltd. Şti.", "", "Holding", "Grup"]
ORG_BY_KIND = {
    "banka": ["Ziraat Bankası", "Halkbank", "VakıfBank", "Akbank", "Garanti BBVA", "İş Bankası",
              "Yapı Kredi", "QNB", "DenizBank", "Anadolu Katılım Bankası", "Toros Yatırım Bankası"],
    "hastane": ["Akdeniz Üniversitesi Hastanesi", "Özel Toros Hastanesi", "Ege Şehir Hastanesi",
                "Anadolu Tıp Merkezi", "Özel Doruk Kliniği", "Marmara Göz Hastanesi",
                "Kepez Devlet Hastanesi"],
    "kargo": ["Yurtiçi Kargo", "Aras Kargo", "MNG Kargo", "PTT Kargo", "Sürat Kargo",
              "Atlas Lojistik", "Pusula Kurye"],
    "kamu": ["SGK", "Konyaaltı Belediyesi", "Muratpaşa Vergi Dairesi", "Antalya Nüfus Müdürlüğü",
             "Çankaya Belediyesi", "İŞKUR", "Ankara Tapu Müdürlüğü", "Sağlık Bakanlığı",
             "Antalya Valiliği", "Esenyurt Kaymakamlığı", "Göç İdaresi Başkanlığı"],
    "telekom": ["Türk Telekom", "Turkcell", "Vodafone", "Mavi Net İnternet", "Zirve Fiber", "Atlas GSM"],
    "sigorta": ["Anadolu Sigorta", "Güven Sigorta", "Doruk Sigorta A.Ş.", "Bereket Hayat Sigorta",
                "Liman Sigorta", "Kartal Sigorta", "Yaprak Sigorta"],
    "yargi": ["Yargıtay 12. Ceza Dairesi", "Yargıtay 9. Hukuk Dairesi", "Danıştay 5. Daire",
              "Anayasa Mahkemesi", "Antalya 3. Asliye Hukuk Mahkemesi", "Ankara 2. İş Mahkemesi",
              "İzmir Bölge Adliye Mahkemesi", "Kadıköy 1. Sulh Ceza Hakimliği",
              "Bursa Cumhuriyet Başsavcılığı", "Kepez İcra Dairesi"],
    "egitim": ["Atatürk Anadolu Lisesi", "Mehmet Akif Ersoy Ortaokulu", "Fatih Sultan Mehmet İlkokulu",
               "Cumhuriyet Fen Lisesi", "Gazi Osman Paşa Ortaokulu", "Karamanoğlu Mehmetbey Üniversitesi",
               "Akdeniz Üniversitesi", "Yunus Emre Mesleki ve Teknik Anadolu Lisesi",
               "Necip Fazıl Kısakürek Anadolu Lisesi", "Toros Koleji"],
    "sistem": ["e-Devlet", "e-Nabız", "UYAP", "GİB İnteraktif Vergi Dairesi", "e-Okul", "ALO 170"],
    "market": ["Çınar Market", "Akdeniz Market", "Bereket Fırını", "Gül Eczanesi", "Umut Kırtasiye",
               "Deniz Optik", "Barış Kuaför", "Ege Pastanesi", "Hamza Usta Kebap", "Nehir Fırını",
               "Papatya Çiçekçilik", "Menekşe Eczanesi"],
}  # fmt: skip
ORG_KINDS = ("sirket", "marka", *ORG_BY_KIND, *pools.TYPES, *pools.KNOWN)


# Organisations that occur in the frozen test set (v1, 120 examples) are kept out of
# train/dev; all others are split 80/20 by hash like names.
_TEST_ORGS = frozenset(
    _n
    for _n in (
        "Akdeniz Tekstil Holding", "Aras Kargo", "Ege Turizm A.Ş.", "Kepez Belediyesi",
        "Koç Holding", "MHRS", "Marmara Göz Hastanesi", "Marmara Sağlık Hizmetleri Grup",
        "Marmara Sigorta Grup", "Marmara Yazılım Holding", "Muratpaşa Vergi Dairesi",
        "Mustafa Kemal Paşa Lisesi", "QNB", "Toros Yatırım Bankası", "Yargıtay 3. Hukuk Dairesi",
        "Yurtiçi Kargo", "Yıldız Market", "Zirve Otomotiv Ltd. Şti.", "Çınar Gıda Grup",
        "Çınar İnşaat A.Ş.", "Özel Toros Hastanesi",
    )
)  # fmt: skip


def _org_key(name: str) -> str:
    tr = str.maketrans("çğıöşüâêîûÇĞİÖŞÜÂÊÎÛ", "cgiosuaeiuCGIOSUAEIU")
    return " ".join(name.translate(tr).lower().split())


_TEST_ORG_KEYS = frozenset(_org_key(n) for n in _TEST_ORGS)


def org_in_split(name: str, split: str) -> bool:
    key = _org_key(name)
    if key in _TEST_ORG_KEYS:
        return split in ("dev", "test")  # never train; dev may use test values
    return _in_split(key, split)


def _no_pool(kind: str, split: str) -> str:
    # falling back to the full list would leak train/test values into other splits
    raise ValueError(f"no {kind!r} organizations in split {split!r}")


def organization(rng: random.Random, kind: str | None = None, split: str = "train") -> str:
    """kind: sirket or a key of ORG_BY_KIND (None = any). Respects the train/dev/test split."""
    if kind is None:
        kind = rng.choice(ORG_KINDS)
    if kind == "marka":
        while not org_in_split(name := pools.brand(rng), split):
            pass
        return name
    if kind != "sirket":
        pool = [o for o in ORG_BY_KIND[kind] if org_in_split(o, split)]
        return rng.choice(pool) if pool else _no_pool(kind, split)
    for _ in range(200):
        shape = rng.random()
        if shape < 0.4:
            name = f"{rng.choice(ORG_ROOTS)} {rng.choice(ORG_SECTORS)}"
        else:
            first = rng.choice(surnames(split) if shape < 0.65 else pools.ROOTS)
            name = f"{pools.brand(rng) if shape > 0.85 else first} {rng.choice(pools.SECTORS)}"
        name = f"{name} {rng.choice(ORG_SUFFIX)}".strip()
        if org_in_split(name, split):
            return name
    return name


def email(rng: random.Random, name: str | None = None) -> str:
    tr = str.maketrans("çğıöşüâêîûÇĞİÖŞÜÂÊÎÛ", "cgiosuaeiuCGIOSUAEIU")
    base = (name or person(rng)).translate(tr).lower().split()
    local = rng.choice(
        [
            ".".join(base),
            "".join(base),
            f"{base[0]}{rng.randint(1, 99)}",
            f"{base[0][0]}{base[-1]}",
            f"{base[0]}_{base[-1]}{rng.randint(1970, 2005)}",
        ]
    )
    domain = rng.choice(["gmail.com", "hotmail.com", "outlook.com", "yandex.com", "icloud.com"])
    return f"{local}@{domain}"


# --------------------------------------------------------------------- address

IL_ILCE = {
    "Antalya": ["Kepez", "Muratpaşa", "Konyaaltı", "Alanya", "Manavgat"],
    "İstanbul": ["Kadıköy", "Üsküdar", "Beşiktaş", "Esenyurt", "Bağcılar", "Pendik"],
    "Ankara": ["Çankaya", "Keçiören", "Yenimahalle", "Mamak", "Etimesgut"],
    "İzmir": ["Karşıyaka", "Bornova", "Buca", "Konak", "Bayraklı"],
    "Bursa": ["Nilüfer", "Osmangazi", "Yıldırım"],
    "Diyarbakır": ["Kayapınar", "Bağlar", "Yenişehir"],
    "Trabzon": ["Ortahisar", "Akçaabat"],
    "Karaman": ["Merkez", "Ermenek"],
    "Van": ["İpekyolu", "Tuşba"],
    "Eskişehir": ["Odunpazarı", "Tepebaşı"],
}
IL_KOD = {"Antalya": 7, "İstanbul": 34, "Ankara": 6, "İzmir": 35, "Bursa": 16, "Diyarbakır": 21,
          "Trabzon": 61, "Karaman": 70, "Van": 65, "Eskişehir": 26}  # fmt: skip
MAHALLE_KOK = ["Çiçek", "Yeni", "Cumhuriyet", "Fatih", "Bahçelievler", "Güzeltepe", "Yıldız",
               "Kültür", "Esentepe", "Sanayi", "Barış", "Gülbahar", "Altınova", "Çamlık",
               "Fevzi Çakmak", "Hürriyet", "İnönü", "Zafer"]  # fmt: skip
SOKAK_KOK = ["Lale", "Menekşe", "Gül", "Papatya", "Akasya", "Çınar", "Ihlamur", "Begonvil",
             "Nergis", "Sedir", "Defne", "Ladin", "Atatürk", "İstiklal", "Gazi"]  # fmt: skip


@dataclass(frozen=True)
class Address:
    text: str
    il: str
    ilce: str


def address(rng: random.Random, split: str = "test") -> Address:
    """Training data has its own neighbourhoods, streets and shapes (see pools.py)."""
    if split == "train":
        return Address(*pools.training_address(rng))
    il = rng.choice(sorted(IL_ILCE))
    ilce = rng.choice(IL_ILCE[il])
    mah = rng.choice(MAHALLE_KOK)
    mah_s = rng.choice([f"{mah} Mah.", f"{mah} Mahallesi", f"{mah} mah."])
    if rng.random() < 0.5:
        street = f"{rng.randint(100, 9999)} {rng.choice(['Sk.', 'Sokak', 'sok.'])}"
    else:
        kok = rng.choice(SOKAK_KOK)
        street = f"{kok} {rng.choice(['Sk.', 'Sokak', 'Cad.', 'Caddesi', 'Blv.'])}"
    n = rng.randint(1, 150)
    no = rng.choice([f"No:{n}", f"No: {n}", f"{n} numara", f"No:{n}/{rng.randint(1, 20)}"])
    daire = rng.choice(["", "", f" D:{rng.randint(1, 30)}", f" Daire {rng.randint(1, 30)}",
                        f" Kat:{rng.randint(1, 12)} D:{rng.randint(1, 30)}"])  # fmt: skip
    posta = f" {IL_KOD[il]:02d}{rng.randint(0, 999):03d}" if rng.random() < 0.3 else ""
    tail = rng.choice([f"{ilce}/{il}", f"{ilce} / {il}", f"{ilce}, {il}", f"{ilce} {il}"])
    sep = rng.choice([" ", ", "])
    text = f"{mah_s}{sep}{street}{sep}{no}{daire}{posta} {tail}"
    return Address(text=text, il=il, ilce=ilce)


# ------------------------------------------------------------- larger org pools
# Hand lists of 6-12 names per kind let the model memorise organisations: it found
# "Akbank" but not an unseen "Halkbank". Real closed sets plus compositional local
# names give every split many organisations the other splits never see.

_ORG_ROOTS_EXTRA = ["Lara", "Kent", "Hayat", "Şifa", "Başak", "Sena", "Yaşam", "Park", "Uzay",
                    "Nova", "Gündoğdu", "Kardelen", "Pınar", "Doğa", "Huzur", "Defne"]  # fmt: skip
_SHOP_ROOTS = ["Çınar", "Akdeniz", "Bereket", "Gül", "Umut", "Deniz", "Barış", "Ege", "Nehir",
               "Papatya", "Menekşe", "Lale", "Yıldız", "Doğa", "Pınar", "Güneş", "Sevgi", "Huzur",
               "Kardelen", "Zambak", "Özlem", "Bahar"]  # fmt: skip
_SHOP_TYPES = ["Market", "Fırını", "Eczanesi", "Kırtasiye", "Optik", "Kuaför", "Pastanesi",
               "Çiçekçilik", "Kasabı", "Manavı", "Oto Yıkama", "Terzisi"]  # fmt: skip
_SCHOOL_NAMES = ["Atatürk", "Mehmet Akif Ersoy", "Fatih Sultan Mehmet", "Gazi Osman Paşa", "Yunus Emre",
                 "Necip Fazıl Kısakürek", "Mimar Sinan", "Piri Reis", "Cahit Arf", "Aziz Sancar",
                 "Barbaros Hayrettin Paşa", "Kâzım Karabekir", "İsmet İnönü", "Namık Kemal",
                 "Ziya Gökalp", "Halide Edip Adıvar", "Sabiha Gökçen", "Nene Hatun", "Cumhuriyet",
                 "Hürriyet", "Zafer"]  # fmt: skip
_SCHOOL_TYPES = ["Anadolu Lisesi", "Fen Lisesi", "Ortaokulu", "İlkokulu",
                 "Mesleki ve Teknik Anadolu Lisesi", "Sosyal Bilimler Lisesi"]  # fmt: skip
_COURTS = ["Asliye Hukuk Mahkemesi", "Asliye Ceza Mahkemesi", "Ağır Ceza Mahkemesi", "İş Mahkemesi",
           "Aile Mahkemesi", "Sulh Hukuk Mahkemesi", "Sulh Ceza Hakimliği", "İcra Hukuk Mahkemesi",
           "Tüketici Mahkemesi", "İdare Mahkemesi", "Vergi Mahkemesi"]  # fmt: skip


def _expand_org_pools() -> None:
    iller = sorted(IL_ILCE)
    ilceler = sorted({i for v in IL_ILCE.values() for i in v if i != "Merkez"})
    roots = sorted(set(ORG_ROOTS) | set(_ORG_ROOTS_EXTRA))
    extra: dict[str, list[str]] = {
        "banka": [
            "Ziraat Bankası", "Halkbank", "VakıfBank", "Akbank", "Garanti BBVA", "İş Bankası",
            "Yapı Kredi", "QNB", "DenizBank", "TEB", "ING Bank", "HSBC", "Şekerbank", "Fibabanka",
            "Odeabank", "Alternatif Bank", "Anadolubank", "Burgan Bank", "ICBC Turkey",
            "Türkiye Finans", "Kuveyt Türk", "Albaraka Türk", "Vakıf Katılım", "Ziraat Katılım",
            "Emlak Katılım", "Aktif Bank", "Enpara", "Hayat Finans", "Dünya Katılım", "Citibank",
            "Pasha Bank", "Nurol Yatırım Bankası", "Türk Eximbank", "İller Bankası",
        ]
        + [f"{r} Katılım Bankası" for r in roots[:8]],
        "hastane": [f"{i} Devlet Hastanesi" for i in ilceler]
        + [f"{il} Şehir Hastanesi" for il in iller]
        + [f"{il} Eğitim ve Araştırma Hastanesi" for il in iller]
        + [f"Özel {r} Hastanesi" for r in roots]
        + [f"Özel {r} Tıp Merkezi" for r in roots]
        + [f"Özel {r} Kliniği" for r in roots]
        + [f"{r} Göz Hastanesi" for r in roots]
        + [f"{r} Ağız ve Diş Sağlığı Merkezi" for r in roots]
        + ["Acıbadem Hastanesi", "Memorial Hastanesi", "Medical Park Hastanesi", "Medipol Hastanesi"],
        "kargo": [
            "Yurtiçi Kargo", "Aras Kargo", "MNG Kargo", "PTT Kargo", "Sürat Kargo", "DHL", "Hepsijet",
            "Trendyol Express", "Kolay Gelsin", "Sendeo", "Horoz Lojistik", "Ceva Lojistik",
        ]
        + [f"{r} {t}" for r in roots for t in ("Lojistik", "Kurye", "Nakliyat")],
        "kamu": [f"{i} Belediyesi" for i in ilceler]
        + [f"{il} Büyükşehir Belediyesi" for il in iller]
        + [f"{i} Vergi Dairesi" for i in ilceler]
        + [f"{i} Kaymakamlığı" for i in ilceler]
        + [f"{i} Nüfus Müdürlüğü" for i in ilceler]
        + [f"{il} Valiliği" for il in iller]
        + [f"{il} Tapu Müdürlüğü" for il in iller]
        + [f"{il} İl Sağlık Müdürlüğü" for il in iller]
        + [f"{il} SGK İl Müdürlüğü" for il in iller],
        "telekom": ["Türk Telekom", "Turkcell", "Vodafone", "Superonline", "TurkNet", "Millenicom",
                    "Kablonet", "D-Smart"]
        + [f"{r} {t}" for r in roots for t in ("Net", "Fiber", "GSM")],
        "sigorta": ["Anadolu Sigorta", "Allianz Sigorta", "Axa Sigorta", "Aksigorta", "Mapfre Sigorta",
                    "Sompo Sigorta", "HDI Sigorta", "Türkiye Sigorta", "Ray Sigorta", "Quick Sigorta"]
        + [f"{r} {t}" for r in roots for t in ("Sigorta", "Hayat Sigorta", "Sigorta A.Ş.")],
        "yargi": [f"{il} {n}. {c}" for il in iller for c in _COURTS for n in range(1, 7)]
        + [f"{i} İcra Dairesi" for i in ilceler]
        + [f"{il} Cumhuriyet Başsavcılığı" for il in iller]
        + [f"{il} Bölge Adliye Mahkemesi" for il in iller]
        + [f"Yargıtay {n}. {t} Dairesi" for n in range(1, 13) for t in ("Hukuk", "Ceza")]
        + [f"Danıştay {n}. Daire" for n in range(1, 16)],
        "egitim": [f"{n} {t}" for n in _SCHOOL_NAMES for t in _SCHOOL_TYPES]
        + [f"{i} Anadolu Lisesi" for i in ilceler]
        + [f"{r} Koleji" for r in roots]
        + ["Ankara Üniversitesi", "Ege Üniversitesi", "Hacettepe Üniversitesi", "Boğaziçi Üniversitesi",
           "Orta Doğu Teknik Üniversitesi", "İstanbul Teknik Üniversitesi", "Dicle Üniversitesi",
           "Karadeniz Teknik Üniversitesi", "Van Yüzüncü Yıl Üniversitesi", "Dokuz Eylül Üniversitesi",
           "Eskişehir Osmangazi Üniversitesi", "Bursa Uludağ Üniversitesi", "Marmara Üniversitesi",
           "Gazi Üniversitesi"],
        "sistem": ["MERNİS", "e-Tebligat", "e-Başvuru", "e-Nabız Mobil"],
        "market": [f"{r} {t}" for r in _SHOP_ROOTS for t in _SHOP_TYPES],
    }  # fmt: skip
    # the same places and shops under the names people use for them
    extra["market"] += [t.format(r=r) for r in pools.ROOTS for t in pools.TYPES["yeme"][-3:]]
    for kind, short in pools.SHORT.items():
        extra[kind] += short
    for kind, types in pools.TYPES.items():
        extra[kind] = [t.format(r=r) for r in pools.ROOTS for t in types]
    extra |= pools.KNOWN
    for kind, names_ in extra.items():
        ORG_BY_KIND.setdefault(kind, [])
        seen = {_org_key(n) for n in ORG_BY_KIND[kind]}
        for n in names_:
            k = _org_key(n)
            if k not in seen:
                ORG_BY_KIND[kind].append(n)
                seen.add(k)


_expand_org_pools()
