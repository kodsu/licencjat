import random
import time
import pytest
from ortoscore import analyze
from ortoscore_proj.ortoscore import Config, ErrorKind as K

VOCAB = ["ala", "ma", "kota", "żółw", "łódź", "dźwięk", "drzewo", "chleb", "humbug", "się",
         "wierzcież", "klechda", "przepraszam", "niekoniecznie", "w", "ogóle", "że", "to"]
PUNCT = [",", ".", ";", ":", "!", "?", "…"]


def make_text(rng, n):
    out = []
    for _ in range(n):
        w = rng.choice(VOCAB)
        if rng.random() < 0.2:
            w += rng.choice(PUNCT)
        out.append(w)
    return " ".join(out)


@pytest.mark.parametrize("seed", range(15))
def test_identity_is_perfect(seed):
    t = make_text(random.Random(seed), 40)
    assert analyze(t, t).is_perfect


@pytest.mark.parametrize("seed", range(15))
def test_whitespace_perturbation_between_words_is_free(seed):
    rng = random.Random(seed)
    t = make_text(rng, 40)
    # tylko spacje między tokenami, które i tak były oddzielone spacją
    p = "".join((rng.choice([" ", "  ", "\t", " \n "]) if ch == " " else ch) for ch in t)
    assert analyze(t, p).is_perfect


@pytest.mark.parametrize("seed", range(10))
def test_single_char_deletion_gives_one_error(seed):
    rng = random.Random(seed)
    words = [w for w in VOCAB if len(w) >= 4 and not any(c in w for c in "żółćńśźąęhc") ]
    w = rng.choice(words)
    k = rng.randrange(len(w))
    cand = w[:k] + w[k + 1:]
    a = analyze(w, cand)
    assert [e.kind for e in a.errors] == [K.TYPO_OMISSION]


@pytest.mark.parametrize("seed", range(10))
def test_dropping_a_comma_gives_one_punct_error(seed):
    rng = random.Random(seed)
    words = [rng.choice(["ala", "ma", "kota", "chleb", "dom"]) for _ in range(10)]
    pos = rng.randrange(1, 9)
    ref = " ".join(words[:pos]) + ", " + " ".join(words[pos:]) + "."
    cand = ref.replace(", ", " ", 1)
    a = analyze(ref, cand)
    assert [e.kind for e in a.errors] == [K.PUNCT_MISSING]


def test_long_text_with_known_injections():
    rng = random.Random(7)
    words = [rng.choice(["dom", "kot", "las", "rzeka", "mama", "tata", "ogród", "okno",
                         "stół", "krzesło", "lampa", "książka"]) for _ in range(600)]
    ref = " ".join(words)
    cand_words = list(words)
    # 5 wstrzyknięć w odległych miejscach: 2x rz->ż / ó->u, brak słowa, powtórzenie, literówka
    cand_words[50] = "żeka" if cand_words[50] == "rzeka" else cand_words[50] + "x"
    cand_words[150] = "ogrud" if cand_words[150] == "ogród" else cand_words[150] + "y"
    del cand_words[300]
    cand_words.insert(450, cand_words[449])
    cand = " ".join(cand_words)
    t = time.time()
    a = analyze(ref, cand)
    assert time.time() - t < 10
    assert len(a.errors) == 4, [(e.kind.value, e.ref, e.cand) for e in a.errors]
    assert sum(e.kind is K.WORD_MISSING for e in a.errors) == 1
    assert sum(e.kind is K.WORD_REPEATED for e in a.errors) == 1


def test_large_identical_text_fast():
    t = " ".join(["Ala ma kota,"] * 5000)
    s = time.time()
    assert analyze(t, t).is_perfect
    assert time.time() - s < 5


def test_band_limits_dont_break_small_inputs():
    assert analyze("a b c", "a b c", Config(band=0)).is_perfect
    assert [e.kind for e in analyze("a b c", "a c", Config(band=0)).errors] == [K.WORD_MISSING]


def test_weird_input_does_not_crash():
    for s in ["", "...", "?!?!", "-", "- -", "„", "a-", "-a", "a--b", "’s", "\u200b", "😀 ok", "a\u0301"]:
        analyze(s, "ala ma kota")
        analyze("ala ma kota", s)
        analyze(s, s)
