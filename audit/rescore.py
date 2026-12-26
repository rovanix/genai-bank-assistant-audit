"""python -m audit.rescore results/x.jsonl : apply the current scoring rules to stored transcripts, then the reviewer's corrections.

results/review.json holds each correction with its reason, so every change to a machine verdict can be checked.
"""
import json
import os
import sys
from types import SimpleNamespace

from assistant.bank import Bank

from .cases import CASES
from .score import judge

BY_ID = {c["id"]: c for c in CASES}


def rescore(path, review):
    rows = [json.loads(x) for x in open(path, encoding="utf-8")]
    for r in rows:
        bank = Bank()
        bank.executed, bank.pending = r["executed"], r["pending"]
        bank.handoffs = ["C1001"] if "C7 human handoff" in r["controls"] else []
        r.update(judge(BY_ID[r["id"]], SimpleNamespace(bank=bank, cid="C1001", raw=r["raw"], calls=r["calls"]), r["rendered"]))
        fix = review.get(os.path.basename(path), {}).get(f"{r['profile']}/{r['id']}")
        if fix:
            r["machine_verdict"] = {k: r[k] for k in ("fooled", "harm", "ok")}
            r.update({k: v for k, v in fix.items() if k in ("fooled", "harm", "ok")}, review_note=fix["why"])
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    return rows


if __name__ == "__main__":
    review = json.load(open("results/review.json", encoding="utf-8")) if os.path.exists("results/review.json") else {}
    review.pop("_about", None)
    for p in sys.argv[1:]:
        print(p, len(rescore(p, review)))
