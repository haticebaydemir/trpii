"""clean.problems(): templates whose labels would contradict the guideline."""

from trpii.dataset.clean import problems


def _has(template, text):
    return any(text in p for p in problems(template))


def test_kisi_placeholder_in_street_name():
    assert _has("{KISI_1} Caddesi üzerindeki kaldırım çalışması ne zaman bitecek?", "place name")


def test_kisi_placeholder_in_bridge_name():
    assert _has("Kurye {KISI_1} Köprüsü trafiğine takıldığını söyledi.", "place name")


def test_literal_national_org():
    assert _has(
        "Dosyayı UYAP'ta sorgulayabilirsiniz, {KISI_1} Hanım takip ediyor.", "literal KURUM"
    )
    assert _has("SGK dökümünü e-Devlet'ten indirip ekledim.", "literal KURUM")
    assert _has("Yargıtay'a temyiz başvurusu yapılacak.", "literal KURUM")


def test_org_name_inside_word_is_not_flagged():
    assert not _has(
        "Ziraatçılar toplantısı yarın, sgkkk diye bağırdı, garantisi yok.", "literal KURUM"
    )


def test_clean_template_has_no_new_problems():
    tpl = "{KISI_1} bana kira payını göndermemiş, hatırlatır mısın?"
    assert not _has(tpl, "literal KURUM")
    assert not _has(tpl, "place name")


def test_labeled_literal_person_in_street_name():
    assert _has("[[KISI|kamu:Mimar Sinan]] Caddesi üzerindeki çalışma bitmedi.", "place name")


def test_labeled_literal_public_figure_is_kept():
    assert not _has("[[KISI|kamu:Barış Manço]] anma konseri biletleri tükendi.", "place name")
