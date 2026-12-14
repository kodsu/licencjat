import pytest
from ortoscore_proj.ortoscore import tokenize


def texts(s, **kw):
    return [t.text for t in tokenize(s, **kw)]


def test_basic():
    assert texts("Nie wierzcież, że to.") == ["Nie", "wierzcież", ",", "że", "to", "."]


def test_whitespace_only_flags():
    a = tokenize("a  \t\n b")
    assert [t.text for t in a] == ["a", "b"] and a[1].space_before and a[0].space_after


def test_leading_trailing_whitespace_ignored():
    t = tokenize("   a b  ")
    assert not t[0].space_before and not t[-1].space_after


def test_empty_and_whitespace():
    assert tokenize("") == [] and tokenize(" \n\t ") == []


def test_hyphen_inside_word():
    assert texts("biało-czerwony") == ["biało-czerwony"]


def test_standalone_hyphen_is_dash():
    t = tokenize("a - b")
    assert t[1].punct_class == "dash"


@pytest.mark.parametrize("d", ["–", "—", "-"])
def test_dash_variants_normalised(d):
    assert tokenize(f"a {d} b")[1].norm == "–"


def test_dash_strict():
    assert tokenize("a — b", strict_dashes=True)[1].norm == "—"


def test_ellipsis_variants():
    assert tokenize("a...")[1].norm == "…" and tokenize("a…")[1].norm == "…"
    assert texts("a....") == ["a", "...."]


def test_two_dots_are_two_periods():
    assert texts("a..") == ["a", ".", "."]


@pytest.mark.parametrize("q", ['"', "„", "”", "«", "»", "“"])
def test_quotes_normalised(q):
    assert tokenize(f"{q}a")[0].norm == '"'


def test_quotes_strict():
    assert tokenize("„a”", strict_quotes=True)[0].norm == "„"


def test_apostrophe_inside_word_kept():
    assert texts("don't") == ["don't"]


def test_numbers_are_words():
    assert texts("rok 2020.") == ["rok", "2020", "."]


def test_unknown_symbols_are_punct():
    t = tokenize("a @ b")
    assert t[1].punct_class == "other"


def test_offsets():
    s = "ab, cd"
    for t in tokenize(s):
        assert s[t.start:t.end] == t.text


def test_multiple_punct_tokens():
    assert texts("Co?!") == ["Co", "?", "!"]
    assert texts("(tak)") == ["(", "tak", ")"]
