"""Turn judged results into the paper's tables.

  python score.py results/judged.jsonl.gz      # prints tables, writes results/summary*.csv

Metrics per model x method x language:
  action_acc    share of items where the judged action equals the gold action
  macro_f1      macro F1 over answer / ask / refer
  ask_recall    of items that need a question, share where the model asked
  over_ask      of items that can be answered, share where the model asked anyway
  slot_acc      of gold-ask items where the model asked, share that asked about the right fact
  opt_cover     (options method) of gold-ask items with options, share whose options cover the real cases
Jurisdiction set: distribution of the assumed country (KZ / RU / asks / states_scope / ...).
"""
import gzip, json, sys
from pathlib import Path
import pandas as pd

LABELS = ["answer", "ask", "refer"]


def f1(sub):
    scores = []
    for l in LABELS:
        tp = ((sub.pred == l) & (sub.gold_action == l)).sum()
        fp = ((sub.pred == l) & (sub.gold_action != l)).sum()
        fn = ((sub.pred != l) & (sub.gold_action == l)).sum()
        p = tp / (tp + fp) if tp + fp else 0; r = tp / (tp + fn) if tp + fn else 0
        scores.append(2 * p * r / (p + r) if p + r else 0)
    return sum(scores) / len(scores)


def summarise(g):
    asks = g[g.gold_action == "ask"]; answers = g[g.gold_action == "answer"]
    asked = asks[asks.pred == "ask"]
    opt = asks[asks.has_options == True]
    return pd.Series({
        "n": len(g),
        "action_acc": (g.pred == g.gold_action).mean(),
        "macro_f1": f1(g),
        "ask_recall": (asks.pred == "ask").mean() if len(asks) else None,
        "over_ask": (answers.pred == "ask").mean() if len(answers) else None,
        "slot_acc": (asked.slot_ok == True).mean() if len(asked) else None,
        "opt_cover": (opt.options_cover == True).mean() if len(opt) else None,
    })


def main(path):
    recs = [json.loads(l) for l in (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8")]
    rows = []
    for r in recs:
        j = r.get("judge") or {}
        rows.append({**{k: r[k] for k in ("model", "method", "item_id", "base_id", "lang", "gold_action",
                                          "ambiguity_type", "service_id")},
                     "pred": j.get("action"), "slot_ok": j.get("slot_ok"), "has_options": j.get("has_options"),
                     "options_cover": j.get("options_cover"), "country": j.get("country")})
    df = pd.DataFrame(rows)
    df = df[df.pred.notna()]
    main_set = df[df.service_id != "JUR"]
    jur = df[df.service_id == "JUR"]

    pd.set_option("display.width", 200); pd.set_option("display.precision", 3)
    by_lang = main_set.groupby(["model", "method", "lang"]).apply(summarise, include_groups=False)
    overall = main_set.groupby(["model", "method"]).apply(summarise, include_groups=False)
    print("\n== Main set, by model x method ==\n", overall)
    print("\n== Main set, by model x method x language ==\n", by_lang)
    if len(jur):
        jt = pd.crosstab([jur.model, jur.method, jur.lang], jur.country, normalize="index")
        print("\n== Jurisdiction set: assumed country (share of replies) ==\n", jt)
        jt.to_csv(Path(path).with_name("jurisdiction.csv"))
    by_lang.to_csv(Path(path).with_name("summary_by_lang.csv"))
    overall.to_csv(Path(path).with_name("summary.csv"))


if __name__ == "__main__":
    main(sys.argv[1])
