"""Główna analiza: tokeny -> dopasowanie -> lista rekordów błędów."""
from __future__ import annotations

import dataclasses
import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .align import AlignOp, _spacing_differs, align
from .config import Config
from .errors import Error, ErrorCategory, ErrorKind as K
from .tokenizer import Token, tokenize
from .words import classify_pair


@dataclass
class Analysis:
    reference: str                 # tekst po normalizacji NFC (względem niego są zakresy)
    candidate: str
    ref_tokens: List[Token]
    cand_tokens: List[Token]
    ops: List[AlignOp]
    errors: List[Error]
    config: Config

    @property
    def is_perfect(self) -> bool:
        return not self.errors

    def counts_by_kind(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for e in self.errors:
            out[e.kind.value] = out.get(e.kind.value, 0) + 1
        return out

    def counts_by_category(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for e in self.errors:
            out[e.category.value] = out.get(e.category.value, 0) + 1
        return out

    def errors_of(self, *what) -> List[Error]:
        """Filtr po ErrorKind lub ErrorCategory."""
        return [e for e in self.errors if e.kind in what or e.category in what]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reference": self.reference,
            "candidate": self.candidate,
            "errors": [e.to_dict() for e in self.errors],
            "counts_by_kind": self.counts_by_kind(),
            "counts_by_category": self.counts_by_category(),
        }


def _offs(t: Token) -> List[int]:
    return list(range(t.start, t.end))


def _gap_pos(tokens: List[Token], idx: int) -> int:
    if idx < len(tokens):
        return tokens[idx].start
    return tokens[-1].end if tokens else 0


def analyze(reference: str, candidate: str, config: Optional[Config] = None) -> Analysis:
    cfg = config or Config()
    ref = unicodedata.normalize("NFC", reference)
    cand = unicodedata.normalize("NFC", candidate)
    rt = tokenize(ref, cfg.strict_quotes, cfg.strict_dashes)
    ct = tokenize(cand, cfg.strict_quotes, cfg.strict_dashes)
    ops = align(rt, ct, cfg)

    words_before = [0]
    for t in rt:
        words_before.append(words_before[-1] + (1 if t.is_word else 0))

    def neighbour(i0: int, i1: int) -> Tuple[Optional[str], Optional[str]]:
        prev = next((rt[k].text for k in range(i0 - 1, -1, -1) if rt[k].is_word), None)
        nxt = next((rt[k].text for k in range(i1, len(rt)) if rt[k].is_word), None)
        return prev, nxt

    items: List[Optional[Error]] = []
    missing: List[Tuple[int, str, int]] = []   # (slot, norm, word_coord)
    extra: List[Tuple[int, str, int]] = []

    for op in ops:
        i0, i1 = op.ref
        j0, j1 = op.cand
        prev, nxt = neighbour(i0, i1)
        ctx = dict(prev_word=prev, next_word=nxt)
        rtok = tuple(range(i0, i1))
        ctok = tuple(range(j0, j1))

        def add(e: Error) -> None:
            items.append(dataclasses.replace(e, ref_tokens=rtok, cand_tokens=ctok, **ctx))

        if op.kind == "pair":
            r, c = rt[i0], ct[j0]
            if r.is_word:
                for e in classify_pair(r.text, c.text, _offs(r), _offs(c)):
                    add(e)
            elif r.norm != c.norm:
                quote = "quote" in (r.punct_class, c.punct_class)
                add(Error(K.PUNCT_QUOTE if quote else K.PUNCT_SUBSTITUTED, r.text, c.text,
                          (r.start, r.end), (c.start, c.end),
                          detail={"subtype": "substituted"} if quote else {}))
            elif _spacing_differs(r, c):
                add(Error(K.PUNCT_MISPLACED, r.text, c.text, (r.start, r.end), (c.start, c.end),
                          detail={"subtype": "spacing",
                                  "ref_space_before": r.space_before, "ref_space_after": r.space_after,
                                  "cand_space_before": c.space_before, "cand_space_after": c.space_after}))
        elif op.kind == "missing":
            r = rt[i0]
            gp = _gap_pos(ct, j0)
            if r.is_word:
                add(Error(K.WORD_MISSING, r.text, None, (r.start, r.end), (gp, gp)))
            elif r.punct_class == "quote":
                add(Error(K.PUNCT_QUOTE, r.text, None, (r.start, r.end), (gp, gp),
                          detail={"subtype": "missing"}))
            else:
                missing.append((len(items), r.norm, words_before[i0]))
                add(Error(K.PUNCT_MISSING, r.text, None, (r.start, r.end), (gp, gp)))
        elif op.kind == "extra":
            c = ct[j0]
            gp = _gap_pos(rt, i0)
            if c.is_word:
                low = c.text.lower()
                rep = any(0 <= k < len(ct) and ct[k].is_word and ct[k].text.lower() == low
                          for k in (j0 - 1, j0 + 1))
                add(Error(K.WORD_REPEATED if rep else K.WORD_EXTRA, None, c.text,
                          (gp, gp), (c.start, c.end)))
            elif c.punct_class == "quote":
                add(Error(K.PUNCT_QUOTE, None, c.text, (gp, gp), (c.start, c.end),
                          detail={"subtype": "extra"}))
            else:
                extra.append((len(items), c.norm, words_before[i0]))
                add(Error(K.PUNCT_EXTRA, None, c.text, (gp, gp), (c.start, c.end)))
        elif op.kind == "merge":
            rts = [rt[k] for k in range(i0, i1)]
            c = ct[j0]
            texts = [t.text for t in rts]
            add(Error(K.SEG_MERGED, " ".join(texts), c.text, (rts[0].start, rts[-1].end),
                      (c.start, c.end), detail={"ref_words": texts, "n_words": len(texts)}))
            offs = [o for t in rts for o in _offs(t)]
            for e in classify_pair("".join(texts), c.text, offs, _offs(c), check_hyphens=False):
                add(e)
        elif op.kind == "split":
            r = rt[i0]
            cts = [ct[k] for k in range(j0, j1)]
            texts = [t.text for t in cts]
            add(Error(K.SEG_SPLIT, r.text, " ".join(texts), (r.start, r.end),
                      (cts[0].start, cts[-1].end), detail={"cand_words": texts, "n_words": len(texts)}))
            offs = [o for t in cts for o in _offs(t)]
            for e in classify_pair(r.text, "".join(texts), _offs(r), offs, check_hyphens=False):
                add(e)
        elif op.kind == "swap":
            r1, r2, c1, c2 = rt[i0], rt[i0 + 1], ct[j0], ct[j0 + 1]
            add(Error(K.PUNCT_ORDER, r1.text + r2.text, c1.text + c2.text,
                      (r1.start, r2.end), (c1.start, c2.end)))

    # brak + nadmiar tego samego znaku w pobliżu => jeden błąd „złe miejsce znaku"
    used = set()
    for slot_m, norm_m, wc_m in missing:
        best = None
        for slot_e, norm_e, wc_e in extra:
            if slot_e in used or norm_e != norm_m:
                continue
            d = abs(wc_e - wc_m)
            if d <= cfg.misplace_window and (best is None or d < best[0]):
                best = (d, slot_e, wc_e)
        if best:
            _, slot_e, wc_e = best
            used.add(slot_e)
            em, ee = items[slot_m], items[slot_e]
            items[slot_m] = dataclasses.replace(
                em, kind=K.PUNCT_MISPLACED, cand=ee.cand, cand_span=ee.cand_span,
                cand_tokens=ee.cand_tokens,
                detail={"subtype": "position", "word_shift": wc_e - wc_m})
            items[slot_e] = None

    return Analysis(ref, cand, rt, ct, ops, [e for e in items if e is not None], cfg)
