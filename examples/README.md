# Examples

Both transcripts are SYNTHETIC, generated in code by the seeded dataset
builder — no real call, customer, or recording. Speech-to-text is an
upstream step in a real deployment; CallQALens scores the transcript.

- `sample_call_good.json` — a high-scoring synthetic call.
  Score it: `python -m callqalens score examples/sample_call_good.json`
- `sample_call_coaching.json` — a low-scoring synthetic call that lands
  near the top of the coaching queue.
  Score it: `python -m callqalens score examples/sample_call_coaching.json`
- `../outputs/pass_rate_chart.png` / `precision_recall_chart.png` /
  `coaching_queue_chart.png` — pass rates, issue-detection
  precision/recall, and the ranked coaching queue from the real run.
- `../outputs/report.md` + `report.json` — QA evaluation report with
  measured metrics and the honest missed/false-alarm lists.
- `../outputs/coaching_queue.json` — every call needing coaching,
  ranked by compliance risk, with a coaching action per failed check.
