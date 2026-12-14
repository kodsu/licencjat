"""Dopasowanie sekwencji tokenów wzorca i kandydata (programowanie dynamiczne)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from .config import Config
from .tokenizer import Token
from .words import word_sub_cost


@dataclass(frozen=True)
class AlignOp:
    kind: str                 # pair | missing | extra | merge | split | swap
    ref: Tuple[int, int]      # [start, end) indeksów tokenów wzorca
    cand: Tuple[int, int]     # [start, end) indeksów tokenów kandydata


def _spacing_differs(r: Token, c: Token) -> bool:
    return (r.space_before, r.space_after) != (c.space_before, c.space_after)


def _identical(r: Token, c: Token) -> bool:
    if r.kind != c.kind:
        return False
    if r.is_word:
        return r.text == c.text
    return r.norm == c.norm and not _spacing_differs(r, c)


def align(ref: Sequence[Token], cand: Sequence[Token], cfg: Config) -> List[AlignOp]:
    n, m = len(ref), len(cand)
    p = 0
    while p < n and p < m and _identical(ref[p], cand[p]):
        p += 1
    s = 0
    while s < n - p and s < m - p and _identical(ref[n - 1 - s], cand[m - 1 - s]):
        s += 1
    ops = [AlignOp("pair", (k, k + 1), (k, k + 1)) for k in range(p)]
    ops += _dp(ref[p:n - s], cand[p:m - s], cfg, p, p)
    ops += [AlignOp("pair", (n - s + k, n - s + k + 1), (m - s + k, m - s + k + 1)) for k in range(s)]
    return ops


def _dp(R: Sequence[Token], C: Sequence[Token], cfg: Config, ro: int, co: int) -> List[AlignOp]:
    n, m = len(R), len(C)
    if n == 0 and m == 0:
        return []
    W = cfg.band + abs(n - m)
    cost: List[Dict[int, int]] = [dict() for _ in range(n + 1)]
    back: List[Dict[int, Tuple[int, int, str]]] = [dict() for _ in range(n + 1)]
    cost[0][0] = 0

    def relax(i: int, j: int, c: int, pi: int, pj: int, kind: str) -> None:
        if abs(i - j) > W:
            return
        d = cost[i]
        if j not in d or c < d[j]:
            d[j] = c
            back[i][j] = (pi, pj, kind)

    for i in range(n + 1):
        row = cost[i]
        for j in range(max(0, i - W), min(m, i + W) + 1):
            if j not in row:
                continue
            base = row[j]
            r = R[i] if i < n else None
            c = C[j] if j < m else None
            if r is not None and c is not None:
                if r.is_word and c.is_word:
                    sc = word_sub_cost(r.text, c.text, cfg)
                    if sc is not None:
                        relax(i + 1, j + 1, base + sc, i, j, "pair")
                elif not r.is_word and not c.is_word:
                    if r.norm == c.norm:
                        sc = 2 if _spacing_differs(r, c) else 0
                    else:
                        sc = cfg.punct_sub_cost
                    relax(i + 1, j + 1, base + sc, i, j, "pair")
            if r is not None:
                relax(i + 1, j, base + (cfg.word_gap_cost if r.is_word else cfg.punct_gap_cost),
                      i, j, "missing")
            if c is not None:
                relax(i, j + 1, base + (cfg.word_gap_cost if c.is_word else cfg.punct_gap_cost),
                      i, j, "extra")
            # sklejenie: k słów wzorca -> 1 słowo kandydata
            if r is not None and c is not None and r.is_word and c.is_word:
                for k in range(2, cfg.max_merge + 1):
                    if i + k > n or not R[i + k - 1].is_word:
                        break
                    concat = "".join(t.text for t in R[i:i + k])
                    sc = word_sub_cost(concat, c.text, cfg, segment=True)
                    if sc is not None:
                        relax(i + k, j + 1, base + cfg.merge_cost * (k - 1) + sc, i, j, "merge")
                # rozdzielenie: 1 słowo wzorca -> k słów kandydata
                for k in range(2, cfg.max_merge + 1):
                    if j + k > m or not C[j + k - 1].is_word:
                        break
                    concat = "".join(t.text for t in C[j:j + k])
                    sc = word_sub_cost(r.text, concat, cfg, segment=True)
                    if sc is not None:
                        relax(i + 1, j + k, base + cfg.merge_cost * (k - 1) + sc, i, j, "split")
            # zamiana kolejności dwóch znaków interpunkcyjnych
            if (i + 1 < n and j + 1 < m and not R[i].is_word and not R[i + 1].is_word
                    and not C[j].is_word and not C[j + 1].is_word
                    and R[i].norm == C[j + 1].norm and R[i + 1].norm == C[j].norm
                    and R[i].norm != R[i + 1].norm):
                relax(i + 2, j + 2, base + cfg.punct_swap_cost, i, j, "swap")

    ops: List[AlignOp] = []
    ci, cj = n, m
    while (ci, cj) != (0, 0):
        pi, pj, kind = back[ci][cj]
        ops.append(AlignOp(kind, (ro + pi, ro + ci), (co + pj, co + cj)))
        ci, cj = pi, pj
    ops.reverse()
    return ops
