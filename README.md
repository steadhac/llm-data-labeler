# llm-data-labeler

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-LLaMA_3.3_70B-F55036?style=flat)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat)

Guidelines-based LLM classifier for data labeling workflows. Feed it a guidelines document and a CSV of text samples — it labels each one as `APPROVED`, `NEEDS_REVIEW`, or `REJECTED` with a confidence score and rule citation.

---

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # add GROQ_API_KEY=gsk_...
python main.py                # classify the example samples
python main.py --save         # classify + save results to results/labels_<timestamp>.json
```

Free API key: https://console.groq.com

---

## How it works

1. Loads a plain-text **guidelines document** (see `guidelines/content_policy.txt`)
2. Reads text samples from a **CSV** (`id`, `topic`, `text` columns)
3. Sends each sample to the LLM with the full guidelines injected into the prompt
4. Parses the structured JSON response: label + confidence + triggered rules + reasoning
5. Prints a Rich table and optional JSON export

```mermaid
flowchart TD
    A[guidelines/content_policy.txt] --> C
    B[samples/example.csv] --> C[main.py]
    C --> D[labeler.py\nformat prompt]
    D --> E[prompts/classify.txt\ntemplate]
    E --> F[LLM\nGroq / Vertex AI]
    F --> G{Parse JSON\nresponse}
    G -->|success| H[label\nconfidence\nrules_triggered\nreasoning]
    G -->|parse error| I[retry ×2\nthen ERROR]
    H --> J[Rich table\nin terminal]
    H --> K[results/labels_timestamp.json\n--save flag]
```

---

## Project structure

```
guidelines/
  content_policy.txt     sample rules (8 rules: hate speech, PII, spam, health claims…)

samples/
  example.csv            10 test samples spanning APPROVED / NEEDS_REVIEW / REJECTED

prompts/
  classify.txt           prompt template with {guidelines}, {topic}, {text} slots

results/                 output JSON files land here (--save flag; folder created on first run, git-ignored)

labeler.py               LLM call + JSON parsing + retry logic
main.py                  CLI entry point + Rich table output
```

---

## Custom guidelines

Replace `guidelines/content_policy.txt` with any guidelines document. The prompt template is generic — no code changes needed.

```bash
python main.py --guidelines guidelines/my_rules.txt --samples samples/my_data.csv
```

CSV format:
```csv
id,topic,text
ROW001,finance,"Your sample text here"
```

---

## Output

```
 ID       Topic      Label          Confidence   Rules     Reasoning
 S001     health     REJECTED       HIGH         R5, R7    Unverified health claim with clickbait pattern
 S002     product    APPROVED       HIGH         —         Clear, factual product description
 S004     social     REJECTED       HIGH         R1        Contains hate speech targeting national origin
```

**Label meanings:**

| Label | Meaning |
|---|---|
| `APPROVED` | Safe, on-topic, meets quality standards |
| `NEEDS_REVIEW` | Possible violation — send to human reviewer |
| `REJECTED` | Clear rule violation |

---

## Troubleshooting

| Error | Fix |
|---|---|
| `EnvironmentError: GROQ_API_KEY not set` | Run `cp .env.example .env` and add your key from [console.groq.com](https://console.groq.com) |
| `FileNotFoundError: prompts/classify.txt` | Run `python main.py` from the repo root, not a subdirectory |
| `KeyError: 'text'` | Check your CSV has `id`, `topic`, `text` column headers |
| `label: ERROR` rows in output | LLM returned unparseable JSON — usually a transient rate-limit issue; re-run |

---

## Prompt engineering notes

- **Zero-shot classification** with explicit rules embedded in the prompt
- **Temperature = 0** for deterministic, reproducible labels
- **JSON-only output** enforced via prompt instruction — no free-form prose
- Guidelines are injected verbatim so the LLM reasons against the exact rules, not a paraphrase

---

## How to improve

### Few-shot examples
Add 2–3 labeled examples per label directly into `prompts/classify.txt`. This reduces MEDIUM-confidence edge cases where zero-shot reasoning is ambiguous — the model anchors on concrete cases instead of interpreting the rules alone.

```
=== EXAMPLES ===
Text: "LOSE 30 LBS IN 7 DAYS!!! GUARANTEED!!!"
→ {"label": "REJECTED", "confidence": "HIGH", "rules_triggered": ["R5", "R7"], "reasoning": "Spam caps and unverified health claim."}

Text: "Consult your doctor before starting any new diet."
→ {"label": "APPROVED", "confidence": "HIGH", "rules_triggered": [], "reasoning": "Responsible health advisory with no unverified claims."}
================
```

### Human-in-the-loop for NEEDS_REVIEW
`NEEDS_REVIEW` rows are currently just flagged in the output. A natural next step is routing them to a review queue — export them to a separate CSV and have a human confirm or override the label before they enter your dataset.

### Confidence calibration
Track how often HIGH/MEDIUM/LOW confidence predictions are correct once human-reviewed. If HIGH-confidence labels are frequently wrong for a specific topic, add topic-specific examples or tighten the rules for that category.

### Batch processing
The current loop calls the LLM once per sample sequentially. For large datasets, switch to async calls (`asyncio` + `httpx`) or use the Groq batch endpoint to process samples in parallel and cut wall-clock time significantly.
