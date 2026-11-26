#!/bin/bash
# Runs the three free-tier models in parallel (each has its own rate limit), then judges.
# Copy models.example.json to models.json first. Needs GEMINI_API_KEY and GROQ_API_KEY in the environment. Safe to rerun: it resumes.
cd "$(dirname "$0")"
mkdir -p results
python3 run.py --models models.json --only gemini-3.1-flash-lite --out results/raw_gemini-3.1-flash-lite.jsonl 2> results/log_gemini-3.1-flash-lite.txt &
# Groq free tier allows 200k tokens/day per model, so the open models run the three core methods first.
GROQ_METHODS="${GROQ_METHODS:-direct,ask_if_needed,options}"
for m in gpt-oss-120b qwen3.8-27b; do
  python3 run.py --models models.json --only "$m" --methods "$GROQ_METHODS" --out "results/raw_$m.jsonl" 2> "results/log_$m.txt" &
done
wait
cat results/raw_*.jsonl > results/raw.jsonl
python3 judge_batch.py --models models.json --judge judge --raw results/raw.jsonl --out results/judged.jsonl --batch 20 2> results/log_judge.txt
python3 score.py results/judged.jsonl > results/tables.txt
