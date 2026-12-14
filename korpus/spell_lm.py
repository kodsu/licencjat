#!/usr/bin/env python3
"""Prototyp oceny podatnosci polskich slow na bledy ortograficzne (znakowy mini-LM, GRU)."""
import re, sys, math, random, itertools, os, json
import numpy as np
import torch, torch.nn as nn

SEED = 1234
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
torch.set_num_threads(max(1, os.cpu_count() or 1))

FREQ_PATH = "pl_full.txt"
MODEL_PATH = "charlm.pt"
TOP_WORDS = 80_000          # ile najczestszych slow bierzemy do slownika treningowego
N_TOKENS = 250_000          # ile wystapien slow w zbiorze treningowym
FREQ_POWER = 0.5            # skalowanie podpierwiastkowe frekwencji
EPOCHS = 2
BATCH = 256
LR = 4e-3

ALPHABET = "abcdefghijklmnopqrstuvwxyząćęłńóśźż"
PAD, BOS, EOS = 0, 1, 2
itos = ["<PAD>", "<BOS>", "<EOS>"] + list(ALPHABET)
stoi = {c: i for i, c in enumerate(itos)}
WORD_RE = re.compile(r"^[a-ząćęłńóśźż]{2,20}$")
VOWELS = set("aeiouyąęó")

# ---------------------------------------------------------------- dane
def load_corpus():
    words, counts = [], []
    with open(FREQ_PATH, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) != 2:
                continue
            w, c = p[0].lower(), int(p[1])
            if WORD_RE.match(w):
                words.append(w); counts.append(c)
            if len(words) >= TOP_WORDS:
                break
    return words, np.array(counts, dtype=np.float64)

FULLFREQ = {}
VALID_MIN_COUNT = 5        # kandydat musi wystepowac w korpusie co najmniej tyle razy...
VALID_MIN_RATIO = 0.05     # ...i byc co najmniej 5% tak czestym jak slowo bazowe (odsiewa literowki typu 'moze')

def load_fullfreq():
    with open(FREQ_PATH, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) == 2:
                FULLFREQ[p[0].lower()] = FULLFREQ.get(p[0].lower(), 0) + int(p[1])

def load_hunspell():
    global HUNSPELL
    from spylls.hunspell import Dictionary      # pip install spylls
    HUNSPELL = Dictionary.from_files("dict/index")   # pl: index.aff + index.dic (wooorm/dictionaries)

def is_valid_word(cand, base):
    """Czy kandydat jest poprawna forma (a nie bledem)? Wtedy nie jest 'bledem'."""
    if FILTER == "dict":
        return HUNSPELL.lookup(cand)
    c = FULLFREQ.get(cand, 0)
    return c >= VALID_MIN_COUNT and c >= VALID_MIN_RATIO * FULLFREQ.get(base, 0)

def make_training_set(words, counts):
    p = counts ** FREQ_POWER
    p /= p.sum()
    rng = np.random.default_rng(SEED)
    idx = rng.choice(len(words), size=N_TOKENS, p=p)   # czestosc w zbiorze ~ freq^0.5
    return [words[i] for i in idx], p

def encode(w):
    return [BOS] + [stoi[c] for c in w] + [EOS]

def batchify(seqs):
    L = max(len(s) for s in seqs)
    x = torch.full((len(seqs), L), PAD, dtype=torch.long)
    for i, s in enumerate(seqs):
        x[i, :len(s)] = torch.tensor(s)
    return x

# ---------------------------------------------------------------- model
class CharLM(nn.Module):
    def __init__(self, V, emb=64, hid=128, layers=2, drop=0.1):
        super().__init__()
        self.emb = nn.Embedding(V, emb, padding_idx=PAD)
        self.rnn = nn.GRU(emb, hid, num_layers=layers, batch_first=True, dropout=drop)
        self.drop = nn.Dropout(drop)
        self.out = nn.Linear(hid, V)
    def forward(self, x):
        h, _ = self.rnn(self.drop(self.emb(x)))
        return self.out(self.drop(h))

def train(model, train_words):
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    lossf = nn.CrossEntropyLoss(ignore_index=PAD)
    enc = [encode(w) for w in train_words]
    steps = EPOCHS * math.ceil(len(enc) / BATCH)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=LR, total_steps=steps)
    model.train(); step = 0
    for ep in range(EPOCHS):
        order = np.random.permutation(len(enc)); tot = 0; n = 0
        for b in range(0, len(order), BATCH):
            x = batchify([enc[i] for i in order[b:b + BATCH]])
            logits = model(x[:, :-1])
            loss = lossf(logits.reshape(-1, logits.size(-1)), x[:, 1:].reshape(-1))
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); step += 1
            tot += loss.item(); n += 1
            if step % 200 == 0:
                print(f"  ep {ep+1} step {step}/{steps} loss {tot/n:.4f}", flush=True)
        print(f"epoka {ep+1}: sredni loss {tot/n:.4f}", flush=True)

@torch.no_grad()
def logp(model, ws, bs=1024):
    """Dokladne log P_LM(w) = sum_t log P(c_t | c_<t) wlacznie z <EOS>."""
    model.eval(); res = []
    for b in range(0, len(ws), bs):
        chunk = ws[b:b + bs]
        x = batchify([encode(w) for w in chunk])
        lp = torch.log_softmax(model(x[:, :-1]), -1)
        tgt = x[:, 1:]
        ll = lp.gather(2, tgt.unsqueeze(-1)).squeeze(-1)
        ll = ll * (tgt != PAD)
        res.extend(ll.sum(1).tolist())
    return res

# ---------------------------------------------------------------- generator bledow
RULES = [ 
    # usuniętę e/ę, a/ą i inne, tabela zorientowana na tak samo brzmiące pomyłki 
    ("RZ_Z", [("rz", "ż")], 1.0),
    ("CH_H", [("ch", "h")], 1.0),
    ("O_U", [("ó", "u")], 1.0),
    ("NASAL", [ ("ę", "em"), ("ę", "en"),
               ("ą", "oł"), ("ą", "om"), ("ą", "on")], 1.0),
    ("SOFTENING", [("ć", "ci"), ("ń", "ni"), ("ś", "si"), ("ź", "zi")], 1.0),
    ("DRZ_DZ", [("drz", "dż")], 1.2),
    ("OTHER", [("i", "ii"), ("ii", "ji"), ("i", "ji"),("ż", "sz"), ("rz", "sz")], 1.5),
]
SOFT_ICHARS = {"ci", "ni", "si", "zi"}
# --filter dict (domyslnie, jesli jest slownik Hunspell) | freq | none
FILTER = sys.argv[sys.argv.index("--filter") + 1] if "--filter" in sys.argv else (
    "dict" if os.path.exists("dict/index.dic") else "freq")
DROP_VALID = FILTER != "none"
HUNSPELL = None

# lista skierowanych zamian (z, na, regula, koszt) - dwukierunkowo
DIRECTED = []
for name, pairs, cost in RULES:
    for a, b in pairs:
        DIRECTED.append((a, b, name, cost))
        DIRECTED.append((b, a, name, cost))

def single_edits(w):
    """Wszystkie pojedyncze edycje: (start, end, zamiennik, regula, koszt)."""
    out = []
    for a, b, name, cost in DIRECTED:
        for m in re.finditer("(?=" + re.escape(a) + ")", w):
            i = m.start(); j = i + len(a)
            # zmiekczenie ci/ni/si/zi -> ć/ń/ś/ź tylko gdy po 'i' jest samogloska
            if name == "SOFTENING" and a in SOFT_ICHARS:
                if not (j < len(w) and w[j] in VOWELS):
                    continue
            out.append((i, j, b, name, cost))
    return out

def candidates(w, max_cands=4000):
    """Zbior C(w): bledy pojedyncze i zlozone (2 rozlaczne zamiany). -> {slowo: (koszt, [reguly])}"""
    E = single_edits(w)
    best = {}
    def add(word, cost, rules):
        if word == w or not word:
            return
        if word not in best or cost < best[word][0]:
            best[word] = (cost, rules)
    for (i, j, b, n, c) in E:
        add(w[:i] + b + w[j:], c, [n])
    for e1, e2 in itertools.combinations(E, 2):
        if e1[0] > e2[0]:
            e1, e2 = e2, e1
        if e1[1] > e2[0]:        # zachodza na siebie
            continue
        word = w[:e1[0]] + e1[2] + w[e1[1]:e2[0]] + e2[2] + w[e2[1]:]
        add(word, e1[4] + e2[4], [e1[3], e2[3]])
    items = list(best.items())
    if DROP_VALID:
        items = [kv for kv in items if not is_valid_word(kv[0], w)]
    if len(items) > max_cands:
        items.sort(key=lambda kv: kv[1][0]); items = items[:max_cands]
    return dict(items)

# ---------------------------------------------------------------- scoring
def lse(a):
    m = np.max(a); return m + np.log(np.sum(np.exp(a - m)))

def score_word(model, w, lam, cache):
    if w not in cache:
        C = candidates(w)
        ws = [w] + list(C.keys())
        lps = np.array(logp(model, ws))
        costs = np.array([0.0] + [C[x][0] for x in C])
        rules = [None] + [C[x][1] for x in C]
        cache[w] = (ws, lps, costs, rules)
    ws, lps, costs, rules = cache[w]
    S = lps - lam * costs
    if len(ws) == 1:                       # brak kandydatów błędu
        return dict(word=w, p_err=0.0, best="—", cat="—",
                    dlogp=float("nan"), n_cands=0, logp=float(lps[0]))
    p_ok = math.exp(S[0] - lse(S))
    k = 1 + int(np.argmax(S[1:]))
    cat = "+".join(dict.fromkeys(rules[k]))
    return dict(word=w, p_err=1 - p_ok, best=ws[k], cat=cat,
                dlogp=float(S[k] - S[0]), n_cands=len(ws) - 1, logp=float(lps[0]))

TEST_WORDS = """szczęście przyjaciel rozstrzygnąć hierarchia trzmiel rzeźbiarz
dźwig źrebię żołądź bezwzględny chrapać szczypiorek
ćwiartka uśmiech chociaż jeżeli podróż zdrój
wszechświat ogórek brzoza łódź ósmy kożuch
śmierć bąbel wąsy pierwiastek ażeby trzcina""".split()

def main():
    words, counts = load_corpus()
    load_fullfreq()
    if FILTER == "dict": load_hunspell()
    print("filtr poprawnych form:", FILTER)
    print(f"slownik: {len(words)} slow z {FREQ_PATH}")
    train_words, p = make_training_set(words, counts)
    from collections import Counter
    cnt = Counter(train_words)
    print("wystapienia w zbiorze treningowym:",
          {w: cnt.get(w, 0) for w in ["rzeka", "drzwi", "wziąć", "gżegżółka", "piegża", "bukszpan", "rzeżucha", "gzik"]})
    print(f"zbior treningowy: {len(train_words)} wystapien, {len(cnt)} roznych slow")

    model = CharLM(len(itos))
    print("parametry:", sum(p.numel() for p in model.parameters()))
    if os.path.exists(MODEL_PATH) and "--retrain" not in sys.argv:
        model.load_state_dict(torch.load(MODEL_PATH))
    else:
        train(model, train_words)
        torch.save(model.state_dict(), MODEL_PATH)

    # --- sanity: log P podstawowe
    for w in ["rzeka", "gżegżółka", "grzegrzółka", "gżegżułka"]:
        print(f"  logP({w}) = {logp(model, [w])[0]:.2f}")

    lam = float(sys.argv[sys.argv.index("--lam") + 1]) if "--lam" in sys.argv else 1.0
    cache = {}
    print("\n=== sanity vs lambda ===")
    for l in [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]:
        a = score_word(model, "rzeka", l, cache); b = score_word(model, "gżegżółka", l, cache)
        print(f"lambda={l:4}: rzeka P(blad)={a['p_err']*100:5.1f}% ({a['best']}) | "
              f"gżegżółka P(blad)={b['p_err']*100:5.1f}% top={b['best']} dlogP={b['dlogp']:+.2f}")

    print(f"\n=== ranking dla lambda={lam} ===")
    res = [score_word(model, w, lam, cache) for w in TEST_WORDS]
    res.sort(key=lambda r: -r["p_err"])
    lines = ["| Poz. | Słowo poprawne | Ryzyko błędu (%) | Najbardziej kuszący błąd | Kategoria pułapki | Delta logP |",
             "|---:|---|---:|---|---|---:|"]
    
    for i, r in enumerate(res, 1):
        dl = "—" if r["dlogp"] != r["dlogp"] else f"{r['dlogp']:+.2f}"
        lines.append(f"| {i} | {r['word']} | {r['p_err']*100:.1f} | {r['best']} | {r['cat']} |{dl} |")
    table = "\n".join(lines)
    print(table)
    open(f"ranking_{FILTER}.md", "w", encoding="utf-8").write(table + "\n")
    json.dump(res, open(f"ranking_{FILTER}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)



if __name__ == "__main__":
    main()