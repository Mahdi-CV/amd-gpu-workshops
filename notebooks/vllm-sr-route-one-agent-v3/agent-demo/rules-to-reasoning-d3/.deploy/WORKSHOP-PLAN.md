---
title: From Rules to Reasoning
description: Route one app across two models, from a keyword rule to small decision models (D3 Lite, Vela).
---

# Workshop plan

## Audience

Developers and platform engineers new to vLLM Semantic Router. Basic HTTP and
LLM inference knowledge assumed.

## Outcomes

Participants can turn an application requirement into a routing recipe,
explain why a request reached its model, and tune a recipe against acceptance
prompts.

## Flow

| Act | Requirement | Concept |
| --- | --- | --- |
| 1 | Private keywords stay on `routine-model` | keyword signal, decision, fallback |
| 2 | Only hard requests use `reasoning-model` | decision model (D3 Lite `noul` question) |
| 3 | Private + hard must not leak | priority |
| 4 | Untagged personal data stays in-house | PII signal (Vela), OR rule |
| 5 | Evaluation finds two misroutes (guided) | modify a signal; add signal + decision |
| 6 | `[HR]` private, `[SECURITY-REVIEW]` reasoning (challenge) | same moves |

Timing and talking points: `PRESENTER-GUIDE.md`. Answers and measured
probabilities: `SOLUTION-KEY.md`.

## Writing rules for the notebook

- One representation per prompt: in code, never repeated in markdown.
- Each run cell is followed by at most a short "what you should see" note.
- Rationale goes in the presenter guide, not the notebook.
- No em dashes. Headings name what the reader does or sees.
