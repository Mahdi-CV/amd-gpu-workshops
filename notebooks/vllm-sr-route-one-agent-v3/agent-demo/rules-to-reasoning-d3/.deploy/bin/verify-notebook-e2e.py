#!/usr/bin/env python3
"""Execute the participant notebook against a running workshop image.

The challenge cell receives the reference solution from SOLUTION-KEY.md.
Every story beat is checked against the executed output, then the Router
configuration that was active before the run is restored.

    WORKSHOP_E2E_CONFIRM_MUTATION=1 python3 verify-notebook-e2e.py
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import nbformat
import requests
import yaml
from nbclient import NotebookClient

if os.getenv("WORKSHOP_E2E_CONFIRM_MUTATION") != "1":
    raise SystemExit("Set WORKSHOP_E2E_CONFIRM_MUTATION=1 to allow Router config changes.")

SOURCE_ROOT = Path(os.getenv("WORKSHOP_SOURCE_ROOT", "/workspace"))
NOTEBOOK = Path(os.getenv(
    "WORKSHOP_NOTEBOOK", SOURCE_ROOT / "route-one-agent-across-two-models-v3.ipynb"
))
LAB_MODULE = Path(os.getenv("WORKSHOP_LAB_MODULE", NOTEBOOK.with_name("workshop_lab.py")))
MANAGEMENT_API = os.getenv("ROUTER_MANAGEMENT_API", "http://127.0.0.1:8080")
EVIDENCE_DIR = Path(os.getenv("WORKSHOP_E2E_EVIDENCE_DIR", "/workspace/state/acceptance"))

CHALLENGE_SOLUTION = '''
recipe.edit_signal("private-marker",
    'keywords: ["[PRIVATE]", "CONFIDENTIAL", "INTERNAL ONLY", "[HR]"]')

recipe.add_signal("keywords", """
name: security-review-marker
operator: OR
keywords: ["[SECURITY-REVIEW]"]
case_sensitive: false
""")

recipe.add_decision("""
name: security-review
priority: 360
rules:
  conditions:
    - {type: keyword, name: security-review-marker}
modelRefs:
  - model: reasoning-model
""")
'''

# (marker that identifies the code cell, substrings its output must contain in order)
EXPECTATIONS = [
    ("check_environment()", ["✓ Semantic Router", "✓ Decision model", "✓ PII model in catalog"]),
    ('CONFIDENTIAL: summarize', [
        "DECISION  private-data", "MODEL     routine-model",
        "DECISION  private-data", "MODEL     routine-model",
        "DECISION  default-route", "MODEL     reasoning-model",
    ]),
    ("A checkout sometimes charges", [
        "DECISION  default-route", "MODEL     routine-model",
        "DECISION  hard-request", "MODEL     reasoning-model",
    ]),
    ("private_and_hard = (", ["DECISION  hard-request", "MODEL     reasoning-model"]),
    ('edit_decision("private-data", "priority: 400")', ["DECISION  private-data", "MODEL     routine-model"]),
    ("customer_request = (", ["MODEL     reasoning-model"]),
    ('recipe.add_signal("pii"', ["✓ Recipe active", "private-data"]),
    ("show_pii_spans(customer_request)", [
        "PERSON", "EMAIL_ADDRESS",
        "DECISION  private-data", "MODEL     routine-model",
        "DECISION  default-route", "MODEL     routine-model",
    ]),
    ("acceptance = {", ["4/6 passed"]),
    ("Does the user ask to compare", ["DECISION  default-route", "MODEL     routine-model"]),
    ("name: incident-marker", ["6/6 passed"]),
    ("challenge = {", ["4/6 passed"]),
    ("# Your edits.", ["6/6 passed"]),
    ("export_router(", ["Exported:"]),
]


def output_text(cell) -> str:
    parts = []
    for output in cell.get("outputs", []):
        if output.get("output_type") == "error":
            raise RuntimeError(f"{output.get('ename')}: {output.get('evalue')}")
        if output.get("output_type") == "stream":
            parts.append(output.get("text", ""))
        elif output.get("output_type") in {"execute_result", "display_data"}:
            parts.append(output.get("data", {}).get("text/plain", ""))
    return "".join(parts)


def contains_in_order(text: str, needles: list[str]) -> str | None:
    position = 0
    for needle in needles:
        found = text.find(needle, position)
        if found < 0:
            return needle
        position = found + len(needle)
    return None


def main() -> None:
    baseline = requests.get(f"{MANAGEMENT_API}/api/v1/config", timeout=30)
    baseline.raise_for_status()
    baseline_yaml = yaml.safe_dump(baseline.json(), sort_keys=False)

    workdir = Path(tempfile.mkdtemp(prefix="vllm-sr-e2e-"))
    shutil.copy2(NOTEBOOK, workdir / NOTEBOOK.name)
    shutil.copy2(LAB_MODULE, workdir / "workshop_lab.py")
    os.environ.setdefault("VLLM_SR_WORKSHOP_DIR", str(workdir / "generated-config"))

    notebook = nbformat.read(workdir / NOTEBOOK.name, as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == "code" and cell.source.startswith("# Your edits."):
            cell.source = cell.source.replace(
                "\n\n\n\napply_recipe(recipe)", "\n" + CHALLENGE_SOLUTION + "\napply_recipe(recipe)"
            )

    failures = []
    try:
        client = NotebookClient(
            notebook, timeout=1200, kernel_name="python3",
            resources={"metadata": {"path": str(workdir)}},
        )
        client.execute()
        code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
        for marker, needles in EXPECTATIONS:
            matches = [cell for cell in code_cells if marker in cell.source]
            if len(matches) != 1:
                failures.append(f"{marker!r}: expected one cell, found {len(matches)}")
                continue
            missing = contains_in_order(output_text(matches[0]), needles)
            if missing:
                failures.append(f"{marker!r}: missing {missing!r}")
                print(output_text(matches[0]))
            else:
                print(f"PASS {marker.strip()[:50]}")
    finally:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        nbformat.write(notebook, EVIDENCE_DIR / "route-one-agent-e2e.executed.ipynb")
        etag = requests.get(f"{MANAGEMENT_API}/api/v1/config", timeout=30).headers.get("ETag")
        restore = requests.put(
            f"{MANAGEMENT_API}/api/v1/config",
            headers={"If-Match": etag} if etag else {},
            json={"yaml": baseline_yaml},
            timeout=180,
        )
        print("PASS baseline restored" if restore.ok else f"FAIL restore HTTP {restore.status_code}")

    if failures:
        raise SystemExit("FAIL\n  " + "\n  ".join(failures))
    print(f"PASS all {len(EXPECTATIONS)} checks; executed notebook in {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
