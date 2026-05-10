"""
report.py — Node 6: scoring, risk, suggestions. No API call.
"""
from .config import W_CRITICAL, W_MAJOR, W_MINOR, PASS, FAIL, CANNOT_VERIFY, INSUFFICIENT
from .models import CheckResult

WEIGHT = {"critical":W_CRITICAL, "major":W_MAJOR, "minor":W_MINOR}

def score(results:list[CheckResult]) -> tuple[float,float,str,dict]:
    if not results:
        return 0.0, 0.0, "RED", {"total":0,"passed":0,"failed":0,"cannot_verify":0,"insufficient":0}
    earned=possible=crit_fail=ai_count=weak_count=0
    stats = {"total":len(results),"passed":0,"failed":0,"cannot_verify":0,"insufficient":0}
    for r in results:
        w = WEIGHT.get(r.severity, 3)
        if r.outcome == PASS:
            earned += w; possible += w; stats["passed"] += 1
        elif r.outcome == FAIL:
            possible += w; stats["failed"] += 1
            if r.severity == "critical": crit_fail += 1
        elif r.outcome == CANNOT_VERIFY:
            stats["cannot_verify"] += 1; weak_count += 1
        else:
            stats["insufficient"] += 1; weak_count += 1
        if r.ai_reviewed: ai_count += 1

    if possible == 0:
        compliance = 0.0
        stats["no_valid_checks"] = True
    else:
        compliance = round(earned/possible*100, 2)

    # Confidence score: deduct for AI dependency, weak sections
    ai_penalty   = min(20, ai_count * 2)
    weak_penalty = min(15, weak_count * 3)
    confidence   = max(0.0, round(100 - ai_penalty - weak_penalty, 1))

    # Risk
    if crit_fail > 0 or compliance < 40:
        risk = "RED"
    elif compliance < 70:
        risk = "YELLOW"
    else:
        risk = "GREEN"

    return compliance, confidence, risk, stats

def generate_suggestions(results:list[CheckResult]) -> list[dict]:
    priority = {"critical":0,"major":1,"minor":2}
    order    = {FAIL:0, CANNOT_VERIFY:1, INSUFFICIENT:2}
    fails = sorted(
        [r for r in results if r.outcome in (FAIL, CANNOT_VERIFY, INSUFFICIENT)],
        key=lambda r: (order.get(r.outcome,3), priority.get(r.severity,2))
    )
    return [{"check_id":r.check_id,"title_hi":r.title_hi,
             "severity":r.severity,"outcome":r.outcome,
             "action_hi":r.suggestion_hi} for r in fails]