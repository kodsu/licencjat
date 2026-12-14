import pytest
from ortoscore_proj.tests.helpers import cats, kinds
from ortoscore import analyze
from ortoscore_proj.ortoscore import ErrorKind as K

SPELLING = [
    ("wierzcież", "wierzcierz", "rz_z"), ("rzeka", "żeka", "rz_z"),
    ("żaba", "rzaba", "rz_z"),
    ("chleb", "hleb", "ch_h"), ("hak", "chak", "ch_h"),
    ("humbug", "humbóg", "o_u"), ("ósmy", "usmy", "o_u"), ("kura", "kura", None),
    ("się", "sie", "nasal"), ("się", "siem", "nasal"), ("się", "sien", "nasal"),
    ("ręka", "rąka", "nasal"), ("mają", "majoł", "nasal"), ("mają", "maja", "nasal"),
    ("mają", "majom", "nasal"), ("mają", "majon", "nasal"), ("mają", "majo", "nasal"),
    ("ćma", "cima", "softening"), ("śnieg", "sinieg", "softening"),
    ("koń", "konia", None), ("ziarno", "źarno", None),
    ("źle", "zile", "softening"), ("dźwięk", "dziwięk", "softening"),
    ("drzewo", "dżewo", "drz_dz"), ("drzwi", "dszwi", "drz_dz"),
    ("ćma", "cma", "diacritic"), ("łąka", "ląka", "diacritic"),
    ("koń", "kon", "diacritic"), ("góra", "gora", "diacritic"),
    ("śnieg", "snieg", "diacritic"), ("źle", "zle", "diacritic"),
    ("żaba", "zaba", "diacritic"),
]


@pytest.mark.parametrize("ref,cand,kind", [x for x in SPELLING if x[2]])
def test_single_spelling_rule(ref, cand, kind):
    a = analyze(ref, cand)
    assert [e.kind.value for e in a.errors] == [kind], a.errors


def test_drz_is_not_reported_as_rz():
    assert kinds("drzewo", "dżewo") == ["drz_dz"]


@pytest.mark.parametrize("ref,cand,exp", [
    ("żółw", "żółw", {}),
    ("żółw", "rzółw", {"spelling": 1}),
    ("żółw", "rzółf", {"spelling": 1, "typo": 1}),
    ("żółw", "rzułf", {"spelling": 2, "typo": 1}),
    ("łódź", "lodz", {"spelling": 3}),
    ("przepraszam", "przerpaszam", {"typo": 1}),
    ("przepraszam", "przerpasam", {"typo": 2}),
    ("kładłbym", "kladlbym", {"spelling": 2}),   # dwa ł->l = 2 błędy (nie 1)
])
def test_user_examples_words(ref, cand, exp):
    assert cats(ref, cand) == exp


@pytest.mark.parametrize("ref,cand,kind", [
    ("kot", "ko", "typo_omission"), ("kot", "kott", "typo_insertion"),
    ("kot", "kit", "typo_substitution"), ("kot", "kto", "typo_transposition"),
    ("kot", "okt", "typo_transposition"), ("kot", "kota", "typo_insertion"),
    ("pies", "pes", "typo_omission"),
])
def test_typo_kinds(ref, cand, kind):
    assert kinds(ref, cand) == [kind]


def test_doubled_letter_flag():
    e = analyze("kot", "kott").errors[0]
    assert e.detail["doubled"] is True


def test_typo_detail_and_span():
    s = "Nie wierzcież"
    e = analyze(s, "Nie wierzcierz").errors[0]
    assert (e.ref, e.cand) == ("wierzcież", "wierzcierz")
    assert s[slice(*e.ref_span)] == "ż"
    assert "Nie wierzcierz"[slice(*e.cand_span)] == "rz"
    assert e.detail["rule"] == "ż→rz"


def test_spans_in_context():
    ref, cand = "a ósmy dzień", "a usmy dzień"
    e = analyze(ref, cand).errors[0]
    assert ref[slice(*e.ref_span)] == "ó" and cand[slice(*e.cand_span)] == "u"


# --- wielkość liter ---
def test_case_missing_capital():
    a = analyze("Polska", "polska")
    assert [e.kind for e in a.errors] == [K.CASE_MISSING_CAPITAL]


def test_case_spurious_capital():
    assert kinds("polska", "Polska") == ["case_spurious_capital"]


def test_case_all_caps_is_one_error():
    assert kinds("nie", "NIE") == ["case_spurious_capital"]
    assert kinds("Nie", "NIE") == ["case_spurious_capital"]
    assert kinds("NIE", "nie") == ["case_missing_capital"]


def test_case_plus_spelling_separate():
    assert cats("Żółw", "zolw") == {"spelling": 3, "case": 1}
    assert cats("Żółw", "Żółw") == {}


def test_case_rule_fragment():
    assert cats("Rzeka", "żeka") == {"spelling": 1, "case": 1}


def test_case_positions_detail():
    e = analyze("Nie", "NIE").errors[0]
    assert e.detail["positions"] == [1, 2]


# --- łączniki ---
def test_hyphen_missing():
    assert kinds("biało-czerwony", "białoczerwony") == ["seg_hyphen"]


def test_hyphen_extra():
    assert kinds("białoczerwony", "biało-czerwony") == ["seg_hyphen"]


def test_hyphen_with_spelling_error():
    assert cats("biało-czerwony", "białoczerwoni") == {"segmentation": 1, "typo": 1}


def test_non_letter_substitution_in_digits():
    assert kinds("2020", "2021") == ["typo_substitution"]
