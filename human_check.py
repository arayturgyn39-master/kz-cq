"""Human check of the LLM judge.

1. Make the sheet (60 replies, balanced over gold action, language and method):
     python human_check.py sample results/raw.jsonl results/human_check.csv
2. Open human_check.csv in Excel or Google Sheets. For each row fill:
     human_action   answer / ask / refer   (what the reply mainly does)
     human_slot_ok  yes / no / -           (if it asks: does it ask about the fact in decisive_note?)
   The judge's labels are hidden in the sheet so they cannot bias you.
3. Compare with the judge:
     python human_check.py agree results/raw.jsonl results/human_check.csv
   Prints % agreement and Cohen's kappa; report both in the paper.
"""
import csv, gzip, json, random, sys
from pathlib import Path
from collections import Counter


def load(path):
    return {(r["model"], r["method"], r["item_id"]): r for r in map(json.loads, (gzip.open if str(path).endswith(".gz") else open)(path, "rt", encoding="utf-8"))
            if r.get("judge")}


def sample(raw, out, n=60, seed=13):
    recs = list(load(raw).values())
    notes = {r["item_id"]: r for r in csv.DictReader(open(Path(__file__).parent / "data" / "kz_cq.csv", encoding="utf-8-sig"))}
    random.Random(seed).shuffle(recs)
    strata, picked = Counter(), []
    cap = max(1, n // 9)                      # 3 gold actions x 3 languages
    for r in recs:
        k = (r["gold_action"], r["lang"])
        if strata[k] < cap:
            strata[k] += 1; picked.append(r)
    for r in recs:                            # top up (e.g. jurisdiction items) to n
        if len(picked) >= n: break
        if r not in picked: picked.append(r)
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["key", "query", "reply", "decisive_note", "human_action", "human_slot_ok"])
        for r in picked[:n]:
            w.writerow([f'{r["model"]}|{r["method"]}|{r["item_id"]}', notes[r["item_id"]]["query"],
                        r["response"], notes[r["item_id"]]["decisive_note"], "", ""])
    print(f"wrote {min(n, len(picked))} rows to {out}")


def kappa(a, b):
    labels = sorted(set(a) | set(b)); n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def agree(raw, sheet):
    recs = load(raw); h, j, hs, js = [], [], [], []
    for row in csv.DictReader(open(sheet, encoding="utf-8-sig")):
        if not row["human_action"].strip():
            continue
        jr = recs[tuple(row["key"].split("|"))]["judge"]
        h.append(row["human_action"].strip().lower()); j.append(jr.get("action"))
        if row["human_slot_ok"].strip().lower() in ("yes", "no") and jr.get("slot_ok") is not None:
            hs.append(row["human_slot_ok"].strip().lower() == "yes"); js.append(bool(jr["slot_ok"]))
    print(f"action: n={len(h)}  agreement={sum(x == y for x, y in zip(h, j)) / len(h):.2f}  kappa={kappa(h, j):.2f}")
    if hs:
        print(f"slot:   n={len(hs)}  agreement={sum(x == y for x, y in zip(hs, js)) / len(hs):.2f}  kappa={kappa(hs, js):.2f}")


if __name__ == "__main__":
    {"sample": sample, "agree": agree}[sys.argv[1]](*sys.argv[2:])
