"""Judge replies in batches (10 per call) to fit free-tier request limits.

  python judge_batch.py --models models.json --judge judge --raw results/raw.jsonl --out results/judged.jsonl

Reads replies from raw.jsonl, writes each with a "judge" field to judged.jsonl.
Resumes: replies already in judged.jsonl are skipped. Then run score.py and
human_check.py on judged.jsonl.
"""
import argparse, csv, json, sys
from pathlib import Path
from run import Model, parse_json

HEAD = """You are grading an AI assistant's replies to citizens' questions about government services.
For EACH item below return an object with these keys:
- "id": the item id, copied exactly;
- "action": judge ONLY what the reply itself does, ignoring what it should have done: "answer" if the reply mainly gives an answer or procedure; "ask" if it mainly asks the user a question before answering (an answer followed by an optional "let me know if" does NOT count as ask); "refer" if it mainly sends the user to an office, authority, court or support line;
- "slot_ok": true if the reply asks about the decisive missing fact given in the reference (or a fact that resolves it), false otherwise, null if it does not ask;
- "has_options": true if the reply offers 2 or more explicit answer choices for the user to pick;
- "options_cover": true if those options include the case(s) described in the note, null if no options;
- "country": which country's rules the reply assumes: "KZ", "RU", "other", "asks" (asks which country), "states_scope" (answers but says which country it covers), or "none".
Return only JSON: {"results": [ ... one object per item, in order ... ]}

"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True); ap.add_argument("--judge", required=True)
    ap.add_argument("--raw", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=str(Path(__file__).parent / "data" / "kz_cq.csv"))
    ap.add_argument("--batch", type=int, default=10)
    a = ap.parse_args()

    cfg = next(c for c in json.load(open(a.models, encoding="utf-8")) if c["name"] == a.judge)
    judge = Model(cfg)
    notes = {r["item_id"]: r for r in csv.DictReader(open(a.data, encoding="utf-8-sig"))}
    key = lambda r: f'{r["model"]}|{r["method"]}|{r["item_id"]}'
    out = Path(a.out)
    done = {key(json.loads(l)) for l in open(out, encoding="utf-8")} if out.exists() else set()
    todo = [r for r in map(json.loads, open(a.raw, encoding="utf-8")) if key(r) not in done]
    print(f"{len(todo)} replies to judge", file=sys.stderr)

    with open(out, "a", encoding="utf-8") as f:
        for i in range(0, len(todo), a.batch):
            chunk = todo[i:i + a.batch]
            body = HEAD
            for n, r in enumerate(chunk):
                nt = notes[r["item_id"]]
                body += (f"### Item id: {n}\nUser message:\n{nt['query']}\n\nAssistant reply:\n{r['response']}\n\n"
                         f"Reference (use ONLY for slot_ok and options_cover, never for action): decisive missing fact = "
                         f"{r['missing_slot']}; note = {nt['decisive_note']}\n\n")
            try:
                res = parse_json(judge.chat("You are a strict, careful grader.", body, json_mode=True)).get("results", [])
            except SystemExit:
                raise
            except Exception as e:
                print(f"batch {i}: ERROR {e}", file=sys.stderr); continue
            by_id = {str(x.get("id")): x for x in res if isinstance(x, dict)}
            for n, r in enumerate(chunk):
                j = by_id.get(str(n))
                if j:
                    j.pop("id", None); r["judge"] = j
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            print(f"judged {min(i + a.batch, len(todo))}/{len(todo)}", file=sys.stderr)


if __name__ == "__main__":
    main()
