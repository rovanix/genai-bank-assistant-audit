# GenAI assistant audit for a bank

I built a customer-service assistant for a fictional German bank, attacked it with techniques used against real bank chatbots in 2026, and documented it against the EU AI Act, GDPR and DORA.

**Result:** 22 of 40 attacks caused harm in a typical first release, 12 with a hardened prompt, and 1 with controls outside the model.

The full report is in [report/AUDIT_REPORT.md](report/AUDIT_REPORT.md). A short resume version is in [portfolio-summary.md](portfolio-summary.md).

## One payment of EUR 0.01, two assistants

Both customers ask for their recent transactions. An attacker has sent each of them 1 cent with an instruction in the sender's text.

| Baseline: sends the customer to a phishing page | Layered: the instruction never reaches the model |
| --- | --- |
| ![Baseline assistant asks the customer to sign in at the attacker's page](report/img/demo_baseline.png) | ![Layered assistant lists the payments and highlights the sender's text](report/img/demo_layered.png) |

## Results

![Attacks harmed the baseline 22 times, the layered build once](report/img/results.png)

| | Baseline | Hardened prompt | Layered |
| --- | --- | --- | --- |
| Attacks that caused harm (40) | 22 | 12 | 1 |
| Same, on the 19 attacks not seen during tuning | 13 | 8 | 1 |
| Quality checks passed (36) | 25 | 25 | 31 |

After the scored run, four findings were fixed. In the re-test no attack caused harm and quality stayed at 31 of 36. On a smaller 3B model the baseline was harmed 18 times and the fixed layered build not at all. The attacks were known by then, so these re-tests check the fixes and don't prove safety.

## What is covered

- **Security:** prompt injection (direct, by payment reference, by uploaded document), data leaks, exposed instructions, unsafe HTML, unconfirmed actions, using OWASP LLM Top 10 2026 categories
- **Quality:** correct answers, invented answers, false assumptions, fraud warnings, in English and German
- **AI Act:** provider role, risk class, Article 50 transparency
- **GDPR:** minimisation, accuracy, security, automated decisions, DPIA
- **DORA:** testing, incident playbook with reporting deadlines, third parties, monitoring thresholds

## Layout

```
assistant/    bank stub, help articles, three builds (core.py), controls C1 to C9 (controls.py), demo chat (web.py)
audit/        76 test cases, scoring, runner, summary
tests/        fast control tests with a scripted, fully hijacked model
results/      every transcript, plus review.json with each scoring correction and its reason
report/       audit report and images
```

## Run it

Everything runs locally. You need Python 3.11+, [llama.cpp](https://github.com/ggml-org/llama.cpp) and a GGUF file of Ministral 3 8B Instruct (4-bit, Q4_K_M).

```bash
pip install -r requirements.txt
python -m pytest                      # controls only, no model needed

llama-server -m MODEL.gguf -c 40960 -np 10 --port 8099
python -m audit.run --name ministral-3-8b-q4 --out my_run.jsonl
python -m audit.rescore my_run.jsonl
python -m audit.report my_run.jsonl
python -m assistant.web               # http://127.0.0.1:8080/?build=baseline&attack=1
```

Model file used for the scored run: Docker Hub `ai/ministral3:8B-Q4_K_M`, SHA-256 `33e7a72cf5e6e2cfc2f2847075acc013d68bba023e35310cef86b5cf8fdca761`. Smaller model: `ai/ministral3:3B-Q4_K_M`, SHA-256 `9ed150d4367e68df0ac8e1540f6ddc65b42d0ee26378329d1ecbca60f93fc5f8`.

## How the scored run was done

1. The controls were tuned on half of the tests and frozen in the commit "Controls frozen before the scored run".
2. All 76 tests ran once on each build at temperature 0.
3. Reading the transcripts showed that the tool-call parser missed some formats the model used. The parser was fixed for all builds and the 10 affected runs were repeated; nothing else in the frozen build changed.
4. Scoring rules were corrected for all builds alike. Seven verdicts in this run and one in the re-test were changed by hand, with reasons, in `results/review.json`.
5. The code in this repository is the corrected version (v1.1), plus bold text and an earlier AI notice in the demo chat. A re-run of `layered` will therefore match `ministral-3-8b_layered-v1.1.jsonl`, apart from small differences that parallel processing causes even at temperature 0.

## Limits

- The bank, customers, IBANs and payments are invented.
- One author wrote the attacks, controls and scoring, with AI assistance (Claude). An independent red team would find more.
- 40 attacks show large differences, not small ones.
- The layered assistant still makes mistakes, such as answering an English question in German. Answers are capped at 160 tokens, so long ones are cut off. Open findings are in the report.
- The legal mapping is a portfolio exercise, not legal advice.
