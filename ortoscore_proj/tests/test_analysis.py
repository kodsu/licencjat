import json
import pytest
from ortoscore_proj.tests.helpers import cats, kinds
from ortoscore import analyze
from ortoscore_proj.ortoscore import Config

REF = "Nie wierzcież, że to klechda czy humbug."

PACZKA_1 = [
    ("Nie wierzcież, że to klechda czy humbug.", {}),
    ("Nie wierzcierz, że to klechda czy humbug.", {"spelling": 1}),
    ("Nie wierzcież, że to klehda czy humbóg.", {"spelling": 2}),
    ("Nie wierzcież ,że to klechda czxy humbug.", {"punctuation": 1, "typo": 1}),
    ("nie wierzcież że to klechda czy humbug.", {"case": 1, "punctuation": 1}),
    ("Nie wierzcież, żeto klechda czy humbug.", {"segmentation": 1}),
]


@pytest.mark.parametrize("cand,exp", PACZKA_1)
def test_paczka_1(cand, exp):
    assert cats(REF, cand) == exp


# --- segmentacja ---
@pytest.mark.parametrize("ref,cand,exp", [
    ("w ogóle", "w ogóle", {}),
    ("w ogóle", "wogóle", {"segmentation": 1}),
    ("w ogóle", "wogule", {"segmentation": 1, "spelling": 1}),
    ("niekoniecznie", "nie koniecznie", {"segmentation": 1}),
    ("nie koniecznie", "niekoniecznie", {"segmentation": 1}),
    ("na pewno", "napewno", {"segmentation": 1}),
    ("po prostu", "poprostu", {"segmentation": 1}),
    ("biało-czerwony", "biało czerwony", {"segmentation": 1}),
])
def test_segmentation(ref, cand, exp):
    assert cats(ref, cand) == exp


def test_segmentation_kinds_and_details():
    e = analyze("że to", "żeto").errors[0]
    assert e.kind.value == "seg_merged" and e.detail["ref_words"] == ["że", "to"]
    e = analyze("niekoniecznie", "nie koniecznie").errors[0]
    assert e.kind.value == "seg_split" and e.detail["cand_words"] == ["nie", "koniecznie"]


def test_segmentation_three_words():
    assert kinds("nie to nie", "nietonie") == ["seg_merged"]


def test_segmentation_inner_errors_have_spans():
    ref, cand = "w ogóle", "wogule"
    a = analyze(ref, cand)
    e = [x for x in a.errors if x.kind.value == "o_u"][0]
    assert ref[slice(*e.ref_span)] == "ó" and cand[slice(*e.cand_span)] == "u"
    assert e.ref_tokens == (0, 1)


# --- interpunkcja ---
def test_punct_missing_with_context():
    e = analyze("Tak, więc", "Tak więc").errors[0]
    assert e.kind.value == "punct_missing"
    assert (e.prev_word, e.next_word) == ("Tak", "więc")


def test_punct_extra_with_context():
    e = analyze("Tak więc", "Tak, więc").errors[0]
    assert e.kind.value == "punct_extra"
    assert (e.prev_word, e.next_word) == ("Tak", "więc")


def test_punct_substituted():
    assert kinds("Tak, więc", "Tak; więc") == ["punct_substituted"]
    assert kinds("Koniec.", "Koniec!") == ["punct_substituted"]


def test_punct_misplaced_position():
    a = analyze("Nie wierzcież, że to", "Nie wierzcież że, to")
    assert [e.kind.value for e in a.errors] == ["punct_misplaced"]
    assert abs(a.errors[0].detail["word_shift"]) == 1


def test_punct_far_away_is_missing_plus_extra():
    assert sorted(kinds("a, b c d e f g", "a b c d e f, g")) == ["punct_extra", "punct_missing"]


def test_punct_spacing_before():
    assert kinds("Tak, więc", "Tak , więc") == ["punct_misplaced"]


def test_punct_spacing_after():
    e = analyze("Tak, więc", "Tak,więc").errors[0]
    assert e.kind.value == "punct_misplaced" and e.detail["subtype"] == "spacing"


def test_punct_spacing_both_is_one_error():
    assert kinds("Tak, więc", "Tak ,więc") == ["punct_misplaced"]


def test_punct_order_swap():
    a = analyze("Powiedział: „tak”.", "Powiedział: „tak.”")
    assert [e.kind.value for e in a.errors] == ["punct_order"]


def test_punct_repeated_is_extra():
    assert kinds("Tak, więc", "Tak,, więc") == ["punct_extra"]
    assert kinds("Tak.", "Tak..") == ["punct_extra"]


def test_ellipsis_equivalence():
    assert kinds("Hm…", "Hm...") == [] and kinds("Hm...", "Hm…") == []
    assert kinds("Hm…", "Hm.") == ["punct_substituted"]


@pytest.mark.parametrize("cand", ["a – b", "a - b", "a — b"])
def test_dash_equivalence(cand):
    assert kinds("a – b", cand) == []


def test_hyphen_vs_dash_spacing():
    assert kinds("a – b", "a–b") == ["punct_misplaced"]


def test_quotes_non_strict_equal():
    assert kinds("„tak” mówi", '"tak" mówi') == []
    assert kinds("„tak” mówi", "«tak» mówi") == []


def test_quotes_strict_mismatch():
    cfg = Config(strict_quotes=True)
    assert kinds("„tak” mówi", '"tak" mówi', config=cfg) == ["punct_quote", "punct_quote"]


def test_quote_missing_and_extra():
    a = analyze("„tak” mówi", "tak” mówi")
    assert [(e.kind.value, e.detail["subtype"]) for e in a.errors] == [("punct_quote", "missing")]
    a = analyze("tak mówi", "„tak” mówi")
    assert [e.detail["subtype"] for e in a.errors] == ["extra", "extra"]


def test_quote_replaced_by_other_punct():
    a = analyze('Tak "nie"', "Tak ,nie,")
    assert all(e.kind.value == "punct_quote" for e in a.errors) and len(a.errors) == 2


def test_brackets():
    assert kinds("(tak) mówi", "tak) mówi") == ["punct_missing"]
    assert kinds("(tak)", "[tak]") == ["punct_substituted", "punct_substituted"]


def test_colon_semicolon_question_exclamation():
    assert kinds("Co? Tak!", "Co! Tak?") == ["punct_substituted"] * 2
    assert kinds("Co: tak;", "Co tak") == ["punct_missing"] * 2


# --- wyrazy ---
def test_word_missing():
    e = analyze("to jest test", "to test").errors
    assert [(x.kind.value, x.ref) for x in e] == [("word_missing", "jest")]
    assert (e[0].prev_word, e[0].next_word) == ("to", "test")


def test_word_extra():
    e = analyze("to jest test", "to jest bardzo test").errors
    assert [(x.kind.value, x.cand) for x in e] == [("word_extra", "bardzo")]


def test_word_repeated():
    assert kinds("to jest test", "to jest jest test") == ["word_repeated"]
    assert kinds("to jest test", "to to jest test") == ["word_repeated"]
    assert kinds("to jest test", "to To jest test") == ["word_repeated"]


def test_completely_different_word_is_missing_plus_extra():
    assert sorted(kinds("to jest test", "to jest dom")) == ["word_extra", "word_missing"]


def test_missing_last_and_first_word():
    assert kinds("a b c", "a b") == ["word_missing"]
    assert kinds("a b c", "b c") == ["word_missing"]
    assert kinds("a b c", "a b c d") == ["word_extra"]


# --- brzegowe ---
def test_identical_and_empty():
    assert analyze("", "").is_perfect
    assert analyze("   ", "\n").is_perfect
    assert analyze("Ala ma kota.", "Ala ma kota.").is_perfect


def test_candidate_empty():
    assert sorted(kinds("Ala ma kota.", "")) == ["punct_missing", "word_missing", "word_missing", "word_missing"]


def test_reference_empty():
    assert sorted(kinds("", "Ala.")) == ["punct_extra", "word_extra"]


def test_multiple_whitespace_ignored():
    assert kinds("Ala ma kota.", "Ala    ma \t\n kota.") == []
    assert kinds("Ala ma kota.", "   Ala ma kota.   \n") == []


def test_unicode_normalization_nfd_equals_nfc():
    import unicodedata
    nfd = unicodedata.normalize("NFD", "żółw łódź")
    assert analyze("żółw łódź", nfd).is_perfect


def test_foreign_letters_in_candidate_are_typos():
    assert kinds("kawa", "kawà") == ["typo_substitution"]


def test_errors_in_document_order():
    a = analyze("Tak, ósmy dzień. Koniec.", "Tak usmy dzien. koniec.")
    pos = [e.ref_span[0] for e in a.errors]
    assert pos == sorted(pos)


def test_to_dict_json_serialisable():
    a = analyze(REF, "nie wierzcierz że to klechda czxy humbug")
    data = json.loads(json.dumps(a.to_dict(), ensure_ascii=False))
    assert data["counts_by_category"]["spelling"] == 1
    assert {"kind", "category", "ref", "cand", "ref_span", "prev_word"} <= set(data["errors"][0])


def test_errors_of_filter():
    from ortoscore_proj.ortoscore import ErrorCategory
    a = analyze(REF, "nie wierzcież że to klechda czy humbug.")
    assert len(a.errors_of(ErrorCategory.PUNCTUATION)) == 1


def test_swapped_words_not_silently_ignored():
    assert not analyze("ala ma kota", "ma ala kota").is_perfect


def test_repeated_identical_words_alignment_stable():
    assert kinds("nie nie nie", "nie nie nie") == []
    assert kinds("nie nie nie", "nie nie") == ["word_missing"]


def test_very_different_texts_do_not_crash():
    analyze("Ala ma kota, a kot ma Alę.", "xxx yyy zzz ??? ...")


def test_word_threshold_configurable():
    strict = Config(max_word_edit_ratio=0.1)
    assert sorted(kinds("klechda", "klchda", config=strict)) == ["word_extra", "word_missing"]
    assert kinds("klechda", "klchda") == ["typo_omission"]


def test_duplicated_word_is_not_explained_as_split():
    assert kinds("rzeka ogród", "rzeka rzeka ogród") == ["word_repeated"]
    assert kinds("dom kot", "dom dom kot") == ["word_repeated"]
