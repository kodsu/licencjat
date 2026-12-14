# ortoscore
Biblioteka oceniając a poprawność ortograficzną tekstu kandydata względem tesktu wzorcowego. Zwraca listę rekordów błędów (typ, słowo wzorca, miejsce w tekście, kontekst -- sąsiednie słowa), oraz podsumowanie liczbowe i pojedyczny wynik. 


## jak to działą 

1. Oba teksty są tokenizowane 
2. Dopawowanie tokenów (DP, align.py): para/brk / nabiar/ sklejenie / rozdzielenie. 
3. Dla sparsowancyh słów dopawowanie znaków z tabelą reguł rotograficznych. 
4. Rekordy błedów -> opcjonalna punktacja. 

 
```python
from ortoscore import analyze, evaluate, ScoringConfig, Config

a = analyze("Nie wierzcież, że to klechda czy humbug.",
            "nie wierzcież ,że to klehda czxy humbug.")
for e in a.errors:
    print(e.kind.value, e.ref, e.cand, e.prev_word, e.next_word, e.detail)
a.counts_by_category()   # {'case': 1, 'punctuation': 1, 'spelling': 1, 'typo': 1}

s = evaluate(ref, cand)                    # Score: A, B, total, error_rate, score 0..1
s.spelling_errors, s.typo_count            # A, B
evaluate(ref, cand, scoring=ScoringConfig(weights={**{c: 1.0 for c in ErrorCategory}, ErrorCategory.SPELLING: 2.0}))  # 2*A + B
```

Instalacja: `pip install .` (testy: `pip install .[dev] && pytest`).

 

| pole | znaczenie |
|---|---|
| `kind` | `ErrorKind` (tabela niżej); `kind.category` → `ErrorCategory` |
| `ref`, `cand` | forma wzorcowa / kandydata: słowo, znak, albo słowa połączone spacją (`None` gdy brak) |
| `ref_span`, `cand_span` | `[start, end)` w tekstach po NFC; `(p, p)` = miejsce, gdzie czegoś brakuje/dodano |
| `ref_tokens`, `cand_tokens` | indeksy tokenów (`Analysis.ref_tokens` / `cand_tokens`); `word_key` grupuje błędy jednego słowa |
| `prev_word`, `next_word` | sąsiednie słowa **wzorca** wokół błędu (= „para sąsiednich słów” dla interpunkcji, segmentacji, braków) |
| `detail` | dane typu: `rule` (`"ż→rz"`), `ref_fragment`, `cand_fragment`, `position` (w słowie bez łączników), `subtype`, `word_shift`, `positions` (wielkość liter) … |

`Analysis`: `.errors`, `.counts_by_kind()`, `.counts_by_category()`, `.errors_of(...)`, `.to_dict()` (JSON),
`.ref_tokens/.cand_tokens`, `.ops` (dopasowanie).

| kategoria | typy (`ErrorKind`) |
|---|---|
| `spelling` (A) | `rz_z`, `ch_h`, `o_u`, `nasal`, `softening`, `drz_dz`, `diacritic` |
| `typo` (B) | `typo_omission`, `typo_insertion`, `typo_substitution`, `typo_transposition` |
| `punctuation` | `punct_missing`, `punct_extra`, `punct_substituted`, `punct_misplaced` (`subtype`: `position` / `spacing`), `punct_order`, `punct_quote` (`subtype`: `missing` / `extra` / `substituted`) |
| `segmentation` | `seg_merged` (słowa sklejone), `seg_split` (słowo rozdzielone), `seg_hyphen` |
| `case` | `case_missing_capital`, `case_spurious_capital` (1 błąd na słowo) |
| `word` | `word_missing`, `word_extra`, `word_repeated` |

## Zasady liczenia

* Każde zastosowanie reguły = 1 błąd ortograficzny (`rzułf` vs `żółw`: `rz→ż`, `u→ó` + literówka `f→w` = 3).
* Reguły (symetryczne, tzn. w obie strony): rz/ż, ch/h, ó/u; ę/e, ę/em, ę/en, ę/ą, ą/oł, ą/a, ą/om, ą/on, ą/o;
  ć/ci, ń/ni, ś/si, ź/zi (pokrywa też dź/dzi); drz/dż, drz/dsz; brak ogonków/kresek ć/c, ł/l, ń/n, ó/o, ś/s, ź/z, ż/z.
  `drz→dż` jest jednym błędem `drz_dz` (nie `rz_z`).
* Pozostałe różnice w słowie to literówki (po jednej operacji edycyjnej: brak, nadmiar, zamiana, przestawienie).
* Błąd wielkości liter jest liczony osobno od ortografii (`Żółw` → `zolw`: 3 × diacritic + 1 × case).
* Literówki w punktacji: domyślnie liczymy **słowa z literówką** (`typo_counting="word"`), `"edit"` = każda operacja osobno.
  `przerpaszam` → 1; `przerpasam` → 2 operacje w 1 słowie (B = 1 lub 2 zależnie od trybu).
* Punktacja: `weighted = Σ waga(kategoria lub typu)`; `error_rate = weighted / liczba tokenów wzorca`;
  `score = max(0, 1 − error_rate)`. Domyślnie A + B; `2*A + B` przez wagi.

## Założenia (dodatkowe względem specyfikacji)

1. Wzorzec zapisany polskim alfabetem; obce znaki w kandydacie to zwykłe literówki.
2. Znak `?` dodany do listy interpunkcji. Dowolny inny symbol traktowany jest jak znak interpunkcyjny „inny”.
3. `...` ≡ `…`; `-`, `–`, `—` otoczone spacjami (myślnik) są równoważne; łącznik wewnątrz słowa
   (`biało-czerwony`) należy do słowa. Rodzaje cudzysłowów są domyślnie równoważne
   (`Config(strict_quotes=True)` zmienia to na błąd `punct_quote`; analogicznie `strict_dashes`).
4. Spacje wokół znaków interpunkcyjnych mają znaczenie (po przecinku spacja, przed – brak). Różnica w spacjach
   przy dopasowanym znaku = `punct_misplaced` (`subtype="spacing"`), jeden błąd na znak.
5. Brak + nadmiar tego samego znaku w odległości ≤ 2 słów (`misplace_window`) = jeden błąd „złe miejsce”.
6. Słowo o zbyt dużej różnicy (`max_word_edit_ratio = 0.5`; reguły ważą 0.3, literówki 1.0) nie jest uznawane
   za wariant wzorca: raportowane jest jako `word_missing` + `word_extra` (nie ma osobnego „błędnego słowa”).
7. Segmentacja: sklejać/rozdzielać można do 4 sąsiednich słów bez znaków interpunkcji między nimi;
   dozwolone literówki w sklejonym wyrazie (`max_segment_edit_ratio = 0.25`) są raportowane osobno.
8. Zamiana kolejności słów nie ma własnego typu – wyjdzie jako braki/nadmiary słów lub literówki.
9. Ta sama reguła powtórzona w jednym słowie liczy się wielokrotnie (`kladlbym` → `kładłbym` = 2, nie 1 jak w notatce).
10. Spany odnoszą się do tekstów po normalizacji NFC (dostępne jako `Analysis.reference/.candidate`).
11. Złożoność ~O(n·min(m, band)) tokenów; identyczny początek/koniec jest pomijany, `Config.band` (200) ogranicza przesunięcie.

## Rozszerzanie

Nowe reguły ortograficzne (np. udźwięcznienie b/p, d/t) – dopisz pary w `rules.py`
(i ewentualnie nowy `ErrorKind`). Nowe wagi – `ScoringConfig`.