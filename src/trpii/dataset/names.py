"""Name pools for synthetic data. Deliberately broad: common, old-fashioned, rare,
Kurdish-, Arabic-, Laz/Circassian-origin and foreign names, plus surnames that are
also common nouns (Umut, Deniz, Ocak, Bayram) to make detection harder."""

MALE = [
    # common
    "Ahmet", "Mehmet", "Mustafa", "Ali", "Hüseyin", "Hasan", "İbrahim", "İsmail", "Osman", "Yusuf",
    "Murat", "Ömer", "Ramazan", "Halil", "Süleyman", "Abdullah", "Mahmut", "Recep", "Salih", "Kemal",
    "Emre", "Burak", "Serkan", "Volkan", "Onur", "Tolga", "Cem", "Can", "Kerem", "Mert",
    "Eren", "Yiğit", "Berk", "Kaan", "Alperen", "Furkan", "Enes", "Oğuzhan", "Batuhan", "Emirhan",
    # old-fashioned / rare
    "Şükrü", "Remzi", "Feridun", "Tevfik", "Hikmet", "Selahattin", "Rıfat", "Cevdet", "Necati", "Nevzat",
    "Muzaffer", "Rüştü", "Fikret", "Şevket", "Nusret", "Kâzım", "Haydar", "Dursun", "Bekir", "Abdülkadir",
    # Kurdish-origin
    "Rojhat", "Şiyar", "Rênas", "Serhat", "Welat", "Azad", "Berzan", "Diyar", "Hejar", "Zana",
    "Rêber", "Zinar", "Ciwan", "Agirî", "Bawer", "Dîyar", "Şêrzad", "Kawa", "Rûbar", "Bêwar",
    # Arabic-origin / religious
    "Abdurrahman", "Ubeydullah", "Muhammed", "Muhammed Emin", "Enver", "Hamza", "Bilal", "Talha", "Zübeyir",
    # Laz / Circassian / regional
    "Temel", "Dursun Ali", "Murtaz", "Aslan", "Tamer", "Aydın", "Şenol",
    # foreign
    "John", "Daniel", "Ahmad", "Ivan", "Giorgi", "Omar", "Khalid", "Thomas",
]  # fmt: skip

FEMALE = [
    # common
    "Ayşe", "Fatma", "Emine", "Hatice", "Zeynep", "Elif", "Meryem", "Şerife", "Zehra", "Sultan",
    "Hanife", "Merve", "Esra", "Büşra", "Kübra", "Özlem", "Sevgi", "Yasemin", "Gamze", "Tuğba",
    "Ebru", "Derya", "Seda", "Gizem", "İrem", "Buse", "Ecrin", "Zümra", "Asel", "Elifnur",
    # old-fashioned / rare
    "Gülizar", "Hayriye", "Cemile", "Saadet", "Ruhsar", "Müzeyyen", "Dürdane", "Behiye", "Nurhan", "Hacer",
    "Naciye", "Münevver", "Feride", "Şükriye", "Nebahat", "Saniye", "Pakize", "Hürmüz", "Nazlıcan", "Gülsüm",
    # Kurdish-origin
    "Berfin", "Rojda", "Delal", "Zelal", "Helin", "Dilan", "Rojin", "Berivan", "Hêvî", "Nazê", "Ruken",
    "Hêlîn", "Rojîn", "Zîlan", "Jîyan", "Bêrîvan", "Şîlan", "Nûjiyan", "Dîlan", "Gulîstan", "Jînda",
    # Arabic-origin / religious
    "Rukiye", "Hüsna", "Sümeyye", "Şeyma", "Rabia", "Hümeyra", "Esma", "Zübeyde", "Havva",
    # foreign
    "Maria", "Olga", "Svetlana", "Anna", "Natalia", "Fatima", "Layla", "Elena",
]  # fmt: skip

UNISEX = ["Deniz", "Umut", "Ilgın", "Ege", "Toprak", "Evren", "Derin", "Bora", "Nehir", "Çağrı",
          "Barış", "Doğa", "Kumsal", "Yağmur", "Özgür", "Aras", "İlke"]  # fmt: skip

SURNAMES = [
    "Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Yıldırım", "Öztürk", "Aydın", "Özdemir",
    "Arslan", "Doğan", "Kılıç", "Aslan", "Çetin", "Kara", "Koç", "Kurt", "Özkan", "Şimşek",
    "Polat", "Özcan", "Korkmaz", "Çakır", "Erdoğan", "Yavuz", "Can", "Acar", "Şen", "Aktaş",
    "Güler", "Yalçın", "Güneş", "Bozkurt", "Bulut", "Keskin", "Ünal", "Turan", "Gül", "Özer",
    "Işık", "Kaplan", "Avcı", "Sarı", "Tekin", "Taş", "Köse", "Yüksel", "Ateş", "Aksoy",
    "Tunç", "Baydar", "Karakaş", "Eryılmaz", "Gündoğdu", "Karagöz", "Sarıkaya", "Ekinci", "Akgül", "Altıntaş",
    "Uysal", "Erdem", "Gök", "Kahraman", "Ertürk", "Oğuz", "Bilgin", "Durmaz", "Sevim", "Akbulut",
    "Zengin", "Çiçek", "Umut", "Deniz", "Toprak", "Ocak", "Bayram", "Temel", "Barış",
    "Karadeniz", "Akdeniz", "Kocaman", "Uçar", "Börekçi", "Kavukçu", "Demirci", "Kalaycı", "Bakırcı", "Terzi",
    "Hacıoğlu", "Kocabaş", "Topal", "Çolak", "Kör", "Uzun", "Kısa", "Esmer", "Ak", "Al",
    "Kurtuluş", "Savaş", "Zafer", "Sönmez", "Tümer", "Bayraktar", "Sancak", "Tepe", "Dağ", "Ova",
    "Ekici", "Biçer", "Orak", "Saban", "Çoban", "Çiftçi", "Bahçıvan", "Balcı", "Arıcı", "Sütçü",
    "Akın", "Alkan", "Ayhan", "Başaran", "Coşkun", "Duman", "Ercan", "Gürbüz", "İnce", "Kartal",
    "Mutlu", "Nas", "Onat", "Pekmez", "Soylu", "Tatlı", "Ulusoy", "Vural", "Yaman", "Zorlu",
    "Ezer", "Bingöl", "Tunceli", "Botan", "Zagros", "Haddad", "Ivanova", "Smith", "Müller", "Petrov",
]  # fmt: skip

# Hitap words that imply gender when they follow a name in a template.
MALE_HITAP = (
    "bey",
    "beyin",
    "beye",
    "beyi",
    "beyden",
    "beyle",
    "amca",
    "abi",
    "ağabey",
    "efendi",
    "hoca",
)
FEMALE_HITAP = (
    "hanım",
    "hanımın",
    "hanıma",
    "hanımı",
    "hanımdan",
    "hanımla",
    "teyze",
    "abla",
    "hanımefendi",
)

# Kinship words that imply gender when they come right BEFORE a name ("babam Ali").
MALE_PRE = (
    "babam",
    "babası",
    "oğlum",
    "oğlu",
    "abim",
    "dedem",
    "amcam",
    "dayım",
    "kocam",
    "eniştem",
)
FEMALE_PRE = (
    "annem",
    "annesi",
    "kızım",
    "kızı",
    "ablam",
    "ninem",
    "babaannem",
    "anneannem",
    "teyzem",
    "halam",
    "karım",
    "yengem",
)
