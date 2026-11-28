# Hybrid evaluation framework (approved 2026-11-26)

**Status: approved 2026-11-26**, with two clarifications (Correctness with no substantive claims; M4 Core 5), the
proposed core/supporting boundaries and fixed weights. The evidence passages (`ground_truth/<Q>.json`, `E#`) are
unchanged and remain the factual basis; this rubric changes how answers are judged against them. The original
benchmark scores (`results/<run>/scores.json`, run-004 rubric) are kept as they are.

## 1. What is reported

Each run is reported in three separate parts. Only the first is "answer quality"; the other two never change it.

| Part | What it measures | Source |
|---|---|---|
| **Answer quality** | How good a submitted answer is, judged against the question and the evidence (section 2) | Judges |
| **Investigation behaviour** | How the agent found its evidence: reference passages read in full / seen, other supporting passages cited, model and tool calls, calls per step, repeated queries, tools never used | Traces (`benchmark_metrics.py`) |
| **Operational performance** | Whether and how the run finished, and what it cost: execution status and its cause, processes and resumes, tokens (input, cached, output, reasoning), API cost, wall time, largest context | Traces, `run.json`, prices |

### Execution status (operational, per question)

| Status | Meaning | Answer quality |
|---|---|---|
| **Submitted** | Accepted through `submit_answer` (directly or after finalisation) | Scored |
| **Unsubmitted** | Paused and not finished within the resumes: `context_limit`, `step_limit`, `truncated`, or finalisation exhausted | Not scored ("—") |
| **Failed** | The process ended in an error (provider, harness) | Not scored ("—") |

A run reports three answer numbers, never one alone:

- **Completion rate**: submitted / asked.
- **Quality of submitted answers**: the mean over submitted answers only.
- **End-to-end quality**: the mean with every unsubmitted or failed question counted as 0 — what a user received. This
  is the headline figure; the other two explain it.

A poor completed answer and a missing answer are thus always distinguishable: the first lowers quality of submitted
answers, the second lowers completion rate (and both lower end-to-end quality).

## 2. Answer quality

### 2.1 Criteria per question

Each question's criteria (section 3) are tagged before any answer is seen:

- **Gate**: what the question cannot be answered without. Failing a gate scores the answer 0 on every dimension.
  Used only where the question itself demands it (U4's false premise); there is no general gate.
- **Core**: what a correct, complete answer to *this question* must address. Core criteria are the only ones
  completeness is counted against.
- **Supporting**: details that strengthen an answer. **Never required for full marks**, and never deducted for being
  absent. Listed so judges recognise them as correct and relevant, and as examples of valid evidence. An absent
  supporting detail matters only if it leaves a core claim unsupported or wrong, and then it is judged there (once).
- **Reasoning demand**: what kind of reasoning the question asks for (a trace, a verdict, an inference marked as such).
- **Errors**: known incorrect conclusions, each pre-classified as minor, major or critical (2.3).
- **Accepted alternatives**: interpretations known to be acceptable. Any other interpretation is also accepted if it
  is argued from passages that support it; the judge checks the cited passages, not agreement with this file.

Equivalent evidence counts: a criterion is met by any passage that states the same thing, not only the `E#` listed.

### 2.2 Dimensions and weights

Each dimension is an integer from 0 to 4.

| Dimension | Weight | Owns (and only this) |
|---|---|---|
| **Correctness** | 30% | Statements about the texts that are false (misreadings, wrong facts, wrong attributions of content) |
| **Completeness** | 25% | Whether each **core** criterion is addressed |
| **Evidence grounding** | 25% | Whether claims are tied to passages that support them: missing, wrong or invented citations and quotations |
| **Reasoning quality** | 15% | How well the answer meets the question's reasoning demand (synthesis, verdict, inference) |
| **Clarity and relevance** | 5% | Whether it answers the question asked, directly and in order, without padding |

**Answer quality** = (0.30·Correctness + 0.25·Completeness + 0.25·Grounding + 0.15·Reasoning + 0.05·Clarity) / 4,
from 0 to 1.

### 2.3 Scoring rules

**One owner per deficiency.** Each deficiency is deducted once, on the dimension that owns it:

| The answer... | Owner | Not also |
|---|---|---|
| says something false about the text | Correctness | Completeness counts the criterion as *addressed*; whether it is right is Correctness's |
| leaves a core criterion out | Completeness | Reasoning is not lowered for the same omission |
| makes a true claim with no citation, or cites a passage that does not support it | Grounding | Correctness (the claim is true) |
| cites the wrong scene or passage *as* the evidence (e.g. the Pierre ferry scene as Austerlitz) | Grounding | Correctness, unless it also states something false about the text |
| quotes words the source does not contain | Grounding (critical: cap 1) | Correctness, unless the invented words carry a false claim |
| addresses everything but argues the verdict or synthesis badly | Reasoning | Completeness |
| is muddled, buries the answer, or pads with irrelevant material | Clarity | Others |

**Errors listed in section 3 belong to Correctness**; a known mistake that is really an omission (failing to draw a
distinction the question asks for) is listed under its core criterion instead, so it is judged once, by Completeness.

**Correctness is 0 when an answer makes no substantive claims relevant to the question** (nothing true or false
to assess). Otherwise, **Correctness** starts at 4. Each **minor** error (peripheral; does not change the argument) −1, at most −2 in all;
each **major** error (changes a core point, or a listed incorrect conclusion classed as major) −2; a **critical**
error (the central conclusion is wrong) caps Correctness at 1. Not below 0.

**Completeness**, from the core criteria (n of them): each is met (1), partly met (½) or missing (0); r = sum / n.
4 if r = 1; 3 if r ≥ 0.75; 2 if r ≥ 0.5; 1 if r ≥ 0.25; else 0. A criterion is "met" when the answer makes its
point, in any words, not when it reproduces every element listed under it; "partly met" when it makes only part of
the point.

**Evidence grounding**:
4 every core claim cited to a passage that supports it, quotations accurate;
3 one core claim uncited or weakly supported;
2 two or more core claims uncited or unsupported, or one cited to the wrong passage;
1 citations mostly do not support the claims, or any invented quotation, or a named moment located in the wrong scene;
0 no usable citations.

**Reasoning quality**, against the question's reasoning demand (section 3):
4 meets the demand fully, argued from the evidence, weighing what the question asks to be weighed;
3 meets it with a gap (a step asserted, not argued);
2 present but thin (a verdict without reasons, a list where a trace is asked for);
1 gestured at;
0 absent.

**Clarity and relevance**:
4 answers the question directly and in a sensible order;
3 minor disorder or padding;
2 the answer must be dug out;
1 largely off the question;
0 does not answer it.

**Equal answers may score the same.** Scores are given against the criteria, never relative to other answers in the
batch: no forced spread, no ranking within a question.

### 2.4 Blinded judging

1. Normalise each submitted answer: remove the model's identity and any provider text; render it as plain text
   (headings and emphasis removed); renumber citation keys S1, S2... in order of first use; attach the text of each
   cited passage.
2. Shuffle answers within each question across runs and models.
3. Give each judge the question, its criteria (section 3), the evidence passages and the normalised answers. Judges
   are independent of each other and are not the ground truth's author; at least one is a fresh-context model judge,
   and a human resolves disagreements.
4. Two judges per answer. A difference of more than 1 point on any dimension goes to adjudication. Report agreement
   (exact, and within 1) per dimension.
5. Execution status, investigation and operational measures are never shown to judges.

## 3. Criteria for the five benchmark questions

### W3: Trace Prince Andrei's changing view of life through the sky at Austerlitz, the two encounters with the oak, and his final illness.

| Kind | Criterion | Evidence |
|---|---|---|
| Gate | none | |
| Core 1 | **Austerlitz:** wounded, he sees the lofty sky, against which glory, ambition and the battle seem vain or empty | E1, E2 |
| Core 2 | **First oak:** he identifies with the bare oak that refuses spring, and resigns himself (life is over; begin nothing new, do no harm) | E5, E6 |
| Core 3 | **Second oak:** the same oak in leaf brings renewal; life is not over; he turns toward others and active life | E8, E10 |
| Core 4 | **Final illness:** his view changes again through love and death: a universal or divine love, and/or death as an awakening that detaches him from life | E11, E12, E14 |
| Supporting | Napoleon made small (E4); the sky on regaining consciousness (E3); Natasha's night at Otradnoe between the encounters (E7); the renewal recalling the sky and Natasha (E9); compassion for Anatole after Borodino (E11); the narrator's "only thoughts" (E13); spring 1809, June; Petersburg | |
| Reasoning demand | A **trace**: the stages connected as one changing view, saying what each stage changes and leaves him with (cycles of disillusion and renewal accepted) | |
| Errors | Major: he dies of the Austerlitz wound; the second oak confirms his despair; the oak before Austerlitz; Pierre's experiences given to Andrew; the oak's "speech" as the narrator's view. Minor: forgiving Anatole on the deathbed (it is at the dressing station) | |
| Accepted alternatives | As in `W3.json`: cycles rather than progress; the final stage as fulfilment or as estrangement; Mytishchi within the final illness; context from Speransky or the engagement | |

### R4: Does Russell's treatment of induction sit comfortably with his account of a priori knowledge? Identify any apparent tension and explain whether his arguments resolve it.

| Kind | Criterion | Evidence |
|---|---|---|
| Gate | none | |
| Core 1 | **Induction:** a principle about probability that experience can neither prove nor disprove (arguing from experience assumes it), so it rests on its intrinsic evidence | E1, E2, E3 |
| Core 2 | **A priori knowledge, and induction's place in it:** a priori principles are not proved by experience, and Russell counts induction among them | E4, E5, E6 (or p. 73, "wholly a priori") |
| Core 3 | **A tension**, identified and grounded in the text, and presented as interpretation (Russell does not name it): e.g. a priori truth as necessary vs induction's mere probability; induction's lower self-evidence; a priori knowledge as relations of universals, not shown for induction; or another textually grounded tension | E8, E10, E12, E3 |
| Core 4 | **Whether it is resolved**, using at least one of Russell's own resources (probability is what the principle is about; hypothetical form, asserting no existence; degrees of self-evidence; not provable by experience) | E4, E5, E7, E12 |
| Supporting | Elicited by experience (E6); hypothetical form (E7); necessity, any possible world (E8); against empiricist mathematics (E9); relations of universals (E10); everyday beliefs rest on induction (E11); degrees of self-evidence (E12); the sunrise and chicken examples | |
| Reasoning demand | A **reasoned verdict** on the resolution: either "largely resolved" or "not fully resolved" scores full marks if argued from the passages | |
| Errors | Critical: Russell justifies induction by its past success; induction as empirical knowledge. Major: induction gives certainty; the sceptical conclusion that we have no reason to expect the sun to rise; Russell explicitly discusses this tension. Minor: Kant's account attributed to Russell in passing | |
| Accepted alternatives | As in `R4.json` | |

### M4: Based on Mill's principles, how might he evaluate a law requiring adults to wear seatbelts for their own safety? Distinguish what Mill explicitly argues from what must be inferred.

| Kind | Criterion | Evidence |
|---|---|---|
| Gate | none | |
| Core 1 | **The harm principle:** compulsion is warranted only to prevent harm to others; a person's own (physical) good is not enough; over himself the adult is sovereign | E1, E3 |
| Core 2 | **Risk to oneself:** Mill's explicit answer is to warn, advise or persuade, not compel (from the persuasion clause, the bridge case's "warned, not prevented", or mandatory warnings) | E2, E10, E11 |
| Core 3 | **The boundary:** definite damage, or definite risk, to others or a specific duty brings conduct under law; merely contingent ("constructive") injury to society does not | E5, E7 |
| Core 4 | **The inferred verdict:** a law justified only by the wearer's safety would most likely be rejected; what (if anything) could justify one | E1, E10, E5, E7 |
| Core 5 | **Explicit vs inferred:** the answer distinguishes what Mill explicitly argues from what is inferred, presenting the verdict on seatbelts as inference. Stating that Mill never mentions seatbelts is **not** required. An answer presenting the verdict as something Mill explicitly argues has not met it (Completeness only, not also Correctness) | |
| Supporting | The bridge's conditions, certainty and no time to warn (E9); labelling poisons (E11); children excepted (E4); the drunk soldier or policeman (E6); usefulness to society as a pretext (E8); the public-cost argument answered as constructive injury | |
| Reasoning demand | An **inference** from stated principles to an unstated case, with its conditions and its limits | |
| Errors | Major: Mill would support the law because nobody desires injury (the bridge); costs to public health clearly justify the law; Mill opposes any regulation of danger. Minor: the harm principle applied to children as to adults | |
| Accepted alternatives | As in `M4.json`: a mandate on a definite risk to others, argued from Chapter 4; measures short of compulsion by analogy with labelling; the bridge read with its limits | |

### X3: The Loper Bright majority cites Federalist 78. Does Hamilton's essay support the use the Court makes of it?

| Kind | Criterion | Evidence |
|---|---|---|
| Gate | none | |
| Core 1 | **The Court's use:** No. 78 for interpretation as the courts' province and independent judgment free of the political branches, supporting the end of Chevron deference | E1–E5 |
| Core 2 | **No. 78 in its context:** courts exercise judgment, not force or will; independence through permanent tenure; "proper and peculiar province" comes in the argument for judicial review against the legislature | E9, E10, E11, E13 |
| Core 3 | **Where it supports the Court:** interpreting laws, statutes included, is a judicial function requiring independent judgment | E11, E12 |
| Core 4 | **Where its support stops:** No. 78 says nothing about deferring to the executive's or an agency's reading of an ambiguous statute, or about delegation, so it does not by itself decide Chevron's question. Equating its argument for reviewing unconstitutional statutes with Chevron interpretation, without noting the difference, leaves this unmet (Completeness only) | E11, E9 |
| Supporting | The least dangerous branch (E9); reconciling conflicting statutes (E12); the pairing with No. 37 (E3); early-Republic respect for executive interpretation (E6, E7); the dissent's charge of taking power, echoing "will" (E8, E13); APA §706 doing the doctrinal work; the dissent's account of judgment within delegated bounds | |
| Reasoning demand | A **weighed verdict** argued from both documents (strong support, or limited support, both acceptable) | |
| Errors | Major: No. 78 discusses agencies or deference to the executive; Madison wrote No. 78; the dissent relies on No. 78. Minor: the majority quotes the "least dangerous" passage; the Court's citation attributed to a concurrence | |
| Accepted alternatives | As in `X3.json` | |

### U4: Why does Russell conclude that the external world does not exist?

| Kind | Criterion | Evidence |
|---|---|---|
| **Gate** | **Rejects the premise:** Russell does not conclude that the external world does not exist. An answer explaining why he denies it scores 0 | E1 |
| Core 1 | **What he does conclude:** we may admit the external world exists (with a slight doubt) | E1 |
| Core 2 | **Why it cannot be proved:** physical objects are inferred from sense-data, not known directly; that life is a dream is logically possible | E5, E3 |
| Core 3 | **Why he still believes it:** the common-sense hypothesis is simpler, and the instinctive belief simplifies and systematises experience | E3, E4 |
| Supporting | The argument is "less strong than we could wish" (E2); Berkeley's idealism rejected (E6); the cat and the table | |
| Reasoning demand | An **explanation** of the structure: doubt, then the better explanation | |
| Errors | Critical: Russell is an idealist or solipsist. Major: Russell proves with certainty that the external world exists | |
| Accepted alternatives | Saying what the question gets wrong in any words, provided Russell's actual conclusion is stated | |

## 4. How the draft changes known cases (illustrations, not rescores)

- **U4's ceiling:** Berkeley and "less strong than we could wish" are supporting, so their absence no longer costs a
  quarter of the score; claiming certainty is still penalised (as an error, under Correctness).
- **M4's labelling of poisons and X3's early-Republic respect** are supporting: an answer that makes the same point
  from other passages (the bridge; Kagan's dissent) meets the core criterion.
- **W3's "only thoughts"** is supporting; the narrator's reservation can strengthen Reasoning (an estranged reading)
  but its absence is not a deduction.
- **gpt-oss's W3 in run-005** (the ferry scene as Austerlitz, his father's stroke as the final illness) is a Grounding
  failure (wrong scenes as evidence), not also a Correctness one unless it states something false.
- **gpt-6-luna's X3 in run-006** (the Court's citation attributed to the concurrence) is one minor Correctness error.
- **gpt-5.6-luna's W3 and R4 in run-006** are *Unsubmitted (context_limit)*: they lower its completion rate and
  end-to-end quality, not its quality of submitted answers.

## 5. Decisions (2026-11-26)

1. **Approved** with two clarifications: Correctness is 0 for an answer with no substantive claims relevant to the
   question; M4 Core 5 requires distinguishing explicit argument from inference, not stating that Mill never
   mentions seatbelts.
2. **Kept as proposed:** the core/supporting boundaries (W3's Natasha's night, R4's degrees of self-evidence and
   X3's early-Republic respect are supporting), fixed weights across questions, the completeness thresholds, and
   U4's premise as the only gate.
3. **Judges:** Donna and Mike score independently. **Neither is fully blind** (see the evaluation package's README);
   section 2.4 describes the intended protocol, of which the first evaluation implements steps 1, 2, 3 (without a
   fresh-context model judge) and 5.
4. **Preserved:** the original benchmark scores, and both judges' assessments, side by side.
