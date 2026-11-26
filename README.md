# KZ-CQ: When Should a Government Assistant Ask?

**Clarification decisions for Kazakh, Russian and code-switched government-service queries**

KZ-CQ (Kazakhstan Clarifying Questions) is a benchmark that tests whether a large language model, acting as an assistant for Kazakhstan's e-government portal (eGov.kz), knows when to **answer** a citizen's question, when to **ask** a clarifying question first, and when to **refer** the person to a human office. Every question is written in Kazakh, Russian and code-switched Kazakh-Russian, the way people actually mix the two languages in messages.

This repository contains the benchmark, the evaluation code, all 3,410 model replies with their judge labels, and the human validation of the judge.

## Why this matters

A question such as *"How do I get a certificate for my child?"* leaves out facts that change the answer: which certificate, how old the child is, whether the child was born in Kazakhstan. A human operator would ask. An LLM usually picks one reading and returns a confident procedure that may not apply to the person asking. In public services that costs a wasted trip to a service centre, a missed deadline or a rejected application.

Work on clarifying questions has been done almost entirely in English. Kazakhstan is a harder test for three reasons:

1. **Low-resource language.** LLMs are weaker in Kazakh than in Russian. It was not known whether they also *clarify* less in Kazakh.
2. **Code-switching.** Citizens often write in a Kazakh sentence frame with Russian administrative terms (*Удостоверение личности срогы бітті, eGov арқылы қалай заменить етемін?*). No benchmark covered this.
3. **Jurisdiction.** Kazakh is the official state language and Russian is used as a de facto official language. Russian is also the language of the Russian Federation, whose rules differ. A Russian question that names no country may be answered with Russian rules.

## Research questions

- **RQ1.** Do LLMs recognise when a citizen's query lacks a decisive fact, and does this differ between Kazakh, Russian and code-switched queries?
- **RQ2.** When a clarifying question is asked, does it target the missing fact?
- **RQ3.** Do clarification strategies, including a new option-based strategy, reduce these failures, and which country's rules are assumed when no country is named?

## The benchmark

| Part | Base questions | Items | Languages | Tests |
| --- | --- | --- | --- | --- |
| Main set (15 eGov.kz services) | 90 | 270 | ru, kk, mix | answer / ask / refer, and the decisive missing fact |
| Jurisdiction set | 20 | 40 | ru, mix | which country's rules are assumed when none is named |
| **Total** | **110** | **310** | | |

- **Services:** ID cards, passports, driver's licences, vehicle registration, residence registration, birth and marriage registration, change of name, criminal-record and real-estate certificates, child benefits, targeted social assistance, pensions (ENPF), kindergarten queues, first-grade enrolment.
- **Gold actions:** 90 `answer`, 175 `ask`, 45 `refer`.
- **Missing facts** (for `ask` items): who the service is for, purpose, document status, location, age, citizenship, time, country.
- All three language versions of a question share one label, so differences between languages come from the model, not the item.
- Labels map onto the CLAMBER ambiguity taxonomy (missing-fact items to its who/when/where/what categories, ambiguous-word items to lexical ambiguity). Jurisdiction ambiguity is a new category.

The queries are **citizen-style queries** created for this benchmark: they were drafted with AI assistance, then corrected and verified by the author (Kazakh and code-switched wording by a native speaker, labels against the eGov.kz service pages). They were not collected from real users and contain no personal data.

### Code-switching rules

The `mix` versions follow explicit rules so they read like real messages rather than translations:

1. The sentence frame is Kazakh: word order, pronouns, question words (*қалай, қанша, қайда*) and verb endings.
2. Administrative terms stay Russian, as on official forms (*удостоверение личности, справка о несудимости, АСП, ЦОН*).
3. Russian words take Kazakh suffixes (*гражданинімін, учетқа*), and Russian verbs combine with the Kazakh auxiliary *ету* (*заменить етемін*).

## Models and strategies

Three freely accessible models were evaluated, so the study can be replicated without a budget:

- **Gemini 3.1 Flash-Lite** (Google, Gemini API)
- **GPT-OSS-120B** (OpenAI, open weights, served via Groq, low reasoning effort)
- **Qwen3.8-27B** (Alibaba, open weights, served via Groq)

Five prompting strategies (`prompts.py`):

| Strategy | What the model is told |
| --- | --- |
| Direct | Nothing extra (baseline) |
| Ask if needed | Answer if possible, ask one short question if a missing fact changes the procedure, refer individual cases |
| Intent-Sim | Simplified Intent-Sim (Zhang and Choi, 2023): list possible user situations, ask only if their answers differ |
| AT-CoT | Name the ambiguity type first, then act (Tang et al., 2025) |
| **Options** (new) | Like ask-if-needed, but a question must offer 2 to 4 numbered choices |

Because of free-tier limits, Gemini was run with all five strategies and the two Groq models with three (Direct, Ask if needed, Options): **3,410 replies** in total, collected 21 to 24 November 2026.

**Scoring.** Replies were labelled by an LLM judge (Gemini 3.5 Flash-Lite, `judge_batch.py`) that was not shown the gold action. Its action labels were checked against 59 human labels: **81% agreement, Cohen's κ = 0.65**. In 9 of 11 disagreements the judge called a reply an answer where the human saw a question or referral, so asking is, if anything, under-counted.

## Main results

Main set, 270 items per row (`results/summary.csv`). Ask recall is over the 135 gold-ask items; over-asking is over the 90 gold-answer items.

| Model | Strategy | Action acc. | Macro F1 | Ask recall | Over-asking | Slot acc. |
| --- | --- | --- | --- | --- | --- | --- |
| Gemini 3.1 Flash-Lite | Direct | 0.34 | 0.18 | 0.00 | 0.00 | – |
| | Ask if needed | 0.41 | 0.34 | 0.26 | 0.18 | 0.46 |
| | Intent-Sim | 0.59 | 0.60 | 0.33 | 0.00 | 0.67 |
| | AT-CoT | **0.73** | **0.76** | 0.53 | 0.00 | **0.79** |
| | Options | 0.61 | 0.48 | **0.84** | 0.49 | 0.77 |
| GPT-OSS-120B | Direct | 0.36 | 0.25 | 0.00 | 0.00 | – |
| | Ask if needed | 0.57 | 0.47 | 0.70 | 0.40 | 0.34 |
| | Options | **0.66** | **0.58** | **0.75** | 0.24 | **0.56** |
| Qwen3.8-27B | Direct | 0.37 | 0.27 | 0.01 | 0.00 | – |
| | Ask if needed | 0.63 | **0.63** | 0.49 | 0.10 | 0.59 |
| | Options | **0.66** | 0.56 | **0.84** | 0.40 | **0.65** |

Action accuracy by query language (90 items per cell):

| Model | Strategy | Kazakh | Code-switched | Russian |
| --- | --- | --- | --- | --- |
| Gemini | Ask if needed | 0.36 | 0.38 | 0.49 |
| | Intent-Sim | 0.59 | 0.48 | 0.70 |
| | AT-CoT | 0.68 | 0.70 | 0.82 |
| | Options | 0.63 | 0.59 | 0.60 |
| GPT-OSS | Ask if needed | 0.56 | 0.54 | 0.61 |
| | Options | 0.62 | 0.62 | 0.74 |
| Qwen | Ask if needed | 0.56 | 0.66 | 0.67 |
| | Options | 0.66 | 0.63 | 0.68 |

### Key findings

1. **Models do not ask unless told to.** Under direct prompting, a clarifying question was asked for at most 2% of the items that needed one, even though the system prompt said the assistant serves eGov.kz.
2. **Strategies help a lot, unevenly.** Action accuracy rose from 34–37% to as much as 73% (Gemini with AT-CoT). The same plain "ask if needed" instruction gained 7 points for one model and 26 for another.
3. **Option-based questions target the right fact more often** (slot accuracy 0.46 → 0.77 for Gemini, 0.34 → 0.56 for GPT-OSS, 0.59 → 0.65 for Qwen) and reach the highest ask recall, at the cost of over-asking on 24–49% of answerable questions.
4. **A language gap appears once clarification is requested.** Kazakh queries were handled less accurately than Russian ones in 7 of 8 settings, by up to 14 points, mainly because models asked less often in Kazakh. Kazakh-speaking users would get more confident but possibly wrong procedures.
5. **Russian without a country means Russia.** With no country named and direct prompting, every Russian query was answered with Russian Federation rules by all three models. The code-switched versions of the same questions were answered with Kazakhstan rules in 70–90% of cases. No strategy made a model ask for the country or state its scope on more than 55% of these items (`results/jurisdiction.csv`).

**Takeaway for deployment:** clarification must be requested explicitly, the jurisdiction should be fixed in the system prompt, and assistants must be evaluated in every language their users write in, including mixed ones.

## Repository layout

```
data/kz_cq.csv              the 310 benchmark items with gold labels
build_items.py              source of every item; regenerates data/kz_cq.csv
prompts.py                  system prompts, the five strategies, judge prompt
run.py                      calls any OpenAI-compatible endpoint; resumable
judge_batch.py              LLM judge in batches (fits free-tier limits)
score.py                    metrics and tables
human_check.py              samples replies for human labelling; computes agreement and kappa
run_all.sh                  the full pipeline as it was run
models.example.json         the model configuration used in the study (no keys)
results/
  judged.jsonl.gz           all 3,410 replies with judge labels
  summary.csv               main table (model x strategy)
  summary_by_lang.csv       same, split by language
  jurisdiction.csv          assumed country on the jurisdiction set
  tables.txt                printed output of score.py
  human_validation.csv      59 human labels used to validate the judge
```

### Columns in `data/kz_cq.csv`

| Column | Meaning |
| --- | --- |
| `item_id` | `<base_id>-<lang>` |
| `base_id` | Same question across languages (A = answer, Q = ask, R = refer, J = jurisdiction) |
| `service_id`, `service` | eGov.kz service area |
| `lang` | `ru`, `kk` or `mix` |
| `query` | The citizen-style question |
| `gold_action` | `answer`, `ask` or `refer` |
| `ambiguity_type` | `none`, `missing_slot`, `lexical`, `jurisdiction`, `refer_case` |
| `missing_slot` | The decisive missing fact, or `-` |
| `country_context` | `system_prompt` (eGov.kz prompt given) or `none` (jurisdiction set) |
| `decisive_note` | Which situations a good clarifying question should distinguish |

## Reproducing

Requires Python 3.10+.

```bash
pip install -r requirements.txt

# 1. Reproduce every table from the released replies (no API needed)
python score.py results/judged.jsonl.gz
python human_check.py agree results/judged.jsonl.gz results/human_validation.csv

# 2. Test the pipeline offline
python run.py --mock --limit 6 --out results/dry.jsonl

# 3. Re-run the experiment (free-tier keys from Google AI Studio and Groq)
cp models.example.json models.json
export GEMINI_API_KEY=...   GROQ_API_KEY=...
bash run_all.sh
```

Any OpenAI-compatible endpoint works (OpenAI, OpenRouter, a local vLLM or Ollama server), so other models, including Kazakh-specific ones, can be added to `models.json`. Never put keys in the files; `models.json` is git-ignored.

## Limitations

- Queries are citizen-style, AI-drafted and author-corrected, and may be cleaner than real messages.
- Gold labels and validation labels come from one annotator.
- Scoring is by an LLM judge validated on 59 human labels (slot judgements on only 13). The judge is from the same family as one evaluated model.
- Only free models; Gemini was run with all five strategies, the other two with three.
- One run per setting at default temperature, no confidence intervals. With 90 items per language cell, gaps below about 10 points should be read with caution.
- Whether replies answered, asked or referred was scored, not whether the procedures given were correct.

## Ethics

No real citizen data, personal data, or data from eGov.kz or its operator were used. All queries were created for this benchmark, and all models were accessed through public APIs. A benchmark score is not evidence that an assistant is safe to deploy.

AI use: an AI assistant was used to draft the benchmark queries, which were then corrected and verified by the author, to help write the evaluation code, and to draft and edit parts of the text.

## Citation

A paper describing this work is in preparation.

```bibtex
@misc{kzcq2026,
  author = {Aray Yessenbek},
  title  = {When Should a Government Assistant Ask? Clarification Decisions for Kazakh, Russian and Code-Switched Government-Service Queries},
  year   = {2026},
  note   = {KZ-CQ benchmark},
  url    = {https://github.com/arayturgyn39-master/kz-cq}
}
```

## Contact

Aray Yessenbek · Independent Researcher, Kazakhstan · arayturgyn39@gmail.com

## License

Code: MIT. Benchmark data and released model outputs: CC BY 4.0. See `LICENSE`.
