import json
import pytest
from ortoscore_proj.ortoscore import ErrorCategory as C, ErrorKind as K, ScoringConfig, evaluate

REF = "Nie wierzcież, że to klechda czy humbug."


def test_perfect():
    s = evaluate(REF, REF)
    assert (s.total_errors, s.weighted_errors, s.error_rate, s.score) == (0, 0, 0, 1.0)
    assert s.ref_units == 9


def test_a_and_b_split():
    s = evaluate("żółw", "rzułf")
    assert (s.spelling_errors, s.typo_count, s.total_errors) == (2, 1, 3)


def test_typo_word_vs_edit_counting():
    word = evaluate("przepraszam", "przerpasam")
    edit = evaluate("przepraszam", "przerpasam", scoring=ScoringConfig(typo_counting="edit"))
    assert word.typo_count == 1 and edit.typo_count == 2


def test_typo_word_counting_two_words():
    s = evaluate("kot pies", "kto pes")
    assert s.typo_count == 2


def test_typo_word_counting_merged_segment_inner_typos_one_word():
    s = evaluate("w ogóle", "wogule")
    assert s.counts == {"segmentation": 1, "spelling": 1}


def test_weights_2a_plus_b():
    sc = ScoringConfig(weights={**{c: 1.0 for c in C}, C.SPELLING: 2.0})
    s = evaluate("żółw", "rzułf", scoring=sc)
    assert s.weighted_errors == 5.0  # 2*2 + 1


def test_kind_weight_overrides_category():
    sc = ScoringConfig(kind_weights={K.DIACRITIC: 0.5})
    s = evaluate("łódź", "lodz", scoring=sc)
    assert s.weighted_errors == 1.5 and s.total_errors == 3


def test_error_rate_and_score():
    s = evaluate(REF, "Nie wierzcierz, że to klehda czy humbug.")
    assert s.weighted_errors == 2 and s.error_rate == pytest.approx(2 / 9)
    assert s.score == pytest.approx(1 - 2 / 9)


def test_score_clamped_to_zero():
    s = evaluate("a", "x y z q w e r t y u i o p")
    assert s.score == 0.0 and s.error_rate > 1


def test_empty_reference_no_division_by_zero():
    s = evaluate("", "ala")
    assert s.ref_units == 0 and s.score == 0.0


def test_invalid_typo_counting():
    with pytest.raises(ValueError):
        evaluate("a", "b", scoring=ScoringConfig(typo_counting="x"))


def test_to_dict_json():
    s = evaluate(REF, "nie wierzcież że to klechda czy humbug.")
    d = json.loads(json.dumps(s.to_dict(), ensure_ascii=False))
    assert d["counts"] == {"case": 1, "punctuation": 1} and d["total_errors"] == 2


def test_category_weights_apply_to_all_categories():
    sc = ScoringConfig(weights={c: 0.0 for c in C})
    assert evaluate(REF, "nie wierzcież że to", scoring=sc).weighted_errors == 0
