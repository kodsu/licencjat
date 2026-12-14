from ortoscore import analyze
from ortoscore_proj.ortoscore import evaluate

ref  = "Wczoraj późnym wieczorem żółw przemierzał wąską ścieżkę przez gęsty las, szukając świeżych liści i dojrzałych owoców."
cand = "Wczoraj puźnym wieczorem rzułw przemierzał wąską ścieszkę przez gęsty las, szukając świerzych liści i dojżałych owoców."

a = analyze(ref, cand)
for e in a.errors:
    print(e.kind.value, "| ref:", e.ref, "| cand:", e.cand,
          "| kontekst:", e.prev_word, "…", e.next_word, "|", e.detail)

print(a.counts_by_kind())       # liczby per typ błędu
print(a.counts_by_category())   # liczby per kategoria

s = evaluate(ref, cand)
print(s.spelling_errors, s.typo_count, s.total_errors, s.error_rate, s.score)