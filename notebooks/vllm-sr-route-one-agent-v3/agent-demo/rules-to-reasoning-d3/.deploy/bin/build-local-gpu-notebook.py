#!/usr/bin/env python3
"""Build the local-GPU variant from the Foundry participant notebook.

Only the model table and the setup cell differ; the routing story is identical.
"""

from pathlib import Path

import nbformat


ROOT = Path(__file__).resolve().parents[2]
WORKSHOP_ROOT = ROOT.parents[1]
SOURCE = WORKSHOP_ROOT / "route-one-agent-across-two-models-v3.ipynb"
OUTPUT = ROOT / "rules-to-reasoning-with-vllm-sr-local-gpu.ipynb"

REPLACEMENTS = [
    ("Qwen 8B, served locally with vLLM on an AMD GPU", "Gemma 4 12B GGUF on this machine's AMD GPU"),
    ("| larger model |", "| Qwen3 8B GGUF on this machine's AMD GPU |"),
    ('src="assets/router-diagram.svg"', 'src="../../assets/router-diagram.svg"'),
]

LOCAL_SETUP_MD = r"""
## Setup

Both task models run on this machine's AMD GPU behind OpenAI-compatible
endpoints (`:8002` routine, `:8001` reasoning). The router, Dashboard, D3 Lite
and Vela are already running. Run the check, which also resets the router to
the starting point (every request goes to `reasoning-model`).

<details>
<summary>If a task model is missing</summary>

Open two terminals:

```bash
/usr/local/bin/llama.cpp/build/bin/llama-server -m /models/gemma4/gemma-4-12b-it-qat-q4_0.gguf \
  --host 0.0.0.0 --port 18002 --alias routine-model -ngl 999 --ctx-size 8192 --reasoning-budget 0
/usr/local/bin/llama.cpp/build/bin/llama-server -m /models/qwen3/qwen3-8b-q4_k_m.gguf \
  --host 0.0.0.0 --port 18001 --alias reasoning-model -ngl 999 --ctx-size 8192 --reasoning-budget 0
```

</details>
""".strip()

LOCAL_SETUP_CODE = r"""
from workshop_lab import *

check_environment()
start_fresh()
""".strip()


notebook = nbformat.read(SOURCE, as_version=4)
for cell in notebook.cells:
    for old, new in REPLACEMENTS:
        cell.source = cell.source.replace(old, new)
    if cell.cell_type == "markdown" and cell.source.startswith("## Setup"):
        cell.source = LOCAL_SETUP_MD
    elif cell.cell_type == "code" and cell.source.startswith("from workshop_lab import *"):
        cell.source = LOCAL_SETUP_CODE

for old, _ in REPLACEMENTS:
    if any(old in cell.source for cell in notebook.cells):
        raise RuntimeError(f"Replacement left behind: {old}")

nbformat.write(notebook, OUTPUT)
print(f"Wrote {OUTPUT} ({len(notebook.cells)} cells)")
