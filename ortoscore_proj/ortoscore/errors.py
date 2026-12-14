"""Model pojedynczego błędu (rekord błędu)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional, Tuple

Span = Tuple[int, int]  # [start, end) w znormalizowanym (NFC) tekście


class ErrorCategory(str, Enum):
    SPELLING = "spelling"            # rozpoznane błędy ortograficzne (A)
    TYPO = "typo"                    # inne literówki (B)
    PUNCTUATION = "punctuation"
    SEGMENTATION = "segmentation"
    CASE = "case"
    WORD = "word"                    # pominięcie / dodanie / powtórzenie wyrazu


class ErrorKind(str, Enum):
    # --- SPELLING ---
    RZ_Z = "rz_z"
    CH_H = "ch_h"
    O_U = "o_u"
    NASAL = "nasal"
    SOFTENING = "softening"
    DRZ_DZ = "drz_dz"
    DIACRITIC = "diacritic"
    # --- TYPO ---
    TYPO_OMISSION = "typo_omission"
    TYPO_INSERTION = "typo_insertion"
    TYPO_SUBSTITUTION = "typo_substitution"
    TYPO_TRANSPOSITION = "typo_transposition"
    # --- PUNCTUATION ---
    PUNCT_MISSING = "punct_missing"
    PUNCT_EXTRA = "punct_extra"
    PUNCT_SUBSTITUTED = "punct_substituted"
    PUNCT_MISPLACED = "punct_misplaced"
    PUNCT_ORDER = "punct_order"
    PUNCT_QUOTE = "punct_quote"
    # --- SEGMENTATION ---
    SEG_MERGED = "seg_merged"
    SEG_SPLIT = "seg_split"
    SEG_HYPHEN = "seg_hyphen"
    # --- CASE ---
    CASE_MISSING_CAPITAL = "case_missing_capital"
    CASE_SPURIOUS_CAPITAL = "case_spurious_capital"
    # --- WORD ---
    WORD_MISSING = "word_missing"
    WORD_EXTRA = "word_extra"
    WORD_REPEATED = "word_repeated"

    @property
    def category(self) -> ErrorCategory:
        return _CATEGORY[self]


_PREFIX = {
    "TYPO_": ErrorCategory.TYPO,
    "PUNCT_": ErrorCategory.PUNCTUATION,
    "SEG_": ErrorCategory.SEGMENTATION,
    "CASE_": ErrorCategory.CASE,
    "WORD_": ErrorCategory.WORD,
}
_CATEGORY: Dict[ErrorKind, ErrorCategory] = {}
for _k in ErrorKind:
    _CATEGORY[_k] = next(
        (c for p, c in _PREFIX.items() if _k.name.startswith(p)), ErrorCategory.SPELLING
    )


@dataclass(frozen=True)
class Error:
    """Jeden zaobserwowany błąd.

    ref / cand        – forma wzorcowa / kandydata (słowo, znak lub słowa połączone spacją)
    ref_span/cand_span – zakresy znaków [start, end) w tekstach (po NFC); zakres pusty (p, p)
                        oznacza miejsce, w którym czegoś brakuje / coś dodano
    ref_tokens/cand_tokens – indeksy tokenów biorących udział w błędzie
    prev_word/next_word – sąsiednie słowa WZORCA wokół miejsca błędu (kontekst pary
                        sąsiednich słów, np. dla interpunkcji)
    detail            – dane specyficzne dla typu (reguła, pozycja w słowie, ...)
    """

    kind: ErrorKind
    ref: Optional[str]
    cand: Optional[str]
    ref_span: Optional[Span] = None
    cand_span: Optional[Span] = None
    ref_tokens: Tuple[int, ...] = ()
    cand_tokens: Tuple[int, ...] = ()
    prev_word: Optional[str] = None
    next_word: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict)

    @property
    def category(self) -> ErrorCategory:
        return self.kind.category

    @property
    def word_key(self) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
        """Identyfikuje „słowo", w którym wystąpił błąd (do grupowania literówek)."""
        return (self.ref_tokens, self.cand_tokens)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind.value,
            "category": self.category.value,
            "ref": self.ref,
            "cand": self.cand,
            "ref_span": list(self.ref_span) if self.ref_span else None,
            "cand_span": list(self.cand_span) if self.cand_span else None,
            "ref_tokens": list(self.ref_tokens),
            "cand_tokens": list(self.cand_tokens),
            "prev_word": self.prev_word,
            "next_word": self.next_word,
            "detail": dict(self.detail),
        }
