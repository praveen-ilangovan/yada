# Community and vendor "skill" adaptations of Recursive Language Models (RLM)

Scope: how the RLM method (the paper's root/sub-LM recursion over a REPL-held context, arXiv:2512.24601) has been packaged as agent skills, plugins, CLIs and MCP servers. Everything here comes from reading the actual skill files and scripts via `gh api` and raw.githubusercontent.com on **2026-12-22**. Nothing was cloned or installed. Quotes are kept under 15 words.

Verbatim copies (permissive licences only) are in `docs/research/agent-skills/deepread-rlm/sources/rlm-skills/<owner>__<repo>/`. Each folder has a `SOURCES.txt` with the commit SHA, the licence, the retrieval date and the SHA-256 of the original bytes. Repositories without a licence are recorded by hash only, in `sources/rlm-skills/_unlicensed_hashes.txt`.

Commits examined:

| Repo | Commit | Licence | Repo dates (created / last push) | Stars on 2026-12-22 |
|---|---|---|---|---|
| brainqub3/RLM | 0039c005c990daeffef818e5e090279b7ac20874 | MIT | 2026-01-18 / 2026-06-22 | 393 |
| BowTiedSwan/rlm-skill | 6673b5d3d90c28289ac247d33fd9944989d6c17e | **none** | 2026-01-12 / 2026-01-13 | 183 |
| Lets7512/rlm-skill | b26de115a7dc4582e8e1558fea6077e588eaaf02 | MIT | 2026-03-05 / 2026-03-06 | 22 |
| vladcioaba/rlm-skill | a829a7749a028d05be3b78cdb8f09138584b7496 | MIT | 2026-04-24 / 2026-04-26 | 1 |
| Tenobrus/claude-rlm | aadb97061e62078832b2e88057dc53e4eb65a244 | **none** | 2026-02-09 / 2026-02-09 | 97 |
| Whamp/pi-rlm | 27b8e12db9a83bd4d5b28bb96fd6ecb58a9de0d4 | MIT | 2026-01-21 / 2026-02-08 | 21 |
| intertwine/dspy-agent-skills | 623dca091e43c9c6485ffff066f60639354ec591 | MIT | 2026-04-19 / 2026-09-06 | 284 |
| XiaoConstantine/rlm-go | 43905b967530d59be5b44f43be45b8f4d1a54146 | MIT | 2026-01-04 / 2026-05-12 | 21 |
| wandb/senpai | 8fd1ebd13c0374763c0816c574cabacc17217efd | Apache-2.0 | 2026-03-11 / 2026-12-21 | 39 |
| NVlabs/Skill2Env | a99ad513b438021ed384c60b0a6bdf650afe0a2a | Apache-2.0 (the skill's own front matter says MIT, author "ClawFu") | 2026-09-16 / 2026-11-14 | 233 |
| OCWC22/rlm-mcp-server | 9ea26ce7c519ac6fe26ee14b0d52c7785ec39dad | MIT | 2026-04-21 / 2026-06-01 | 0 |

---

## 1. brainqub3/RLM: the Claude Code `rlm` skill

### Takeaway
brainqub3/RLM gives the Claude Code session one job: be the root model. The session drives a Python "REPL" through Bash. The REPL is not a running process: each command reloads its state from a pickle file and saves it again. The context sits in a `context` variable that the root never reads. The root writes code that probes the context, chunks it and sends batches to `llm_query_map`, which runs parallel `claude -p --model haiku` subprocesses with all tools disabled. Python does the counting, and the answer is returned through `FINAL`/`FINAL_VAR`. The central rule is a split of labour: "LLM does the semantics… Python does the bookkeeping."

### Cited findings

**Files and layout** (tree at 0039c00, [repo](https://github.com/brainqub3/RLM)):
- `.claude/skills/rlm/SKILL.md` (12,022 B), `.claude/skills/rlm/scripts/rlm_repl.py` (38,308 B; this is the "~38 KB REPL script"), `.claude/skills/rlm/scripts/rlm_audit_runtime.py` (4,513 B), `.claude/settings.json` (deny rules and PreToolUse hooks that guard the eval), `CLAUDE.md`, `README.md`, LICENSE (MIT). There is also an OOLONG eval under `.claude/skills/rlm/eval/` and `rlm_vs_agent_experiment/` (REPORT.md, harness, sandbox). The repo commits the paper PDF itself. — [tree](https://github.com/brainqub3/RLM/tree/0039c005c990daeffef818e5e090279b7ac20874)
- The repo has **no agents, commands or skill-level hooks** at HEAD. The only hooks are in `.claude/settings.json`, and they only stop eval sessions reading answer keys and sealed results, or stop control arms using the scaffold. — [settings.json](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/settings.json)
- **History.** The first version (commit 3a46c1c, 2026-01-18) had a 3 KB SKILL.md and a 13 KB REPL. Its sub-LM was a **Task subagent**, `.claude/agents/rlm-subcall.md` (`model: haiku`, `tools: Read`), which returned JSON `{chunk_id, relevant[{point, evidence, confidence}]}`. In that version the REPL wrote ~200,000-char chunk files and the root dispatched subagents over them. The 2026-06-19 rewrite (commit 693c021, "Add OOLONG trec_coarse long-context eval", PR #5) replaced the subagent with programmatic `claude -p` calls. The README says the subagent "is no longer used". — [v1 SKILL.md](https://github.com/brainqub3/RLM/blob/3a46c1c/.claude/skills/rlm/SKILL.md), [v1 subagent](https://github.com/brainqub3/RLM/blob/3a46c1c/.claude/agents/rlm-subcall.md), [README](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/README.md)
- Main has only 8 commits: Jan 18 ×4, Jun 19, Jun 21 ×2, Jun 22. PRs #1 ("Load sub agent functionality", 2026-01-19), #2 ("new permisions") and #3 ("KB-first MCP integration pattern as RLM variant", 2026-04-28) are closed, but none of them appears as its own commit on main. **Unverified** whether they were merged and later squashed or rewritten. — [commits](https://github.com/brainqub3/RLM/commits/main), [issues/PRs](https://github.com/brainqub3/RLM/issues?q=)

**Workflow the skill prescribes** ([SKILL.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/SKILL.md)):
- **Trigger.** Contexts from "~50K chars up to millions", where the task needs most of the content (counting, classifying every item, multi-hop questions, whole-document summary). Not for a needle that `grep` can find.
- **Inputs.** `context=<path>` and `query=` are required. Optional: `sub_model` (default `haiku`), `max_workers` (8), `max_depth` (1). These are also set through the env vars `RLM_SUB_MODEL`, `RLM_MAX_WORKERS` and `RLM_MAX_DEPTH`.
- **Step 1, init.** `rlm_repl.py init <path>` prints the type, chars, lines, a chars/4 token estimate and the first 600 chars. The rule: "**Do not** read the context file with the Read tool."
- **Step 2, probe.** Small `exec` blocks print `peek(0,1500)`, line counts and a sample record. The question to answer here: is the data line-oriented, JSON, Markdown sections or logs? "The format dictates the chunking."
- **Step 3, decompose and sub-query.** Build records from the format you observed. Batch them (example `BATCH = 50`) into prompts that demand "one line per record as 'N: <category>'". Call `outs = llm_query_map(prompts)`. Parse with a regex, then compute `missing = [i … if i not in labels]` and `Counter`. Print `classified: X / N missing: M`.
- **Step 4, aggregate and answer.** Do the arithmetic in Python, then `FINAL_VAR("answer")` and `rlm_repl.py final`. "The answer must be a REPL variable or literal".
- **Guardrails (short quotes):**
  - "Never read the whole context into the conversation."
  - "Split semantics from arithmetic." Both failure modes are named: counting with the LLM, and classifying with `if "keyword" in line`.
  - "Batch sub-calls; don't make one call per line." Guide size is "50–100 short lines per call". The other side: "verify `classified == total`" and re-run short or garbled batches.
  - "Process the *entire* context before answering", and "Check your coverage counts."
  - Recursion (`rlm_query`) "is for sub-tasks too big for one leaf"; most tasks need only `llm_query`.
- **Leaf call.** One sub-call is a nested headless Claude Code that "reuses your existing login — no API key or SDK". Scratch files go in `.claude/rlm_state/`.

**How the REPL works** ([rlm_repl.py](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/scripts/rlm_repl.py)):
- **Not a long-lived process.** Each `exec` loads `.claude/rlm_state/state.pkl`, runs `exec(code, env, env)`, then pickles the user variables again and drops any that cannot be pickled (listed under `--warn-unpickleable`). `context`/`content`, `buffers` and the helpers are re-injected on every call. The file is written atomically (`.tmp` then `replace`).
- **Commands:** `init [--max-bytes] [--audit-dir] [--audit-run-id] [--no-audit]`, `status`, `exec [-c CODE | stdin] [--max-output-chars 8000]`, `final`, `reset`, `export-buffers OUT`. `--state PATH` selects another state file.
- **Helpers:**
  - `peek(start,end)`
  - `grep(pattern, max_matches=20, window=120)`, which returns `{match, span, snippet}`
  - `chunked(seq,size)`
  - `chunk_indices(size=200_000, overlap)` and `write_chunks(dir,…)`
  - `add_buffer`/`buffers`
  - `llm_query`, `llm_query_map`, `rlm_query`
  - `FINAL`, `FINAL_VAR`. `FINAL_VAR` looks the variable up in the caller's frame.
- **Output cap.** stdout and stderr are each cut to 8,000 chars, with a note "[stdout truncated: N chars total…]".
- **`llm_query`:** `claude -p --model <haiku> --allowedTools "" --append-system-prompt <leaf system>`, with the prompt passed on stdin. Default timeout is 300 s. It never raises: timeouts and errors come back as marker strings such as `"[llm_query: TIMEOUT after 300s]"`, "so a large loop is not aborted by one bad call". The leaf system prompt asks for "Output only the answer in the exact format requested".
- **`llm_query_map`:** a `ThreadPoolExecutor` with `max_workers` (default 8). Results come back in input order.
- **`rlm_query(context_text, query)`:**
  - If `RLM_DEPTH+1 >= RLM_MAX_DEPTH`, it falls back to a single `llm_query`. That is always the case at the default `max_depth=1`.
  - Otherwise it writes the sub-context to `.claude/rlm_state/sub_<id>.context.txt` and spawns `claude -p --model sonnet` (`RLM_ROOT_MODEL`) with `--allowedTools "Bash Read Write Edit Grep Glob Skill"` and a disallow list (WebSearch, WebFetch, Task*, Cron*, Worktree…). The child gets `RLM_DEPTH` incremented and an isolated `--state`. Timeout is 1,200 s.
- **Optional usage accounting.** If `RLM_LEAF_USAGE_LOG` is set, leaf calls add `--output-format json` and append token and cost records as JSONL. Without it the leaf output is "byte-identical" to plain mode.
- **Audit replay** (added in PR #9, 2026-06-22). `init` creates `.claude/rlm_runs/<run_id>/` containing `manifest.json` (with the context SHA-256), `replay_all.py`, `runtime/` and `README.md`. Each `exec` writes `steps/step_NNNN.py` (the original code plus a prelude), `.json` metadata (code SHA, final-answer SHA) and the stdout and stderr. Replay calls the LLM live, so its output is "not expected to be byte-for-byte reproducible".
- **No call budgets, token budgets or iteration caps** are enforced anywhere. The limits are per-call timeouts, worker count, depth and stdout truncation.

**Files written:** `.claude/rlm_state/state.pkl`, `sub_*.pkl`, `sub_*.context.txt`, optional chunk directories, and `.claude/rlm_runs/<id>/…`. Optionally also the leaf-usage JSONL. — [rlm_repl.py](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/scripts/rlm_repl.py)

**Dependencies:** Python 3 (standard library only), the `claude` CLI on PATH with a logged-in account, and a writable working directory. `CLAUDE.md` says to use `python`, not `python3`, "on this machine". The README says Codex is not supported directly because sub-calls launch headless Claude Code. It also ships a separate `codex-headless` wrapper (`codex exec` with `gpt-5.5`, xhigh reasoning) that is **not** used by the skill. The security warning in the README: "not intended for production use". — [README](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/README.md), [CLAUDE.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/CLAUDE.md)

**Evidence (all by the authors; I re-ran nothing):**
- **OOLONG `trec_coarse`.** 10 samples, ~3,182 items, ~131K tokens. Run `20260618_221644` (2026-06-18/19). Opus 4.8 root with a Haiku 4.5 leaf. — [REPORT.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/REPORT.md)

  | Arm | Accuracy | Cost | Tokens | Wall time |
  |---|---|---|---|---|
  | RLM | 55.6% | $47.73 | 44.92M | 88.6 min |
  | Plain Opus agent | 40.0% | $25.43 | 9.34M | 115 min |
  | Plain Haiku agent | 40.0% | $1.59 | 6.31M | 19.9 min |

  - The RLM had 0/10 orchestration failures.
  - The leaf took 90% of the spend: ~1,303 leaf calls and 42.4M tokens. One task (277 calls, $8.65) cost more than the whole Haiku arm.
  - Exact counting (NUMERIC) failed in every arm: RLM ~0.6/4, agents 0/4. Every arm missed one "same frequency" comparison.
  - Caveats the report itself states: n=10, no repeats; the premise of a Haiku "collapse" did not reproduce; the RLM was the most expensive arm in pay-per-token terms; the subscription-economics argument is "an inference, not a billed result".
- **Eval hardening.** Each task runs in a sandbox whose only contents are `context.txt` and the skill. Reading the context directly counts as a failure (`CONTEXT_READ_DIRECT`). A `claude` shim counts sub-model calls that the control arms spawn themselves. — [HARDENING_NOTES.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/HARDENING_NOTES.md)
- **ESG prospectus test** (PR #7, 2026-06-21). One question over a ~708 KB Markdown conversion of a BlackRock prospectus. The scoring doc credits the RLM with the correct 26-fund universe and the 17 ESG / 9 non-ESG split, where the non-RLM answer had arithmetic errors. But the RLM answer was weaker on benchmarks (3.0 vs 4.5) and on risk factors (2.5 vs 4.5), because it "only extracted per-fund-section risks". Overall 19.5 vs 19.0 of 25. Suggested fix: add "a second extraction pass over the general… sections". The scorer is not named. — [ESG-Answer-Comparison-Scoring.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/eval_artifacts/esg_fund_prospectus_rlm_test/ESG-Answer-Comparison-Scoring.md)
- **Issues.** #6 (open, 2026-06-18) is the A/B experiment spec. No user bug reports exist; all 9 issues and PRs are from the author's workflow. — [issues](https://github.com/brainqub3/RLM/issues?q=)

**How it differs from the paper:**
- The root is a Claude Code chat session driving the REPL through Bash tool calls, not a dedicated loop.
- Each sub-LM call is a separate `claude -p` process, which brings Claude Code's system prompt overhead.
- Depth defaults to 1, so there is no real recursion unless configured. A recursive call is a full Claude Code agent with the skill, not an RLM call.
- `FINAL` is a REPL function and the root then repeats the answer in chat.
- Added on top of the paper: parallel `llm_query_map`, the audit replay package, a leaf system prompt for parseable output, and explicit coverage-check guidance.

### Inferences
- The REPL holds state in a pickle and re-runs once per `exec`, so the "persistent REPL" works from **any single shell tool**, with no long-lived process. Only `llm_query` is tied to the harness, through the hard-coded `claude -p`.
- The prompts carry more of the method than the code does: "count in Python", "verify classified == total", "probe format before chunking", "FINAL from a variable". The ESG test suggests per-section extraction can miss information that cuts across sections. An investigator setting needs a "global sections" pass alongside the per-item map.
- Cost is dominated by how many leaf calls the root chooses to make, and nothing in the code caps it. The authors name "a more token-frugal leaf strategy" as the next lever.

### Gaps
- I did not read the eval harness (`run_rlm_skill_eval.py`, `eval_sandbox.py`) or the archived traces line by line. Accuracy and cost figures are as the authors report them, not re-derived.
- Whether PRs #1 and #3 (KB-first MCP variant) ever reached main is unverified.
- No independent third-party evaluation of this skill was found.

---

## 2. Other RLM skills, plugins, CLIs and MCP servers

### Takeaway
The adaptations fall into four families:
- **(a) Faithful REPL ports:** brainqub3, vladcioaba, Whamp/pi-rlm, OCWC22 MCP. These keep a pickled Python namespace and offer `llm_query`, `FINAL`, `peek` and `grep`.
- **(b) "Map-reduce with subagents"** that keep only the slogan: BowTiedSwan, the ClawFu copy in NVlabs/Skill2Env, and Lets7512's step 4. No REPL variable and no programmatic sub-calls; the root model dispatches agents itself.
- **(c) "Code instead of Read" context-hygiene plugins:** Lets7512's hook rewrites large `Read`s into metadata scripts, which is not really recursion.
- **(d) Wrappers around a library:** `dspy.RLM`, alexzhang13/rlm through Lets7512's `rlm-cli`, and the Go `rlm` binary. Here the RLM loop runs outside the agent, and the skill just teaches the agent to call it.

The most relevant for a local setting is **vladcioaba/rlm-skill**: standard library plus `urllib`, any OpenAI-compatible endpoint including Ollama, pickled state between calls, and an enforced sub-call budget. The closest to "bash-only" is **Tenobrus/claude-rlm**, where the filesystem is the variable store, but it relies on nested `claude` agents and tmux.

### Cited findings

**BowTiedSwan/rlm-skill** (no licence, so not copied; hashes recorded)
- Files: `SKILL.md` (3,711 B), `rlm.py` (3,171 B), `README.md`, `install.sh`. The installer is `curl … | bash` into `~/.claude/skills/rlm`. — [repo](https://github.com/BowTiedSwan/rlm-skill/tree/6673b5d3d90c28289ac247d33fd9944989d6c17e)
- Approach: the skill frames the root as a "Root Node" whose job "is NOT to read code". Two modes:
  - "Native Mode": `find`/`grep`.
  - "Strict Mode": `rlm.py scan|peek|chunk`. `rlm.py` globs every file, keeps them in a dict, does a substring `peek` (first 20 hits, ±200 chars) and makes fixed 5,000-char chunks emitted as **JSON on stdout**. State does not persist across calls; it reloads everything each time.
  - The map step uses `background_task(agent="explore", …)`. That tool is an OpenCode/oh-my-opencode tool, not a Claude Code built-in (**my inference, unverified**). The skill asks to "Launch at least 3-5 agents in parallel".
  - Rules: "NEVER use `cat *` or read more than 3-5 files"; "Python is your Memory". If subagents are unavailable, fall back to iterative Python scripting.
  - — [SKILL.md](https://github.com/BowTiedSwan/rlm-skill/blob/6673b5d3d90c28289ac247d33fd9944989d6c17e/SKILL.md), [rlm.py](https://github.com/BowTiedSwan/rlm-skill/blob/6673b5d3d90c28289ac247d33fd9944989d6c17e/rlm.py)
- How it differs from the paper: no REPL-held context, no `llm_query` from code, no FINAL variable. `chunk` prints the chunks' **content** to stdout, which pulls the context into the root's window. That contradicts the method. It is codebase-oriented.
- Evidence: none. The only issue is #1 (2026-03-16), asking for OpenCode support. — [issues](https://github.com/BowTiedSwan/rlm-skill/issues/1)

**NVlabs/Skill2Env `SkillHub/skills/rlm/SKILL.md`** (repo Apache-2.0; front matter `license: MIT`, `author: ClawFu`, `version: 2.1.0`)
- A lightly edited version of the same subagent map-reduce pattern as BowTiedSwan, with the same API-endpoint/auth example. The rules are "NEVER read more than 3-5 files" and "ALWAYS use parallel agents when file count > 5". It is included in a skill collection; it is not an NVIDIA-authored method. — [SKILL.md](https://github.com/NVlabs/Skill2Env/blob/a99ad513b438021ed384c60b0a6bdf650afe0a2a/SkillHub/skills/rlm/SKILL.md)

**Lets7512/rlm-skill** (MIT; a Claude Code plugin plus an OpenCode plugin plus an MCP server plus a Python CLI)
- **Files:** `skills/rlm/SKILL.md` (7,302 B), `hooks/hooks.json`, `hooks/pretooluse-rlm.mjs` (9,582 B), `mcp/server.mjs`, `mcp/store.mjs` (SQLite FTS5 store), `src/cli.py` (`rlm-cli`), `src/stats.py`, `.opencode/plugins/rlm-interceptor.ts`, `BENCHMARK.md`. — [repo](https://github.com/Lets7512/rlm-skill/tree/b26de115a7dc4582e8e1558fea6077e588eaaf02)
- **SKILL.md protocol:**
  - Size-based decision table: <5 KB read directly; 5 KB–500 KB use steps 1–3; ≥500 KB use all six steps.
  - Steps: METADATA → PEEK (head, tail, every n-th line) → SEARCH (regex) → ANALYZE (subagents, "**Max 15 sub-queries**", each returning ≤1,000 chars) → SYNTHESIZE → SUBMIT. SUBMIT is a fixed block with Confidence high/medium/low and counts of sub-queries spawned and completed.
  - Budget: "Max REPL iterations 20", 15,000 chars of output per step, 15 sub-queries. "If you hit max iterations… SUBMIT with confidence: low."
  - Every step is a throwaway `python3 -c` through Bash, so **no persistent REPL state**.
  - — [SKILL.md](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/skills/rlm/SKILL.md)
- **Hook:**
  - Runs before Read/Bash/WebFetch. It uses `updatedInput` to **silently rewrite** a `Read` of a large file into a Bash Python script that prints metadata plus a 500-char head and tail. The README says "the model sees the rewritten result without knowing" about the interception.
  - Rewrites `cat|head|tail` on large files the same way.
  - Blocks WebFetch outright (`decision: "block"`).
  - Thresholds: 5 KB, 500 KB, 50 MB.
  - Logs to `~/.rlm/stats/events.jsonl`.
  - — [pretooluse-rlm.mjs](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/hooks/pretooluse-rlm.mjs), [README](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/README.md)
- **`rlm-cli`:** a thin wrapper around `from rlm import RLM` (alexzhang13/rlm, the official library). `--backend openai|anthropic|portkey|litellm`, `--base-url` for local vLLM or Ollama, `--environment local|docker|modal`, defaults `--max-depth 1` and `--max-iterations 10`. With `--repo` it concatenates source files as `### path` blocks. — [cli.py](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/src/cli.py)
- **Evidence:** BENCHMARK.md claims "Avg context reduction 97%" and 99.9% savings, but these are **estimates**. "Context used" is "typical stdout from extraction scripts", and tokens are bytes/4. It also asserts an 8B model "produces the same quality results as a frontier model". It reports no accuracy measurements, so I treat these claims as unsupported.
- **Bug report:** issue #1 (2026-08-15). The MCP `rlm_execute` hard-codes `python`, which exits with 127 on Debian and Ubuntu, and also has a separate shell problem. Still open. — [BENCHMARK.md](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/BENCHMARK.md), [issue #1](https://github.com/Lets7512/rlm-skill/issues/1)
- **How it differs from the paper:** most of the skill is "write code, print summaries", without an LLM in the loop. Semantic sub-calls are subagents capped at 15, and the true RLM path is pushed out to an external library CLI.

**vladcioaba/rlm-skill** (MIT; aims to work with Claude Code, Copilot, Cursor and Aider, or as a library)
- **Files:** `skills/rlm/SKILL.md` (11,901 B), `rlm_repl.py` (15,437 B), `rlm_helper.py` (9,331 B), `rlm_providers.py` (10,158 B), `INTEGRATION.md`, tests. — [repo](https://github.com/vladcioaba/rlm-skill/tree/a829a7749a028d05be3b78cdb8f09138584b7496)
- **Commands:** `start --input PATH [--glob] [--budget N] [--token-warning N] [--token-limit N]`, then `exec --session SID` (code on stdin), `final`, `stop`, `budget`. Like brainqub3, state is **pickled per session**: `/tmp/rlm-sessions/<sid>/`, with callables skipped. — [rlm_repl.py](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/skills/rlm/rlm_repl.py)
- **Directory input.** Files are concatenated with `======== FILE: <path> (<n> chars) ========` headers, plus a `context_files` list of `{path,start,end,chars}` for slicing. Common directories are pruned, and files over 4 MiB are skipped.
- **Each `exec` returns JSON:** `stdout_prefix` (≤2 KB), the variables with name, type and size, any error, and the budget. If output was cut off, the full stdout goes to a file. — [SKILL.md](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/skills/rlm/SKILL.md)
- **Hard invariants:** never `Read` or `cat` the target; "Never paste sub-LLM results back into the conversation manually"; return the answer through `FINAL`/`FINAL_VAR`.
- **Strategy patterns:** A, chunk-and-aggregate (50,000-char chunks, then an aggregate `llm_query`); B, filter-then-deep-dive (regex candidates, windows, `llm_query_batch`); C, pairwise (O(n) summaries first, then O(n²) reasoning over the summaries only).
- **Budgets:**
  - A call cap, default 100 per session, **enforced**: `BudgetExceeded` is raised *before* dispatch. The skill motivates it with the paper's tail cost ("95th-percentile cost is ~5× the median").
  - An opt-in token warning and hard token limit.
  - Advice: on a token warning, "prefer `FINAL` with current results".
- **Providers:** standard library plus `urllib` only ("Zero runtime dependencies"). Supports Anthropic native and any OpenAI-compatible endpoint through `LLM_PROVIDER=openai LLM_BASE_URL=http://localhost:11434/v1`; the README has an Ollama example with `RLM_OPENAI_FAST=llama3.1`.
  - Sub-calls support a cached `system` and a cached `prefix` for shared preambles.
  - Defaults: concurrency 20, `RLM_SUB_MAX_TOKENS` 4096.
  - — [rlm_providers.py](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/skills/rlm/rlm_providers.py), [README](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/README.md)
- **Self-declared limits:** "No deeper recursion", "No automatic chunking". The skill also asserts that the paper caps depth at 1; I did not check that here.
- **Evidence:** unit tests plus `tests/test_live.py`, which I did not run. No evaluations. 1 star, no issues.

**Tenobrus/claude-rlm** (no licence, so not copied; hashes recorded)
- **Files:** `rlm-skill/SKILL.md` (3,699 B), `rlm-skill/prompts/rlm-agent.md` (10,239 B), `rlm-skill/scripts/rlm-query` (7,888 B) and `rlm-batch` (1,623 B). — [repo](https://github.com/Tenobrus/claude-rlm/tree/aadb97061e62078832b2e88057dc53e4eb65a244)
- **Approach:**
  - The main session does no orchestration ("**Do not try to orchestrate the work yourself**"). It writes `.rlm/<task>/task.md` and launches `rlm-query … --model opus --max-depth 2 &` in the background, then polls tmux sessions and `results/*.out`.
  - Sub-agents are full `claude` instances in named **tmux** sessions. Defaults: `RLM_MAX_PARALLEL` 15 shared across the whole tree, `--max-depth` 3, timeout 1,200 s.
  - The orchestrator prompt's key idea, near-verbatim: "Bash is your symbolic programming environment. The filesystem is your variable store." Also: file paths are variables, `split` is decomposition, and "Sub-agents do the understanding."
  - Its example map-reduce runs `split -l 200` and writes one prompt per chunk with the content inlined. `rlm-batch` fans the prompts out, and a Python `Counter` aggregates the results.
  - — [SKILL.md](https://github.com/Tenobrus/claude-rlm/blob/aadb97061e62078832b2e88057dc53e4eb65a244/rlm-skill/SKILL.md), [rlm-agent.md](https://github.com/Tenobrus/claude-rlm/blob/aadb97061e62078832b2e88057dc53e4eb65a244/rlm-skill/prompts/rlm-agent.md)
- **How it differs from the paper:** files replace the REPL variable, and every sub-call is a full agent that can recurse (true depth >1), so it is costly. Needs `claude`, `tmux` and Opus.

**Whamp/pi-rlm** (MIT; for the "pi" coding agent; adapted from brainqub3 v1, which its `devdocs/claude_code_RLM/` directory records)
- **SKILL.md "Escalation Ladder":**
  - Level 1: REPL analysis is the default ("Pattern matching, structure extraction, aggregation").
  - Level 2: REPL plus `llm_query()` / `llm_query_batch(prompts, concurrency=5)`, which returns `(results, failures)`, for judgment calls.
  - Level 3: a subagent (`rlm-subcall`) for final synthesis, capped at "~5KB max per subagent", "Max 8 parallel tasks", total returns under 400 KB.
- An explicit decision tree routes structural questions to Level 1. In this version `grep` returns a "handle stub" that is expanded later with `expand(hits, limit=5)`, so results do not flood the context.
- State lives in `.pi/rlm_state/<file>-<timestamp>/state.pkl`.
- — [SKILL.md](https://github.com/Whamp/pi-rlm/blob/27b8e12db9a83bd4d5b28bb96fd6ecb58a9de0d4/skills/rlm/SKILL.md). I did not read the scripts.

**intertwine/dspy-agent-skills, `dspy-rlm-module`** (MIT)
- Teaches the agent to *write code that uses* `dspy.RLM`, rather than act as the root itself. Per the skill:
  - The RLM loop runs in "a sandboxed Python REPL (Pyodide/WASM via Deno)", so Deno is required.
  - Constructor parameters: `max_iterations=20`, `max_llm_calls=50`, `max_output_chars=10_000`, `sub_lm`, `tools`, `interpreter`.
  - Example: `dspy.RLM("context, query -> answer", …)` with gpt-4o as root and gpt-4o-mini as `sub_lm`.
  - — [SKILL.md](https://github.com/intertwine/dspy-agent-skills/blob/623dca091e43c9c6485ffff066f60639354ec591/skills/dspy-rlm-module/SKILL.md)
- Not checked against DSPy's own docs (**unverified** here). Another DSPy RLM skill exists, `lebsral/DSPy-Programming-not-prompting-LMs-skills/skills/dspy-rlm/SKILL.md`, which I did not read.

**XiaoConstantine/rlm-go** (MIT)
- The skill wraps a Go binary, `~/.local/bin/rlm -context <file> -query …`, with a Go REPL. Defaults: model `claude-sonnet-4-20250514`, `-max-iterations 30`. It claims "40% token savings" (**unverified**; no benchmark read). — [SKILL.md](https://github.com/XiaoConstantine/rlm-go/blob/43905b967530d59be5b44f43be45b8f4d1a54146/.claude/skills/rlm/SKILL.md)

**wandb/senpai `.agents/skills/rlm`** (Apache-2.0, CoreWeave)
- A coding pattern for async fan-out scripts (semaphore-capped, one sub-LLM call per item, JSON results), not a REPL loop. Its reference implementation extracts W&B run IDs from 1,678 PR bodies "using 30 parallel sub-LLM calls".
- It names four paper strategies: Peek, Grep, Partition+Map, Summarise.
- It says to use the pattern "proactively whenever a script needs to call the Anthropic API in a loop".
- — [SKILL.md](https://github.com/wandb/senpai/blob/8fd1ebd13c0374763c0816c574cabacc17217efd/.agents/skills/rlm/SKILL.md)

**OCWC22/rlm-mcp-server** (MIT; MCP server for Claude Desktop/Code, Codex CLI, Gemini CLI, Cursor)
- 14 tools: `rlm_init`, `rlm_peek` (≤50k chars), `rlm_grep`, `rlm_chunk_indices`, `rlm_write_chunks`, buffers, `rlm_exec` (a stateful `exec()`), and `rlm_sub_query`. Sub-queries use **MCP Sampling first, with a callback fallback** (`rlm_sub_query_result`). The fallback is how a client without sampling support answers a sub-query itself.
- Pickled state lives in `~/.cache/rlm-mcp/`.
- The README claims "Free, local, no API keys".
- It reports a CDNA4 benchmark (baseline vs RLM, N=10) and a DSPy/GEPA wrapper. I did not read those results (**unverified**).
- — [README](https://github.com/OCWC22/rlm-mcp-server/blob/9ea26ce7c519ac6fe26ee14b0d52c7785ec39dad/README.md)

**Found but not read** (from GitHub search on 2026-12-22): Lets7512's sibling forks and many single-star skills (felmonon, ahmealy, yurekami, KIKILOL909, lokendra1704, Magic8Ballin), the OpenCode ports (manikanda-kumar/opencode-rlm, which uses an `rlm-subcall` agent and a 21 KB `rlm_repl.py`), `KJLavender/rlm-skill-lab` (described as "rebuilt on one 8 GB GPU… local vs Claude routing, Docker sandbox"), `jmagly/aiwg` (rlm-mode, rlm-search and rlm-status skills), `avalanche-run/predict-rlm`, `richardwhiteii/rlm`, `Linaqruf/claude-rlm-windows`, `dmoskov/sharedskills`, `jdubray/puffin`, `youfun/Cortex`, OpenClaw RLM skills, and other RLM MCP servers (delonsp, gaberger, wgthomas). `lzdravkov/rlm-skills` is about Salesforce "Revenue Lifecycle Management" and is a **false positive**. — [GitHub search "rlm skill"](https://github.com/search?q=rlm+skill&type=repositories), [code search: SKILL.md "Recursive Language Model"](https://github.com/search?q=%22Recursive+Language+Model%22+path%3ASKILL.md&type=code)

### Inferences
- The thing most often lost in community skills is the programmatic sub-call from inside code. Families (b) and (c) have the root model dispatch agents itself, or rely on code with no LLM. That reintroduces the root-orchestrates-every-chunk bottleneck the paper avoids, or drops semantic per-item work altogether.
- The ideas that recur across independent implementations:
  - metadata-only init with a short prefix
  - truncated stdout (2–15 KB)
  - pickled namespace between calls
  - `FINAL`/`FINAL_VAR`
  - batched parallel leaf calls
  - a cheap leaf model
  - "don't Read the file"

  These are the stable core of the method as practitioners understand it.
- Budgets differ widely: none (brainqub3); 100 calls, enforced (vladcioaba); 15 sub-queries and 20 iterations, as prompt guidance only (Lets7512); 50 LLM calls and 20 iterations (dspy.RLM, per the skill); 30 iterations (rlm-go).

### Gaps
- I found no vendor-official RLM skill from Anthropic, OpenAI, Google or Cursor. The only well-known organisations are wandb/CoreWeave (a pattern skill) and NVlabs (a third-party skill in a collection). No Codex- or Gemini-specific RLM skill was found, beyond MCP servers that claim to support those clients.
- I did not read most of the long tail, or the scripts of pi-rlm, Tenobrus (`rlm-query`) and OCWC22.

---

## 3. Dependencies and runtime assumptions

### Takeaway
Every faithful port needs three things: a Python (or Go/Deno) interpreter, a **writable** state directory for the pickle or files, and a way to make a second model call from inside code. That second call is either a CLI binary (`claude -p`, nested agents) or HTTP to an API (Anthropic, OpenAI-compatible, Ollama). Several also assume tools that are not available in a read-only, no-network, single-tool, no-subagent container: parallel subagents, tmux, Node/Bun hooks, a logged-in `claude` CLI, or MCP sampling.

### Cited findings

| Skill | Binaries | Python / packages | Model access | Writable paths | Persistent process | Budgets |
|---|---|---|---|---|---|---|
| brainqub3/RLM | `python`, `claude` (logged in) | stdlib | `claude -p --model haiku` (leaf), `sonnet` (recursive) | `.claude/rlm_state/`, `.claude/rlm_runs/` | No (pickle per exec) | Timeouts 300/1200 s, 8 workers, depth 1, 8,000-char stdout; no call cap — [rlm_repl.py](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/scripts/rlm_repl.py) |
| vladcioaba | `python3` | stdlib + urllib | HTTP: Anthropic or any OpenAI-compatible endpoint (Ollama via `LLM_BASE_URL`) | `/tmp/rlm-sessions/` (`RLM_SESSION_DIR`) | No (pickle) | 100 calls (enforced), optional token cap, 2 KB stdout, 4096 max_tokens — [SKILL.md](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/skills/rlm/SKILL.md) |
| Lets7512 | `python3`/`python`, `node` or `bun` (hook), optional `rlm-cli` + `rlms` library | stdlib; the CLI needs alexzhang13/rlm | Subagents (Agent tool); CLI: OpenAI/Anthropic/vLLM/Ollama | `~/.rlm/stats/` | No | 20 iterations, 15 sub-queries, 15 KB/step (prompt-level) — [SKILL.md](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/skills/rlm/SKILL.md) |
| BowTiedSwan | `python3` | stdlib | `background_task` subagents | none | No | None — [SKILL.md](https://github.com/BowTiedSwan/rlm-skill/blob/6673b5d3d90c28289ac247d33fd9944989d6c17e/SKILL.md) |
| Tenobrus | `claude`, `tmux`, bash | — | Nested `claude` agents (Opus default) | `.rlm/<task>/` | Yes (background orchestrator + tmux sessions) | 15 parallel, depth 3, 1200 s — [SKILL.md](https://github.com/Tenobrus/claude-rlm/blob/aadb97061e62078832b2e88057dc53e4eb65a244/rlm-skill/SKILL.md) |
| dspy-rlm-module | `deno` | `dspy` | Any dspy.LM | (Deno sandbox) | Interpreter process | 20 iterations, 50 LLM calls, 10k chars — [SKILL.md](https://github.com/intertwine/dspy-agent-skills/blob/623dca091e43c9c6485ffff066f60639354ec591/skills/dspy-rlm-module/SKILL.md) |
| OCWC22 MCP | `pipx`/Python | (server) | MCP Sampling, or a callback in which the client answers | `~/.cache/rlm-mcp/` | Yes (MCP server) | `rlm_peek` ≤50k chars — [README](https://github.com/OCWC22/rlm-mcp-server/blob/9ea26ce7c519ac6fe26ee14b0d52c7785ec39dad/README.md) |
| rlm-go | Go `rlm` binary | — | Anthropic API (Sonnet default) | optional `-log-dir` | No | 30 iterations — [SKILL.md](https://github.com/XiaoConstantine/rlm-go/blob/43905b967530d59be5b44f43be45b8f4d1a54146/.claude/skills/rlm/SKILL.md) |

- **Model capabilities assumed.** The root must write correct multi-line Python with regex parsing, and must reason about format and coverage from truncated stdout. brainqub3 and its eval use Opus 4.8 as root. Leaves must follow strict output formats such as "N: label". brainqub3 adds a leaf system prompt for exactly this.
- **Cost.** brainqub3's RLM arm cost $47.73 for 10 OOLONG tasks, 90% of it from leaf calls. — [REPORT.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/REPORT.md)

### Inferences
- A read-only container conflicts with every REPL port as written, because they all write a state pickle into the working directory or `/tmp`. They would need a writable tmpfs or scratch mount, or state passed some other way.
- "No network" rules out every leaf-call mechanism unless the harness provides a local endpoint. An Ollama endpoint reachable from the container would make vladcioaba's provider layer usable as-is.

### Gaps
- No skill documents performance with small local root models. Lets7512 asserts 8B models work, but gives no measurement. KJLavender/rlm-skill-lab (8 GB GPU) was not read.

---

## 4. Evidence, limitations and failure modes

### Takeaway
The only substantial evidence comes from brainqub3's own small evaluations. RLM beat plain agents on OOLONG accuracy (55.6% vs 40%, n=10) but at the highest dollar cost. Exact counting failed in every arm. Per-section extraction missed cross-cutting material in the ESG test. Other repositories offer estimates (Lets7512), unsupported percentages (rlm-go "40%"), or nothing.

### Cited findings
- **OOLONG results.** All arms scored 0/4 on exact counts; the RLM got partial credit 0.56 on one. One item it was off by ~0.5%. "Counting is the shared weakness." The cost tail was heavy, consistent with the paper's tail behaviour as the report describes it. — [REPORT.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/REPORT.md)
- **Leakage risks.** The authors found and fixed several ways an agent could read the answer key: a README with gold distributions, grep bypasses, cross-arm leaks, and control arms spawning their own `claude`. Hence the sandbox. — [HARDENING_NOTES.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/HARDENING_NOTES.md)
- **ESG test.** Good coverage and counting; missed general risk and benchmark sections. Scored 19.5 vs 19.0 of 25. — [ESG scoring](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/rlm_vs_agent_experiment/eval_artifacts/esg_fund_prospectus_rlm_test/ESG-Answer-Comparison-Scoring.md)
- **Failure modes in the code** (from reading [rlm_repl.py](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/scripts/rlm_repl.py)):
  - Leaf failures come back as marker strings. Unless the root's parser checks for them, `[llm_query: TIMEOUT…]` silently becomes missing labels; hence the coverage check.
  - Variables that cannot be pickled, such as generators, open files or `re.Match` objects, are dropped silently unless `--warn-unpickleable` is set.
  - The whole context is re-read from the pickle on every `exec`, an I/O cost for very large inputs.
- **Lets7512 issue #1.** The hard-coded `python` breaks on Debian and Ubuntu. — [issue](https://github.com/Lets7512/rlm-skill/issues/1)
- **BowTiedSwan's `chunk`** prints chunk content as JSON to stdout. That pulls bulk data into the root's context, a design flaw visible in [rlm.py](https://github.com/BowTiedSwan/rlm-skill/blob/6673b5d3d90c28289ac247d33fd9944989d6c17e/rlm.py) (my reading).
- **Lets7512 BENCHMARK** has no accuracy numbers. The savings are computed from file sizes and assumed stdout sizes. — [BENCHMARK.md](https://github.com/Lets7512/rlm-skill/blob/b26de115a7dc4582e8e1558fea6077e588eaaf02/BENCHMARK.md)

### Inferences
- For questions that need exact aggregation, the weak point is per-item leaf accuracy, not the orchestration. The skills' mitigations are prompt-level: batch-size advice, coverage checks, re-running garbled batches. None runs repeat-and-vote or adjudication.

### Gaps
- No independent replications. No issue trackers with substantive user bug reports beyond the two cited.

---

## 5. Transferability to a single-bash-tool, no-subagent, local setting (secondary)

Target setting: qwen3.8-27b through Ollama, one bash tool, read-only Docker, Python 3.12, no network, a budget of 20 responses, no subagents.

### Takeaway
Most of the method can run as-is in a bash-only harness because it is just discipline, and the REPL itself needs only a writable scratch directory. The part that does not transfer is the sub-LM call. Every skill makes it either through a vendor CLI or API, or through subagents. In our setting it has to be a **harness-provided second model call** (for example a local endpoint, or a `llm` shim command the container can execute). Without one, the agent can only do the "Level 1" code-only half, and semantic per-item labelling has to be done in the root's own context, which brings the context-rot problem back.

### Cited findings and assessment

**Harness-independent method (portable as instructions):**
- "Split semantics from arithmetic"; count and aggregate in Python, never by the model. — [brainqub3 SKILL.md](https://github.com/brainqub3/RLM/blob/0039c005c990daeffef818e5e090279b7ac20874/.claude/skills/rlm/SKILL.md)
- Metadata first: size, lines, a short prefix, then probe the format ("format dictates the chunking"). — same source; Lets7512's METADATA/PEEK steps.
- Never cat or Read the whole target; print summaries only; truncate stdout (2 KB vlad, 8 KB brainqub3, 15 KB Lets7512).
- A coverage check: `classified == total`, and list the missing indices. — brainqub3.
- An escalation ladder: structural questions go to code alone; reach for an LLM only for judgment. — [pi-rlm](https://github.com/Whamp/pi-rlm/blob/27b8e12db9a83bd4d5b28bb96fd6ecb58a9de0d4/skills/rlm/SKILL.md)
- Size thresholds for when to use any of this: <5 KB read directly, and so on — Lets7512. Under ~50K tokens, skip it — vladcioaba.
- Filter, then deep-dive; and for pairwise questions, summarise first, then reason over the summaries. — [vladcioaba SKILL.md](https://github.com/vladcioaba/rlm-skill/blob/a829a7749a028d05be3b78cdb8f09138584b7496/skills/rlm/SKILL.md)
- Return a structured final answer with a confidence level and a statement of what was processed (Lets7512's SUBMIT block). Lower the confidence when the budget runs out.
- The filesystem as variable store: paths as names, `split` for decomposition — [Tenobrus rlm-agent.md](https://github.com/Tenobrus/claude-rlm/blob/aadb97061e62078832b2e88057dc53e4eb65a244/rlm-skill/prompts/rlm-agent.md). This maps directly onto a bash-only tool.

**Needs adaptation:**
- **Sub-LM calls.** Turn `llm_query` into a harness-provided call: a command inside the container (`llm-query` reading stdin, talking to a host Ollama socket), or vladcioaba's OpenAI-compatible `urllib` provider pointed at a local base URL. That requires opening one network route, or a socket mount, to the model server. Each sub-call would also need to count against some budget. The current 20-response budget counts root turns only, and brainqub3 shows leaf calls can reach hundreds per task.
- **State persistence.** The pickle-per-exec design fits a stateless bash tool well, but needs a writable path (tmpfs). In a read-only container, mount `/tmp` or a scratch volume.
- **Budgets.** Adopt vladcioaba's enforced pre-dispatch call cap and token warning, plus the rule "prefer `FINAL` with current results" when warned. That fits a hard 20-response budget better than brainqub3's uncapped design.
- **Parallelism.** `llm_query_map` with 8–20 workers assumes a provider that serves requests concurrently. A single local Ollama model may serialise them, which multiplies wall time. Untested.
- **Root capability.** All the evidence uses frontier roots (Opus 4.8). Whether a 27B local root reliably writes the parsing, coverage and FINAL code is unknown.

**Incompatible with the setting as specified:**
- Subagent fan-out: BowTiedSwan, the ClawFu/NVlabs copy, Lets7512 step 4, pi-rlm Level 3, brainqub3 v1.
- Nested `claude -p` or Claude Code recursion: brainqub3 `llm_query`/`rlm_query`, Tenobrus. These also need network access and an Anthropic login.
- tmux and background orchestrators (Tenobrus); MCP sampling servers (OCWC22); Node/Bun PreToolUse hooks that rewrite tool input (Lets7512). These are harness features, not something a bash tool can supply. A harness could implement the same idea itself, for example by refusing or rewriting `cat` of large files.
- Deno/Pyodide (`dspy.RLM`) and external library CLIs (`rlm-cli`, Go `rlm`). They need installation and usually network access.

### Inferences
- A minimal faithful port for the laboratory would be: brainqub3's REPL script with `llm_query` re-pointed at a local endpoint (or vladcioaba's REPL as-is, with `LLM_BASE_URL` set), a writable scratch directory, an enforced call cap, and brainqub3's SKILL.md guardrails rewritten for bash. Even with no sub-LM, the code-only discipline (metadata, probe, Python counting, coverage check, structured submit) transfers today.
- The ESG finding argues for adding an explicit "global or cross-cutting sections" pass to any per-item extraction plan.

### Gaps
- No public evidence of any of these skills running with a local ~27B root and no subagents. That has to be tested in our own laboratory.
