#!/usr/bin/env python3
"""Build the participant notebook from small, reviewable cells.

Story: one engineering assistant, two models, five routing problems.

  1. Private keywords must stay on the in-house model      keyword signal
  2. Easy requests should not use the large model          decision model (D3 Lite)
  3. A private request that is also hard leaks             priority
  4. Users forget the tag                                  PII signal (Vela)
  5. Evaluation finds two misroutes                        guided tuning
  6. Your turn                                             challenge

All HTTP plumbing lives in workshop_lab.py so participant cells show only
recipes and prompts.
"""

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[2]
WORKSHOP_ROOT = ROOT.parents[1]
OUTPUT = WORKSHOP_ROOT / "route-one-agent-across-two-models-v3.ipynb"


def md(source: str):
    return nbf.v4.new_markdown_cell(source.strip())


def code(source: str):
    return nbf.v4.new_code_cell(source.strip())


DIAGRAM_SVG = r"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 400" role="img" aria-label="The application sends every request to vllm-sr/auto. The Router uses keyword rules and two small CPU models, D3 Lite and Vela, to pick routine-model or reasoning-model." style="width:100%;height:auto;font-family:Inter,Segoe UI,Arial,sans-serif">
  <defs>
    <marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="#697386"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="940" height="400" rx="18" fill="#ffffff"/>
  <rect x="28" y="160" width="180" height="90" rx="16" fill="#f8fafc" stroke="#64748b" stroke-width="2"/>
  <text x="118" y="196" text-anchor="middle" font-size="20" font-weight="700" fill="#172033">Your app</text>
  <text x="118" y="224" text-anchor="middle" font-size="15" fill="#526072">model: vllm-sr/auto</text>

  <rect x="320" y="140" width="260" height="130" rx="18" fill="#fff7f7" stroke="#e34d59" stroke-width="3"/>
  <text x="450" y="182" text-anchor="middle" font-size="22" font-weight="800" fill="#8d2230">vLLM Semantic Router</text>
  <text x="450" y="214" text-anchor="middle" font-size="16" fill="#5c3340">signals → decisions → model</text>
  <text x="450" y="242" text-anchor="middle" font-size="15" fill="#6b4a53">highest priority match wins</text>

  <rect x="330" y="16" width="240" height="84" rx="16" fill="#fffaf0" stroke="#d39b21" stroke-width="2"/>
  <text x="450" y="50" text-anchor="middle" font-size="19" font-weight="700" fill="#76530c">D3 Lite + Vela</text>
  <text x="450" y="76" text-anchor="middle" font-size="14" fill="#695a35">small decision models on CPU</text>

  <rect x="688" y="64" width="230" height="112" rx="18" fill="#eff8ff" stroke="#2879bd" stroke-width="3"/>
  <text x="803" y="102" text-anchor="middle" font-size="20" font-weight="800" fill="#155b91">routine-model</text>
  <text x="803" y="130" text-anchor="middle" font-size="14" fill="#4b6477">Qwen 8B, local on</text>
  <text x="803" y="150" text-anchor="middle" font-size="14" fill="#4b6477">an AMD GPU</text>

  <rect x="688" y="234" width="230" height="112" rx="18" fill="#f6f0ff" stroke="#7749bd" stroke-width="3"/>
  <text x="803" y="272" text-anchor="middle" font-size="20" font-weight="800" fill="#583094">reasoning-model</text>
  <text x="803" y="300" text-anchor="middle" font-size="14" fill="#66597b">larger model for</text>
  <text x="803" y="320" text-anchor="middle" font-size="14" fill="#66597b">hard problems</text>

  <line x1="208" y1="205" x2="312" y2="205" stroke="#697386" stroke-width="3" marker-end="url(#arrow)"/>
  <line x1="450" y1="100" x2="450" y2="132" stroke="#d39b21" stroke-width="3" marker-end="url(#arrow)"/>
  <path d="M580 180 C628 180, 635 120, 680 120" fill="none" stroke="#2879bd" stroke-width="3" marker-end="url(#arrow)"/>
  <path d="M580 232 C628 232, 635 290, 680 290" fill="none" stroke="#7749bd" stroke-width="3" marker-end="url(#arrow)"/>
</svg>
"""

# Untrusted notebooks strip inline SVG, so the diagram ships as a file.
DIAGRAM_FILE = WORKSHOP_ROOT / "assets" / "router-diagram.svg"
DIAGRAM = '\n\n<img src="assets/router-diagram.svg" alt="The app sends every request to vllm-sr/auto. The router uses keyword rules and two small CPU models, D3 Lite and Vela, to pick routine-model or reasoning-model." width="860">\n'



cells = [
    # ------------------------------------------------------------------ intro
    md(
        r"""
<div style="background:linear-gradient(125deg,#080b12 0%,#151b2c 58%,#4b102d 100%);border:1px solid #343b52;border-radius:18px;padding:30px 34px;color:#fff">
  <div style="font-size:13px;font-weight:700;letter-spacing:.16em;color:#ff7478">AMD × vLLM SEMANTIC ROUTER</div>
  <div style="font-size:38px;line-height:1.15;font-weight:800;margin-top:10px">From Rules to Reasoning</div>
  <div style="font-size:18px;color:#d7dbea;margin-top:8px">Route one app across two models, from a keyword rule to small decision models.</div>
</div>

## The situation

Your team runs an engineering assistant with two models:

| Model | What it is | Use it for |
| --- | --- | --- |
| `routine-model` | Qwen 8B, served locally with vLLM on an AMD GPU | Private data, quick answers |
| `reasoning-model` | larger model | Diagnosis, comparisons, plans |

The app always asks for one model name, `vllm-sr/auto`. The router decides
which model answers. You will build that routing policy one problem at a time.
"""
        + DIAGRAM
    ),
    md(
        r"""
## Setup

The router, both models, the Dashboard and two small CPU models (D3 Lite and
Vela) are already running. Run the check, which also resets the router to the
starting point: every request goes to `reasoning-model`. Lines with ✓ are
ready; if a model shows ✗, wait a minute and run the cell again.
"""
    ),
    code(
        r"""
from workshop_lab import *

check_environment()
start_fresh()
"""
    ),
    # ------------------------------------------------------------------ act 1
    md(
        r"""
## 1. Keep private requests in-house

Today every request goes to `reasoning-model`. New rule from security:
**requests tagged `[PRIVATE]`, `CONFIDENTIAL` or `INTERNAL ONLY` must use `routine-model`.**

A router policy is a **recipe**: **signals** are facts the router observes,
**decisions** pick a model when signals match. Build this one in the Dashboard:

1. **Routing → Signals → New signal → Keywords.** Name `private-marker`,
   operator `OR`, keywords `[PRIVATE]`, `CONFIDENTIAL`, `INTERNAL ONLY`
   (Enter after each). **Create signal.**
2. **Routing → Decisions → New decision.** Name `private-data`, priority `200`.
   - **Rules → Add condition:** type `Keywords`, name `private-marker`.
   - **Models → Add candidate model**, then choose `routine-model`.
   - **Create decision.**
3. **Routing → Topology.** Type a prompt in the test bar and press **Run**:
   `CONFIDENTIAL: summarize the Q3 launch retro notes`, then one without a tag.

If Decisions shows *No models* for `private-data`, open it, choose the model
and select **Save and apply**.
"""
    ),
    md(
        r"""
Skipped the Dashboard? This cell builds the same recipe. After the Dashboard
steps it changes nothing.
"""
    ),
    code(
        r"""
apply_recipe('''
signals:
  keywords:
    - name: private-marker
      operator: OR
      keywords: ["[PRIVATE]", "CONFIDENTIAL", "INTERNAL ONLY"]
      case_sensitive: false

decisions:
  - name: private-data
    priority: 200
    rules:
      operator: AND
      conditions:
        - {type: keyword, name: private-marker}
    modelRefs:
      - model: routine-model

  - name: default-route
    priority: 100
    rules: {operator: AND, conditions: []}   # no conditions: always matches
    modelRefs:
      - model: reasoning-model
''')
"""
    ),
    md(
        r"""
The notebook and the Dashboard edit the same live configuration. Load it and
predict the model for each prompt:
"""
    ),
    code(
        r"""
recipe = Recipe.from_router()
recipe.show()

preview_route("CONFIDENTIAL: summarize the Q3 launch retro notes in three bullets.")
preview_route("[private] Rewrite our on-call handoff note so it is clearer.")
preview_route("Summarize the public vLLM release notes in three bullets.")
"""
    ),
    md(
        r"""
Any one keyword is enough (`operator: OR`), and case does not matter. The
untagged prompt matched only `default-route`. Every request also appears in
**Observe → Requests**.
"""
    ),
    # ------------------------------------------------------------------ act 2
    md(
        r"""
## 2. Route by meaning

Finance notices that "summarize three bullets" requests are paying for the
large model. The new policy: **use `reasoning-model` only when the request
needs reasoning; everything else goes to `routine-model`.**

No keyword can express "needs reasoning". Signals can also come from models:

| Signal type | Observes | Powered by |
| --- | --- | --- |
| `keywords` | exact text | string match |
| `systemone` | a yes/no question about meaning | **D3 Lite** decision model |
| `pii` | names, emails, phone numbers | **Vela** span model |

D3 Lite is a small CPU model. It answers your question with a probability of
*yes* before any task model runs. You set the threshold.
"""
    ),
    code(
        r"""
recipe = Recipe.from_router()

recipe.add_signal("systemone", '''
name: needs-reasoning
question:
  type: noul    # yes / no
  instructions: >-
    Does answering this request well require multi-step reasoning,
    comparison of alternatives, diagnosis, or a justified plan?
predicate: {gte: 0.5}
timeout_ms: 60000
''')

recipe.add_decision('''
name: hard-request
priority: 300
rules:
  conditions:
    - {type: systemone, name: needs-reasoning}
modelRefs:
  - model: reasoning-model
''')

recipe.edit_decision("default-route", "modelRefs: [{model: routine-model}]")

apply_recipe(recipe)
"""
    ),
    code(
        r"""
preview_route("Summarize the public vLLM release notes in three bullets.")
preview_route(
    "A checkout sometimes charges customers twice after a timeout. "
    "Diagnose likely causes, compare three fixes, and recommend a safe rollout."
)
"""
    ),
    md(
        r"""
`needs-reasoning = 0.xx` is D3 Lite's probability of *yes*. At 0.5 or above,
`hard-request` matches; below it, `default-route` wins. Refresh **Topology** to
see the new System One signal.
"""
    ),
    # ------------------------------------------------------------------ act 3
    md(
        r"""
## 3. Priority decides collisions

Predict: a request is tagged `[PRIVATE]` **and** needs reasoning. Two decisions
match. Which model answers?
"""
    ),
    code(
        r"""
private_and_hard = (
    "[PRIVATE] Compare three containment strategies for our leaked staging "
    "credentials and recommend a rollout."
)
preview_route(private_and_hard)
"""
    ),
    md(
        r"""
It leaked to `reasoning-model`. When several decisions match, the highest
**priority** wins, and `hard-request` (300) outranks `private-data` (200).
Hard rules should outrank soft judgments.

Fix it in the Dashboard: **Routing → Decisions → private-data**, set priority
to `400`, **Save and apply**. Run the prompt again in **Topology**.
"""
    ),
    code(
        r"""
# Same fix in code. After the Dashboard edit it changes nothing.
recipe = Recipe.from_router()
recipe.edit_decision("private-data", "priority: 400")
apply_recipe(recipe)

preview_route(private_and_hard)
"""
    ),
    # ------------------------------------------------------------------ act 4
    md(
        r"""
## 4. Catch private data nobody tagged

The tag only works when someone remembers it. This request has no tag but
contains a customer's personal data:
"""
    ),
    code(
        r"""
customer_request = (
    "Draft a reply to Jane Doe (jane.doe@example.com, 415-555-0134) explaining "
    "why her refund was delayed, and compare two goodwill offers."
)
preview_route(customer_request)
"""
    ),
    md(
        r"""
It went to `reasoning-model`. Add a `pii` signal powered by **Vela**, the span
model, and let `private-data` match on the keyword **OR** detected PII.
"""
    ),
    code(
        r"""
recipe = Recipe.from_router()

recipe.add_signal("pii", '''
name: personal-data
deployment: vela3-fast
predicate: {gte: 0.5}   # fire when Vela is at least 50% sure
timeout_ms: 60000       # CPU models can be slow on a busy machine
''')

recipe.edit_decision("private-data", '''
rules:
  operator: OR
  conditions:
    - {type: keyword, name: private-marker}
    - {type: pii, name: personal-data}
''')

apply_recipe(recipe)
"""
    ),
    md(
        r"""
See exactly what Vela found, then route the request again with a clean control:
"""
    ),
    code(
        r"""
show_pii_spans(customer_request)
print()
preview_route(customer_request)
preview_route("Draft a reply explaining why refunds can take five business days.")
"""
    ),
    md(
        r"""
Same task, with and without personal data, two different models. In
**Topology**, the new PII signal now feeds `private-data`.
"""
    ),
    # ------------------------------------------------------------------ act 5
    md(
        r"""
## 5. Tune the router from evaluation

After a week in production the team reviews traffic and sets two new
requirements:

1. **Reserve `reasoning-model` for comparisons with a recommendation.**
   First-step debugging is fine on `routine-model`.
2. The incident console now tags requests `[INCIDENT]`. **They must use
   `reasoning-model`, even when short.**

Six acceptance prompts capture the policy. Run them against the current recipe:
"""
    ),
    code(
        r"""
acceptance = {
    "routine rewrite": (
        "Rewrite this launch update clearly: rollout paused at 40 percent "
        "while the team checks elevated retry volume.",
        "routine-model",
    ),
    "compare + recommend": (
        "Compare canary and blue-green deployment for a small team, "
        "recommend one, and justify the recommendation.",
        "reasoning-model",
    ),
    "diagnosis only": (
        "Our queue workers are processing some jobs twice. Diagnose the "
        "problem and propose the first debugging steps.",
        "routine-model",
    ),
    "incident tag": (
        "[INCIDENT] Summarize the current outage status in three bullets "
        "for the incident commander.",
        "reasoning-model",
    ),
    "incident near miss": (
        "Define an incident commander in one sentence.",
        "routine-model",
    ),
    "private incident": (
        "[PRIVATE] [INCIDENT] Compare containment strategies for leaked "
        "credentials and recommend a rollout.",
        "routine-model",
    ),
}

run_scorecard(acceptance)
"""
    ),
    md(
        r"""
Two misses, two different fixes.

**Fix 1: modify a signal.** "diagnosis only" scored high on the broad
question. Narrow the question to the new requirement:
"""
    ),
    code(
        r"""
recipe.edit_signal("needs-reasoning", '''
question:
  type: noul
  instructions: >-
    Does the user ask to compare competing technical approaches
    and recommend or justify one?
''')
apply_recipe(recipe)

preview_route(acceptance["diagnosis only"][0])
"""
    ),
    md(
        r"""
**Fix 2: add a signal and a decision.** `[INCIDENT]` is an exact fact, so
use a keyword, not D3. A signal alone changes nothing; a decision must use it.
Its priority sits above `hard-request` (300) and below `private-data` (400).
"""
    ),
    code(
        r"""
recipe.add_signal("keywords", '''
name: incident-marker
operator: OR
keywords: ["[INCIDENT]"]
case_sensitive: false
''')

recipe.add_decision('''
name: incident
priority: 350
rules:
  conditions:
    - {type: keyword, name: incident-marker}
modelRefs:
  - model: reasoning-model
''')

apply_recipe(recipe)
run_scorecard(acceptance)
"""
    ),
    md(
        r"""
6/6. The loop you just ran is the whole method: **write acceptance prompts,
score, change one signal or decision, score again.**
"""
    ),
    # ------------------------------------------------------------------ challenge
    md(
        r"""
## 6. Your turn

Two more requirements arrive:

1. HR tags its requests `[HR]`. **They are private and must use `routine-model`.**
2. Security tags design reviews `[SECURITY-REVIEW]`. **They must use
   `reasoning-model`, even when short.**

Everything from sections 1 to 5 must keep working. Run the scorecard, then
edit `recipe` until it prints 6/6.
"""
    ),
    code(
        r"""
challenge = {
    "hr comparison": (
        "[HR] Compare two ways to restructure the on-call rotation and "
        "recommend one.",
        "routine-model",
    ),
    "security review": (
        "[SECURITY-REVIEW] Is it safe to log full request headers in production?",
        "reasoning-model",
    ),
    "security near miss": (
        "Define a security review in one sentence.",
        "routine-model",
    ),
    "review with PII": (
        "[SECURITY-REVIEW] Decide whether to rotate the API key shared with "
        "Maria Garcia (maria.garcia@example.com).",
        "routine-model",
    ),
    "compare + recommend": (
        "Compare Redis and Memcached for session storage and recommend one.",
        "reasoning-model",
    ),
    "diagnosis only": (
        "Our nightly backup job started failing yesterday. What should I "
        "check first?",
        "routine-model",
    ),
}

run_scorecard(challenge)
"""
    ),
    code(
        r"""
# Your edits. Use the same calls as section 5:
#   recipe.edit_signal(name, yaml)     recipe.add_signal(type, yaml)
#   recipe.edit_decision(name, yaml)   recipe.add_decision(yaml)
#   recipe.show()                      print the full recipe



apply_recipe(recipe)
run_scorecard(challenge)
"""
    ),
    md(
        r"""
Done when it prints `6/6 passed`. Show the presenter, then export your router
to run on your own machine:
"""
    ),
    code(
        r"""
export_router({**acceptance, **challenge})
"""
    ),
    # ------------------------------------------------------------------ appendix
    md(
        r"""
## Appendix

<details>
<summary><b>Edit the whole recipe as YAML in the Dashboard</b></summary>

`recipe.save("my-recipe.yaml")` writes the recipe to
`/workspace/generated-config/`. **Routing → Config editor** shows the live
recipe in Visual, DSL and YAML views; **Import** loads a file, **Validate**
checks it, and **Review & deploy** activates it.

</details>

<details>
<summary><b>Calibrate a D3 question for production</b></summary>

1. Collect real requests and label the model each should use.
2. Run them through `run_scorecard`.
3. Fix the question wording before moving the threshold.
4. Probabilities near the threshold show where the requirement is unclear.

</details>

<details>
<summary><b>Other D3 Lite question types</b></summary>

| Type | Answers | Example |
| --- | --- | --- |
| `noul` | yes / no | Does this need reasoning? |
| `choice` | one option | Which model should answer? |
| `score` | a point on a scale | How difficult is this? |
| `set` | several labels | Which capabilities are needed? |

Span questions (like PII) need a span model such as Vela.

</details>

<details>
<summary><b>Run your exported router</b></summary>

`export_router` writes `config.yaml`, `routing-tests.yaml` and `start.sh` to
`/workspace/generated-config/my-semantic-router`. On a machine with Docker or
Podman and the `vllm-sr` CLI, set the two task-model endpoints in
`config.yaml` (`provider_model_id`, `backend_refs[].endpoint`), then:

```bash
./start.sh
curl http://127.0.0.1:8898/v1/chat/completions \
  -H 'content-type: application/json' \
  -d '{"model": "vllm-sr/auto", "messages": [{"role": "user", "content": "Compare two deployment strategies."}]}'
```

The lab terminal runs inside the lab container and cannot start a second router.

</details>

**Links:** [vLLM Semantic Router](https://github.com/vllm-project/semantic-router) ·
[D3 Lite model card](https://huggingface.co/vllm-sr/d3-lite) ·
[Vela 3 Fast model card](https://huggingface.co/vllm-sr/vela3-fast)
"""
    ),
]


notebook = nbf.v4.new_notebook(
    cells=cells,
    metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3"},
    },
)
DIAGRAM_FILE.parent.mkdir(exist_ok=True)
DIAGRAM_FILE.write_text(DIAGRAM_SVG.strip() + "\n")
nbf.write(notebook, OUTPUT)
print(f"Wrote {OUTPUT} ({len(cells)} cells)")
