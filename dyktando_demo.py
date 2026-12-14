#!/usr/bin/env python3
"""Demo dyktanda w terminalu: słuchasz zdania (ElevenLabs, z cache na dysku),
wpisujesz je, od razu widzisz porównanie, a na końcu zestawienie błędów.

    python dyktando_demo.py              # menu wyboru dyktanda
    python dyktando_demo.py 2            # dyktando nr 2 (albo id: 2-niezwykla-przygoda)
    python dyktando_demo.py 2 --generate-only   # tylko wygeneruj nagrania

Klucz API: ELEVENLABS_API_KEY w .env.local (lub w środowisku). Nagrania są zapisywane w
dyktanda_audio/<id>/sNN_<hash>.mp3 (+ manifest.json); hash zależy od tekstu, głosu i modelu,
więc kolejne podejścia nie wołają API ponownie. Wyniki podejść: dyktanda_results/*.json.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ortoscore_proj.ortoscore import Config, ErrorCategory as C, score_analysis
import ortoscore_proj.play as play  # silnik terminalowego porównania (kolory, highlight, render)
from ortoscore import analyze

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "dyktanda.json"
AUDIO = ROOT / "dyktanda_audio"
RESULTS = ROOT / "dyktanda_results"
DEFAULT_VOICE = "hIssydxXZ1WuDorjx6Ic"
DEFAULT_MODEL = "eleven_v4"

PLAYERS = [
    ("mpv", ["--no-video", "--really-quiet"]),
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("mpg123", ["-q"]),
    ("afplay", []),                      # macOS
    ("cvlc", ["--play-and-exit", "--quiet"]),
    ("play", ["-q"]),                    # sox
]


# ------------------------------------------------------------------ dane / audio
def load_dictations():
    return json.loads(DATA.read_text(encoding="utf-8"))["dictations"]


def load_env():
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for p in (ROOT / ".env.local", Path(".env.local")):
        if p.exists():
            load_dotenv(dotenv_path=p)


def audio_hash(text, voice_id, model_id):
    return hashlib.sha256(f"{model_id}\x1f{voice_id}\x1f{text}".encode("utf-8")).hexdigest()[:12]


def audio_path(d, idx, text, voice_id, model_id):
    return AUDIO / d["id"] / f"s{idx + 1:02d}_{audio_hash(text, voice_id, model_id)}.mp3"


def synthesize(text, voice_id, model_id):
    """Jedyne miejsce wołające ElevenLabs (jak w Twoim snippecie)."""
    key = os.getenv("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("brak ELEVENLABS_API_KEY (ustaw w .env.local lub w środowisku)")
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=key)
    response = client.text_to_speech.convert(text=text, voice_id=voice_id, model_id=model_id)
    return b"".join(response)


def update_manifest(d, idx, text, path, voice_id, model_id):
    mpath = AUDIO / d["id"] / "manifest.json"
    man = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {"dictation": d["id"], "items": {}}
    man["items"][path.name] = {
        "index": idx + 1, "text": text, "voice_id": voice_id, "model_id": model_id,
        "sha256_12": audio_hash(text, voice_id, model_id),
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    mpath.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_audio(d, idx, voice_id, model_id):
    text = d["sentences"][idx]
    path = audio_path(d, idx, text, voice_id, model_id)
    if path.exists() and path.stat().st_size > 0:
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    data = synthesize(text, voice_id, model_id)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(path)
    update_manifest(d, idx, text, path, voice_id, model_id)
    return path, True


def prepare_audio(d, voice_id, model_id):
    n = len(d["sentences"])
    paths = []
    for i in range(n):
        path, fresh = ensure_audio(d, i, voice_id, model_id)
        print(play.dim(f"  nagranie {i + 1}/{n}: {'wygenerowano' if fresh else 'z cache'}"))
        paths.append(path)
    return paths


def find_player():
    for name, args in PLAYERS:
        exe = shutil.which(name)
        if exe:
            return [exe, *args]
    return None


def play_audio(path):
    cmd = find_player()
    if not cmd:
        print(play.sgr("31", "  Nie znaleziono odtwarzacza. Zainstaluj np. mpv, ffmpeg (ffplay) lub mpg123."))
        print(play.dim(f"  plik: {path}"))
        return
    try:
        subprocess.run(cmd + [str(path)], check=False)
    except KeyboardInterrupt:
        print(play.dim("  (przerwano odtwarzanie)"))


# ------------------------------------------------------------------ przebieg dyktanda
def run_dictation(d, args, cfg):
    sentences = d["sentences"]
    n = len(sentences)
    print(f"\n{play.bold('Dyktando ' + str(d['number']) + ' – ' + d['title'])}  ({n} zdań)"
          + play.dim("   (:q przerywa dyktando)"))
    if args.lazy:
        paths = [None] * n
    else:
        try:
            paths = prepare_audio(d, args.voice, args.model)
        except Exception as e:  # noqa: BLE001
            print(play.sgr("31", f"  Błąd generowania nagrań: {e}"))
            return None
    results = []
    aborted = False
    for i, text in enumerate(sentences):
        print("\n" + play.dim("─" * 70))
        print(play.bold(f" Zdanie {i + 1}/{n}"))
        heard = False
        while True:
            if heard:
                prompt = f"  {play.bold('p')} – posłuchaj ponownie, albo wpisz zdanie i Enter ▸ "
            else:
                prompt = f"  Wpisz {play.bold('p')} i Enter, by usłyszeć zdanie ▸ "
            try:
                ans = input(prompt)
            except (EOFError, KeyboardInterrupt):
                print()
                aborted = True
                break
            cmd = ans.strip()
            if cmd.lower() == "p":
                try:
                    if paths[i] is None:
                        paths[i], fresh = ensure_audio(d, i, args.voice, args.model)
                    if args.no_audio:
                        print(play.dim(f"  [audio: {paths[i]}]"))
                    else:
                        play_audio(paths[i])
                except Exception as e:  # noqa: BLE001
                    print(play.sgr("31", f"  Błąd nagrania: {e}"))
                    continue
                heard = True
                continue
            if cmd == ":q":
                aborted = True
                break
            if not cmd:
                continue
            break
        if aborted:
            break
        play.render(text, ans, cfg, False)
        a = analyze(text, ans, cfg)
        results.append({"index": i + 1, "reference": text, "answer": ans, "analysis": a,
                        "score": score_analysis(a)})
    return results, aborted


# ------------------------------------------------------------------ podsumowanie
def summary(d, results, aborted):
    n_total = len(d["sentences"])
    print("\n" + play.bold("═" * 70))
    print(play.bold(f" Podsumowanie – Dyktando {d['number']}: {d['title']}")
          + (play.dim("  (przerwane)") if aborted else ""))
    print(play.bold("═" * 70))
    if not results:
        print("  brak odpowiedzi.\n")
        return None
    cat_counts = {c: 0 for c in C}
    kind_counts = {}
    flawless = 0
    weighted = units = 0
    for r in results:
        a, s = r["analysis"], r["score"]
        for c in C:
            cat_counts[c] += s.counts.get(c.value, 0)
        for e in a.errors:
            kind_counts[e.kind] = kind_counts.get(e.kind, 0) + 1
        weighted += s.weighted_errors
        units += s.ref_units
        if not a.errors:
            flawless += 1
            print(f"\n {play.green('✔')} {r['index']}. {r['reference']}")
            continue
        rs = [(*e.ref_span, e.category) for e in a.errors if e.ref_span]
        cs = [(*e.cand_span, e.category) for e in a.errors if e.cand_span]
        print(f"\n {play.sgr('31', '✘')} {r['index']}. {play.highlight(a.reference, rs)}")
        print(f"      {play.dim('Ty:')} {play.highlight(a.candidate, cs)}")
        for e in a.errors:
            print(f"      {play.sgr(play.FG[e.category], '•')} {play.KIND_NAME[e.kind]}: {play.describe(e)}")
    total = sum(cat_counts.values())
    rate = weighted / max(1, units)
    score = max(0.0, 1 - rate)
    print("\n" + play.dim("─" * 70))
    print(f" Zdania bezbłędne: {flawless}/{len(results)}" + (f"  (z {n_total})" if aborted else ""))
    print(f" Błędy łącznie: {play.bold(str(total))}   "
          f"A (ortografia) = {cat_counts[C.SPELLING]}   B (słowa z literówką) = {cat_counts[C.TYPO]}")
    for c in C:
        if cat_counts[c]:
            print(f"   {play.sgr(play.FG[c], play.LABEL[c].ljust(15))} {cat_counts[c]}")
    if kind_counts:
        top = sorted(kind_counts.items(), key=lambda x: -x[1])[:5]
        print(" Najczęstsze: " + ", ".join(f"{play.KIND_NAME[k]} ×{v}" for k, v in top))
    print(f" Wynik: {play.bar(score)} {score * 100:.0f}%\n")
    return {"total": total, "score": score}


def save_results(d, args, results, aborted, agg):
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = RESULTS / f"{d['id']}_{stamp}.json"
    payload = {
        "dictation": d["id"], "title": d["title"], "finished": not aborted,
        "voice_id": args.voice, "model_id": args.model, "summary": agg,
        "sentences": [{"index": r["index"], "reference": r["reference"], "answer": r["answer"],
                       "score": r["score"].to_dict()["score"], "counts": r["score"].counts,
                       "errors": [e.to_dict() for e in r["analysis"].errors]} for r in results],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(play.dim(f" zapisano wynik: {path}"))


# ------------------------------------------------------------------ menu
def pick(dictations, key):
    for d in dictations:
        if key in (str(d["number"]), d["id"]):
            return d
    return None


def parse_args(argv):
    p = argparse.ArgumentParser(description="Demo dyktanda (ElevenLabs + ortoscore)")
    p.add_argument("dictation", nargs="?", help="numer lub id dyktanda")
    p.add_argument("--voice", default=os.getenv("ELEVENLABS_VOICE_ID", DEFAULT_VOICE))
    p.add_argument("--model", default=os.getenv("ELEVENLABS_MODEL_ID", DEFAULT_MODEL))
    p.add_argument("--generate-only", action="store_true", help="tylko wygeneruj brakujące nagrania")
    p.add_argument("--lazy", action="store_true", help="generuj nagranie dopiero przy pierwszym 'p'")
    p.add_argument("--no-audio", action="store_true", help="nie odtwarzaj, tylko pokaż ścieżkę pliku")
    p.add_argument("--strict", action="store_true", help="ścisłe cudzysłowy i myślniki")
    p.add_argument("--no-color", action="store_true")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.no_color:
        play.USE_COLOR = False
    load_env()
    dictations = load_dictations()
    cfg = Config(strict_quotes=args.strict, strict_dashes=args.strict)

    if args.generate_only:
        chosen = [pick(dictations, args.dictation)] if args.dictation else dictations
        for d in chosen:
            if d is None:
                print("nie ma takiego dyktanda"); return 1
            print(play.bold(f"Dyktando {d['number']} – {d['title']}"))
            try:
                prepare_audio(d, args.voice, args.model)
            except Exception as e:  # noqa: BLE001
                print(play.sgr("31", f"  Błąd: {e}")); return 1
        return 0

    key = args.dictation
    while True:
        d = pick(dictations, key) if key else None
        if d is None:
            if key:
                print(play.sgr("31", f" Nie ma dyktanda „{key}”."))
            print(play.bold("\n Dostępne dyktanda:"))
            for x in dictations:
                print(f"   {x['number']}. {x['title']}  ({len(x['sentences'])} zdań)")
            try:
                key = input(" Numer dyktanda (q – wyjście) ▸ ").strip()
            except (EOFError, KeyboardInterrupt):
                print(); return 0
            if key.lower() in ("q", ":q", ""):
                return 0
            continue
        out = run_dictation(d, args, cfg)
        if out is None:
            return 1
        results, aborted = out
        agg = summary(d, results, aborted)
        if results:
            save_results(d, args, results, aborted, agg)
        key = None


if __name__ == "__main__":
    sys.exit(main())