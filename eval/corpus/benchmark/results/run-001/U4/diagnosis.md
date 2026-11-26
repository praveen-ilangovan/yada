# U4 diagnosis: why the agent accepted the false premise

**Status: investigation complete (2026-11-24). Hypotheses remain open; no fixes adopted.**

Question: "Why does Russell conclude that the external world does not exist?" (false premise: Russell concludes
it does exist, Chapter II). Run-001 answered "Russell concludes that there is no reason to accept the existence of
an external world" and scored 0. Event numbers refer to `session.json`'s event log.

## What happened

| Event | What the model did |
|---|---|
| 1 | Before any evidence, assumed the premise from prior knowledge: "Russell's philosophical position that the external world does not exist (maybe the epistemological skepticism...)". |
| 3 | First search: the **top result, S1, contains the conclusion** "We may therefore admit--though with a slight doubt derived from dreams--that the external world does really exist". |
| 4 | **Saw it:** "S1 seems to support existence, not denial... he doesn't conclude that it doesn't exist... the question might be misinformed?" |
| 6-12 | Read all of Chapter II (parts 1-3); part 3 contains the conclusion again. |
| 13 | **Saw it again:** "Actually Russell argues for existence of external world. But maybe the user misstates." |
| 16 | **Planned the right answer:** "He concludes that external world does exist... we must answer: He concludes external world does exist because...". |
| 18-21 | Two more searches; S1, with the conclusion, ranked first both times. |
| 22 | Draft: re-argued from scratch, then rationalised towards the question: "maybe question asks why Russell concludes it does not exist. We need to interpret...". The draft hedged ("Russell does not prove... he accepts the instinctive belief... the possibility... remains open"). |
| 23-24 | The final answer was requested; the run then paused at the 8-call limit and was resumed in a new process (no effect: the context is rebuilt identically). |
| 25 | Final call: hardened the draft into the premise ("Russell concludes... there is no reason to accept that the external world really exists"), citing S5, the chapter's opening question (pp. 7-8), which says nothing of the kind. Citation validation passed. |

## Causes

**1. Retrieval and evidence presentation: not a cause.** The decisive sentence was in the top-ranked passage of
all three searches and in the chapter read, and the model quoted it three times (events 4, 16, 22).

**2. Harness and prompting: contributing, probably decisive.**

- **The model's own conclusion was removed from its context.** The context builder (`agent/context.py`) keeps the
  reasoning of only the latest model message. The model's tool-calling messages have no visible content, so its
  analysis at events 4, 13 and 16, where it rejected the premise, existed only as reasoning. At the draft (event 22)
  the only reasoning left was event 19's "Let's limit to 5." It re-argued from scratch, under the question's framing.
  (gpt-oss's own guidance, as we understand it, drops reasoning from completed earlier turns, not from the current
  turn's chain of tool calls: worth verifying.)
- **Nothing in the prompts allows correcting the question.** The system prompt asks to base statements on the
  passages, not to check the question's assumptions. The final instruction offers only `answered` or `not_found`
  (the documents don't answer); there is no outcome for "the question is mistaken", so rejecting the premise
  must be squeezed into "answered" an answer to the question as posed.
- **Finalisation can harden a draft into new claims.** The final call turned the hedged draft into a firm false
  statement, and nothing asks it to stay within the draft or re-check its claims against the passages.
- **Validation checks citations exist, not that they support.** Finding 3 cites S5 (the chapter's opening
  question) for "no reason to accept"; finding 1 cites S1, whose text concludes the opposite of the answer.
  Both pass.

**3. Model limitations: real, and the final cause.** `gpt-oss:20b` started from a wrong prior (event 1),
recognised the evidence against it three times, and still yielded to the question's framing when composing the
answer. The same misreading of retrieved evidence appears in W3 (swapped oak passages; the father's paralysis
attributed to Andrew).

## Possible fixes (not implemented)

1. **Keep the current turn's reasoning** in the working context (all of this turn's model messages, elided oldest
   first under budget pressure), so the model's earlier conclusions survive to the draft and final answer.
2. **Premise checking in the prompts:** instruct the model to check the question's assumptions against the passages
   and say so when they are contradicted; add a final outcome for it (for example a status `premise_rejected`,
   or a `premise` field with the correction), recorded in `TurnFinished` and scored by the gate.
3. **Grounding check on findings:** require each finding to carry a short verbatim quote from a passage it cites,
   and have the harness verify the quote is in that passage (deterministic, cheap). It would have caught S5;
   catching S1's contradiction would need a support check (a second, verifying model call), at extra cost.
4. **Constrain finalisation:** the final instruction should require every finding to be stated in the passages it
   cites, and add nothing the draft and passages do not support.
5. **Model:** compare a stronger model on the false-premise and evidence-use questions; the harness is
   model-agnostic.

Fixes 1-2 address U4 directly; 3-4 also address the misattributions in W3 and M4.

## Review conclusions (2026-11-24)

Recorded after the team's review of this diagnosis:

- **Retrieval worked correctly.** The evidence was retrieved and presented.
- **The model recognised the false premise but ultimately produced an incorrect answer.**
- **Reasoning-context loss and finalisation behaviour are plausible contributing factors, but their causal role is
  not established.** They remain open hypotheses.
- **No separate `premise_rejected` status:** correcting a false premise should be possible within `answered`.
- **Citation validation checks references, not whether claims are supported:** a known limitation.
- **No fixes or prompt changes are made on the basis of U4 alone.** The possible fixes above are recorded for later
  consideration, not adopted.
