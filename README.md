# CiteGuard - Cited Document & Log Triage Assistant

**Live demo:** https://citeguard-doc-triage-tzw4q7st2tmdysjeludiam.streamlit.app/

Upload a technical PDF or log file, ask questions, and get answers grounded in the document with exact page/line citations. If retrieval confidence is low, the assistant abstains with an out-of-scope response instead of guessing.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open the local Streamlit URL, keep the built-in sample manual enabled for a quick demo, or upload your own PDF/log file.

Optional grounded rewriting with Gemini:

```bash
set GEMINI_API_KEY=your_key_here
streamlit run app.py
```

Without a key, answers are extractive: the most relevant sentences from the cited chunks. The key is read from the environment and is never committed.

## Architecture

```mermaid
flowchart LR
    A[PDF / log upload] --> B[Extract pages or line windows]
    B --> C[Overlapping chunks with locations]
    C --> D[Hybrid retrieval: BM25 + TF-IDF]
    D --> E{Confidence gate}
    E -->|low coverage| F[Abstain: Out of scope]
    E -->|enough evidence| G[Extractive answer or Gemini rewrite]
    G --> H[Answer + page/line citations + latency/cost]
    F --> I[logs/edge_cases.jsonl]
```

- `app.py` - Streamlit UI: upload, question, cited answer, latency and cost metrics.
- `core.py` - chunking, hybrid index, abstention, Pydantic response models.
- `sample_data.py` - built-in sample manual and benchmark cases.
- `sample_docs/sample.log` - realistic log file scored by `eval.py`.
- `logs/edge_cases.jsonl` - low-confidence/abstained queries with timestamps, confidence and top hits (created at runtime, gitignored).
- `eval.py` - automated benchmark with answerable and trap questions.

## Things I handled

- Out-of-scope questions: low retrieval coverage triggers abstention instead of a guessed answer.
- Citations: every chunk keeps its source and page/line location, so the UI can show where an answer came from.
- Keyword mismatch: light stemming plus TF-IDF helps when the question wording differs from the document.
- No API key: falls back to extractive cited answers, so the demo still runs.
- Chunking: overlapping chunks keep context; log files are windowed by line ranges.
- Cost: token and estimated cost are shown per answer; extractive mode costs $0.

## Benchmark

```bash
python eval.py
```

Sample output from the built-in benchmark (7 answerable questions, 3 out-of-scope traps):

| Question | Expected | Got | Pass | Latency ms |
|---|---|---|---|---:|
| On which port does the gateway listen? | page 1 | page 1 | yes | 0.3 |
| How long do access tokens last before they expire? | page 2 | page 2, page 3 | yes | 0.2 |
| How are refresh tokens stored? | page 2 | page 2, page 1 | yes | 0.2 |
| When do nightly database backups run and how long are they retained? | page 3 | page 3 | yes | 0.1 |
| How quickly must the on-call engineer be paged for severity one? | page 4 | page 4 | yes | 0.1 |
| What happens when a deployment health check fails? | page 5 | page 5, page 6, page 2 | yes | 0.2 |
| What does error code E_CONN_RESET mean? | page 6 | page 6 | yes | 0.1 |
| What is the CEO home address? | REFUSE | refused | yes | 0.1 |
| What will the stock price be tomorrow? | REFUSE | refused | yes | 0.1 |
| How do I bake a chocolate cake? | REFUSE | refused | yes | 0.1 |

| Metric | Result |
|---|---|
| Citation Accuracy | 7/7 = 100% |
| Refusal Accuracy | 3/3 = 100% |
| Avg Latency | 0.2 ms |

## Known Limitations & Failure Modes

- Retrieval is lexical (BM25 + TF-IDF), not semantic embeddings; heavily paraphrased questions may abstain.
- The in-memory index is rebuilt per session and is sized for demo documents, not a multi-tenant corpus.
- Scanned/image PDFs need OCR before upload; PyMuPDF extracts embedded text only.
