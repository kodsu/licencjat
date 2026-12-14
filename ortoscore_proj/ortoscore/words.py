"""Porównanie pojedynczego słowa wzorca ze słowem kandydata (poziom znaków)."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Sequence, Tuple

from .config import Config
from .errors import Error, ErrorKind as K
from .rules import MAX_RULE_LEN, RULES_BY_REF, Rule

TYPO_COST = 100
_INF = 10 ** 9


@dataclass(frozen=True)
class CharOp:
    kind: str  # match | rule | transpose | sub | omit | insert
    i: int
    rlen: int
    j: int
    clen: int
    rule: Optional[Rule] = None


def _lower(s: str) -> str:
    return "".join(ch.lower() if len(ch.lower()) == 1 else ch for ch in s)


@lru_cache(maxsize=1 << 16)
def _align(R: str, C: str) -> Tuple[int, Tuple[CharOp, ...]]:
    n, m = len(R), len(C)
    dp = [[_INF] * (m + 1) for _ in range(n + 1)]
    dp[n][m] = 0
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n and j == m:
                continue
            best = _INF
            if i < n and j < m:
                if R[i] == C[j]:
                    best = dp[i + 1][j + 1]
                best = min(best, dp[i + 1][j + 1] + TYPO_COST)
            if i < n:
                for L in range(1, min(MAX_RULE_LEN, n - i) + 1):
                    for rule in RULES_BY_REF.get(R[i:i + L], ()):
                        if C.startswith(rule.cand, j):
                            best = min(best, dp[i + L][j + len(rule.cand)] + rule.cost)
                best = min(best, dp[i + 1][j] + TYPO_COST)
                if (i + 1 < n and j + 1 < m and R[i] == C[j + 1]
                        and R[i + 1] == C[j] and R[i] != R[i + 1]):
                    best = min(best, dp[i + 2][j + 2] + TYPO_COST)
            if j < m:
                best = min(best, dp[i][j + 1] + TYPO_COST)
            dp[i][j] = best

    ops: List[CharOp] = []
    i = j = 0
    while i < n or j < m:
        t = dp[i][j]
        if i < n and j < m and R[i] == C[j] and dp[i + 1][j + 1] == t:
            ops.append(CharOp("match", i, 1, j, 1)); i += 1; j += 1; continue
        done = False
        if i < n:
            for L in range(min(MAX_RULE_LEN, n - i), 0, -1):
                for rule in RULES_BY_REF.get(R[i:i + L], ()):
                    if C.startswith(rule.cand, j) and dp[i + L][j + len(rule.cand)] + rule.cost == t:
                        ops.append(CharOp("rule", i, L, j, len(rule.cand), rule))
                        i += L; j += len(rule.cand); done = True
                        break
                if done:
                    break
        if done:
            continue
        if (i + 1 < n and j + 1 < m and R[i] == C[j + 1] and R[i + 1] == C[j]
                and R[i] != R[i + 1] and dp[i + 2][j + 2] + TYPO_COST == t):
            ops.append(CharOp("transpose", i, 2, j, 2)); i += 2; j += 2
        elif i < n and j < m and dp[i + 1][j + 1] + TYPO_COST == t:
            ops.append(CharOp("sub", i, 1, j, 1)); i += 1; j += 1
        elif i < n and dp[i + 1][j] + TYPO_COST == t:
            ops.append(CharOp("omit", i, 1, j, 0)); i += 1
        else:
            ops.append(CharOp("insert", i, 0, j, 1)); j += 1
    return dp[0][0], tuple(ops)


def _hyphens(s: str) -> Tuple[str, List[int]]:
    core, pos = [], []
    for ch in s:
        if ch == "-":
            pos.append(len(core))
        else:
            core.append(ch)
    return "".join(core), pos


@lru_cache(maxsize=1 << 17)
def _sub_cost(a: str, b: str, thr: float) -> int:
    if a == b:
        return 0
    ac, ha = _hyphens(a)
    bc, hb = _hyphens(b)
    pen = 0 if ha == hb else 10
    R, C = _lower(ac), _lower(bc)
    if R == C:
        return 5 + pen
    cost, _ = _align(R, C)
    ratio = cost / (TYPO_COST * max(len(R), len(C), 1))
    if ratio > thr:
        return -1
    return 10 + int(round(100 * ratio)) + pen


def word_sub_cost(a: str, b: str, cfg: Config, segment: bool = False) -> Optional[int]:
    """Koszt uznania b za (błędny) wariant a; None = to zupełnie inne słowa.
    segment=True: porównanie sklejonych/rozdzielonych słów (ostrzejszy próg)."""
    v = _sub_cost(a, b, cfg.max_segment_edit_ratio if segment else cfg.max_word_edit_ratio)
    return None if v < 0 else v


def _frag_span(offs: Sequence[int], i: int, length: int) -> Tuple[int, int]:
    if length > 0:
        return (offs[i], offs[i + length - 1] + 1)
    p = offs[i] if i < len(offs) else offs[-1] + 1
    return (p, p)


def classify_pair(ref: str, cand: str, ref_offsets: Sequence[int],
                  cand_offsets: Sequence[int], check_hyphens: bool = True) -> List[Error]:
    """Błędy zapisu między `ref` a `cand` (różne napisy). Pozycje w detail liczone
    w słowie bez łączników."""
    if ref == cand:
        return []
    errors: List[Error] = []
    rc, rh = _hyphens(ref)
    cc, ch = _hyphens(cand)
    ro = [o for k, o in enumerate(ref_offsets) if ref[k] != "-"]
    co = [o for k, o in enumerate(cand_offsets) if cand[k] != "-"]
    whole_r = (min(ref_offsets), max(ref_offsets) + 1)
    whole_c = (min(cand_offsets), max(cand_offsets) + 1)

    if check_hyphens and rh != ch:
        errors.append(Error(K.SEG_HYPHEN, ref, cand, whole_r, whole_c,
                            detail={"ref_hyphens": len(rh), "cand_hyphens": len(ch)}))

    R, C = _lower(rc), _lower(cc)
    case_pos: List[int] = []

    def mk(kind: K, op: CharOp, **detail) -> Error:
        return Error(kind, ref, cand, _frag_span(ro, op.i, op.rlen),
                     _frag_span(co, op.j, op.clen), detail=detail)

    if R == C:
        case_pos = [k for k, (a, b) in enumerate(zip(rc, cc)) if a != b]
    else:
        _, ops = _align(R, C)
        for op in ops:
            if op.kind == "match":
                if rc[op.i] != cc[op.j]:
                    case_pos.append(op.i)
            elif op.kind == "rule":
                rf, cf = rc[op.i:op.i + op.rlen], cc[op.j:op.j + op.clen]
                if rf[0].isupper() != cf[0].isupper():
                    case_pos.append(op.i)
                errors.append(mk(op.rule.kind, op, rule=f"{rf.lower()}→{cf.lower()}",
                                 ref_fragment=rf, cand_fragment=cf, position=op.i))
            elif op.kind == "omit":
                errors.append(mk(K.TYPO_OMISSION, op, ref_char=rc[op.i], position=op.i))
            elif op.kind == "insert":
                doubled = op.j > 0 and C[op.j - 1] == C[op.j]
                errors.append(mk(K.TYPO_INSERTION, op, cand_char=cc[op.j],
                                 position=op.i, doubled=doubled))
            elif op.kind == "sub":
                errors.append(mk(K.TYPO_SUBSTITUTION, op, ref_char=rc[op.i],
                                 cand_char=cc[op.j], position=op.i))
            elif op.kind == "transpose":
                errors.append(mk(K.TYPO_TRANSPOSITION, op, ref_fragment=rc[op.i:op.i + 2],
                                 cand_fragment=cc[op.j:op.j + 2], position=op.i))
    if case_pos:
        kind = K.CASE_MISSING_CAPITAL if rc[case_pos[0]].isupper() else K.CASE_SPURIOUS_CAPITAL
        errors.append(Error(kind, ref, cand, whole_r, whole_c, detail={"positions": case_pos}))
    return errors
