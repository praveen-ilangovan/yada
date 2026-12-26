# The Investigator's Laboratory: reconciliation and staged research programme

**Status:** proposal for discussion, 2026-12-20. Nothing is implemented, built, installed or run.

**Update, 2026-12-20 (later):**
- This proposal is kept as the **future research direction**.
- The programme now proceeds in very small, independently validated increments. Their decisions and experiments
  are recorded in `EXPERIMENTS.md`.
- **Settled there:** D1 (Docker, initially) and D3 (a standalone research harness in `laboratory/`).
- Everything else here stays open, including R-1.

**Inputs:**
- `RESEARCH-DIRECTION.md`: written on 2026-12-19, kept unchanged as the record of that evening.
- The reviewers' agreed direction of 2026-12-20: research objective, principles, environment, reference experiments
  and RQ1–RQ8. Summarised in §1.

**Curation stays parked.** All existing research and results are preserved.

**Labels:**
- **[O] observed** here or in our traces.
- **[D] documented** by a vendor. From public documentation as I recall it, not yet verified on this machine.
- **[I] inference.**
- **[H] hypothesis.**
- **[Q] open question.**

## 1. The agreed direction, as I understand it

**Objective:** understand and recreate the computational capabilities that make agents such as Codex CLI and Claude
Code effective, and apply them to document investigation.

**The central separation:** the investigator's intelligence (the model) from its computational environment, and
both from the agent's execution architecture.

**Principles:**
- general-purpose capabilities, not question-specific tools;
- isolated, session-scoped workspaces;
- provider-agnostic intelligence; local execution need not mean local inference;
- observable, reproducible execution;
- security enforced by the environment, independently of the model;
- capabilities expanded only on evidence;
- continuous comparison with Codex CLI and Claude Code;
- research isolated from production YADA.

**Environment, initial thinking:**
- read-only original documents, and possibly YADA's parsed representations;
- a writable workspace;
- Bash;
- Python with data and document libraries;
- standard utilities.

**Runtime:** Docker is preferred for research, not decided. A rich environment behind a minimal agent-facing
interface.

**Do not design** around the limits of today's local models.

## 2. Reconciliation with last night's document

### 2.1 Agreement

| Topic | 2026-12-19 | 2026-12-20 |
|---|---|---|
| Core hypothesis | operate on evidence, not only retrieve it (§3) | same, broadened to "recreate the computational capabilities" |
| General environment over per-operation tools | corollary in §3 | principle 1, and "minimal agent-facing interface" |
| Original source documents, read-only | "authorised original source documents" | read-only originals |
| Writable working area | writable working directory | writable, session-scoped workspace |
| Python | yes | yes, with libraries |
| Complements YADA, not mandatory | §4 | implied by RQ4 (when is retrieval enough?) |
| Isolation, resource bounds, reproducibility | open question | principles, and RQ6–RQ7 |
| Provenance (ADR 0001) | open question | RQ5 |
| Local models | open question | RQ3; not designed around them |
| Beyond tables, including semantic work | open question | RQ4 |

### 2.2 Differences

**1. Scope of the objective.**
- Last night: motivated by tables, with S8 and the context budget.
- Today: a general research programme on the investigator's environment and its separation from model and
  architecture. Tables become one class of test, not the purpose.

**2. Shell.**
- Last night: "Python, possibly other controlled utilities."
- Today: Bash is first-class from the start.
- In the trace [O], Codex's shell, not Python alone, was what it used: `unzip`, `pdfinfo`, `pdftotext`, `pdftoppm`,
  a Swift script. Today's position matches the evidence better.

**3. Reference harnesses.**
- Last night: a one-off exploratory observation.
- Today: living references used throughout, with a defined list of what to observe. This is a methodological change:
  it needs a protocol and an instrument (§4, Stage 0).

**4. Runtime.**
- Last night: no preference.
- Today: Docker preferred, alternatives to be considered. See §3.2 for the one fact that bears directly on this.

**5. Workspace scope.**
- Last night: "investigation-scoped", with artefacts persisting "independent of model context and curation".
- Today: "session-scoped".
- In YADA, a session holds several investigations (ADR 0013). The two are compatible only if "session" means YADA's
  session. Needs a decision (§3.4, D6).

**6. Missing from today's list.** Last night listed visual inspection and skills; today's list does not mention them.
Both are §3.1.

### 2.3 Items in last night's document that today's direction now answers

- **"Is Python sufficient?"** Answered in principle: shell plus Python, with other runtimes added on evidence.
- **"Original documents or YADA's representations?"** Answered as a direction: originals read-only, YADA's
  representations possibly. Still open as an experimental variable (D4).

## 3. Overlooked requirements, assumptions and unresolved decisions

### 3.1 Overlooked requirements

**R1. Visual inspection is an interface element, not a utility.**
- [O] On the PDF table count, Codex rendered pages and *viewed* them (`view_image`). That was decisive for the
  ambiguous pages, 38–40 and 43–45.
- A shell can create an image but cannot put it in the model's context. Something in the agent-facing interface has
  to.
- Two consequences:
  - the "minimal interface" is at least shell plus image viewing;
  - the model must accept images, which many local models do not.

**R2. Output bounds are the interface's real design problem.**
- Whatever a command prints enters the context.
- The curation programme exists because tool results overflowed the context (`eval/experiments/curation/STATUS.md`).
- A shell tool needs a stated policy: truncation, a pointer to the full output in the workspace, and a size shown to
  the model. That policy is part of the execution architecture and should be a recorded experimental variable, not an
  accident.

**R3. Skills are a third variable, alongside model and environment.**
- [O] Codex read a vendor "documents" skill before S8, and a "PDF" skill before the count.
- Skills carry method knowledge, such as "a DOCX is a zip; parse `word/document.xml`". They are neither model nor
  environment.
- If they are not controlled for, "environment" effects will be partly skill effects. RQ2 should cover them, and
  reference runs should record which skills were read and preserve their text.

**R4. Blindness and contamination of reference runs.**
- Both harnesses load user-level and project-level instructions and memory (AGENTS.md, CLAUDE.md, Claude Code's
  auto-memory) [D].
- The Claude Code on this machine has extensive YADA memory.
- Reference runs need a clean home or config, a folder holding only the source documents, and no route to the
  repository or ground truth.

**R5. Adversarial documents.**
- Executing code chosen by a model that has read a document means document content can steer execution: prompt
  injection with a shell.
- "Security enforced by the environment" must assume the documents are hostile:
  - no network by default;
  - originals mounted read-only;
  - no credentials inside the workspace;
  - limits on CPU, memory, disk, processes and wall time.
- This bears on RQ7 from the first prototype, not only at hardening.

**R6. API keys stay outside the workspace.**
- Local execution with frontier inference means the model call is made by the harness, outside the sandbox.
- The workspace must never hold a provider key.

**R7. Provenance needs a source-coordinate vocabulary.**
- ADR 0001 citations resolve to YADA's evidence units (S# aliases for FEUs and blocks).
- A finding computed from `word/document.xml` row 601, or from a PDF page region, has no such unit.
- RQ5 needs a decision on what a computed citation points to:
  - YADA units, which requires a mapping;
  - source coordinates (file, page, XML path or cell, bounding box);
  - both.
- And on how a reader verifies it. This is architectural and should be decided before the first prototype is judged
  on citations.

**R8. Two meanings of "reproducible".**
- **Re-execution:** the retained scripts, run on the same inputs, give the same artefacts. Deterministic and testable.
- **Re-investigation:** the agent, run again, reaches the same answer. Stochastic; measured by repetitions.
- RQ6 should name which one each experiment tests.

**R9. Pinned versions.**
- [O] The session's log records Codex CLI 0.179.0, from VS Code. The CLI installed on the path is 0.178.0. Claude
  Code here is 2.1.352.
- Harness versions, models, effort settings and skill texts change under us. Each reference run must record them.

**R10. Ground truth for the PDF.**
- The wellbeing PDF has no table ground truth (the 18/17/14 counts).
- Any PDF question used to compare harnesses needs a ground truth written first, under a stated convention.

### 3.2 A fact that bears on the Docker preference

- **What Codex used [O]:** a Swift/AppKit script to build contact sheets. That is macOS-only.
- **What both harnesses document [D]:** OS-native sandboxes, not containers. Codex uses Seatbelt on macOS and
  Landlock/seccomp on Linux. Claude Code uses Seatbelt on macOS and bubblewrap on Linux.
- **On this machine [O]:** Docker 28.5.1 is installed. On macOS it runs a Linux VM.

So a Docker laboratory is a Linux environment, compared against references that ran natively on macOS with macOS
tools.

**[I]** This does not argue against Docker; its reproducibility and resource controls are real. But "our environment
vs theirs" (RQ8) then mixes OS, toolset and isolation mechanism.

**[Q]** Whether that matters is empirical. Stage 1 can measure it (§4).

### 3.3 Assumptions worth stating

**A1. Codex's success came from computation.**
- Unestablished. Model (`gpt-6.1-sol`), skills, no context budget and a conversational setting are all confounded
  with it.
- The first experiment should test this assumption, not build on it.

**A2. A minimal shell-centred interface suffices for frontier models.**
- [I] Plausible, but the evidence is mixed. The two references take different positions [D]:
  - Codex is shell-centred, plus patch, image-view and plan tools.
  - Claude Code adds dedicated file read, write, edit and search tools beside Bash.
- That difference is itself evidence for RQ2, not a settled answer.

**A3. Frontier models' shell competence transfers to documents.**
- [I] These models are heavily tuned for software tasks in exactly these harnesses.
- Document investigation is adjacent, but not the same.

**A4. A YADA-built harness with the same model and environment would perform like the reference.**
- That is RQ8's question. It should not be assumed.

**A5. ADR 0001's evidence contract stays authoritative for computed findings.**
- Probably right, but it needs extending (R7).

### 3.4 Unresolved decisions

| # | Decision | When it is needed | My lean |
|---|---|---|---|
| D1 | Runtime: Docker, native OS sandbox, or another VM | before Stage 2 | decide after Stage 1's capability census |
| D2 | Agent-facing interface: shell only, or shell + image view, or + file tools, or + plan | the starting point before Stage 2; the variants in Stage 3 | start with shell + image view (R1) |
| D3 | Where the laboratory agent lives: YADA's harness (event log, curation, budget) or a separate research harness | before Stage 2 | a research harness outside `src/yada`, reusing YADA's model clients, to respect isolation |
| D4 | Originals, YADA representations, or both | before Stage 2; a variable in Stage 3 | originals first |
| D5 | What a computed citation points to (R7) | before Stage 2 is judged on citations | Q for discussion |
| D6 | Workspace lifetime: per investigation or per YADA session | before Stage 2 | per investigation for research, simpler to reproduce |
| D7 | Context budget for laboratory runs: 27,648 (experiment), 244,736 (production) or unbudgeted | before Stage 2 | run at both, because the budget is what broke S8 |
| D8 | Models in scope: frontier (Sol, Astra, a Claude model?) and local (Qwen, Gemma) | Stage 1 for references; Stage 4 for local | Q |
| D9 | Output-size policy (R2) | before Stage 2 | Q |
| D10 | How skills are treated (R3): excluded, our own, or the vendors' | Stage 1 records them; decide before Stage 3 | record first |

## 4. Proposed staged programme

**The order follows one rule: observe before building.**
- Principle 6 requires the environment's contents to be justified by evidence.
- So the first evidence comes from the reference harnesses, on questions we already have ground truth for.

### Stage 0: protocol and instrument (no paid runs)

**Question set:**
- The single-table scenarios S1, S3, S6, S7, S8, S9 and S10 on the r1000 register. They have ground truth, and
  YADA's frontier results already exist in run-002 (`gpt-6.2-sol` and Astra, 27,648 budget).
- Two or three wellbeing-PDF questions on the 10-page Annex 2 table, with ground truth written first (R10).
- Two semantic questions from the existing benchmark as controls, where computation should not be needed. Does the
  reference reach for it anyway?

**Run protocol:**
- one question per fresh session;
- non-interactive mode (`codex exec --json`; `claude -p` with stream output [D]);
- a blind folder holding only the source document;
- a clean configuration and home (R4);
- no network;
- versions and settings recorded (R9).

**Trace instrument:** a normaliser from both harnesses' session logs to one schema: commands, tools, files created,
images viewed, skills read, errors, timings, tokens. It keeps observed, documented and inferred separate, as you
asked.

**Measures:**
- correctness against ground truth;
- provenance (can each claim be located in the source?);
- capability census;
- verification and error recovery;
- completion;
- time, tokens, cost.

### Stage 1: the first experiment, R-1 "reference census"

**Design:**
- Stage 0's question set, run on Codex CLI and Claude Code.
- Fresh sessions; one repetition first, then three on the questions that discriminate.
- Codex on `gpt-6.2-sol` if it can be selected, so the model matches YADA's run-002 [Q: verify]. Claude Code on a
  Claude model.

**Optional arm:** Claude Code with Bash disabled (dedicated read tools only).
- This gives a within-harness, within-model contrast of computation against no computation.
- It is the cleanest test of A1 available without building anything.

**What R-1 should establish, and why it comes first:**

1. **Whether the gap is real and how big it is.**
   - It replaces last night's single anecdote with ground-truthed results across directed, complete-coverage, open
     and semantic questions.
   - With the model held (partly) constant, Codex against run-002 separates model from environment plus architecture
     for the first time.
2. **Whether computation is what makes the difference (A1).**
   - Through the optional arm, and through the census: did the reference actually compute on S8, S9 and S10, and not
     on S1 or the semantic controls?
   - If it reads rather than computes, the hypothesis weakens before anything is built.
3. **What the environment must contain.**
   - The census of executables, libraries, file operations, image views and skills, across both references, is the
     evidence base for the first image or sandbox specification.
   - Without it, the environment's contents are guesses.
4. **Whether macOS-native tools matter (§3.2).**
   - If the references depend on macOS-only tools, that bears directly on D1.
   - An optional extension runs one reference inside a Linux container with the same questions.
5. **The instrument itself.** The protocol and trace normaliser are reused at every later stage, as principle 7
   requires.

**What R-1 does not do:**
- build anything;
- touch `src/yada`;
- install dependencies into YADA.

**Size and cost:**
- About 12 questions, 2 harnesses, one repetition: about 24 sessions, plus repetitions and the optional arm.
- [O] Session durations of 30–120 s suggest roughly an hour of wall time in all.
- Cost depends on how each harness is billed. To be estimated and approved before running, under the usual caps.

### Stage 2: L-1, the minimal laboratory

- One frontier model (the same as in R-1), on the same questions.
- The runtime (D1), interface (D2), harness location (D3) and output policy (D9) are chosen from R-1's evidence.
- The security baseline applies from the start (R5, R6).
- **Comparison:** against Codex with the same model (RQ8, architecture and environment) and against run-002 (YADA's
  retrieval architecture). This is the first point where "recreate" is tested.

### Stage 3: interface and retrieval

Factorial on the questions where Stages 1–2 discriminate:
- **Interface (RQ2):** shell + image view; plus file tools; plus skills.
- **Sources (D4):** originals; YADA representations; both.
- **Retrieval against computation (RQ4):** YADA's retrieval tools only; laboratory only; both. Run on table *and*
  semantic questions.

### Stage 4: model portability (RQ3)

- The same environment and interface, with local models (Qwen, Gemma) beside frontier ones.
- [D, to verify] Codex can run against local models through an OpenAI-compatible endpoint. If so, it is a reference
  harness with the model held constant here too.
- Image viewing (R1) will separate vision-capable local models from the others.

### Stage 5: provenance and reproducibility (RQ5, RQ6)

- **Measured from Stage 1 on.** Here the citation contract (D5) is finalised.
- **Re-execution is tested deterministically:** retained scripts against the retained inputs.
- **Re-investigation is tested by repetitions.**

### Stage 6: isolation, lifecycle and hardening (RQ7)

- Adversarial documents (embedded instructions), resource exhaustion, cleanup and workspace lifecycle under failure.
- A baseline exists from Stage 2; here it is attacked.

### Later: relationship to production

Only after evidence, and through an ADR. Nothing in Stages 0–6 changes `src/yada`.

## 5. How this relates to existing work

- **Table research questions** (`RESEARCH-DIRECTION.md` §6; Track B; TABLE-DISCOVERABILITY): preserved, not
  superseded. The laboratory gives another route to some of them in Stage 3.
- **Curation:** parked (`eval/experiments/curation/STATUS.md`).
  - R2 (output bounds) and workspace persistence revisit the same pressure from another side.
  - Any effect on curation is a later question, not a premise.
- **Single-table experiment** (`eval/experiments/single-table/`): its scenarios, ground truth and run-002 results
  become the programme's first common yardstick.

## 6. For discussion

1. Is the reconciliation right, especially on visual inspection (R1), skills (R3) and the provenance vocabulary (R7)?
2. Do you agree with observing before building, so that R-1 comes first?
3. R-1's question set, harness models, repetitions, the optional no-Bash arm, the Linux-container extension and its
   cost cap.
4. D3: a research harness outside `src/yada`, or YADA's own harness behind a flag?
5. D7: should laboratory runs carry YADA's context budget?
