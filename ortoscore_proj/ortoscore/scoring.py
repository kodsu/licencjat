"""Zamiana listy błędów na liczby i ocenę końcową."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional

from .analyze import Analysis, analyze
from .config import Config
from .errors import ErrorCategory, ErrorKind


def _default_weights() -> Dict[ErrorCategory, float]:
    return {c: 1.0 for c in ErrorCategory}


@dataclass(frozen=True)
class ScoringConfig:
    """weights       – waga kategorii (np. {SPELLING: 2.0} => 2*A + B)
    kind_weights  – wagi nadpisujące wagę kategorii dla konkretnych typów błędów
    typo_counting – "word": literówki liczone jako liczba SŁÓW z literówką (B);
                    "edit": każda operacja edycyjna osobno
    """

    weights: Mapping[ErrorCategory, float] = field(default_factory=_default_weights)
    kind_weights: Mapping[ErrorKind, float] = field(default_factory=dict)
    typo_counting: str = "word"

    def weight(self, kind: ErrorKind) -> float:
        if kind in self.kind_weights:
            return self.kind_weights[kind]
        return self.weights.get(kind.category, 1.0)


@dataclass
class Score:
    analysis: Analysis
    counts: Dict[str, int]        # jednostki policzone per kategoria (literówki wg typo_counting)
    spelling_errors: int          # A
    typo_count: int               # B
    total_errors: int             # suma counts
    weighted_errors: float
    ref_units: int                # liczba tokenów (słowa + znaki) wzorca
    error_rate: float             # weighted_errors / max(1, ref_units)
    score: float                  # 1 - error_rate, obcięte do [0, 1]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "counts": self.counts, "spelling_errors": self.spelling_errors,
            "typo_count": self.typo_count, "total_errors": self.total_errors,
            "weighted_errors": self.weighted_errors, "ref_units": self.ref_units,
            "error_rate": self.error_rate, "score": self.score,
            "analysis": self.analysis.to_dict(),
        }


def score_analysis(a: Analysis, sc: Optional[ScoringConfig] = None) -> Score:
    sc = sc or ScoringConfig()
    if sc.typo_counting not in ("word", "edit"):
        raise ValueError("typo_counting must be 'word' or 'edit'")
    counts: Dict[str, int] = {}
    weighted = 0.0
    typo_words = {}
    for e in a.errors:
        cat = e.category
        if cat is ErrorCategory.TYPO and sc.typo_counting == "word":
            typo_words[e.word_key] = e
            continue
        counts[cat.value] = counts.get(cat.value, 0) + 1
        weighted += sc.weight(e.kind)
    if typo_words:
        counts[ErrorCategory.TYPO.value] = len(typo_words)
        weighted += len(typo_words) * sc.weights.get(ErrorCategory.TYPO, 1.0)
    total = sum(counts.values())
    units = len(a.ref_tokens)
    rate = weighted / max(1, units)
    return Score(a, counts, counts.get("spelling", 0), counts.get("typo", 0), total,
                 weighted, units, rate, max(0.0, min(1.0, 1.0 - rate)))


def evaluate(reference: str, candidate: str, config: Optional[Config] = None,
             scoring: Optional[ScoringConfig] = None) -> Score:
    return score_analysis(analyze(reference, candidate, config), scoring)
