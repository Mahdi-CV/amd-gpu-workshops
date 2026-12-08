# Presenter guide: From Rules to Reasoning

The notebook is deliberately terse. The explanations it no longer carries live
here as talking points.

## Story

One engineering assistant, two models, one endpoint (`vllm-sr/auto`).

| Act | Problem | Router concept | Payoff on screen |
| --- | --- | --- | --- |
| 1 | Private keywords must stay in-house | keyword signal, decision, fallback (built in the Dashboard) | Topology Run highlights keyword → `private-data` → `routine-model` |
| 2 | Easy requests waste the large model | decision model (D3 Lite) | summary P=0.05 routine, checkout diagnosis P=0.92 reasoning |
| 3 | A private request that is also hard leaks | priority (fixed in the Dashboard) | leak at 300 > 200; after setting 400, Topology shows both signals fire and `private-data` wins |
| 4 | Users forget the tag | PII signal (Vela), OR rule | Vela finds name, email, phone; same task routes differently with and without PII |
| 5 | Evaluation finds two misroutes | tune a signal, add signal + decision | scorecard 4/6 → 6/6 |
| 6 | Attendees solve a similar case | same moves | scorecard 4/6 → 6/6 |

## Timing (estimate, not yet measured with attendees)

| Segment | Min | Running |
| --- | ---: | ---: |
| Slides: why route, signals vs decisions | 8 | 8 |
| Setup check | 3 | 11 |
| 1. Keywords (Dashboard) | 10 | 21 |
| 2. Meaning with D3 Lite | 10 | 31 |
| 3. Priority (Dashboard) | 6 | 37 |
| 4. PII with Vela | 8 | 45 |
| 5. Guided tuning | 10 | 55 |
| 6. Challenge | 15 | 70 |
| Wrap-up, export | 4 | 74 |

## Talking points per act

**Setup.** Task models are Azure Foundry deployments behind a local relay. D3
Lite and Vela are small CPU models inside the lab container; they never write
the answer. If a line shows ✗, run `/opt/workshop/bin/start-platform.sh` in a
terminal and check `/workspace/logs/*.log`.

**Act 1.** Demo the Dashboard steps once on the projector, then let people
repeat them. Signals → New signal → Keywords; Decisions → New decision with a
condition and a model; Topology → Run. Points to make: a saved signal shows
"Skipped at request time" until a decision reads it; `default-route` has no
conditions so it always matches and wins only when nothing ranks higher.
Common slip: the router accepts a decision with no model. If Decisions shows
"No models", open it, choose `routine-model`, Save and apply. The next notebook
cell loads the live recipe, proving Dashboard and code edit the same config.
Requests appear under Observe → Requests (there is no "Insights" page in this
Dashboard build). People who cannot use the Dashboard run the "Skipped the
Dashboard?" cell.

**Act 2.** The new rule flips the default: `default-route` now points at
`routine-model`. D3 Lite answers a `noul` (yes/no) question and returns
P(yes); the predicate `gte: 0.5` is application policy, not a model property.
D3 is zero-shot: wording matters more than the threshold. Mention other
signal families only briefly (complexity, context, jailbreak, conversation,
agent); do not walk the catalog.

**Act 3.** Ask the room to predict before running. Hard requirements
(privacy, compliance) must outrank soft judgments. The fix is one field in
the Dashboard (priority 400, Save and apply). Re-run the prompt in Topology:
both signals fire and the higher-priority decision wins. The following code
cell repeats the fix and is a no-op after the Dashboard edit.

**Act 4.** This is the crowd favorite. Run the leak first, then add the PII
signal. Vela is a span model: it returns the exact text and label, which
makes the decision auditable. The `private-data` decision now has two
triggers (`operator: OR`). Use only fictional data. Vela starts when a recipe
first uses it (about 10 s on the lab CPU). If a preview prints
`ERROR pii:personal-data: systemone_timeout`, Vela answered too slowly and the
signal counted as no match, so the request goes to `reasoning-model`. The
recipe sets `timeout_ms: 60000`; raise it on slow hosts.

**Act 5.** The method is the takeaway: acceptance prompts, score, change one
thing, score again. Fix 1 changes evidence (the D3 question), fix 2 adds an
exact fact (`[INCIDENT]`). A signal alone changes nothing; a decision must
reference it. Priority 350 sits between `hard-request` (300) and
`private-data` (400) so private still wins on "private incident".

**Act 6.** Hints if people stall, in order:
1. One requirement is "add a keyword to an existing list".
2. The other mirrors the `[INCIDENT]` fix.
3. Check the priority of your new decision against `private-data`.

Answers are in `SOLUTION-KEY.md`. Ask finishers to open Insights and explain
two of the six routes.

## Production caveat

A prompt marker is not a privacy control. The workshop teaches router
structure: exact facts, semantic evidence, decisions, priority and
behavior-based validation.

## Verification before delivery

```bash
WORKSHOP_E2E_CONFIRM_MUTATION=1 python3 /opt/workshop/bin/verify-notebook-e2e.py
```

Expected last line: `PASS all 14 checks`.

To test the attendee path through the Dashboard as well (Playwright,
outside the workshop container, see the script header):

```bash
python3 verify-dashboard-flow.py   # expected: PASS mixed Dashboard + notebook flow
```
