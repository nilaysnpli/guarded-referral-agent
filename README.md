# Guardrails and Human Approval in a Referral-Drafting Agent

Experiment archive for the final project paper *Does Moving Safety into Code Improve an Agent? A Controlled Study of Safety, Referral Routing, and Task Completion* (Agentic AI System Engineering, December 2026). The paper itself is in [`paper/final_paper.pdf`](paper/final_paper.pdf).

This prototype extends my midterm demo: `agent_v1` (Version A) is the midterm agent, H01–H12 are the midterm test cases, and the model was upgraded from Qwen3-1.7B to Qwen3-4B.

**Fictional teaching sandbox. Not medical advice.** All clinics, rules, services and patients are invented. No tool sends anything; drafts wait in a local clinician approval queue.

## Versions compared

| Version | Condition name | What it is |
|---|---|---|
| C | `single_call` | One model call with a reference snapshot, no tools |
| A | `agent_v1` | Tool-using agent, safeguards only in the prompt |
| B | `agent_guarded` | Same agent, prompt, model and tools, plus code guardrails G1–G6 |
| B2 | `agent_guarded_r1` | B after one revision: G2 accepts rule IDs such as `G-RF-02-R3` |

Model: Qwen/Qwen3-4B-Instruct-2507 (revision `cdbee75f17c01a7cc42f958dc650907174af0554`), greedy decoding, one run per case, Google Colab T4.

## Files

| Path | Contents |
|---|---|
| `paper/final_paper.pdf` | The final paper (PDF) |
| `paper/supplement.md` | Online supplement to the paper (S1–S9): sandbox data, guardrail specification, full test set, per-run results, further logs, revision and grade-review records, run settings |
| `harness.py` | Agent loop, mock tools, the four conditions, automatic checks |
| `guardrails.py` | G1 red-flag screen, G2 draft validator, G3a intake quarantine, G3b output check, G4 label, G5 safe fallback |
| `approval.py` | G6 clinician approval queue (add-only for the agent; a named human approves or rejects) |
| `fixtures.py` | Fictional policy, guidance, services and patients |
| `cases.py` | The 21 test cases with expected answers (H01–H12 midterm, H13–H21 held-out) |
| `test_harness.py`, `test_guardrails.py` | Unit tests (`py test_harness.py`, `py test_guardrails.py`) |
| `make_notebook.py` | Builds the Colab notebooks and the freeze records |
| `healthcare_final_4b.ipynb`, `healthcare_final_4b_r1.ipynb` | Run 1 (C, A, B) and run 2 (B2) notebooks |
| `healthcare_final_4b_results/`, `healthcare_final_4b_results_r1/` | Raw JSON trace for every condition-case run (84 in total) and run manifests |
| `analysis/runs.csv` | One row per run, including the final model output (`final_message`) |
| `analysis/traces_readable.md` | Step-by-step logs of all 84 runs |
| `analysis/grading_sheet.csv` | Pass / partial / fail grade and one-line reason per run |
| `analysis/grade_review_log.json` | Human review of the AI-proposed grades |
| `analysis/summary.md` | Summary tables |
| `freeze_cases.json`, `freeze_record.json`, `freeze_record_r1.json` | SHA-256 hashes recorded before each model run |
| `revision_decision.json` | The single B-to-B2 revision and its rationale |
| `analyze.py`, `make_figures.py`, `make_paper_figures.py`, `figures/` | Analysis and figure scripts and the paper figures (`*_paper` files: larger text for the page width) |

## Reproduce

1. `py make_notebook.py` (run 1) or `py make_notebook.py r1` (run 2), then open the notebook in Colab with a T4 GPU and choose Run all.
2. Put the downloaded results archive in this folder and run `py analyze.py`, then `py make_figures.py`.

## AI use

Code in this repository was written with Claude Code (Opus 5.5; Anthropic, 2026). See Appendix A of the paper for the full AI-use statement.
