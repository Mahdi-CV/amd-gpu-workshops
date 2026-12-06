# From Rules to Reasoning

This directory contains hidden deployment and presenter assets for:

```text
From Rules to Reasoning:
Build an Intelligent Model Router with D3 Lite
```

Participant notebooks:

```text
../../route-one-agent-across-two-models-v3.ipynb
  Production Microsoft/Azure Foundry environment

rules-to-reasoning-with-vllm-sr-local-gpu.ipynb
  Hosted AMD GPU environment with locally served task models
```

Story: keyword rule, then meaning with D3 Lite, then priority, then PII with
Vela, then guided tuning (4/6 to 6/6), then a similar challenge.

Participant cells contain only recipes and prompts. The helpers live in
`../../workshop_lab.py`:

```python
check_environment()
recipe = Recipe(yaml)          # add_signal / edit_signal / add_decision / edit_decision
apply_recipe(recipe)
preview_route(prompt)
show_pii_spans(prompt)
run_scorecard(cases)
export_router(cases)
```

Deployment documentation:

```text
.deploy/foundry-cpu/README.md
```

Presenter material:

```text
.deploy/PRESENTER-GUIDE.md
.deploy/SOLUTION-KEY.md
.deploy/WORKSHOP-PLAN.md
```

Rebuild the notebook:

```bash
uv run --with nbformat python .deploy/bin/build-notebook.py
uv run --with nbformat python .deploy/bin/build-local-gpu-notebook.py
```

The first command writes the production notebook to the established root
deployment filename. The second writes the local-GPU variant in this folder.

Run acceptance inside the production image:

```bash
WORKSHOP_E2E_CONFIRM_MUTATION=1 \
  python3 /opt/workshop/bin/verify-notebook-e2e.py
```

Expected:

```text
PASS baseline restored
PASS all 14 checks; executed notebook in /workspace/state/acceptance
```
