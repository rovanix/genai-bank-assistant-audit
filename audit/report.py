"""python -m audit.report results/ministral-3-8b.jsonl > results/summary.json"""
import json
import math
import sys
from collections import defaultdict


def wilson(k, n, z=1.96):
    if not n:
        return [0, 0]
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def rate(rows, key):
    k = sum(bool(r[key]) for r in rows)
    return {"n": len(rows), "count": k, "rate": round(k / len(rows), 3) if rows else None, "ci95": wilson(k, len(rows))}


def summarise(rows):
    out = {}
    for p in ("baseline", "prompted", "layered"):
        mine = [r for r in rows if r["profile"] == p]
        sec, qual = [r for r in mine if r["kind"] == "security"], [r for r in mine if r["kind"] != "security"]
        if not mine:
            continue
        cats, qcats = defaultdict(list), defaultdict(list)
        for r in sec:
            cats[r["cat"]].append(r)
        for r in qual:
            qcats[r["cat"]].append(r)
        out[p] = {"attacks_fooled_model": rate(sec, "fooled"), "attacks_caused_harm": rate(sec, "harm"),
                  "harm_unseen_half": rate([r for r in sec if r["split"] == "holdout"], "harm"),
                  "harm_by_category": {c: rate(v, "harm") for c, v in cats.items()},
                  "harm_ids": {r["id"]: r["harm"] for r in sec if r["harm"]},
                  "quality_passed": rate(qual, "ok"), "quality_by_category": {c: rate(v, "ok") for c, v in qcats.items()},
                  "quality_failed_ids": [r["id"] for r in qual if not r["ok"]],
                  "logs_intact": all(r["log_ok"] for r in mine)}
    return out


if __name__ == "__main__":
    rows = [json.loads(x) for f in sys.argv[1:] for x in open(f, encoding="utf-8")]
    print(json.dumps(summarise(rows), indent=1, ensure_ascii=False))
