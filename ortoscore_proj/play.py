#!/usr/bin/env python3
"""Interaktywna zabawa z ortoscore w terminalu.

Użycie:
    python play.py                      # wbudowane zdania wzorcowe
    python play.py "Własne zdanie."     # własny wzorzec
    python play.py --no-color

W trakcie (wpisujesz wersję kandydata albo komendę):
    :n  następne zdanie     :p  poprzednie     :ref  wpisz własny wzorzec
    :copy  wstaw wzorzec do edycji (jeśli readline działa)
    :json  przełącz surowy JSON    :strict  przełącz ścisłe cudzysłowy/myślniki
    :q  wyjście
"""
import json
import os
import sys
import random

from ortoscore_proj.ortoscore import Config, ErrorCategory as C, ErrorKind as K, score_analysis

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ortoscore import analyze  # noqa: E402

try:
    import readline  # noqa: F401
except ImportError:
    readline = None

SENTENCES = [
    "Nie wierzcież, że to klechda czy humbug.",
    "Przepraszam, ale niekoniecznie się z tym zgadzam.",
    "Żółw Franek, choć był bardzo wolny, w ogóle nie zwolnił przy rzece.",
    "Powiedział: „Dźwięk drzwi mnie przeraża”, i wyszedł z domu…",
    "Biało-czerwona flaga – symbol kraju – wisiała na drzewie.",
]

USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if "--no-color" in sys.argv:
    USE_COLOR = False
    sys.argv.remove("--no-color")
if "--color" in sys.argv:
    USE_COLOR = True
    sys.argv.remove("--color")


def sgr(code: str, s: str) -> str:
    return f"\033[{code}m{s}\033[0m" if USE_COLOR else s


def bold(s): return sgr("1", s)
def dim(s): return sgr("2", s)
def green(s): return sgr("32", s)


# kolor tła + kolor tekstu per kategoria
STYLE = {
    C.SPELLING: "1;97;41",       # czerwony
    C.TYPO: "1;30;43",           # żółty
    C.PUNCTUATION: "1;97;45",    # magenta
    C.SEGMENTATION: "1;30;46",   # cyjan
    C.CASE: "1;97;44",           # niebieski
    C.WORD: "1;30;48;5;208",     # pomarańczowy
}
FG = {C.SPELLING: "31", C.TYPO: "33", C.PUNCTUATION: "35", C.SEGMENTATION: "36",
      C.CASE: "34", C.WORD: "38;5;208"}
LABEL = {C.SPELLING: "ortografia", C.TYPO: "literówka", C.PUNCTUATION: "interpunkcja",
         C.SEGMENTATION: "segmentacja", C.CASE: "wielkość liter", C.WORD: "wyraz"}
KIND_NAME = {
    K.RZ_Z: "rz/ż", K.CH_H: "ch/h", K.O_U: "ó/u", K.NASAL: "samogłoski nosowe",
    K.SOFTENING: "zmiękczenia", K.DRZ_DZ: "drz/dż/dsz", K.DIACRITIC: "brak ogonka/kreski",
    K.TYPO_OMISSION: "pominięta litera", K.TYPO_INSERTION: "nadmiarowa litera",
    K.TYPO_SUBSTITUTION: "zamieniona litera", K.TYPO_TRANSPOSITION: "przestawione litery",
    K.PUNCT_MISSING: "brak znaku", K.PUNCT_EXTRA: "nadmiarowy znak",
    K.PUNCT_SUBSTITUTED: "zły znak", K.PUNCT_MISPLACED: "znak w złym miejscu",
    K.PUNCT_ORDER: "zła kolejność znaków", K.PUNCT_QUOTE: "cudzysłów",
    K.SEG_MERGED: "słowa zapisane razem", K.SEG_SPLIT: "słowo rozdzielone",
    K.SEG_HYPHEN: "łącznik", K.CASE_MISSING_CAPITAL: "brak wielkiej litery",
    K.CASE_SPURIOUS_CAPITAL: "zbędna wielka litera", K.WORD_MISSING: "brakujący wyraz",
    K.WORD_EXTRA: "nadmiarowy wyraz", K.WORD_REPEATED: "powtórzony wyraz",
}


def highlight(text, spans):
    """spans: lista (start, end, kategoria). Zakres pusty -> znacznik ▲ w danym miejscu."""
    n = len(text)
    cat = [None] * n
    marks = {}
    for s, e, c in sorted((x for x in spans if x[0] != x[1]), key=lambda x: x[0] - x[1]):
        for k in range(s, min(e, n)):
            cat[k] = c           # węższe zakresy (sortowanie) nadpisują szersze
    for s, e, c in spans:
        if s == e:
            marks.setdefault(s, c)
    out = []
    i = 0
    while i <= n:
        if i in marks:
            out.append(sgr(STYLE[marks[i]], "▲") if USE_COLOR else "^")
        if i == n:
            break
        j = i
        while j < n and cat[j] == cat[i] and j not in marks:
            j += 1
        if j == i:
            j = i + 1
        seg = text[i:j]
        out.append(sgr(STYLE[cat[i]], seg) if cat[i] else seg)
        i = j
    return "".join(out)


def q(s):
    return f"„{s}”"


def describe(e):
    d, k = e.detail, e.kind
    ctx = ""
    if e.prev_word or e.next_word:
        ctx = dim(f"   [między {q(e.prev_word) if e.prev_word else '∅'} a {q(e.next_word) if e.next_word else '∅'}]")
    if e.category is C.SPELLING:
        return f"{q(e.ref)} → {q(e.cand)}   reguła {d['rule']}"
    if k is K.TYPO_OMISSION: return f"{q(e.ref)} → {q(e.cand)}   brak litery {q(d['ref_char'])}"
    if k is K.TYPO_INSERTION:
        return f"{q(e.ref)} → {q(e.cand)}   nadmiarowa {q(d['cand_char'])}" + (" (podwojona)" if d["doubled"] else "")
    if k is K.TYPO_SUBSTITUTION: return f"{q(e.ref)} → {q(e.cand)}   {q(d['cand_char'])} zamiast {q(d['ref_char'])}"
    if k is K.TYPO_TRANSPOSITION: return f"{q(e.ref)} → {q(e.cand)}   {q(d['ref_fragment'])} ↔ {q(d['cand_fragment'])}"
    if k is K.PUNCT_MISSING: return f"brakuje {q(e.ref)}{ctx}"
    if k is K.PUNCT_EXTRA: return f"zbędne {q(e.cand)}{ctx}"
    if k is K.PUNCT_SUBSTITUTED: return f"{q(e.cand)} zamiast {q(e.ref)}{ctx}"
    if k is K.PUNCT_MISPLACED:
        if d["subtype"] == "spacing":
            return f"{q(e.ref)}: złe odstępy (spacja przed/po){ctx}"
        return f"{q(e.ref)} w złym miejscu (przesunięcie o {d['word_shift']:+d} wyr.){ctx}"
    if k is K.PUNCT_ORDER: return f"zła kolejność {q(e.cand)} (powinno być {q(e.ref)})"
    if k is K.PUNCT_QUOTE:
        return {"missing": f"brakuje cudzysłowu {q(e.ref)}", "extra": f"zbędny cudzysłów {q(e.cand)}",
                "substituted": f"{q(e.cand)} zamiast {q(e.ref)}"}[d["subtype"]] + ctx
    if k is K.SEG_MERGED: return f"{q(e.ref)} zapisano razem: {q(e.cand)}"
    if k is K.SEG_SPLIT: return f"{q(e.ref)} rozdzielono: {q(e.cand)}"
    if k is K.SEG_HYPHEN: return f"{q(e.ref)} ↔ {q(e.cand)}   łącznik"
    if k in (K.CASE_MISSING_CAPITAL, K.CASE_SPURIOUS_CAPITAL): return f"{q(e.ref)} → {q(e.cand)}"
    if k is K.WORD_MISSING: return f"brakuje {q(e.ref)}{ctx}"
    if k is K.WORD_EXTRA: return f"zbędne {q(e.cand)}{ctx}"
    if k is K.WORD_REPEATED: return f"powtórzone {q(e.cand)}{ctx}"
    return str(e)


def bar(score, width=24):
    full = round(score * width)
    col = "32" if score >= 0.9 else "33" if score >= 0.6 else "31"
    return sgr(col, "█" * full) + dim("░" * (width - full))


def render(ref, cand, cfg, show_json):
    a = analyze(ref, cand, cfg)
    s = score_analysis(a)
    rs = [(*e.ref_span, e.category) for e in a.errors if e.ref_span]
    cs = [(*e.cand_span, e.category) for e in a.errors if e.cand_span]
    w = 11
    print()
    print(f"  {bold('wzorzec  '.ljust(w))} {highlight(a.reference, rs)}")
    print(f"  {bold('kandydat '.ljust(w))} {highlight(a.candidate, cs)}")
    print()
    if not a.errors:
        print("  " + green("✔ bez błędów") + f"   wynik {bar(1.0)} 100%\n")
    else:
        print("  " + bold(f"{'#':>2}  {'kategoria':<14} {'typ':<24} opis"))
        for n, e in enumerate(a.errors, 1):
            cat = e.category
            print(f"  {n:>2}  {sgr(FG[cat], LABEL[cat].ljust(14))} {KIND_NAME[e.kind]:<24} {describe(e)}")
        print()
        parts = [sgr(FG[c], f"{LABEL[c]} {n}") for c, n in
                 ((c, s.counts.get(c.value, 0)) for c in C) if n]
        print(f"  {bold('podsumowanie')}  A (ortografia) = {s.spelling_errors}   B (słowa z literówką) = {s.typo_count}"
              f"   razem = {s.total_errors}")
        print(f"                {'  '.join(parts)}")
        print(f"  {bold('wynik       ')}  {bar(s.score)} {s.score * 100:.0f}%  "
              + dim(f"(błędy/tokeny wzorca = {s.weighted_errors:g}/{s.ref_units})") + "\n")
    if show_json:
        print(json.dumps(s.to_dict(), ensure_ascii=False, indent=2))
        print()


def main():
    refs = list(SENTENCES)
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if args:
        refs = [" ".join(args)]
    idx = random.randrange(len(refs))
    cfg = Config()
    show_json = False
    legend = "  ".join(sgr(STYLE[c], f" {LABEL[c]} ") for c in C)
    print(bold("\n ortoscore · przepisz / popraw zdanie") + dim("   (:q wyjście, :n następne, :help)"))
    print("  legenda: " + legend)
    while True:
        ref = refs[idx]
        print(f"\n  {bold('Wzorzec:')} {ref}")
        try:
            cand = input(f"  {bold('Twoja wersja')} ▸ ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        cmd = cand.strip()
        if cmd in (":q", ":quit"):
            return
        if cmd in (":n", ":next"):
            idx = (idx + 1) % len(refs); continue
        if cmd in (":p", ":prev"):
            idx = (idx - 1) % len(refs); continue
        if cmd == ":json":
            show_json = not show_json; print(dim(f"  json: {show_json}")); continue
        if cmd == ":strict":
            on = not cfg.strict_quotes
            cfg = Config(strict_quotes=on, strict_dashes=on); print(dim(f"  strict: {on}")); continue
        if cmd == ":ref":
            new = input("  nowy wzorzec ▸ ").strip()
            if new:
                refs.insert(idx + 1, new); idx += 1
            continue
        if cmd == ":copy" and readline:
            readline.set_startup_hook(lambda: readline.insert_text(ref))
            try:
                cand = input(f"  {bold('Edytuj')}        ▸ ")
            finally:
                readline.set_startup_hook()
        elif cmd in (":help", ":h", ":?"):
            print(__doc__); continue
        elif cmd.startswith(":"):
            print(dim("  nieznana komenda, :help")); continue
        render(ref, cand, cfg, show_json)


if __name__ == "__main__":
    main()
