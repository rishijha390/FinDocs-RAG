# AskYourPolicies

A RAG assistant that answers questions about a company's finance, travel, procurement, HR and Oracle Integration Cloud (OIC) policies, with citations, an "I don't know" fallback, role-based access and measured retrieval quality.

**Live demo:** https://askyourpolicies.streamlit.app/

The 17 documents are synthetic, for a fictional company, and were designed to be hard: superseded policy versions, US-office and contractor variants, an HR-only file, and a wiki page with a planted prompt injection.

## How it works

```mermaid
flowchart LR
    Q[Question + role] --> R{History words?}
    R -- no --> F1[Filter: current versions only]
    R -- yes --> F2[Include superseded versions]
    F1 --> A[Access filter: HR-only docs hidden from employees]
    F2 --> A
    A --> V[ChromaDB: section-aware chunks with title, version and date header]
    V --> L[Gemini: answer only from sources, cite them, else 'I don't know']
    L --> C[Checks: untrusted links, unsupported numbers]
    C --> U[Answer + cited sources]
```

## Results

Metrics: retrieval hit-rate@5 and MRR, answer accuracy (expected facts present), correct "I don't know" on unanswerable questions, and citation accuracy.

| Stage | Set | Overall | MRR |
|---|---|---|---|
| Baseline, 10 docs | Dev (24) | 96% | 1.00 |
| Final, 15 docs with distractors | Dev (27) | 100% | 0.95 |
| Baseline config, 15 docs | Held-out test (18) | 100% | 0.93 |
| Final config, 15 docs | Held-out test (18) | 94% | 0.94 |
| Safety (injection, access, out of scope) | 6 | 6/6 | — |

### Ablations (dev set)

| Change | Overall | MRR | What it fixed |
|---|---|---|---|
| Fixed 500-char chunks | 96% | 1.00 | — (an approval table was split across chunks) |
| Section-aware chunks | 100% | 0.98 | The split-table failure |
| + 5 distractor documents | 100% | 0.84 | — (older versions took top retrieval slots) |
| + Superseded-version filter | 96% | 0.90 | Precision; but historical questions became unanswerable |
| + Version/date header on every chunk + history router | 100% | 0.95 | Historical questions answered from the right version |

## What I learned

- **My first eval was saturated** (100% hit-rate, MRR 1.00), so I added realistic distractors: superseded versions and policies for other regions and audiences.
- **Document-level hit-rate hid real misses.** Three failures had the right document but not the right section in the top 5.
- **Dev improvements didn't measurably generalise.** On the held-out set, the final config matched the fixed-chunk baseline (MRR 0.94 vs 0.93) and lost one answer: section chunks separated "payment runs" from "payment terms", so a question about "vendor payment runs" missed. Chunk granularity is a trade-off; parent-child retrieval is the next thing I'd test.
- **Retrieval is an attack surface.** The planted injection page ranked first for both injection tests. The model ignored it, but prompt rules are probabilistic, so access control and output checks are plain code.
- **I didn't add hybrid search** because no exact-code question (like OIC-SUB-4401) failed. I measured before adding complexity.

## Safety

- HR-only documents are filtered out **before retrieval** for non-HR roles, so the model never sees them.
- Sources are passed as data; the prompt tells the model to ignore instructions inside them.
- Answers are checked for untrusted links or emails and for numbers that appear in no source.
- Superseded versions are excluded unless the question asks about the past.
- Per-session question limit on the public demo.

## Known limitations

- Small evaluation sets (27 dev, 18 test, 6 safety), so one question moves a score by 4 to 6 points.
- The history router is keyword-based and can miss phrasing like "last year's policy".
- Citation accuracy is 92% on dev: answers can be right while citing the wrong source number.
- Section chunks can lose context from neighbouring sections.

## Run it locally

```bash
python -m venv .venv
.venv\Scripts\activate             # Windows
pip install -r requirements.txt
# create .env with: GEMINI_API_KEY=your-key
python ingest.py                   # builds the ChromaDB index from docs/
python -m streamlit run app.py     # web UI
python rag.py                      # terminal; use `python rag.py hr` for the HR role
python -m pytest -v                # 11 unit tests, no API calls
python eval.py dev                 # evaluation: dev | test | safety | all
```

## Tech stack

Python, ChromaDB (all-MiniLM-L6-v2 embeddings), Gemini API, Streamlit, pytest
