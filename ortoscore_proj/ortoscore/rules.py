"""Tabela rozpoznawanych błędów ortograficznych (symetryczne pary fragmentów)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from .errors import ErrorKind as K


@dataclass(frozen=True)
class Rule:
    kind: K
    ref: str    # fragment wzorca
    cand: str   # fragment kandydata
    cost: int


RULE_COST = 30
DRZ_COST = 25  # drz->dż ma pierwszeństwo przed d + rz->ż

_GROUPS = [
    (K.RZ_Z, [("rz", "ż")], RULE_COST),
    (K.CH_H, [("ch", "h")], RULE_COST),
    (K.O_U, [("ó", "u")], RULE_COST),
    (K.NASAL, [("ę", "e"), ("ę", "em"), ("ę", "en"), ("ę", "ą"),
               ("ą", "oł"), ("ą", "a"), ("ą", "om"), ("ą", "on"), ("ą", "o")], RULE_COST),
    # dź/dzi jest pokryte przez ź/zi
    (K.SOFTENING, [("ć", "ci"), ("ń", "ni"), ("ś", "si"), ("ź", "zi")], RULE_COST),
    (K.DRZ_DZ, [("drz", "dż"), ("drz", "dsz")], DRZ_COST),
    (K.DIACRITIC, [("ć", "c"), ("ł", "l"), ("ń", "n"), ("ó", "o"),
                   ("ś", "s"), ("ź", "z"), ("ż", "z")], RULE_COST),
]


def _build() -> Dict[str, List[Rule]]:
    table: Dict[str, List[Rule]] = {}
    for kind, pairs, cost in _GROUPS:
        for a, b in pairs:
            for x, y in ((a, b), (b, a)):
                table.setdefault(x, []).append(Rule(kind, x, y, cost))
    return table


RULES_BY_REF: Dict[str, List[Rule]] = _build()
MAX_RULE_LEN = max(len(k) for k in RULES_BY_REF)
