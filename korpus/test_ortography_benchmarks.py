"""
test_orthography_benchmarks.py

Ustandaryzowany zestaw testów rankingowych (Spearman rho) i separacyjnych (ROC-AUC)
dla modeli oceniających podatność polskich słów na błędy ortograficzne.

Uruchomienie:
    pytest -v -s test_orthography_benchmarks.py
lub bezpośrednio jako raport CLI:
    python test_orthography_benchmarks.py
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable, Sequence

try:
    import pytest
except ImportError:  # pozwala uruchamiać plik bez pytesta (python test_orthography_benchmarks.py)
    pytest = None  # type: ignore[assignment]


# Typ funkcji ocenianej: słowo -> wynik trudności (WYŻSZY = większe ryzyko błędu)
ScorerFn = Callable[[str], float]


@dataclass(frozen=True)
class RankingBenchmark:
    name: str
    reference: str
    input_words: tuple[str, ...]
    expected_order: tuple[str, ...]  # od NAJTRUDNIEJSZEGO (index 0) do NAJŁATWIEJSZEGO
    min_spearman: float = 0.50


@dataclass(frozen=True)
class SeparationBenchmark:
    name: str
    hard_words: tuple[str, ...]
    ordinary_words: tuple[str, ...]
    min_roc_auc: float = 0.85


# =============================================================================
# ZESTAWY RANKINGOWE (expected_order: najtrudniejsze -> najłatwiejsze)
# =============================================================================

RANKING_BENCHMARKS: tuple[RankingBenchmark, ...] = (
    RankingBenchmark(
        name="set_1_gemini_neon",
        reference="Gemini Neon",
        input_words=(
            "dom", "woda", "okno", "trawa", "most", "szkoła",
            "żółtodziób", "hipochondryk", "brzuchomówca", "tchórz", "zmierzch", "wachlarz",
            "bezszelestny", "mrzonka", "grząski", "kombajn", "pociąg", "błażeństwo",
            "gwóźdź", "krzew", "rzeźnik", "kwiat", "liść", "deszcz",
            "wróżba", "hałas", "orzech", "chmura", "burza", "stół",
        ),
        expected_order=(
            "żółtodziób", "bezszelestny", "hipochondryk", "brzuchomówca", "gwóźdź",
            "tchórz", "mrzonka", "zmierzch", "wróżba", "grząski",
            "wachlarz", "błażeństwo", "krzew", "rzeźnik", "kombajn",
            "orzech", "hałas", "pociąg", "chmura", "burza",
            "stół", "deszcz", "kwiat", "liść", "szkoła",
            "trawa", "most", "okno", "woda", "dom",
        ),
        min_spearman=0.60,
    ),
    RankingBenchmark(
        name="set_2_chatgpt",
        reference="ChatGPT",
        input_words=(
            "porzeczka", "filiżanka", "wahadło", "rzemiosło", "skuwka",
            "marzenie", "hańba", "sprężyna", "korytarz", "zuchwałość",
            "krużganek", "nastrój", "archiwum", "żarówka", "kaftan",
            "próżnia", "gorączka", "zasuwka", "błahostka", "oranżada",
            "rzeźba", "życiorys", "chrzciny", "pszczoła", "bagaż",
            "przestwór", "dżungla", "hołota", "rzodki", "wybiórczy",
        ),
        expected_order=(
            "krużganek", "rzemiosło", "przestwór", "wybiórczy", "błahostka",
            "chrzciny", "zuchwałość", "porzeczka", "sprężyna", "pszczoła",
            "rzeźba", "zasuwka", "skuwka", "hańba", "próżnia",
            "oranżada", "życiorys", "dżungla", "wahadło", "korytarz",
            "filiżanka", "gorączka", "marzenie", "nastrój", "żarówka",
            "bagaż", "archiwum", "hołota", "kaftan", "rzodki",
        ),
        min_spearman=0.45,
    ),
    RankingBenchmark(
        name="set_3_claude_sonnet",
        reference="Claude Sonnet 5.5",
        input_words=(
            "szczęście", "przyjaciel", "rozstrzygnąć", "hierarchia", "trzmiel", "rzeźbiarz",
            "dźwig", "źrebię", "żołądź", "bezwzględny", "chrapać", "szczypiorek",
            "ćwiartka", "uśmiech", "chociaż", "jeżeli", "podróż", "zdrój",
            "wszechświat", "ogórek", "brzoza", "łódź", "ósmy", "kożuch",
            "śmierć", "bąbel", "wąsy", "pierwiastek", "ażeby", "trzcina",
        ),
        expected_order=(
            "rozstrzygnąć", "szczypiorek", "trzmiel", "źrebię", "dźwig",
            "żołądź", "rzeźbiarz", "hierarchia", "bezwzględny", "szczęście",
            "wszechświat", "chrapać", "zdrój", "kożuch", "brzoza",
            "ażeby", "jeżeli", "ćwiartka", "trzcina", "przyjaciel",
            "pierwiastek", "podróż", "chociaż", "ogórek", "łódź",
            "uśmiech", "śmierć", "ósmy", "bąbel", "wąsy",
        ),
        min_spearman=0.45,
    ),
    # --- NOWY ZESTAW 4: Wyjątki fonotaktyczne, trudne zbitki vs wysoka frekwencja ---
    RankingBenchmark(
        name="set_4_exceptions_and_clusters",
        reference="Curated (wyjątki i zbitki)",
        input_words=(
            "kot", "las", "rzeka", "chleb", "drzwi", "ściana",
            "gżegżółka", "rzeżucha", "piegża", "dżdżownica", "wehikuł", "chrząszcz",
            "bukszpan", "źdźbło", "szczegół", "wsuwka", "kształt", "pszenica",
            "tętnica", "północ", "wiewiórka", "rzodkiewka", "stempel", "gołąb",
            "żółw", "drzemka", "jeździć", "pieniądze", "kompot", "dżem",
        ),
        expected_order=(
            "gżegżółka",   # podwójny wyjątek g+ż + ó
            "rzeżucha",    # kumulacja rz, ż, ch w rzadkim słowie
            "piegża",      # rzadki wyjątek g+ż
            "dżdżownica",  # zbitka dż+dż
            "wehikuł",     # obce h + u
            "chrząszcz",   # kumulacja ch, rz, ą, szcz
            "bukszpan",    # wyjątek sz po k
            "źdźbło",      # rzadka zbitka ź+dź+b+ł
            "wsuwka",      # wyjątek -uwka (analogia do -ówka)
            "szczegół",    # częsty błąd ó/u + szcz
            "pszenica",    # wyjątek sz po p
            "kształt",     # wyjątek sz po k
            "rzodkiewka",  # rz + ubezdźwięcznienia d/w
            "stempel",     # pułapka em vs ę w zapożyczeniu
            "tętnica",     # nosówka ę przed t
            "wiewiórka",   # ó + miękkie w (ale dobrze osłuchane)
            "drzemka",     # drz vs dż
            "gołąb",       # ą + ubezdźwięcznienie b
            "północ",      # ó + ł
            "jeździć",     # kumulacja zmiękczeń ź, dź, ć
            "żółw",        # ż + ó + w, ale bardzo znane ze szkoły
            "pieniądze",   # ą + dz, wysoka frekwencja
            "kompot",      # om vs ą, wysoka frekwencja
            "dżem",        # dż vs drz, krótkie i częste
            "ściana",      # ś + ci, bardzo częste
            "drzwi",       # drz, ekstremalnie częste
            "chleb",       # ch + b, ekstremalnie częste
            "rzeka",       # rz, kotwica wysokiej frekwencji
            "las",         # zapis fonetyczny
            "kot",         # zapis fonetyczny
        ),
        min_spearman=0.60,
    ),
    # --- NOWY ZESTAW 5: Realne pułapki korpusowe (nosówki, h w środku, ubezdźwięcznienia) ---
    RankingBenchmark(
        name="set_5_real_world_traps",
        reference="Curated (pułapki w realnych tekstach)",
        input_words=(
            "mama", "lato", "noga", "kawa", "pies", "ziemia",
            "hemoglobina", "hiperbola", "wziąć", "mężczyzna", "niedźwiedź", "żołnierz",
            "później", "narzędzie", "bohater", "alkohol", "wkrótce", "również",
            "drużyna", "rzadki", "kąpiel", "tłumacz", "pamięć", "historia",
            "krótki", "gorący", "książka", "córka", "król", "słońce",
        ),
        expected_order=(
            "hemoglobina",  # obce h w rzadkim terminie
            "hiperbola",    # obce h, niższa frekwencja
            "mężczyzna",    # ubezdźwięcznienie ż przed cz (męszczyzna) + ę
            "niedźwiedź",   # podwójne dź + ubezdźwięcznienie
            "wziąć",        # bardzo częsty realny błąd (wziąść / wziąźć)
            "żołnierz",     # ż + ł + rz
            "później",      # ó + ź + ni
            "narzędzie",    # rz + ę + dzi
            "bohater",      # h w śródgłosie (częste *bochater)
            "alkohol",      # h w śródgłosie (częste *alkochol)
            "wkrótce",      # ó + t (ubezdźwięcznienie / analogia)
            "również",      # ó + ż (częste *równierz / *ruwnież)
            "drużyna",      # u + ż (częste *dróżyna)
            "rzadki",       # rz + d->t
            "kąpiel",       # ą przed p (słychać om)
            "tłumacz",      # ł + u + cz
            "pamięć",       # ę + ć
            "historia",     # h w nagłosie, bardzo wysoka frekwencja
            "krótki",       # ó, ale częste i wymienne (krótszy/skrót)
            "gorący",       # ą, wysoka frekwencja
            "książka",      # ą + ż->sz, bardzo znane ze szkoły
            "córka",        # ó, bardzo znane
            "król",         # ó, bardzo wysoka frekwencja
            "słońce",       # ł + ń, bardzo częste
            "ziemia",       # zmiękczenie zi, brak trudnej opozycji
            "pies",         # proste zmiękczenie
            "kawa",         # zapis fonetyczny
            "noga",         # zapis fonetyczny
            "lato",         # zapis fonetyczny
            "mama",         # zapis fonetyczny
        ),
        min_spearman=0.60,
    ),
)

# =============================================================================
# TEST SEPARACJI: 10 TRUDNYCH VS 10 ZWYCZAJNYCH
# =============================================================================

SEPARATION_BENCHMARKS: tuple[SeparationBenchmark, ...] = (
    SeparationBenchmark(
        name="hard_vs_ordinary_10x10",
        hard_words=(
            "gżegżółka",
            "hoży",
            "prószyć",
            "rzeżucha",
            "skuwka",
            "sufrażystka",
            "strużka",
            "chaszcze",
            "chomąto",
            "cherlawy",
        ),
        # Uzupełnione 10 słów zwyczajnych (5 czysto fonetycznych + 5 częstych z ortografią)
        ordinary_words=(
            "dom",
            "woda",
            "okno",
            "las",
            "kot",
            "rzeka",
            "chleb",
            "król",
            "szkoła",
            "drzwi",
        ),
        min_roc_auc=0.85,
    ),
)


# =============================================================================
# METRYKI (CZYSTY PYTHON, BEZ SCIPY)
# =============================================================================

def _average_ranks(values: Sequence[float]) -> list[float]:
    """Zwraca rangi z uśrednianiem remisów (1-based)."""
    indexed = sorted(enumerate(values), key=lambda pair: pair[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def spearman_rho(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Współczynnik korelacji rang Spearmana (obsługuje remisy)."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Sekwencje muszą mieć równą długość >= 2.")
    rx = _average_ranks(xs)
    ry = _average_ranks(ys)
    mean_x = sum(rx) / len(rx)
    mean_y = sum(ry) / len(ry)

    cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    var_x = sum((a - mean_x) ** 2 for a in rx)
    var_y = sum((b - mean_y) ** 2 for b in ry)
    if var_x == 0.0 or var_y == 0.0:
        return 0.0
    return cov / math.sqrt(var_x * var_y)


def roc_auc(hard_scores: Sequence[float], easy_scores: Sequence[float]) -> float:
    """Prawdopodobieństwo, że losowe słowo trudne dostanie wyższy score niż łatwe."""
    wins = 0.0
    total = len(hard_scores) * len(easy_scores)
    for h in hard_scores:
        for e in easy_scores:
            if h > e:
                wins += 1.0
            elif h == e:
                wins += 0.5
    return wins / total if total else 0.0


def evaluate_ranking(benchmark: RankingBenchmark, scorer: ScorerFn) -> dict:
    """Ocenia funkcję scorer na danym zestawie rankingowym i zwraca diagnostykę."""
    n = len(benchmark.expected_order)
    # Wyższy expected_score = trudniejsze słowo (index 0 -> n, index n-1 -> 1)
    expected_scores = [float(n - i) for i in range(n)]
    predicted_scores = [float(scorer(word)) for word in benchmark.expected_order]

    rho = spearman_rho(expected_scores, predicted_scores)

    # Pozycje (1 = najtrudniejsze) do znalezienia największych rozjazdów
    pred_order = sorted(
        benchmark.expected_order,
        key=lambda w: (-predicted_scores[benchmark.expected_order.index(w)], w),
    )
    pred_rank_map = {w: idx + 1 for idx, w in enumerate(pred_order)}
    disagreements = [
        (word, exp_idx + 1, pred_rank_map[word], predicted_scores[exp_idx])
        for exp_idx, word in enumerate(benchmark.expected_order)
    ]
    disagreements.sort(key=lambda row: abs(row[1] - row[2]), reverse=True)

    return {
        "name": benchmark.name,
        "reference": benchmark.reference,
        "spearman": rho,
        "predicted_order": pred_order,
        "top_mismatches": disagreements[:5],  # (słowo, oczekiwana_poz, Twoja_poz, score)
    }


def evaluate_separation(benchmark: SeparationBenchmark, scorer: ScorerFn) -> dict:
    hard_scores = {w: float(scorer(w)) for w in benchmark.hard_words}
    easy_scores = {w: float(scorer(w)) for w in benchmark.ordinary_words}
    auc = roc_auc(list(hard_scores.values()), list(easy_scores.values()))

    # Ile z top-K słów (K = len(hard_words)) to faktycznie słowa trudne
    k = len(benchmark.hard_words)
    combined = sorted(
        [(w, s, True) for w, s in hard_scores.items()]
        + [(w, s, False) for w, s in easy_scores.items()],
        key=lambda x: (-x[1], x[0]),
    )
    precision_at_k = sum(1 for _, _, is_hard in combined[:k] if is_hard) / k

    return {
        "name": benchmark.name,
        "roc_auc": auc,
        "precision_at_k": precision_at_k,
        "hard_scores": hard_scores,
        "easy_scores": easy_scores,
    }


# =============================================================================
# PODPIĘCIE TWOJEGO MODELU (TU PODMIEŃ NA SWÓJ IMPORT)
# =============================================================================

def get_model_scorer() -> ScorerFn:
    """
    Zwraca funkcję `scorer(word: str) -> float` (wyższy wynik = trudniejsze słowo).
    Podmień poniższy kod na import z własnego projektu, np.:

        from my_orthography.model import OrthographyScorer
        model = OrthographyScorer.load("checkpoints/mini_lm.pt")
        return lambda word: model.score_word(word).error_prob
    """
    from spell_lm import load_scorer
    return load_scorer(lam=1.0)


# =============================================================================
# TESTY PYTEST
# =============================================================================

def test_benchmark_data_integrity() -> None:
    """Sprawdza brak duplikatów i zgodność zbiorów wejściowych z oczekiwanymi."""
    for bm in RANKING_BENCHMARKS:
        assert len(bm.input_words) == len(set(bm.input_words)), f"Duplikaty w input: {bm.name}"
        assert len(bm.expected_order) == len(set(bm.expected_order)), f"Duplikaty w expected: {bm.name}"
        assert set(bm.input_words) == set(bm.expected_order), f"Niezgodne zbiory słów: {bm.name}"

    for sep in SEPARATION_BENCHMARKS:
        assert len(sep.hard_words) == len(set(sep.hard_words))
        assert len(sep.ordinary_words) == len(set(sep.ordinary_words))
        assert set(sep.hard_words).isdisjoint(set(sep.ordinary_words))


if pytest is not None:

    @pytest.fixture(scope="session")
    def scorer() -> ScorerFn:
        return get_model_scorer()

    @pytest.mark.parametrize("benchmark", RANKING_BENCHMARKS, ids=lambda b: b.name)
    def test_ranking_benchmark(benchmark: RankingBenchmark, scorer: ScorerFn) -> None:
        result = evaluate_ranking(benchmark, scorer)
        mismatches_str = ", ".join(
            f"{w} (exp #{exp} vs got #{got}, score={sc:.3f})"
            for w, exp, got, sc in result["top_mismatches"]
        )
        assert result["spearman"] >= benchmark.min_spearman, (
            f"[{benchmark.name} vs {benchmark.reference}] "
            f"Spearman rho = {result['spearman']:.3f} < {benchmark.min_spearman:.2f}. "
            f"Największe rozjazdy: {mismatches_str}"
        )

    @pytest.mark.parametrize("benchmark", SEPARATION_BENCHMARKS, ids=lambda b: b.name)
    def test_separation_benchmark(benchmark: SeparationBenchmark, scorer: ScorerFn) -> None:
        result = evaluate_separation(benchmark, scorer)
        assert result["roc_auc"] >= benchmark.min_roc_auc, (
            f"[{benchmark.name}] ROC-AUC = {result['roc_auc']:.3f} < {benchmark.min_roc_auc:.2f} "
            f"(Precision@K = {result['precision_at_k']:.2f})"
        )


# =============================================================================
# RAPORT CLI (python test_orthography_benchmarks.py)
# =============================================================================

def run_cli_report(scorer: ScorerFn) -> None:
    test_benchmark_data_integrity()
    print("=== RAPORT BENCHMARKÓW ORTOGRAFICZNYCH ===\n")

    rhos: list[float] = []
    for bm in RANKING_BENCHMARKS:
        res = evaluate_ranking(bm, scorer)
        rhos.append(res["spearman"])
        status = "PASS" if res["spearman"] >= bm.min_spearman else "FAIL"
        print(f"[{status}] {bm.name:<30} ({bm.reference:<35}) | Spearman rho = {res['spearman']:+.3f}")
        top3 = ", ".join(
            f"{w} (ref #{e} -> model #{g})" for w, e, g, _ in res["top_mismatches"][:3]
        )
        print(f"       Największe rozjazdy: {top3}")

    print(f"\nŚredni Spearman (wszystkie zestawy): {sum(rhos) / len(rhos):+.3f}\n")

    for sep in SEPARATION_BENCHMARKS:
        res = evaluate_separation(sep, scorer)
        status = "PASS" if res["roc_auc"] >= sep.min_roc_auc else "FAIL"
        print(
            f"[{status}] {sep.name:<30} | ROC-AUC = {res['roc_auc']:.3f} "
            f"| Precision@{len(sep.hard_words)} = {res['precision_at_k']:.2f}"
        )


if __name__ == "__main__":
    run_cli_report(get_model_scorer())