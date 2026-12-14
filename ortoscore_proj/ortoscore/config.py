from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Parametry analizy (wszystkie koszty są względne, skala: słowo brakujące = 100)."""

    strict_quotes: bool = False      # True: różne rodzaje cudzysłowów = błąd PUNCT_QUOTE
    strict_dashes: bool = False      # True: '-', '–', '—' (myślnik) rozróżniane
    max_word_edit_ratio: float = 0.5  # powyżej tego słowa NIE są uznawane za wariant tego samego wyrazu
    max_segment_edit_ratio: float = 0.25  # tolerancja literówek wewnątrz sklejonych/rozdzielonych słów
    max_merge: int = 4               # maks. liczba słów sklejanych / rozdzielanych naraz
    misplace_window: int = 2         # maks. odległość (w słowach) brak+nadmiar znaku => „złe miejsce"
    band: int = 200                  # maks. przesunięcie tokenów przy dopasowaniu (wydajność)
    word_gap_cost: int = 100
    punct_gap_cost: int = 60
    punct_sub_cost: int = 50
    punct_swap_cost: int = 50
    merge_cost: int = 40
