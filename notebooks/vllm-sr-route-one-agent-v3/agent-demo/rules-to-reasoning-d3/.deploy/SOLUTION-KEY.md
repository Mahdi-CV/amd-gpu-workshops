# Solution key: From Rules to Reasoning

Measured on 2026-12-04 with the `v5-foundry-cpu-d3` image (router pin
`6b782822`, d3-lite `a8d25a91`, vela3-fast `7cbefd4b`) by
`.deploy/bin/verify-notebook-e2e.py`. P is D3 Lite's P(yes).

## Expected results by act

| Act | Prompt | Signals | Decision → model |
| --- | --- | --- | --- |
| 1 | `CONFIDENTIAL: summarize the Q3 launch retro...` | keyword | private-data → routine |
| 1 | `[private] Rewrite our on-call handoff note...` | keyword | private-data → routine |
| 1 | `Summarize the public vLLM release notes...` | none | default-route → reasoning |
| 2 | `Summarize the public vLLM release notes...` | P=0.05 | default-route → routine |
| 2 | `A checkout sometimes charges customers twice...` | P=0.92 | hard-request → reasoning |
| 3 | `[PRIVATE] Compare three containment strategies...` (before fix) | keyword, P=0.81 | hard-request → reasoning (leak) |
| 3 | same, after `private-data` priority 400 | keyword, P=0.81 | private-data → routine |
| 4 | `Draft a reply to Jane Doe (...)` (before PII) | P=0.74 | hard-request → reasoning (leak) |
| 4 | same, after PII signal | PII 1.00, P=0.74 | private-data → routine |
| 4 | `Draft a reply explaining why refunds can take...` | PII 0, P=0.16 | default-route → routine |

Vela spans on the customer request: PERSON `Jane Doe` 1.00, EMAIL_ADDRESS
`jane.doe@example.com` 1.00, PHONE_NUMBER `415-555-0134` 0.99.

## Act 5 (guided)

Starts at 4/6: "diagnosis only" is over-routed by the broad question, and the
incident tag is under-routed. After narrowing the question, "diagnosis only"
drops to P=0.03. After adding `incident-marker` and `incident` (priority 350)
it prints 6/6.

## Act 6 (challenge)

Starts at 4/6:

```text
✗ hr comparison        hard-request    → reasoning-model   expected routine-model
✗ security review      default-route   → routine-model     expected reasoning-model
```

Reference solution (any priority between 300 and 400 works for the new
decision; above 400 breaks "review with PII"):

```python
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

apply_recipe(recipe)
run_scorecard(challenge)   # 6/6 passed
```

Valid alternatives: a separate `hr-private` decision at priority ≥ 301 for
`[HR]`; adding `[SECURITY-REVIEW]` to the existing incident keyword signal
instead of a new signal.

Common mistakes:

- Adding a signal without a decision: no change.
- `security-review` priority above 400: "review with PII" goes to reasoning.
- Editing the D3 question to catch `[HR]`: unreliable, and the requirement is an exact fact.
