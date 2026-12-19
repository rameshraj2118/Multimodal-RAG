# Retrieval evaluation dataset

The evaluation CLI reads one JSON object per line. Curate labels using document IDs
from `GET /api/documents` and the source locations shown by search results:

```json
{"query":"What changed in the protocol?","relevant_sources":[{"doc_id":"<document-id>","location_contains":"page 4"}]}
```

Each label needs `doc_id` and either an exact `location` or a partial
`location_contains`. The evaluator reports source-level Recall@K, Precision@K, MRR,
retrieval latency, optional response latency, and optional inline-citation correctness.
Keep this dataset separate from user documents and update its labels as the corpus
changes.

Copy [dataset.example.jsonl](./dataset.example.jsonl), replace the placeholders with
real document IDs and locations, and run from `chat1/sih-25231-rag/api`:

```powershell
python -m app.evaluation --dataset ..\docs\evaluation\my-dataset.jsonl --output evaluation-report.json
```

By default, evaluation makes no LLM calls. `--include-generation` measures end-to-end
answer latency and model citation behavior; cloud mode sends questions and retrieved
passages to the configured provider. Accuracy scores describe only the supplied
labeled dataset and are not a guarantee of production retrieval quality.
