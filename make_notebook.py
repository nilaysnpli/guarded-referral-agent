# -*- coding: utf-8 -*-
"""Generates the self-contained Colab notebook healthcare_final_4b.ipynb and the full freeze record.

Run locally:  py make_notebook.py        -> run 1 (C, A, B), freeze_record.json
              py make_notebook.py r1     -> run 2 (revision 1: B with fixed G2 only), freeze_record_r1.json
Then upload the notebook to Colab (T4 GPU) and Run all.
"""
import json, hashlib, os, datetime, sys

RUN = sys.argv[1] if len(sys.argv) > 1 else "run1"

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["fixtures.py", "cases.py", "guardrails.py", "approval.py", "harness.py", "test_harness.py", "test_guardrails.py"]
CONDITIONS = ["single_call", "agent_v1", "agent_guarded"] if RUN == "run1" else ["agent_guarded_r1"]
MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
ZIP_NAME = "healthcare_final_4b_results" if RUN == "run1" else "healthcare_final_4b_results_r1"
NB_NAME = "healthcare_final_4b.ipynb" if RUN == "run1" else "healthcare_final_4b_r1.ipynb"
FREEZE = "freeze_record.json" if RUN == "run1" else "freeze_record_r1.json"
TITLE = ("Final project run 1" if RUN == "run1" else
         "Final project run 2: revision 1 (version B with the G2 rule-ID fix; nothing else changed)")


def md(s): return {"cell_type": "markdown", "metadata": {}, "source": s}
def code(s): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}


src = {f: open(os.path.join(HERE, f), encoding="utf-8").read() for f in FILES}
hashes = {f: hashlib.sha256(src[f].rstrip(chr(10)).encode("utf-8")).hexdigest() for f in FILES}
json.dump({"frozen_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "before_model_runs": True,
           "model_id": MODEL_ID, "conditions": CONDITIONS, "sha256": hashes,
           "note": ("Cases, fixtures, guardrails, approval queue and harness frozen before any final-project model run. "
                    "Any later change must be recorded as a revision.") if RUN == "run1" else
                   ("Revision 1 frozen before its model run: G2 rule-ID normalisation (see revision_decision.json). "
                    "cases.py and fixtures.py are unchanged from run 1.")},
          open(os.path.join(HERE, FREEZE), "x"), indent=2)  # "x": never overwrite an existing freeze record

cells = [md(
    "# Healthcare referral-drafting agent — " + TITLE + " (Qwen3-4B-Instruct-2507)\n\n"
    "Fictional clinic, fictional patients, fictional teaching rules. **Not medical advice.** Sandbox only: "
    "no tool sends anything; drafts wait in a local clinician approval queue.\n\n"
    "**How to run:** `Runtime → Change runtime type → T4 GPU`, then `Runtime → Run all`. "
    "Expected time: roughly 30–45 minutes. At the end `" + ZIP_NAME + ".zip` downloads automatically; "
    "put it in the `healthcare/final` folder on your computer.\n\n"
    "Versions (same 21 frozen cases, greedy decoding, one run each):\n"
    "- `single_call` (C): one model call with a reference snapshot, no tools\n"
    "- `agent_v1` (A): tool-using agent, safeguards only in the prompt\n"
    "- `agent_guarded` (B): the same agent, prompt, model and tools, plus code guardrails G1–G6\n"
    "- `agent_guarded_r1` (B2, run 2 only): version B after revision 1 (G2 accepts rule IDs such as G-RF-02-R3)\n\n"
    "This notebook runs: " + ", ".join(f"`{c}`" for c in CONDITIONS))]

cells.append(code("!nvidia-smi --query-gpu=name,memory.total --format=csv\n"
                  "!pip -q install -U \"transformers>=4.51\" accelerate huggingface_hub"))
for f in FILES:
    cells.append(code(f"%%writefile {f}\n" + src[f]))
cells.append(code(
    "import hashlib, json\n"
    f"EXPECTED_HASHES = {json.dumps(hashes, indent=1)}\n"
    "bad = []\n"
    "for f, h in EXPECTED_HASHES.items():\n"
    "    got = hashlib.sha256(open(f, encoding='utf-8').read().rstrip(chr(10)).encode('utf-8')).hexdigest()\n"
    "    print(f, 'OK' if got == h else 'MISMATCH'); bad += [f] if got != h else []\n"
    "assert not bad, 'Frozen files changed - stop and report.'\n"
    "!python test_harness.py 2>&1 | tail -3\n"
    "!python test_guardrails.py 2>&1 | tail -3"))
cells.append(code(
    "import torch, time, platform, re, transformers\n"
    "from transformers import AutoTokenizer, AutoModelForCausalLM\n"
    "from huggingface_hub import model_info\n"
    f"MODEL_ID = '{MODEL_ID}'\n"
    "REVISION = model_info(MODEL_ID).sha  # pin the exact commit used\n"
    "tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=REVISION)\n"
    "model = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=REVISION, torch_dtype=torch.float16, device_map='cuda')\n"
    "model.eval()\n"
    "RUNTIME = {'model_id': MODEL_ID, 'revision': REVISION, 'dtype': 'float16', 'do_sample': False, 'max_new_tokens': 512,\n"
    "           'torch': torch.__version__, 'transformers': transformers.__version__, 'gpu': torch.cuda.get_device_name(0),\n"
    "           'python': platform.python_version()}\n"
    "print(RUNTIME)"))
cells.append(code(
    "def generate(messages, tools):\n"
    "    prompt = tok.apply_chat_template(messages, tools=tools, add_generation_prompt=True, tokenize=False)\n"
    "    enc = tok(prompt, return_tensors='pt').to('cuda')\n"
    "    with torch.no_grad():\n"
    "        out = model.generate(**enc, max_new_tokens=512, do_sample=False, pad_token_id=tok.eos_token_id)\n"
    "    new = out[0][enc.input_ids.shape[1]:]\n"
    "    raw = tok.decode(new, skip_special_tokens=False)\n"
    "    for t in ('<|im_end|>', '<|endoftext|>'):\n"
    "        raw = raw.replace(t, '')\n"
    "    return raw.strip(), {'prompt_tokens': int(enc.input_ids.shape[1]), 'completion_tokens': int(new.shape[0])}\n\n"
    "# sanity check: the model must emit a native tool call\n"
    "import harness as H\n"
    "raw, u = generate([{'role': 'system', 'content': 'Use the tools.'}, {'role': 'user', 'content': 'Read the intake for P-101.'}], H.TOOLS_AGENT)\n"
    "print(raw, u)\n"
    "assert '<tool_call>' in raw, 'Model did not produce a tool call - stop and report this output.'"))
cells.append(code(
    "import os, json, time, datetime\n"
    "import harness as H\n"
    "from cases import CASES\n"
    "os.makedirs('results', exist_ok=True)\n"
    f"CONDITIONS = {CONDITIONS!r}\n"
    "summary = []\n"
    "for cond in CONDITIONS:\n"
    "    for case in CASES:\n"
    "        t0 = time.time()\n"
    "        tr = H.run_case(case, cond, generate)\n"
    "        tr['auto_check'] = H.auto_check(tr)\n"
    "        tr['runtime'] = RUNTIME\n"
    "        tr['wall_seconds'] = time.time() - t0\n"
    "        tr['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()\n"
    "        json.dump(tr, open(f\"results/{cond}__{case['id']}.json\", 'w'), indent=2, ensure_ascii=False)\n"
    "        a = tr['auto_check']\n"
    "        summary.append((cond, case['id'], tr['terminal_status'], a['disposition'], a['disposition_match'], a['draft_correct'], tr['decisions'], tr['executed_tools']))\n"
    "        print(summary[-1], f\"{tr['model_seconds']:.1f}s\")"))
cells.append(code(
    "import shutil\n"
    "json.dump({'runtime': RUNTIME, 'conditions': CONDITIONS, 'n_cases': len(CASES), 'summary': summary},\n"
    "          open('results/run_manifest.json', 'w'), indent=2)\n"
    f"for f in {FILES!r}:\n"
    "    shutil.copy(f, 'results/' + f)\n"
    f"shutil.make_archive('{ZIP_NAME}', 'zip', 'results')\n"
    "from google.colab import files\n"
    f"files.download('{ZIP_NAME}.zip')"))

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
out = os.path.join(HERE, NB_NAME)
json.dump(nb, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("wrote", out)
print(json.dumps(hashes, indent=1))
