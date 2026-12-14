#!/usr/bin/env python3
"""Ocena podatnosci polskich slow na bledy ortograficzne (znakowy mini-LM, GRU/LSTM).

Wersja dostosowana do eksperymentow w Google Colab (GPU/CPU, AMP, cache zasobow,
konfigurowalne treningi bez globalnego sys.argv) z zachowaniem kompatybilnosci CLI i pytest.
"""
from __future__ import annotations

import argparse
import itertools
import math
import os
import random
import re
import time
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Callable, Optional, Sequence

import numpy as np
import torch
import torch.nn as nn

BASE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()

ALPHABET = "abcdefghijklmnopqrstuvwxyząćęłńóśźż"
PAD, BOS, EOS = 0, 1, 2
itos = ["<PAD>", "<BOS>", "<EOS>"] + list(ALPHABET)
stoi = {c: i for i, c in enumerate(itos)}
WORD_RE = re.compile(r"^[a-ząćęłńóśźż]{2,20}$")
VOWELS = set("aeiouyąęó")
NO_CAND_SCORE = -50.0
_DIACRITICS_TRANS = str.maketrans("ąćęłńóśźż", "acelnoszz")


# ======================================================================== SPRZET (GPU / CPU)
@dataclass
class HardwareProfile:
    device: torch.device
    device_name: str
    is_cuda: bool
    amp_dtype: Optional[torch.dtype]
    use_grad_scaler: bool
    recommended_batch: int
    eval_batch_size: int
    tf32: bool


def detect_hardware(device: str = "auto", use_amp: str | bool = "auto", hid: int = 128) -> HardwareProfile:
    """Dobiera optymalne ustawienia GPU/CPU dla Google Colab (T4/L4/A100) lub maszyny lokalnej."""
    if device == "auto":
        if torch.cuda.is_available():
            dev = torch.device("cuda")
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            dev = torch.device("mps")
        else:
            dev = torch.device("cpu")
    else:
        dev = torch.device(device)

    if dev.type == "cuda":
        props = torch.cuda.get_device_properties(dev)
        vram_gb = props.total_memory / (1024 ** 3)
        major = props.major
        is_ampere_plus = major >= 8  # L4, A100, H100, RTX 30xx/40xx

        if use_amp is False:
            amp_dtype, use_scaler = None, False
        elif is_ampere_plus and torch.cuda.is_bf16_supported():
            amp_dtype, use_scaler = torch.bfloat16, False
        elif use_amp is True or hid >= 192:
            # Na T4/V100 dla malych sieci (hid < 192) fp32 bywa rownie szybkie i bez narzutu GradScalera
            amp_dtype, use_scaler = torch.float16, True
        else:
            amp_dtype, use_scaler = None, False

        if vram_gb >= 20:
            rec_batch, eval_bs = 1024, 8192
        elif vram_gb >= 10:
            rec_batch, eval_bs = 512, 4096
        else:
            rec_batch, eval_bs = 256, 2048

        return HardwareProfile(
            device=dev,
            device_name=f"{props.name} ({vram_gb:.1f} GB VRAM)",
            is_cuda=True,
            amp_dtype=amp_dtype,
            use_grad_scaler=use_scaler,
            recommended_batch=rec_batch,
            eval_batch_size=eval_bs,
            tf32=is_ampere_plus,
        )

    if dev.type == "mps":
        return HardwareProfile(
            device=dev,
            device_name="Apple MPS",
            is_cuda=False,
            amp_dtype=None,
            use_grad_scaler=False,
            recommended_batch=512,
            eval_batch_size=2048,
            tf32=False,
        )

    threads = os.cpu_count() or 2
    return HardwareProfile(
        device=dev,
        device_name=f"CPU ({threads} threads)",
        is_cuda=False,
        amp_dtype=None,
        use_grad_scaler=False,
        recommended_batch=256,
        eval_batch_size=1024,
        tf32=False,
    )


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ======================================================================== KONFIGURACJA
@dataclass
class TrainConfig:
    seed: int = 1234
    top_words: int = 80_000
    n_tokens: int = 250_000
    freq_power: float = 0.5
    epochs: int = 2
    batch: Optional[int] = None      # None = automatyczny dobor z profilu GPU/CPU
    lr: float = 4e-3
    weight_decay: float = 0.0
    emb: int = 64
    hid: int = 128
    layers: int = 2
    drop: float = 0.1
    rnn_type: str = "GRU"            # "GRU" lub "LSTM"
    val_frac: float = 0.02           # ulamek probek do walidacji (0.0 = wylaczone)
    grad_clip: float = 1.0
    device: str = "auto"             # "auto" | "cuda" | "cpu" | "mps"
    use_amp: str | bool = "auto"     # "auto" | True | False
    compile_model: bool = False      # opcjonalne torch.compile (glownie L4/A100 przy dlugich treningach)

    def resolved(self) -> tuple["TrainConfig", HardwareProfile]:
        hw = detect_hardware(self.device, self.use_amp, hid=self.hid)
        data = asdict(self)
        if data["batch"] is None:
            data["batch"] = hw.recommended_batch
        return TrainConfig(**data), hw

    def model_arch_dict(self) -> dict:
        return dict(
            emb=self.emb,
            hid=self.hid,
            layers=self.layers,
            drop=self.drop,
            rnn_type=self.rnn_type,
        )

    def signature_dict(self) -> dict:
        """Kluczowe parametry determinujace wytrenowane wagi (do porownania z checkpointem)."""
        return dict(
            seed=self.seed,
            top_words=self.top_words,
            n_tokens=self.n_tokens,
            freq_power=self.freq_power,
            epochs=self.epochs,
            batch=self.batch,
            lr=self.lr,
            weight_decay=self.weight_decay,
            emb=self.emb,
            hid=self.hid,
            layers=self.layers,
            drop=self.drop,
            rnn_type=self.rnn_type,
            val_frac=self.val_frac,
            grad_clip=self.grad_clip,
        )


# ======================================================================== GENERATOR BLEDOW
RULES = [
    ("RZ_Z", [("rz", "ż")], 1.0),
    ("CH_H", [("ch", "h")], 1.0),
    ("O_U", [("ó", "u")], 1.0),
    ("NASAL", [("ę", "e"), ("ę", "em"), ("ę", "en"), ("ę", "ą"),
               ("ą", "oł"), ("ą", "a"), ("ą", "om"), ("ą", "on"), ("ą", "o")], 1.0),
    ("SOFTENING", [("ć", "ci"), ("ń", "ni"), ("ś", "si"), ("ź", "zi")], 1.0),
    ("DRZ_DZ", [("drz", "dż"), ("drz", "dsz")], 1.2),
    ("DIACRITIC", [("ć", "c"), ("ł", "l"), ("ń", "n"), ("ó", "o"),
                   ("ś", "s"), ("ź", "z"), ("ż", "z")], 1.5),
]
SOFT_ICHARS = {"ci", "ni", "si", "zi"}


def _build_directed_rules() -> list[tuple[str, str, str, float]]:
    out = []
    for name, pairs, cost in RULES:
        for a, b in pairs:
            out += [(a, b, name, cost), (b, a, name, cost)]
    return out


DIRECTED_RULES = _build_directed_rules()


def single_edits(w: str) -> list[tuple[int, int, str, str, float]]:
    out = []
    for a, b, name, cost in DIRECTED_RULES:
        for m in re.finditer("(?=" + re.escape(a) + ")", w):
            i = m.start()
            j = i + len(a)
            if name == "SOFTENING" and a in SOFT_ICHARS and not (j < len(w) and w[j] in VOWELS):
                continue
            out.append((i, j, b, name, cost))
    return out


# ======================================================================== ZASOBY (CACHE W RAM)
class CorpusResources:
    """Laduje pl_full.txt i opcjonalny slownik Hunspell RAZ, a potem udostepnia je wszystkim eksperymentom."""

    def __init__(
        self,
        freq_path: str = os.path.join(BASE, "pl_full.txt"),
        dict_prefix: str = os.path.join(BASE, "dict", "index"),
        filter_mode: Optional[str] = None,
        valid_min_count: int = 5,
        valid_min_ratio: float = 0.05,
    ):
        self.freq_path = freq_path
        self.dict_prefix = dict_prefix
        if filter_mode is None:
            filter_mode = "dict" if os.path.exists(dict_prefix + ".dic") else "freq"
        self.filter_mode = filter_mode
        self.valid_min_count = valid_min_count
        self.valid_min_ratio = valid_min_ratio

        self.fullfreq: dict[str, int] = {}
        self._corpus_words: list[str] = []
        self._corpus_counts: Optional[np.ndarray] = None
        self._hunspell = None
        self._cand_cache: dict[tuple[str, bool, int], dict[str, tuple[float, list[str]]]] = {}

        self._load_all()

    def _load_all(self) -> None:
        if not os.path.exists(self.freq_path):
            raise FileNotFoundError(f"Nie znaleziono pliku korpusu: {self.freq_path}")

        words: list[str] = []
        counts: list[int] = []
        fullfreq: dict[str, int] = {}

        with open(self.freq_path, encoding="utf-8") as f:
            for line in f:
                p = line.split()
                if len(p) != 2:
                    continue
                w = p[0].lower()
                c = int(p[1])
                fullfreq[w] = fullfreq.get(w, 0) + c
                if WORD_RE.match(w):
                    words.append(w)
                    counts.append(c)

        self.fullfreq = fullfreq
        self._corpus_words = words
        self._corpus_counts = np.array(counts, dtype=np.float64)

        if self.filter_mode == "dict":
            from spylls.hunspell import Dictionary
            self._hunspell = Dictionary.from_files(self.dict_prefix)

    def get_top_words(self, top_words: int) -> tuple[list[str], np.ndarray]:
        assert self._corpus_counts is not None
        return self._corpus_words[:top_words], self._corpus_counts[:top_words]

    def is_valid_word(self, cand: str, base: str) -> bool:
        if self.filter_mode == "none":
            return False
        if self.filter_mode == "dict":
            assert self._hunspell is not None
            return bool(self._hunspell.lookup(cand))
        c = self.fullfreq.get(cand, 0)
        return c >= self.valid_min_count and c >= self.valid_min_ratio * self.fullfreq.get(base, 0)

    def candidates(self, w: str, max_cands: int = 4000, compound: bool = True) -> dict[str, tuple[float, list[str]]]:
        key = (w, compound, max_cands)
        if key in self._cand_cache:
            return self._cand_cache[key]

        edits = single_edits(w)
        best: dict[str, tuple[float, list[str]]] = {}

        def add(word: str, cost: float, rules: list[str]) -> None:
            if word and word != w and (word not in best or cost < best[word][0]):
                best[word] = (cost, rules)

        for (i, j, b, n, c) in edits:
            add(w[:i] + b + w[j:], c, [n])
        if compound:
            for e1, e2 in itertools.combinations(edits, 2):
                if e1[0] > e2[0]:
                    e1, e2 = e2, e1
                if e1[1] > e2[0]:
                    continue
                add(
                    w[:e1[0]] + e1[2] + w[e1[1]:e2[0]] + e2[2] + w[e2[1]:],
                    e1[4] + e2[4],
                    [e1[3], e2[3]],
                )

        items = list(best.items())
        if self.filter_mode != "none":
            items = [kv for kv in items if not self.is_valid_word(kv[0], w)]
        if len(items) > max_cands:
            items.sort(key=lambda kv: kv[1][0])
            items = items[:max_cands]

        res = dict(items)
        self._cand_cache[key] = res
        return res


# ======================================================================== KODOWANIE I MODEL
def encode(w: str) -> list[int]:
    return [BOS] + [stoi[c] for c in w] + [EOS]


def batchify(seqs: Sequence[Sequence[int]]) -> torch.Tensor:
    L = max(len(s) for s in seqs)
    x = torch.full((len(seqs), L), PAD, dtype=torch.long)
    for i, s in enumerate(seqs):
        x[i, :len(s)] = torch.tensor(s, dtype=torch.long)
    return x


class CharLM(nn.Module):
    def __init__(self, V: int, emb: int = 64, hid: int = 128, layers: int = 2, drop: float = 0.1, rnn_type: str = "GRU"):
        super().__init__()
        self.emb = nn.Embedding(V, emb, padding_idx=PAD)
        rnn_cls = nn.LSTM if rnn_type.upper() == "LSTM" else nn.GRU
        self.rnn = rnn_cls(emb, hid, num_layers=layers, batch_first=True, dropout=drop if layers > 1 else 0.0)
        self.drop = nn.Dropout(drop)
        self.out = nn.Linear(hid, V)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h, _ = self.rnn(self.drop(self.emb(x)))
        return self.out(self.drop(h))


def build_model(arch: dict) -> CharLM:
    return CharLM(
        len(itos),
        emb=arch.get("emb", 64),
        hid=arch.get("hid", 128),
        layers=arch.get("layers", 2),
        drop=arch.get("drop", 0.1),
        rnn_type=arch.get("rnn_type", "GRU"),
    )


@torch.no_grad()
def _eval_tensor_loss(
    model: nn.Module,
    word_table: torch.Tensor,
    idx_tensor: torch.Tensor,
    batch_size: int,
    lossf: nn.Module,
    amp_dtype: Optional[torch.dtype],
    device_type: str,
) -> float:
    model.eval()
    tot = 0.0
    n = 0
    for b in range(0, len(idx_tensor), batch_size):
        x = word_table[idx_tensor[b : b + batch_size].long()].long()
        with torch.amp.autocast(device_type=device_type, dtype=amp_dtype, enabled=amp_dtype is not None):
            logits = model(x[:, :-1])
            loss = lossf(logits.reshape(-1, logits.size(-1)), x[:, 1:].reshape(-1))
        tot += loss.item()
        n += 1
    return tot / max(n, 1)


def train_model(
    cfg: TrainConfig,
    resources: CorpusResources,
    save_path: Optional[str] = None,
    force_retrain: bool = False,
    verbose: bool = True,
) -> tuple[CharLM, dict]:
    """Trenuje (lub laduje zgodny checkpoint) CharLM z automatycznym przyspieszeniem GPU/CPU."""
    cfg, hw = cfg.resolved()
    seed_everything(cfg.seed)

    if hw.is_cuda:
        torch.backends.cuda.matmul.allow_tf32 = hw.tf32
        torch.backends.cudnn.allow_tf32 = hw.tf32

    sig = cfg.signature_dict()
    if save_path and os.path.exists(save_path) and not force_retrain:
        ck = torch.load(save_path, map_location="cpu")
        if isinstance(ck, dict) and ck.get("cfg") == sig:
            model = build_model(ck["cfg"]).to(hw.device)
            model.load_state_dict(ck["state"])
            model.eval()
            if verbose:
                print(f"[CACHE] Zaladowano zgodny checkpoint {save_path} na {hw.device_name}")
            return model, ck.get("metrics", {})

    words, counts = resources.get_top_words(cfg.top_words)
    p = counts ** cfg.freq_power
    p /= p.sum()
    rng = np.random.default_rng(cfg.seed)
    sampled_idx = rng.choice(len(words), size=cfg.n_tokens, p=p).astype(np.int32)

    # Pre-kodowanie unikalnych slow do lekkiej tablicy uint8 i przeniesienie do VRAM/RAM
    max_len = max(len(w) for w in words) + 2
    word_table_np = np.full((len(words), max_len), PAD, dtype=np.uint8)
    for i, w in enumerate(words):
        enc = encode(w)
        word_table_np[i, :len(enc)] = enc

    if cfg.val_frac > 0.0:
        n_val = max(1, int(len(sampled_idx) * cfg.val_frac))
        val_idx_np = sampled_idx[:n_val]
        train_idx_np = sampled_idx[n_val:]
    else:
        val_idx_np = None
        train_idx_np = sampled_idx

    word_table = torch.from_numpy(word_table_np).to(hw.device, non_blocking=hw.is_cuda)
    train_idx = torch.from_numpy(train_idx_np).to(hw.device, non_blocking=hw.is_cuda)
    val_idx = torch.from_numpy(val_idx_np).to(hw.device, non_blocking=hw.is_cuda) if val_idx_np is not None else None

    model = build_model(cfg.model_arch_dict()).to(hw.device)
    n_params = sum(p_.numel() for p_ in model.parameters())
    train_mod: nn.Module = torch.compile(model) if (cfg.compile_model and hasattr(torch, "compile")) else model

    assert cfg.batch is not None
    opt = torch.optim.AdamW(train_mod.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    lossf = nn.CrossEntropyLoss(ignore_index=PAD)
    steps_per_ep = math.ceil(len(train_idx) / cfg.batch)
    total_steps = cfg.epochs * steps_per_ep
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg.lr, total_steps=total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=hw.use_grad_scaler)

    if verbose:
        amp_str = str(hw.amp_dtype).replace("torch.", "") if hw.amp_dtype else "float32"
        print(
            f"[TRAIN] {hw.device_name} | AMP={amp_str} | batch={cfg.batch} | "
            f"params={n_params:,} | unique_train={len(np.unique(train_idx_np)):,}/{len(words):,}"
        )

    t0 = time.perf_counter()
    step = 0
    last_train_loss = float("nan")
    last_val_loss = float("nan")

    for ep in range(cfg.epochs):
        train_mod.train()
        if hw.device.type == "mps":
            perm = torch.randperm(len(train_idx)).to(hw.device)
        else:
            gen = torch.Generator(device=hw.device)
            gen.manual_seed(cfg.seed + ep)
            perm = torch.randperm(len(train_idx), generator=gen, device=hw.device)

        tot = 0.0
        n_batches = 0
        for b in range(0, len(train_idx), cfg.batch):
            batch_word_ids = train_idx[perm[b : b + cfg.batch]].long()
            x = word_table[batch_word_ids].long()

            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast(
                device_type=hw.device.type,
                dtype=hw.amp_dtype,
                enabled=hw.amp_dtype is not None,
            ):
                logits = train_mod(x[:, :-1])
                loss = lossf(logits.reshape(-1, logits.size(-1)), x[:, 1:].reshape(-1))

            if hw.use_grad_scaler:
                old_scale = scaler.get_scale()
                scaler.scale(loss).backward()
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(train_mod.parameters(), cfg.grad_clip)
                scaler.step(opt)
                scaler.update()
                if scaler.get_scale() >= old_scale:
                    sched.step()
            else:
                loss.backward()
                nn.utils.clip_grad_norm_(train_mod.parameters(), cfg.grad_clip)
                opt.step()
                sched.step()

            tot += loss.item()
            n_batches += 1
            step += 1

        last_train_loss = tot / max(n_batches, 1)
        if val_idx is not None:
            last_val_loss = _eval_tensor_loss(
                train_mod, word_table, val_idx, hw.eval_batch_size, lossf, hw.amp_dtype, hw.device.type
            )
        if verbose:
            val_msg = f" | val_loss {last_val_loss:.4f}" if val_idx is not None else ""
            print(f"  epoka {ep + 1}/{cfg.epochs}: train_loss {last_train_loss:.4f}{val_msg}", flush=True)

    if hw.is_cuda:
        torch.cuda.synchronize()
    elapsed = time.perf_counter() - t0
    tokens_per_sec = (cfg.epochs * len(train_idx)) / max(elapsed, 1e-6)

    metrics = dict(
        train_loss=round(last_train_loss, 5),
        val_loss=round(last_val_loss, 5) if not math.isnan(last_val_loss) else None,
        elapsed_s=round(elapsed, 2),
        samples_per_sec=round(tokens_per_sec, 1),
        n_params=n_params,
        device=hw.device_name,
        batch=cfg.batch,
    )

    model.eval()
    if save_path:
        os.makedirs(os.path.dirname(os.path.abspath(save_path)), exist_ok=True)
        cpu_state = {k: v.detach().cpu() for k, v in model.state_dict().items()}
        torch.save({"cfg": sig, "state": cpu_state, "metrics": metrics}, save_path)

    return model, metrics


def load_model_checkpoint(model_path: str, device: str = "auto") -> CharLM:
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Brak checkpointu: {model_path}")
    hw = detect_hardware(device)
    ck = torch.load(model_path, map_location="cpu")
    if isinstance(ck, dict) and "cfg" in ck:
        model = build_model(ck["cfg"])
        model.load_state_dict(ck["state"])
    else:
        model = CharLM(len(itos))
        model.load_state_dict(ck)
    model.to(hw.device).eval()
    return model


# ======================================================================== INFERENCJA I SCORING
@torch.no_grad()
def logp(
    model: nn.Module,
    ws: Sequence[str],
    bs: Optional[int] = None,
    device: Optional[torch.device] = None,
) -> list[float]:
    """Dokladne log P_LM(w) = sum_t log P(c_t | c_<t) z sortowaniem po dlugosci (mniej paddingu)."""
    model.eval()
    if not ws:
        return []
    if device is None:
        device = next(model.parameters()).device
    if bs is None:
        bs = 4096 if device.type == "cuda" else 1024

    indexed = sorted(enumerate(ws), key=lambda kv: len(kv[1]))
    out = [0.0] * len(ws)
    for b in range(0, len(indexed), bs):
        chunk = indexed[b : b + bs]
        seqs = [encode(w) for _, w in chunk]
        x = batchify(seqs).to(device, non_blocking=(device.type == "cuda"))
        logits = model(x[:, :-1]).float()
        lp = torch.log_softmax(logits, dim=-1)
        tgt = x[:, 1:]
        ll = (lp.gather(2, tgt.unsqueeze(-1)).squeeze(-1) * (tgt != PAD)).sum(dim=1).tolist()
        for (orig_i, _), val in zip(chunk, ll):
            out[orig_i] = val
    return out


def lse(a: np.ndarray) -> float:
    m = float(np.max(a))
    return m + float(np.log(np.sum(np.exp(a - m))))


def build_eval_cache(
    model: nn.Module,
    words: Sequence[str],
    resources: CorpusResources,
    bs: Optional[int] = None,
) -> dict[str, tuple[list[str], np.ndarray, np.ndarray, list[Optional[list[str]]]]]:
    """Liczy logp dla wszystkich slow i ich kandydatow w JEDNYM zbatchowanym przebiegu GPU/CPU.
    Pozwala potem testowac dziesiatki wartosci lambda i wag hybrydy w ulamku sekundy."""
    norm_words = sorted({w.lower() for w in words})
    per_word_cands: dict[str, dict[str, tuple[float, list[str]]]] = {}
    all_strings: set[str] = set()

    for w in norm_words:
        bad = [c for c in w if c not in stoi]
        if bad:
            raise ValueError(f"Znaki spoza alfabetu modelu: {bad} w {w!r}")
        cands = resources.candidates(w)
        per_word_cands[w] = cands
        all_strings.add(w)
        all_strings.update(cands.keys())

    unique_list = list(all_strings)
    lp_values = logp(model, unique_list, bs=bs)
    lp_map = dict(zip(unique_list, lp_values))

    cache = {}
    for w in norm_words:
        cands = per_word_cands[w]
        ws = [w] + list(cands.keys())
        lps = np.array([lp_map[x] for x in ws], dtype=np.float64)
        costs = np.array([0.0] + [cands[x][0] for x in cands], dtype=np.float64)
        rules: list[Optional[list[str]]] = [None] + [cands[x][1] for x in cands]
        cache[w] = (ws, lps, costs, rules)
    return cache


def score_word(
    model: nn.Module,
    w: str,
    lam: float,
    resources: CorpusResources,
    cache: dict,
) -> dict:
    w = w.lower()
    if w not in cache:
        cands = resources.candidates(w)
        ws = [w] + list(cands.keys())
        lps = np.array(logp(model, ws), dtype=np.float64)
        costs = np.array([0.0] + [cands[x][0] for x in cands], dtype=np.float64)
        cache[w] = (ws, lps, costs, [None] + [cands[x][1] for x in cands])
    ws, lps, costs, rules = cache[w]
    if len(ws) == 1:
        return dict(word=w, p_err=0.0, best="—", cat="—", dlogp=float("nan"), n_cands=0, logp=float(lps[0]))
    S = lps - lam * costs
    p_ok = math.exp(S[0] - lse(S))
    k = 1 + int(np.argmax(S[1:]))
    return dict(
        word=w,
        p_err=1.0 - p_ok,
        best=ws[k],
        cat="+".join(dict.fromkeys(rules[k] or [])),
        dlogp=float(S[k] - S[0]),
        n_cands=len(ws) - 1,
        logp=float(lps[0]),
    )


def make_lm_scorer(
    model: nn.Module,
    resources: CorpusResources,
    lam: float = 1.0,
    eval_cache: Optional[dict] = None,
) -> Callable[[str], float]:
    """Tworzy scorer(word) -> log-odds bledu. Jesli podano eval_cache, dziala bez odpytywania sieci."""
    local_cache: dict[str, float] = {}

    def scorer(word: str) -> float:
        w = word.lower()
        if w in local_cache:
            return local_cache[w]
        if eval_cache is not None and w in eval_cache:
            ws, lps, costs, _ = eval_cache[w]
            if len(ws) == 1:
                local_cache[w] = NO_CAND_SCORE
            else:
                S = lps - lam * costs
                local_cache[w] = float(lse(S[1:]) - S[0])
            return local_cache[w]

        bad = [c for c in w if c not in stoi]
        if bad:
            raise ValueError(f"Znaki spoza alfabetu modelu: {bad} w {word!r}")
        cands = resources.candidates(w)
        if not cands:
            local_cache[w] = NO_CAND_SCORE
        else:
            ws = [w] + list(cands.keys())
            S = np.array(logp(model, ws), dtype=np.float64) - lam * np.array(
                [0.0] + [cands[x][0] for x in cands], dtype=np.float64
            )
            local_cache[w] = float(lse(S[1:]) - S[0])
        return local_cache[w]

    return scorer


# ======================================================================== HYBRYDA
TRAP_PATTERNS = [
    (r"rz", 1.0), (r"ż", 1.0), (r"ó", 1.0),
    (r"ch", 1.0), (r"(?<!c)h", 1.0),
    (r"ą", 1.0), (r"ę", 1.0),
    (r"[ćńśź]", 0.7), (r"(?:ci|ni|si|zi)(?=[aeiouyąęó])", 0.7),
    (r"drz|dż", 0.8), (r"szcz", 0.5),
    (r"ji|ii", 0.5),
]
HYBRID_WEIGHTS = dict(lm=1.0, traps=1.5, logfreq=-0.4, length=0.15, emp=0.0)


def strip_diacritics(s: str) -> str:
    return s.translate(_DIACRITICS_TRANS)


def trap_count(w: str) -> float:
    return sum(wt * len(re.findall(p, w)) for p, wt in TRAP_PATTERNS)


def empirical_error_feature(w: str, resources: CorpusResources) -> float:
    base = resources.fullfreq.get(w, 0)
    sw = strip_diacritics(w)
    err = sum(
        resources.fullfreq.get(c, 0)
        for c in resources.candidates(w, compound=False)
        if strip_diacritics(c) != sw
    )
    return math.log1p(1000.0 * err / (base + err + 1.0))


def hybrid_features(lm_scorer: Callable[[str], float], word: str, resources: CorpusResources) -> dict[str, float]:
    w = word.lower()
    return dict(
        lm=max(lm_scorer(w), -15.0),
        traps=trap_count(w),
        logfreq=math.log1p(resources.fullfreq.get(w, 0)),
        length=float(len(w)),
        emp=empirical_error_feature(w, resources),
    )


def make_hybrid_scorer(
    lm_scorer: Callable[[str], float],
    resources: CorpusResources,
    weights: Optional[dict[str, float]] = None,
) -> Callable[[str], float]:
    W = dict(HYBRID_WEIGHTS)
    W.update(weights or {})
    feat_cache: dict[str, dict[str, float]] = {}
    score_cache: dict[str, float] = {}

    def get_feats(word: str) -> dict[str, float]:
        w = word.lower()
        if w not in feat_cache:
            feat_cache[w] = hybrid_features(lm_scorer, w, resources)
        return feat_cache[w]

    def scorer(word: str) -> float:
        w = word.lower()
        if w not in score_cache:
            f = get_feats(w)
            score_cache[w] = float(sum(W[k] * f[k] for k in W))
        return score_cache[w]

    scorer.features = get_feats  # type: ignore[attr-defined]
    return scorer


# ======================================================================== KOMPATYBILNOSC Z test_ortography_benchmarks.py
_DEFAULT_RESOURCES: Optional[CorpusResources] = None


def _get_default_resources(
    freq_path: Optional[str] = None,
    dict_prefix: Optional[str] = None,
    filter_mode: Optional[str] = None,
) -> CorpusResources:
    global _DEFAULT_RESOURCES
    if _DEFAULT_RESOURCES is None or freq_path or dict_prefix or filter_mode:
        _DEFAULT_RESOURCES = CorpusResources(
            freq_path=freq_path or os.path.join(BASE, "pl_full.txt"),
            dict_prefix=dict_prefix or os.path.join(BASE, "dict", "index"),
            filter_mode=filter_mode,
        )
    return _DEFAULT_RESOURCES


def load_scorer(
    lam: float = 1.0,
    model_path: Optional[str] = None,
    freq_path: Optional[str] = None,
    dict_prefix: Optional[str] = None,
    filter_mode: Optional[str] = None,
    device: str = "auto",
) -> Callable[[str], float]:
    resources = _get_default_resources(freq_path, dict_prefix, filter_mode)
    model = load_model_checkpoint(model_path or os.path.join(BASE, "charlm.pt"), device=device)
    return make_lm_scorer(model, resources, lam=lam)


def load_hybrid_scorer(
    weights: Optional[dict[str, float]] = None,
    lam: float = 1.0,
    model_path: Optional[str] = None,
    freq_path: Optional[str] = None,
    dict_prefix: Optional[str] = None,
    filter_mode: Optional[str] = None,
    device: str = "auto",
) -> Callable[[str], float]:
    resources = _get_default_resources(freq_path, dict_prefix, filter_mode)
    lm = load_scorer(lam=lam, model_path=model_path, freq_path=freq_path, dict_prefix=dict_prefix,
                     filter_mode=filter_mode, device=device)
    return make_hybrid_scorer(lm, resources, weights=weights)


# ======================================================================== CLI
TEST_WORDS = """rzeka król chleb drzwi słońce wziąć ludziom ciasto
gżegżółka rzeżucha pszenica bukszpan wehikuł szczegół wiewiórka żółw chrząszcz piegża gzik rzodkiewka
tętnica pieniądze kąpiel gołąb miękki stempel kompot
niedźwiedź źdźbło dżdżownica drzemka dżem siano ściana jeździć
łaska może kąt pąk błąd
córka wąż książka mężczyzna wyjątek chrzan huśtawka ćma kałuża żądło""".split()


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Trening i ocena znakowego mini-LM dla polskiej ortografii.")
    p.add_argument("--seed", type=int, default=1234)
    p.add_argument("--top-words", type=int, default=80_000)
    p.add_argument("--n-tokens", type=int, default=250_000)
    p.add_argument("--freq-power", type=float, default=0.5)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch", type=int, default=None)
    p.add_argument("--lr", type=float, default=4e-3)
    p.add_argument("--weight-decay", type=float, default=0.0)
    p.add_argument("--emb", type=int, default=64)
    p.add_argument("--hid", type=int, default=128)
    p.add_argument("--layers", type=int, default=2)
    p.add_argument("--drop", type=float, default=0.1)
    p.add_argument("--rnn-type", choices=["GRU", "LSTM"], default="GRU")
    p.add_argument("--val-frac", type=float, default=0.02)
    p.add_argument("--device", default="auto")
    p.add_argument("--no-amp", action="store_true")
    p.add_argument("--lam", type=float, default=1.0)
    p.add_argument("--filter", choices=["dict", "freq", "none"], default=None)
    p.add_argument("--valid-min-count", type=int, default=5)
    p.add_argument("--valid-min-ratio", type=float, default=0.05)
    p.add_argument("--freq-path", default=os.path.join(BASE, "pl_full.txt"))
    p.add_argument("--model-path", default=os.path.join(BASE, "charlm.pt"))
    p.add_argument("--dict-prefix", default=os.path.join(BASE, "dict", "index"))
    p.add_argument("--retrain", action="store_true")
    p.add_argument("--hybrid", action="store_true")
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    resources = CorpusResources(
        freq_path=args.freq_path,
        dict_prefix=args.dict_prefix,
        filter_mode=args.filter,
        valid_min_count=args.valid_min_count,
        valid_min_ratio=args.valid_min_ratio,
    )
    cfg = TrainConfig(
        seed=args.seed,
        top_words=args.top_words,
        n_tokens=args.n_tokens,
        freq_power=args.freq_power,
        epochs=args.epochs,
        batch=args.batch,
        lr=args.lr,
        weight_decay=args.weight_decay,
        emb=args.emb,
        hid=args.hid,
        layers=args.layers,
        drop=args.drop,
        rnn_type=args.rnn_type,
        val_frac=args.val_frac,
        device=args.device,
        use_amp=False if args.no_amp else "auto",
    )
    model, metrics = train_model(cfg, resources, save_path=args.model_path, force_retrain=args.retrain)
    print("Metryki treningu:", metrics)

    eval_cache = build_eval_cache(model, TEST_WORDS, resources)
    res = sorted((score_word(model, w, args.lam, resources, eval_cache) for w in TEST_WORDS), key=lambda r: -r["p_err"])
    lines = [
        "| Poz. | Słowo poprawne | Ryzyko błędu (%) | Najbardziej kuszący błąd | Kategoria pułapki | Delta logP |",
        "|---:|---|---:|---|---|---:|",
    ]
    for i, r in enumerate(res, 1):
        dl = "—" if math.isnan(r["dlogp"]) else f"{r['dlogp']:+.2f}"
        lines.append(f"| {i} | {r['word']} | {r['p_err']*100:.1f} | {r['best']} | {r['cat']} | {dl} |")
    print(f"\n=== ranking LM (lambda={args.lam}) ===\n" + "\n".join(lines))

    if args.hybrid:
        lm_sc = make_lm_scorer(model, resources, lam=args.lam, eval_cache=eval_cache)
        hy = make_hybrid_scorer(lm_sc, resources)
        rows = sorted(((hy(w), w, hy.features(w)) for w in TEST_WORDS), key=lambda r: -r[0])
        hl = ["| Poz. | Słowo | Hybryda | LM | pułapki | ln(freq) | dł. | emp |", "|---:|---|---:|---:|---:|---:|---:|---:|"]
        for i, (s, w, f) in enumerate(rows, 1):
            hl.append(f"| {i} | {w} | {s:.2f} | {f['lm']:.2f} | {f['traps']:.1f} | {f['logfreq']:.1f} | {int(f['length'])} | {f['emp']:.2f} |")
        print("\n=== ranking HYBRYDA ===\n" + "\n".join(hl))


if __name__ == "__main__":
    main()