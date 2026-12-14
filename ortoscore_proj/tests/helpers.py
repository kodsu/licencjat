from ortoscore import analyze


def cats(ref, cand, **kw):
    return analyze(ref, cand, **kw).counts_by_category()


def kinds(ref, cand, **kw):
    return [e.kind.value for e in analyze(ref, cand, **kw).errors]
