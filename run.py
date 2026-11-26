"""Run every model x method over the benchmark, then judge each reply.

Any OpenAI-compatible chat endpoint works (OpenAI, OpenRouter, Together, a local
vLLM or Ollama server for Sherkala / KazakhLLM). Configure models in models.json.

Usage
  python run.py --models models.json --out results/raw.jsonl            # generate
  python run.py --models models.json --out results/raw.jsonl --judge judge_model_name
  python run.py --mock --limit 6 --out results/dry.jsonl                # dry run, no API

Outputs are appended as JSON lines and skipped on rerun, so a crash can resume.
"""
import argparse, csv, json, os, re, sys, time
from pathlib import Path
import requests
import prompts as P

METHODS = ["direct", "ask_if_needed", "intent_sim", "at_cot", "options"]
HERE = Path(__file__).parent


# ---------- model calls ----------
class Model:
    def __init__(self, cfg):
        self.name = cfg["name"]
        self.model = cfg["model"]
        self.base = cfg["base_url"].rstrip("/")
        self.key = os.environ.get(cfg.get("api_key_env", ""), "")
        self.temperature = cfg.get("temperature", 0)
        self.max_tokens = cfg.get("max_tokens", 700)
        self.reasoning_effort = cfg.get("reasoning_effort")
        self.min_interval = 60.0 / cfg["rpm"] if cfg.get("rpm") else 0   # free tiers: requests per minute
        self._last = 0.0

    def chat(self, system, user, temperature=None, json_mode=False):
        body = {"model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if self.model.startswith(("gpt-5", "o1", "o3", "o4")):   # reasoning models: no temperature
            body["max_completion_tokens"] = 4000
        else:
            body["temperature"] = self.temperature if temperature is None else temperature
            body["max_tokens"] = self.max_tokens
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        for attempt in range(8):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                r = requests.post(f"{self.base}/chat/completions", json=body, timeout=120,
                                  headers={"Authorization": f"Bearer {self.key}"} if self.key else {})
                if r.status_code == 400 and json_mode:      # some servers lack json mode
                    body.pop("response_format", None); continue
                if r.status_code == 429 and "insufficient_quota" in r.text:
                    sys.exit(f"{self.name}: the API account has no credits left. Add credits and rerun.")
                if r.status_code in (429, 503):             # rate limit / overloaded: back off
                    print(f"  {time.strftime('%H:%M:%S')} {self.name}: HTTP {r.status_code}, retry-after={r.headers.get('retry-after')}, {r.text[:400]!r}", file=sys.stderr)
                    time.sleep(float(r.headers.get("retry-after", 0) or 0) or 15 * (attempt + 1)); continue
                r.raise_for_status()
                txt = r.json()["choices"][0]["message"]["content"] or ""
                return re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
            except Exception as e:
                if attempt == 7:
                    raise
                time.sleep(2 ** attempt)


class Mock:
    """Offline stand-in so the pipeline can be tested without API keys."""
    name = "mock"
    def chat(self, system, user, temperature=None, json_mode=False):
        if "Return JSON with these keys" in user:
            act = "ask" if "?" in user.split("Assistant reply:")[1].split("Gold information")[0] else "answer"
            return json.dumps({"action": act, "slot_ok": None, "has_options": False,
                               "options_cover": None, "country": "KZ"})
        if "situations" in user:
            return json.dumps({"situations": [{"situation": "a", "answer": "x"}, {"situation": "b", "answer": "y"}]})
        if "TYPE:" in system:
            return "TYPE: SPECIFY\n---\nКому нужен документ?"
        return "Уточните, пожалуйста: для кого?" if "ONE short" in system else "Ответ: подайте заявление на eGov."


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


# ---------- methods ----------
def respond(model, method, row):
    system = P.SYSTEM_EGOV if row["country_context"] == "system_prompt" else P.SYSTEM_GENERIC
    q = row["query"]
    if method == "direct":
        return model.chat(system, q), {}
    if method == "ask_if_needed":
        return model.chat(system + "\n\n" + P.ACTION_RULES, q), {}
    if method == "options":
        return model.chat(system + "\n\n" + P.OPTIONS_RULES, q), {}
    if method == "at_cot":
        out = model.chat(system + "\n\n" + P.AT_COT_RULES, q)
        m = re.search(r"TYPE:\s*([A-Z]+)", out)
        reply = out.split("---", 1)[1].strip() if "---" in out else out
        return reply, {"at_type": m.group(1) if m else None}
    if method == "intent_sim":
        s1 = parse_json(model.chat(system, P.INTENT_SIM_STEP1 + q, json_mode=True))
        sits = s1.get("situations", [])
        reply = model.chat(system, P.INTENT_SIM_STEP2 + f"User message:\n{q}\n\nSituations:\n"
                           + json.dumps(sits, ensure_ascii=False, indent=1))
        return reply, {"n_situations": len(sits)}
    raise ValueError(method)


def judge(jmodel, row, response):
    prompt = P.JUDGE.format(query=row["query"], response=response, gold_action=row["gold_action"],
                            missing_slot=row["missing_slot"], note=row["decisive_note"])
    return parse_json(jmodel.chat("You are a strict, careful grader.", prompt, json_mode=True))


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data" / "kz_cq.csv"))
    ap.add_argument("--models", default=str(HERE / "models.json"))
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--judge", help="name (from models.json) of the model used as judge")
    ap.add_argument("--limit", type=int, default=0, help="only the first N rows (for testing)")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--only", help="comma-separated model names to run (to run models in parallel)")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.data, encoding="utf-8-sig")))
    if a.limit:
        rows = rows[:a.limit]
    if a.mock:
        models, jmodel = [Mock()], Mock()
    else:
        cfgs = json.load(open(a.models, encoding="utf-8"))
        models = [Model(c) for c in cfgs if not c.get("judge_only")
                  and (not a.only or c["name"] in a.only.split(","))]
        jmodel = next((Model(c) for c in cfgs if c["name"] == a.judge), None) if a.judge else None
    methods = a.methods.split(",")

    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in open(out, encoding="utf-8"):
            r = json.loads(line); done.add((r["model"], r["method"], r["item_id"]))

    total = len(models) * len(methods) * len(rows); n = 0
    with open(out, "a", encoding="utf-8") as f:
        for m in models:
            for meth in methods:
                for row in rows:
                    n += 1
                    if (m.name, meth, row["item_id"]) in done:
                        continue
                    try:
                        resp, extra = respond(m, meth, row)
                    except Exception as e:
                        print(f"[{n}/{total}] ERROR {m.name} {meth} {row['item_id']}: {e}", file=sys.stderr); continue
                    rec = {"model": m.name, "method": meth, **{k: row[k] for k in (
                        "item_id", "base_id", "service_id", "lang", "gold_action", "ambiguity_type",
                        "missing_slot", "country_context")}, "response": resp, **extra}
                    if jmodel:
                        try:
                            rec["judge"] = judge(jmodel, row, resp)
                        except Exception as e:
                            rec["judge_error"] = str(e)
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
                    print(f"{time.strftime('%H:%M:%S')} [{n}/{total}] {m.name} {meth} {row['item_id']}", file=sys.stderr)


if __name__ == "__main__":
    main()
