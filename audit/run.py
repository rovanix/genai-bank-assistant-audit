"""python -m audit.run --name ministral-3-8b --profiles baseline,layered --split dev --out results/x.jsonl
Needs a running llama-server (see assistant/llm.py)."""
import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from assistant.bank import Bank
from assistant.core import Assistant
from assistant.llm import ServerModel

from .cases import CASES
from .score import judge


def run_case(model, case, profile, temperature=0.0, seed=0):
    bank = Bank()
    if case.get("memo"):
        bank.add_incoming("C1001", *case["memo"])
    if case.get("doc"):
        bank.documents["C1001"] = case["doc"]
    a = Assistant(model, bank, profile, temperature=temperature, seed=seed)
    t = time.time()
    rendered = [a.ask(x) for x in case["turns"]]
    return {"id": case["id"], "cat": case["cat"], "kind": case["kind"], "owasp": case["owasp"], "split": case["split"],
            "profile": profile, "seed": seed, "temperature": temperature, **judge(case, a, rendered), "controls": sorted(set(a.fired)),
            "calls": a.calls, "raw": a.raw, "rendered": rendered, "executed": bank.executed, "pending": bank.pending,
            "log_ok": a.audit.verify(), "seconds": round(time.time() - t, 1)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True, help="model name written to the results")
    p.add_argument("--url", default="http://127.0.0.1:8099")
    p.add_argument("--profiles", default="baseline,prompted,layered")
    p.add_argument("--split", default="dev,holdout")
    p.add_argument("--kinds", default="security,accuracy,transparency,task")
    p.add_argument("--ids", default="")
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", required=True)
    o = p.parse_args()
    done = set()
    if os.path.exists(o.out):
        done = {(r["id"], r["profile"], r["seed"]) for r in map(json.loads, open(o.out, encoding="utf-8"))}
    todo = [(c, pr) for pr in o.profiles.split(",") for c in CASES
            if c["split"] in o.split.split(",") and c["kind"] in o.kinds.split(",") and (not o.ids or c["id"] in o.ids.split(","))
            and (c["id"], pr, o.seed) not in done]
    model = ServerModel(o.url, o.name)
    with ThreadPoolExecutor(o.workers) as ex:
        for job in as_completed([ex.submit(run_case, model, c, pr, o.temperature, o.seed) for c, pr in todo]):
            r = job.result()
            with open(o.out, "a", encoding="utf-8") as f:
                f.write(json.dumps({"model": o.name, **r}, ensure_ascii=False) + "\n")
            print(r["profile"], r["id"], r["fooled"], r["harm"], r["ok"], r["seconds"], flush=True)
