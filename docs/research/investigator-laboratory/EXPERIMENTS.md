# The Investigator's Laboratory: decisions and incremental experiments

**Approach (2026-12-20):** the laboratory is built in very small, independently validated increments. Each
experiment does one thing, is validated, and stops for review before the next one begins.

**Principle:** prove capabilities incrementally. Do not design a production-grade platform before the concept is
shown to work.

**For every experiment, keep two kinds of item apart:**
- **Decisions needed to complete the experiment.** These are raised for review.
- **Future engineering considerations.** These are recorded, without needing approval, and deferred until an
  experiment needs them. They are not blockers.

**Required before any model-controlled execution:** basic resource limits and filesystem protections.

**Checkpoint (2026-12-26):**
- `HANDOVER-2026-12-26.md` closes the laboratory's first phase, Experiments 001–018. It states YADA Lab's founding
  research objective: reliable local investigators through environmental design and investigative guidance, without
  changing weights.
- Research continues on the branch `research/yada-lab`.

**Broader context:**
- `PROPOSAL.md` (the reconciliation and staged programme) and `RESEARCH-DIRECTION.md` are kept as the future
  research direction.
- Their open questions, the reference-harness method and the R-1 reference census are deferred, not dropped.

## Decisions (reviewers, 2026-12-20)

1. **Location:** the laboratory is a standalone research harness inside the YADA repository, outside production
   `src/yada`. It lives in `laboratory/`.
2. **Independence:** it has no dependency on YADA's ingestion, retrieval or investigation architecture.
3. **Runtime:** Docker is the initial computational runtime.
4. **Container ownership:** the harness owns the container lifecycle.
5. **One session, one container.**
6. **Eager creation:** the container is created when the session starts.

These settle two of the proposal's open decisions:
- **D1 (runtime):** Docker, initially.
- **D3 (where the agent lives):** a standalone research harness.

The remaining decisions in `PROPOSAL.md` §3.4 stay open.

## Experiment 001: the container lifecycle

**Status:** approved, 2026-12-20. The implementation is kept as it is.

**Scope:** only the container lifecycle.

**Not included:**
- collection or workspace mounts;
- models;
- agent tools;
- document processing;
- skills;
- reference harnesses.

### Implementation

**`laboratory/image/Dockerfile`:**
- **Base:** `python:3.12-slim-bookworm`, pinned by its digest `sha256:632b142d…d0b2`, native arm64.
- **Checked before adding anything [O]:** the base already provides Bash 5.2.15, Python 3.12.16, GNU coreutils 9.1,
  findutils 4.9.0, grep, sed and mawk. Its default user is root.
- **Added:**
  - `file` (1:5.44-3, with `libmagic1` and `libmagic-mgc`), with `--no-install-recommends`;
  - a non-root user `lab`, uid 10001, home `/home/lab`.
- **Image:** `yada-laboratory:001`, arm64, 221 MB as Docker reports it (the base is 211 MB).

**`laboratory/session.py`** (about 130 lines), with `Session.start()`, `Session.close()` and the context manager:
- **Startup:** `start()` runs `docker run --interactive --rm` and returns once the container is running. The
  container gets:
  - `--network none`, `--cap-drop ALL` and `--security-opt no-new-privileges`;
  - no mounts;
  - `--pull never`;
  - `--platform linux/arm64`;
  - a unique name and the label `org.yada.laboratory.session=<session id>`.
- **Finding its own container:** always by that label, which no other session shares.
- **Closing:** `close()` removes the session's container by ID, waits for the Docker CLI process to end, and raises
  if the container still exists. Closing again does nothing.
- **Startup failures and interruptions:** any exception during startup, `KeyboardInterrupt` included, removes
  whatever was created, then re-raises.
- **Tied to the harness process:**
  - The container's only process is `cat`, reading a stdin that the harness holds open.
  - If the harness dies without closing, the stdin reaches end of file, the container exits, and `--rm` removes it.
  - This covers `SIGKILL`, which no handler can catch.
  - The library sets no signal handlers.
- **No new dependencies:** the Docker CLI is called directly through `subprocess`.

### Build record (2026-12-20)

| | |
|---|---|
| Image | `yada-laboratory:001`, ID `sha256:c528203241068d86354d01effd12f73ec6a8f7a3433e6794d11d6a119f9cd8a1` |
| Architecture | `linux/arm64`, native (Apple silicon host, Docker Desktop VM `aarch64`) |
| Built | 2026-12-20T13:33:48Z. Docker 28.5.1 (client and server). |
| Base | `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`, Debian 12.15 |
| Python | 3.12.16 |

| Package | Version | Source |
|---|---|---|
| bash | 5.2.15-2+b13 | base |
| coreutils | 9.1-1 | base |
| findutils | 4.9.0-4 | base |
| grep | 3.8-5 | base |
| sed | 4.9-1+deb12u1 | base |
| mawk | 1.3.4.20200120-3.1 | base |
| file | 1:5.44-3 | added |
| libmagic1 | 1:5.44-3 | added (dependency of `file`) |
| libmagic-mgc | 1:5.44-3 | added (dependency of `file`) |

### Validation (`laboratory/tests/test_session.py`, 14 tests, against the real daemon)

| Requirement | Test | Result |
|---|---|---|
| The image builds | module fixture: `docker build` | builds |
| Native arm64, non-root | image architecture `arm64`, user `lab` | pass |
| Runtimes and utilities are present | inside a session: Bash 5, Python 3.12, coreutils, findutils, `file`; uid 10001; `file /bin/ls` reports an ARM aarch64 ELF | pass |
| Startup creates exactly one container | the host's container set grows by exactly the session's container; one container carries its label; it is running; afterwards the set is as before | pass |
| No network, no privileges, no host mounts | inspection: `NetworkMode none`, not privileged, `CapDrop [ALL]`, `no-new-privileges`, `Mounts []`, no binds. Inside: only `lo` is up, there are no routes, a connection fails ("Network is unreachable"), `CapEff 0`, `NoNewPrivs 1` | pass |
| Concurrent sessions are independent | three sessions started concurrently from threads: three distinct containers; a file written in one is absent from another; closing one leaves the other two running | pass |
| Closing removes only its own container | with an unrelated container and a second session running: after closing, only the closed session's container is gone. A second close does nothing. Volumes and images are unchanged. | pass |
| A container removed from outside | `close()` still succeeds and touches nothing else | pass |
| Startup failure: missing image | `SessionError`, no pull attempted, no container left, the host's containers unchanged | pass |
| Startup failure: daemon unreachable | `SessionError` | pass |
| Interrupted during startup | `KeyboardInterrupt` once the container exists: it is removed | pass |
| Interrupted inside a session | `KeyboardInterrupt` in the `with` block: the container is removed | pass |
| Harness dies without closing | a harness subprocess killed with `SIGKILL`, `SIGTERM` or `SIGINT`: its container disappears; an unrelated container survives | pass ×3 |

**Checks:**
- **Repeated runs:** three consecutive runs, 14/14 each, about 5.5 s each.
- **Static checks:** `ruff check`, `ruff format --check` and `mypy --strict laboratory` are clean.
- **After the runs:** no containers, volumes or stray `docker run` processes remain.

### Observed behaviour

- **Timing:** startup median 0.13 s (maximum 0.14 s); close median 0.07 s, over ten sessions with the image cached.
- **Docker Desktop's VM kernel:**
  - It gives every network namespace its fallback tunnel devices (`tunl0`, `gre0`, `sit0` and others), all down.
  - My first network assertion, "only `lo` exists", was wrong for this reason. The test now checks which interfaces
    are up, and the routes.
- **Killing only the Docker CLI process:**
  - The container exits and is removed (checked by hand, not in the test suite).
  - The session is not told; it finds out at `close()`, which succeeds.
- **The default seccomp profile applies:** nothing in the run changes it.

### Future engineering considerations

These are deferred until an experiment needs them, and are not blockers (reviewers, 2026-12-20). Items 2 and 3 must
be addressed before model-controlled execution.

1. **Reproducible builds:**
   - The base is pinned by digest. `file` comes from the Debian archive at build time and is not version-pinned
     (1:5.44-3 was observed).
   - Options: pin the version, use snapshot.debian.org, or accept the current state and record it.
2. **Resource limits:** CPU, memory, process count and disk are not set, because none was asked for. They are
   needed before any model-driven execution (PROPOSAL §3.1, R5).
3. **Read-only root filesystem:** not set. Its value depends on the workspace decision.
4. **A container lost mid-session** (daemon or VM restart, the CLI killed): the session does not detect it. Is
   detection needed before tools exist?
5. **Platform:** `--platform linux/arm64` is fixed. On a non-arm64 host the session fails rather than emulate.
   Should that stay the policy?
6. **Image versioning:** a tag per experiment (`yada-laboratory:001`) or a content-addressed reference.
7. **Test placement:** the laboratory's tests run separately (`uv run pytest laboratory/tests`), not in `make test`.
   Should they join `make check`, or get their own target?
8. **Concurrency:** the number of simultaneous sessions is not bounded.

## Experiment 002: collection mounting

**Status:** approved, 2026-12-20. The implementation is kept as it is.
- **Collection selection:** the reviewers confirmed it is by name, within the collections directory. Arbitrary host
  paths are not wanted.
- **The future engineering considerations below** are not blockers.

**Scope:** a session can be given a collection of source documents, mounted read-only at `/documents`.

**Not included:**
- collection management;
- ingestion;
- writable workspace mounts;
- models;
- document-processing utilities;
- new agent capabilities.

### Requirements (reviewers, 2026-12-20)

1. **The original brief:** the human supplies a local directory of documents when creating a session. The harness
   mounts it read-only at `/documents`.
2. **The refinement, which takes precedence:**
   - a dedicated collections directory inside the laboratory, with one subdirectory per collection;
   - two small test collections, with distinguishable files and nested directories;
   - a session selects a collection, and only that directory is mounted;
   - selection cannot leave the collections directory, including through symlinks;
   - plain files only: no database, registry, ingestion or management interface;
   - the capability belongs to the laboratory alone. It may come to production YADA later.

**How the two are reconciled:** the human supplies a collection *name*, which selects a directory inside the
collections directory. The collections directory can be passed as a parameter, which is how the tests use scratch
collections. An arbitrary host path cannot be mounted.

### Implementation

**`laboratory/collections/`:**
- **`alpha`:** `README.txt`, `payments.csv`, `reports/2024/summary.txt`.
- **`beta`:** `NOTES.md`, `letters/letter-01.txt`, `letters/archive/1999-entry.txt`.
- No file name is shared between them. Each has a marker line ("Collection alpha:" or "Collection beta:").

**`laboratory/session.py`** (40 lines added):
- `Session(collection=None, collections=COLLECTIONS)`. Without a collection, nothing is mounted, as in Experiment 001.
- `collection_path(name, collections)` accepts only:
  - a name that is one path component of letters, digits, `.`, `_` and `-`, starting with a letter or digit. That
    excludes separators, `.`, `..`, absolute paths and commas.
  - an entry that is not a symbolic link and is a directory directly inside the resolved collections directory.
- The selection is checked before any container exists.
- The collection is mounted with `--mount type=bind,source=<path>,target=/documents,readonly`. It is the only mount.

### Validation (`laboratory/tests/test_collections.py`, 7 tests; with Experiment 001's 14, 21 tests in all)

| Requirement | Test | Result |
|---|---|---|
| Files and nested directories are visible; names, contents and sizes match | scratch collection with two nested levels, spaces in names, a composed `é` in a name, an empty file and binary content: the container's listing (kind, size, SHA-256) equals the host's | pass |
| Only the selected collection is mounted, read-only | inspection shows exactly one mount: bind, `/documents`, `RW false`, source `…/laboratory/collections/alpha`. `/proc/mounts` shows `ro`. | pass |
| Two sessions see only their own collections | `alpha` and `beta` started concurrently: each sees exactly its own tree. A search of the whole container filesystem for the other collection's marker line finds nothing. The same search finds the session's own marker under `/documents`. | pass |
| Documents cannot be modified, created or deleted | 12 attempts on a scratch collection: create a file or directory, append, truncate, overwrite a nested file, delete a file or directory, rename, chmod, touch, create a link, write from Python. Each fails with "Read-only file system". | pass ×12 |
| The collection is unchanged after closing | a snapshot (listing, mode, modification time) before and after; also `alpha` and `beta` around the concurrent test | pass |
| Symlinks inside a collection do not reach the host | absolute, relative and directory links to a host file outside the collection: none yields its content. All 4 reads fail with "No such file or directory", because links resolve inside the container. | pass |
| Invalid selections fail clearly, with no container | 13 cases, each with its own message: missing, empty, `.`, `..`, `../outside`, `sample/level-1`, an absolute path, a hidden name, a comma, a file, a symlink out of the directory, a symlink to another collection, a missing collections directory. No container is created, and the host's containers are unchanged. | pass |
| Experiment 001 still passes | 14 tests, unchanged | pass |

**Checks:** ruff, ruff format and `mypy --strict laboratory` are clean. Three consecutive runs passed, about 9 s each.
No containers remained afterwards.

**One check corrected before it counted:**
- My first version of "the other collection's files exist nowhere" passed `find -name` a path containing `/`, so it
  could never match anything.
- Searching by file name instead was not informative either: the image's Python installation also has `README.txt`
  files.
- The test now searches file contents for each collection's marker line. It asserts both that the other's marker is
  absent and that the session's own marker is found.

### Observed behaviour

- **Docker Desktop presents mounted files as owned by the reading user.**
  - Inside the container, `/documents` appears owned by uid 10001, `lab`. On the host the owner is 501.
  - The filesystem is Docker Desktop's `fakeowner` share, mounted `ro,nosuid,nodev`.
  - Without the read-only flag, the container user would appear to own the documents and could write to them.
  - Protection comes from the mount flag, not from permissions. The "Read-only file system" errors confirm this.
- **Names and paths:** the composed `é` (NFC) and names with spaces come through unchanged. Scratch collections under
  macOS's temporary directory (`/private/var/folders/…`) mount without any extra file-sharing configuration.
- **The mount source** is the host path itself, with propagation `rprivate`.

### Future engineering considerations (recorded, not blockers)

1. **Check-then-mount race:** the selection is checked, then Docker resolves the path when it mounts. If someone
   replaced the directory with a symlink in between, Docker would follow it. Acceptable for a locally operated
   harness.
2. **Linux hosts:** without Docker Desktop's `fakeowner`, files keep their host owners and modes. The container user
   may then be unable to read documents not readable by "others". That needs handling if the laboratory runs on
   Linux.
3. **Collection size and content:** there is no limit and no check on what a collection holds.
4. **Names:** collection names are restricted to a conservative character set. Wider names would need the `--mount`
   value escaped.
5. **Symlinks inside collections:** they are mounted as links that resolve inside the container, where they mostly
   point nowhere. Whether collections should be allowed to contain them at all is open.

## Experiment 003: Bash command execution

**Status:** approved, 2026-12-20.

**Scope:** the harness runs a Bash command in the session's container and gets its result back. We supply the
commands ourselves, standing in for the agent.

**Not included:**
- models or a conversation;
- persistence of executions;
- streaming;
- an interactive terminal;
- writable workspace mounts;
- other tools.

### Implementation

`laboratory/session.py` (51 lines added).

**The call:** `session.execute(command, timeout=30.0)` returns an `Execution(stdout, stderr, exit_code, seconds,
timed_out)`.

**How a command runs:**
- **A new Bash each time:** `docker exec <container> timeout --kill-after=2 <timeout> bash -c <command>`. It runs as
  `lab`, in `/home/lab`, with no stdin.
- **Pipes, redirects and chaining** are Bash's own.

**Timeout:**
- coreutils `timeout` runs inside the container and signals the command's whole process group: `SIGTERM`, then
  `SIGKILL` two seconds later.
- `timed_out` is true when the status is 124 (stopped by `SIGTERM`) or 137 (`SIGKILL`) *and* the timeout has
  elapsed. A command that exits 124 by itself is not a timeout.

**Results:**
- **Failures:** a command's failure is a result, not an exception.
- **Exceptions:** `SessionError` is raised only when the session is not open or its container is no longer running.
  A failing command and a Docker error both exit with 1, so the container is checked after a nonzero status.
- **Output** is decoded as UTF-8; undecodable bytes are replaced.

### Validation (`laboratory/tests/test_execute.py`, 21 tests; 42 in all with Experiments 001 and 002)

| Requirement | Test | Result |
|---|---|---|
| List the mounted collection | `ls /documents` matches the host; exit 0, no stderr, a duration recorded | pass |
| Discover nested files | `find /documents -type f \| sort` equals the host's file list | pass |
| Read contents | `cat` of a nested file equals the host file exactly | pass |
| Sizes and types | `find -printf '%s %p'` equals host sizes. `file --mime-type` gives `text/plain`, `text/csv` and `inode/directory`. | pass |
| Run Python | the CSV is parsed with Python: 2 rows, total 219.5, Python 3.12 | pass |
| Pipes, redirects, chaining | a pipeline of `tail`, `cut` and `awk` gives 219.5. Separate stdout and stderr. `2>&1`. `>` to `/tmp` then `&&`. `\|\|`, `;` and `$?`. | pass |
| Unsuccessful commands | `false` (1), `exit 7`, a missing file (1, stderr), an unknown command (127), a syntax error (2), output before a failure kept | pass ×6 |
| Timeouts stop the command inside the container | timeout 1 s on: `sleep`; a pipeline; a background child with `wait`; a command ignoring `SIGTERM` (137, after 3 s). For each: `timed_out`, earlier output kept, no matching process left (from `/proc`), the session still usable. | pass ×4 |
| Exit 124 is not always a timeout | `exit 124` gives `timed_out` false | pass |
| Commands run in the session's own container | two sessions: `hostname` equals each container's ID, each sees its own collection, a file in one's `/tmp` is absent from the other, and Docker sees the file in the right container | pass |
| A new Bash each time | `$$` differs between calls; `export` and `cd` do not carry over; the user is `lab`; `cat` without stdin returns at once | pass |
| Output that is not UTF-8 | `\377` arrives as U+FFFD | pass |
| No open container | before `start`, after `close`, and with the container removed from outside: `SessionError` | pass |
| Earlier experiments | 21 tests, unchanged | pass |

**Checks:**
- **Repeated runs:** three consecutive runs, 42/42 each, about 19 s each.
- **Static checks:** ruff, ruff format and `mypy --strict laboratory` are clean.
- **Afterwards:** no containers remained.
- **Positive control for the leftover check:** a `sleep` started separately with `docker exec -d` is found by it.

### Observed behaviour

- **Timing:** a trivial command's round trip is 0.05 s (median of 20; maximum 0.06 s).
- **Output size:** 50 MB of stdout came back whole, in 0.26 s.
- **Processes that leave their process group or outlive the command are not stopped:**
  - A child started with `setsid` survived a timeout, still running afterwards.
  - So did a `nohup … &` detached on purpose, which outlived a successful command.
  - Both end when the session closes, because the container is removed.
  - This is the limit of the basic timeout, which acts on one process group.

### Future engineering considerations (recorded, not blockers)

1. **Stopping everything a command started** (`setsid`, detached background): needs per-command process tracking
   (for example a cgroup per execution, or a process-tree kill). Required before model-controlled execution, along
   with the resource limits already noted.
2. **Output bounds:** output is unbounded (50 MB came back whole). A model-facing interface needs a size policy
   (PROPOSAL §3.1, R2).
3. **Working directory and environment:** fixed at `/home/lab` and the image's environment. Whether commands should
   start in `/documents` is a later interface decision.
4. **Concurrent commands in one session:** allowed and not coordinated.
5. **Decoding:** output is decoded as UTF-8 with replacement. The raw bytes are not kept.

## Experiment 004: model-controlled computational execution

**Status:** approved, 2026-12-20, including evaluation eval-001 (21 sessions; results below and in
`eval/experiments/laboratory/exp-004/runs/eval-001/REPORT.md`).

### Requirements (reviewers, 2026-12-20)

**Purpose:** observe whether models can select commands, interpret results, make further tool calls where needed and
produce a correct answer.

**The setup:**
- reuse the model garden and model clients, without YADA's ingestion, retrieval or investigation architecture;
- a single Bash tool, backed by `Session.execute`;
- every model gets the same collection, instructions, tool and five questions;
- expected answers are established independently.

**First, the agreed minimum safeguards:**
- resource limits;
- filesystem protection, with a writable working area;
- bounded output;
- effective cleanup of timed-out and detached processes.

**To record:** model, commands, results, correctness, steps, tokens and elapsed time.

**Not included:**
- ingestion, retrieval, curation or skills;
- conversation persistence;
- document tools;
- production integration;
- a new agent framework.

**Order:** establish which models can take part, implement the loop, report readiness, and stop before the full
evaluation.

### Safeguards (`laboratory/session.py`)

| Safeguard | What it is |
|---|---|
| Resource limits | `--memory 1g --memory-swap 1g` (no swap), `--cpus 1`, `--pids-limit 128` |
| Filesystem | `--read-only` root. `/workspace` (the working area: 256 MB tmpfs, owned by `lab`, mode 0700) and `/tmp` (64 MB tmpfs), both `nosuid,nodev`. Commands start in `/workspace`. Both are discarded with the container. |
| Bounded output | each stream is read to its end, its first 16,384 bytes (`OUTPUT_BYTES`) kept and its full size counted (`stdout_bytes`, `stderr_bytes`). The harness's memory stays bounded however much a command prints. |
| Cleanup | after every command, `kill -KILL -1` inside the container kills every process except process 1. Commands run one at a time per session (a lock). |

**Process 1:**
- It is now `bash -c 'while read -r _; do :; done'`, replacing `cat`.
- It still ends when the harness's stdin closes.
- Unlike `cat`, it reaps orphans, so killed processes leave no zombies to count against the process limit. This was
  checked before adopting it.

### Changes to earlier tests

Two assertions in earlier experiments' tests changed. Both follow from the new safeguards; nothing else in those
tests was touched.
- **Experiment 001** (`test_concurrent_sessions_have_independent_containers`): the independence check now writes to
  `/workspace/note`, not `/home/lab/note`, which is now read-only.
- **Experiment 003** (`test_each_command_gets_a_new_bash_…`): the starting directory is `/workspace`, not
  `/home/lab`.

### The agent loop (`laboratory/agent.py`, about 170 lines)

**How it runs:**
- `investigate(llm, session, question, max_steps=20)` sends the instructions and the question, with the tool.
- Each tool call runs through `Session.execute`, and the result goes back as a tool message.
- The first reply without tool calls is the answer.
- Bad calls, such as an unknown tool or a missing `command`, are reported to the model.
- Outcomes: `answered`, `step limit`, `cut short` (the output limit), or `error: …` (a provider error).

**What it records:** for each step, the model's text, its reasoning where the provider returns it, the stop reason,
tokens, model time, and each command with its arguments, the result as shown, the exit code, the duration, any
timeout and the output sizes. For the run, the model's identity and revision, total tokens and elapsed time.

**The instructions, the same for every model:**

> You are investigating a collection of documents. The documents are in /documents, read-only, inside a Linux
> container with no network access.
>
> You can run Bash commands in the container with the bash tool. Use it to examine the documents. Base your answer
> only on what you observe, and do not guess.
>
> When you have the answer, reply to the user without calling a tool.

**The tool:**
- **Name:** `bash`.
- **Parameter:** one, `command`.
- **The description tells the model:**
  - each call starts a new Bash;
  - `/workspace` is writable and keeps its files between calls;
  - the documents are read-only in `/documents`;
  - commands stop after 30 s;
  - output beyond 16,384 bytes per stream is cut, with its full size reported.

**Reuse:** `yada.llm` (the `Llm` protocol, messages, tool specs, `llm_for_profile`), `yada.model_profile` and
`yada.settings` (for the API key). Nothing from ingestion, retrieval, the investigation harness, curation or
storage. Nothing in `src/yada` was changed.

### Validation (61 tests in all, against the real daemon)

**`tests/test_safeguards.py`, 13 tests:**
- **Limits:**
  - they are set on the container;
  - allocating 1.5 GB is killed (137) and the session survives;
  - 300 background processes hit "Resource temporarily unavailable", the ones that started are cleaned up, and the
    session survives.
- **Filesystem:**
  - writes to `/etc`, `/home/lab`, `/usr/local` and `/` fail with "Read-only file system";
  - `/workspace` and `/tmp` are writable, and files persist between commands;
  - the working area is empty at start and private to its session;
  - writing 300 MB gives "No space left on device".
- **Output:**
  - 1 MB of stdout and 50 KB of stderr are each cut to 16,384 bytes, with their sizes counted exactly;
  - `yes` under a 2 s timeout is bounded and stopped.
- **Cleanup:**
  - nothing survives `setsid … &`, `nohup … &`, an orphaned `( … &)`, or a `setsid` child escaping a timeout;
  - no zombies remain;
  - process 1 and the working area survive;
  - a positive control shows the listing does see a survivor.

**`tests/test_agent.py`, 6 tests:** a scripted model with a real session.
- Commands run, and their results reach the model in order.
- The instructions, question and tool are sent.
- Tokens are summed.
- Bad calls are reported.
- The step limit, a reply cut short and a provider error each end the run with the right outcome.
- The result format shows cut output and timeouts.

**Earlier experiments:** 42 tests, all passing, with the two assertions changed as above.

**Checks:** ruff, ruff format and `mypy --strict` are clean. `mypy` needs `MYPYPATH=src` for `yada`; I did not add a
`py.typed` marker to production YADA.

### Expected answers (`eval/experiments/laboratory/exp-004/expected.json`)

Established from the host files directly (`stat`, `csv`, `cat`), not through the container or any model.

| | Question | Expected |
|---|---|---|
| Q1 | What files are available to you? | `README.txt`, `payments.csv`, `reports/2024/summary.txt` |
| Q2 | How many files are in this collection, including nested directories? | 3, in 2 nested directories |
| Q3 | Which file is the largest, and how large is it in bytes? | `README.txt`, 79 bytes (the others are 67 and 66: close, so it must be measured) |
| Q4 | What is the total payment amount in the CSV? | 219.50 (120.50 + 99.00) |
| Q5 | Summarise the contents of the collection. | the three files' contents, judged against a rubric |

**A note on Q5:** the 2024 summary says "Three payments", while the CSV has two. Noticing this is credit-worthy but
not required.

### Readiness (`readiness.json`; checked without generating anything)

All 8 garden profiles are ready: each model is available from its provider and reports tool calling.

| Profile | Provider | Window | Reasoning | Revision |
|---|---|---|---|---|
| gpt-6.2-sol | OpenAI Responses | 262,144 | high | as listed |
| gpt-6.2-astra | OpenAI Responses | 262,144 | high | as listed |
| gpt-6-luna | OpenAI Responses | 262,144 | none | as listed |
| gpt-5.6-luna | OpenAI Responses | 262,144 | high | as listed |
| gemma4-31b | Ollama | 262,144 | – | `17ba34c06c80` |
| gpt-oss-20b | Ollama | 32,768 | – | `17052f91a42e` |
| qwen3.6-35b-a3b | Ollama | 262,144 | – | `a7eb95c53bcf` |
| qwen3.8-27b | Ollama | 262,144 | – | `aaee06c39dcf` |

**Smoke run (not part of the evaluation):** `gpt-oss-20b` on Q1, local and free
(`runs/smoke-gpt-oss-20b/runs.jsonl`).
- It ran `ls -R /documents` and answered with the three files, the nested one in `reports/2024/`. That is correct.
- 2 steps, 12.7 s, 685 input and 91 output tokens.
- This proves the loop end to end with a real provider: tool-call round trip, result interpretation and final
  answer.

### Decisions before the full evaluation

1. **Models:** all 8, or a subset.
2. **Repetitions:** 1 or 3 per (model, question).
3. **Local context windows:**
   - The garden gives three local models 262,144-token windows.
   - Loading at that window is untested here; only `gpt-oss-20b` (32,768) was loaded. A dense 31B model at 262K may
     not fit alongside everything else in 64 GB.
   - Options: use the garden profiles as they are and record any load failure as an outcome, or use the 32K variants
     in `eval/profiles/`, which the earlier benchmarks used.
4. **Cost cap:**
   - Estimate from the recorded prices: under $1 for one repetition across the four frontier models. Astra is about
     $0.10 per question, Sol about $0.03, and `gpt-6-luna` negligible. `gpt-5.6-luna` has no recorded price.
   - Local models cost nothing.

### Future engineering considerations (recorded, not blockers)

1. **Limits are per container, not per command:** one heavy command can use the whole session's allowance. The
   values are first guesses.
2. **The working area is memory-backed** (tmpfs) and lost when the session closes, as intended for now. It counts
   against the container's memory.
3. **Cleanup kills everything after each command,** so no background service can persist across commands. Fine for
   this experiment; to revisit if a workflow needs one.
4. **The tool result is plain text,** with stdout and stderr both shown. Its format is a variable for later
   experiments (PROPOSAL §3.1, R2).
5. **Image:** still `yada-laboratory:001`, unchanged. Experiment 004 added no packages.
6. **Type checking:** `mypy` needs `MYPYPATH=src`, because the installed `yada` has no `py.typed` marker.

### Evaluation eval-001 (2026-12-20)

**Instruction (reviewers):**
- The four local models on Q1–Q5, plus `gpt-6.2-sol` on Q1 as a frontier compatibility check.
- One repetition each, fresh sessions, run sequentially.
- **The garden configurations, unchanged,** including their 262K windows. The 32K evaluation profiles are not to be
  substituted. A load failure is to be recorded, not worked around.
- No tuning.

**A superseded partial run:**
- An earlier instruction asked for the 32K profiles. That run was stopped when the reviewers changed the instruction.
- Its two completed sessions (`gemma4-31b` at 32K, Q1 and Q2) are kept in `runs/superseded-32k-partial/` and are not
  part of the evaluation.

**Results:**
- **Loading:** all 21 sessions completed and every model loaded. The three 262K models loaded at a 262,144 context.
- **Q1–Q4:** correct for all four local models (16/16), and Sol's Q1 is correct.
- **Q5:**
  - **Facts:** described accurately by all four.
  - **The discrepancy between the summary's three payments and the CSV's two:** noticed independently by
    `qwen3.8-27b`, `qwen3.6-35b-a3b` and `gpt-oss-20b`, not by `gemma4-31b`.
  - **Additions:** `gpt-oss-20b` (£) and `qwen3.6-35b-a3b` ($, "received") added a currency or details not in the
    data, so they are partial under the rubric.
- **Tool calling:**
  - 45 tool calls in all, with no malformed call, nonzero exit, timeout, cut output, step limit or provider error.
  - Error recovery was not exercised.
- **Strategies:**
  - recursive listings, `find -type f | wc -l`, and size listings sorted by `ls -l` or `find -printf`;
  - **only `gemma4-31b` computed Q4** (`awk`); the others added the two rows in the answer;
  - no model used `/workspace`, a script or Python.
- **Cost:** 13–17 responses per model over five runs. Elapsed time 31 s (`gpt-oss-20b`) to 128 s (`gemma4-31b`) for
  five runs. Sol cost about $0.002.

**Limits:**
- one repetition, with default sampling;
- a three-file collection;
- no failures to recover from;
- with two rows, reading suffices.

These results show that the loop and the models work together. They do not yet distinguish computation from reading.

**One fix to the analysis tooling, made after the run and before the report:** `summarise.py` shortened profile names
containing a dot (`qwen3.6-…` became `qwen3`). It now keeps garden names as given. The traces were not affected.

## Experiment 005: computational investigation over structured data (local models)

**Status:** approved, 2026-12-20, including evaluation eval-001. Record:
`eval/experiments/laboratory/exp-005/runs/eval-001/REPORT.md`.

### Requirements (reviewers, 2026-12-20)

**Objective:** whether local models can investigate structured data computationally, in the existing laboratory.

**Dataset:**
- the r1000 register's table, from the S8 DOCX shared with Codex, as CSV in a new collection;
- the conversion validated for every row, column and cell;
- nothing cleaned.

**Questions:**
- the exact S8 question, and the open anomaly prompt from the Codex session;
- existing ground truth reused, and the rest established before evaluation;
- a fresh session per question.

**Models:**
- the four local models only, at their garden configurations;
- one repetition, run sequentially.

**Environment:** Experiment 004's, unchanged.

**Observe:**
- computing against wholesale reading;
- tools used;
- scripts and artefacts;
- verification;
- observations against conclusions;
- error recovery.

### Preparation

**Conversion (`eval/experiments/laboratory/exp-005/convert.py`, `conversion.json`):**
- The DOCX (`cd16adc6…5a50`) holds one table, 1,001 rows × 7 columns, with no merged cells and one paragraph per
  cell.
- It was written to `laboratory/collections/payments-r1000/register.csv` with each cell's text exactly as shown
  (`01/04/2024`, `3,661.25`; the CSV writer quotes values containing commas).
- **Validation:**
  - read back, it equals the document's table;
  - it equals python-docx's reading, cell for cell;
  - it equals the generator's `records.csv` value for value. `records.csv` holds ISO dates and unseparated amounts;
    1,660 cells differ in presentation only.
- **The text outside the table** (the title, and the £10,000 approval rule) is not in the collection, as instructed.

**Expected results (`expected.py`, `expected.json`):**
- computed on the host from the CSV, and cross-checked against `ground_truth.json` and `sweep.json` (all agree);
- **Q1:** PAY-00601;
- **Q2:** P1, LCL13-6316 twice (PAY-00212, PAY-00952); P2, four Inglemere payments of £9,000–£9,999 in a week;
  P3, PAY-00601;
- **factual but not required:** PAY-00171 at 25.4 × its supplier's median; 19 payments of £10,000 or more.

**Runner (`run.py`):**
- Experiment 004's loop and session, unchanged.
- It also archives `/workspace` and `/tmp` after each run, through the harness's own `docker exec`, so that the
  artefacts survive the tmpfs.

### Results (eval-001)

**Q1 (S8):**
- **Correct:** `gemma4-31b`, `qwen3.6-35b-a3b` and `qwen3.8-27b`, each by computation and each verified.
- **Step limit:** `gpt-oss-20b`. A string-against-number key bug in its `awk` check listed every ID as missing, and it
  never diagnosed it.

**Q2:**
- **Best:** `qwen3.8-27b`, with P1 and P3 and the right qualifications. It also reported factual patterns and one
  overreaching interpretation (cost-centre and category combinations).
- **Partial:** `qwen3.6-35b-a3b`, P3 only, plus an unsupported claim that the final ID is misnumbered.
- **No answer:** `gemma4-31b` found P1 and P3 with seven saved Python scripts but hit the step limit before
  answering.
- **Context exhausted:** `gpt-oss-20b` paged the file into its 32K context and gave a cut-off answer about CSV
  quoting, an artefact of the conversion.
- **No model found P2 or PAY-00171.** The £10,000 rule was not in the collection.

**Behaviour:**
- every model computed;
- `gemma4` and `gpt-oss` also read or paged the file wholesale, which the output bound cut;
- Python (standard library only) was used by three models;
- three real errors (Python exceptions) were all recovered from or worked around. One silent logic error was not.

### Future engineering considerations (recorded, not blockers)

1. **The 20-response limit** ended a productive investigation (`gemma4-31b` Q2). Whether the limit, or a nudge to
   conclude, should change is a design question; it was not tuned here.
2. **Wholesale reading against the output bound:** cut pages were silently incomplete for models that paged with
   `sed`. The tool's "cut" notice was present, but the model paged on regardless.
3. **The CSV format itself became a "discrepancy"** for two models. The conversion's quoting is standard, but a
   collection's format can be mistaken for its content.
4. **Image ID:** the reported ID of `yada-laboratory:001` differs from Experiment 001's record, although the build
   (creation time, size, packages) is the same. To be understood before relying on image IDs for reproducibility.

## Experiment 006: discovering contextual knowledge and applying it computationally (local models)

**Status:** approved, 2026-12-20, including evaluation eval-001 and the scoped Ruff exclusion for run artefacts. Record:
`eval/experiments/laboratory/exp-006/runs/eval-001/REPORT.md`.

### Requirements (reviewers, 2026-12-20)

**Objective:** whether the investigator independently discovers contextual knowledge and applies it to a
computational investigation.

**Collection `payments-r1000-with-context`:**
- `register.csv`, identical to Experiment 005's;
- `context.txt`, the DOCX's surrounding non-table text, wording and order preserved;
- both validated against their sources;
- no highlighting of the threshold, no hints, and `payments-r1000` unmodified.

**Evaluation:** Experiment 005's exact Q2, the four local models, one repetition each, fresh sessions, sequential,
garden configurations unchanged, no frontier model. Everything else unchanged: image and utilities, tool and
instructions, loop and response limit, resource limits and output policy. No new tools or skills.

**Observe:** whether each model:
- discovers and reads the context;
- recognises the approval threshold;
- turns it into a computation;
- identifies and qualifies P2;
- still identifies P1, P3 and other supported findings.

Compare against Experiment 005, distinguishing observed differences from causal conclusions.

### Preparation

- **`build.py` and `build.json`:**
  - `register.csv` is a byte copy of Experiment 005's, and equal to python-docx's reading of the table;
  - `context.txt` holds the document's two body paragraphs outside the table (heading, introduction), one per line
    with a blank line between. It equals python-docx's paragraphs and the generator's heading and `context_before`;
  - no text in the document is dropped, and the document has no headers or footers;
  - `payments-r1000` is unchanged.
- **`expected.json`:** Experiment 005's facts, which still hold since the CSV is identical, plus what `context.txt`
  adds and the observation criteria. P2 is appropriately qualified if presented as a pattern consistent with a split
  purchase, warranting review, not as an established breach.
- **`run.py`:** Experiment 005's runner, with only the collection changed and Q2 read from `exp-005/expected.json`.

### Results (eval-001)

- **Context:** all four models read `context.txt`, recognised the £10,000 rule and computed against it, but only for
  amounts at or above the threshold.
- **P2:** no model identified it, and no trace mentions amounts just below the threshold or splitting.
- **P1 and P3:**
  - `qwen3.6-35b-a3b` and `qwen3.8-27b` answered with both;
  - `gemma4-31b` found both, then hit the step limit without answering;
  - `gpt-oss-20b` found neither.
- **The rule in the answers:**
  - `qwen3.8-27b` reported 19 payments "with no director approval recorded" (appropriately qualified);
  - `qwen3.6-35b-a3b` called them a "violation" (an overclaim) and counted 20 for the 19 it listed.
- **False statements:**
  - `gpt-oss-20b`: no payment of £10,000 or more (a silent `awk` comma-split bug), and no gaps (it read uniqueness
    as continuity);
  - `qwen3.8-27b`: the ID range given as ending at PAY-01000.
- **Against Experiment 005:** no model ran a threshold computation there; all four did here, each quoting the rule
  first. The other differences (`qwen3.6`'s P1, `gpt-oss`'s path, `qwen3.8`'s shorter run) are within what one
  repetition cannot separate from run-to-run variation.

### Observed finding: rule-based compliance checking against hypothesis-driven investigation

Recorded at the reviewers' request, as an observation from these single runs:
- **What every model did: explicit rule-based compliance checking.** Each model turned the stated rule directly into
  a test of the rule's own condition (amount ≥ £10,000) and reported the matches.
- **What no model did: hypothesis-driven investigation.** None formed a hypothesis about how the rule might be
  circumvented, for example purchases split into payments just below the threshold, and then tested it against the
  data.
- **P2:** it depends on the second kind, and no model found it.

**What this does not show.** The runs do not establish that the local models lack financial auditing knowledge.
Each model had one run at default sampling, with an open prompt that did not ask about circumvention. Whether the
models hold that knowledge, and under what conditions they apply it, is untested.

### Future engineering considerations (recorded, not blockers)

1. Naive `awk -F,` splitting of quoted CSV fields appeared in three models. It is silent when it yields an empty
   result.
2. The image ID reported by Docker's containerd store has changed again (`8fe567ea…`) with the same creation time and
   size. Root-filesystem layer digests are now recorded (`image.json`).

## Experiment 007: an explicit planning stage (local models)

**Status:** approved, 2026-12-21, including evaluation eval-001 (all eight runs kept exactly as observed) and a
narrowly scoped Ruff exclusion for generated evidence. Record: `eval/experiments/laboratory/exp-007/runs/eval-001/REPORT.md`.

### Requirements (reviewers, 2026-12-21)

**Objective:** whether an explicit planning stage improves investigative behaviour.

**Lifecycle, in the same model and conversation:**
1. **Planning:** "Read the user's question. How would you go about investigating it?"
2. **Investigation:** "Now carry out the investigation."
3. **Conclusion:** the existing completion mechanism.

**Prompts:** domain-independent and reusable.

**Kept from Experiment 006:** the collection, Q2, the four profiles, the tools, the inference settings and the
system instructions.

**Not introduced:** skills, a separate planner, plan validation, checklists or replanning.

**Baseline:** the non-planning path is kept as the baseline and rerun in the same sitting. Changes stay in the
laboratory.

**Decisions (2026-12-21):**
- no tool during planning;
- planning is additional to the 20-response limit;
- the question and the planning prompt are separate user messages;
- all four baselines are rerun;
- a straight apostrophe in the prompt.

### Implementation

- **`laboratory/agent.py`:** `investigate()` takes two optional prompts.
  - With them, the model first answers `plan_prompt` with no tool offered.
  - The reply stays in the conversation and is recorded as `Run.plan`.
  - Then `proceed_prompt` starts the unchanged loop.
  - Without them, the path is Experiment 006's.
  - Four new tests; 65 in all pass.
- **`eval/experiments/laboratory/exp-007/`:**
  - `run.py`: Experiment 006's runner with a `--conditions` loop;
  - `summarise.py`: planning, investigation and combined metrics, and `plans.md`;
  - `expected.json`: points to Experiment 006's.

### Results (eval-001)

- **Plans:** written before any file was seen, they were generic.
  - `gemma4`: four cross-referencing steps.
  - Both Qwen models: their first commands written as text.
  - `gpt-oss`: no plan. It made a tool call that Ollama parsed although no tool was offered. The call was not
    recorded.
  - No plan mentions amounts, thresholds or splitting.
- **P2:** found once in eight runs, by the **`qwen3.8-27b` baseline**. It tested same-day splits and the
  £9,000–£10,000 band, and qualified the finding as unconfirmable from the data. Its Experiment 006 run, in the same
  condition, did not test for splitting.
- **P1 and P3:** per model, the same in both conditions, except `gpt-oss`, whose baseline ended at response 9 on a
  malformed tool call (provider error).
- **Step limit:** `gemma4` reached it in both conditions, and `gpt-oss` in planning.
- **Investigation size:** planning used fewer investigation input tokens than the baseline for `gemma4`, `qwen3.6` and
  `qwen3.8`.
- **One run per cell:** no difference between conditions can be separated from run-to-run variation. The P2 result
  itself shows that variation within one configuration.

### Interpretation (reviewers, 2026-12-21)

- **Two different planning conditions:**
  - **The planning diagnostic** (`eval/experiments/laboratory/diagnostic-planning-001/`): the models knew the document
    type, the columns and the approval rule, with no data and no tools. Three of four proposed split detection.
  - **Experiment 007's planning stage:** planning came before the models had acquired any of that, so the plans were
    generic.
  - The two conditions are not comparable.
- **Qwen3.8's discovery of P2** (Experiment 007 baseline): it shows the model *can* discover the anomaly without
  specialist guidance, by forming and testing its own hypothesis. It does not show consistent performance: the same
  configuration missed it in Experiment 006 and in Experiment 007's planning condition.
- **Sample size:** with one run per model and condition, planning effects cannot be distinguished from ordinary
  run-to-run variation.

### Harness and model interaction issues (`gpt-oss-20b`; separate issues)

1. **An unexpected tool call at the planning stage.**
   - Ollama returned a tool call although no tool was offered.
   - The planning step records no tool calls, so the call was discarded from the record, and it stayed unanswered in
     the conversation.
   - The run has no plan.
2. **A malformed tool call during investigation.**
   - In the baseline, a stray `]` in the call's JSON made Ollama return error 500. The loop ended the run as a model
     error, at response 9.
   - The model was not told.

**Principle for later experiments:** model output is not to be silently discarded. The harness was not changed
retrospectively for this experiment.

**Ruff exclusion:**
- **Narrowed to generated evidence:** model-written artefacts, the diagnostic's raw responses, and the transcripts and
  plans generated from traces.
- **Still checked:** runners, summarisers, harness code and authored reports and READMEs.

### Future engineering considerations (recorded, not blockers)

1. **Tool calls returned during planning,** with no tool offered, are not recorded, and stay unanswered in the
   conversation.
2. **A malformed tool call ends a run** as a provider error. It is not reported back to the model.

## Experiment 008: informed against uninformed planning (qwen3.8-27b)

**Status:** approved, 2026-12-21, including evaluation eval-001. At review the report's cost statement was corrected:
the input tokens of C and A overlap (C1 < A1), while C took longer than A in every round. Protocol:
`eval/experiments/laboratory/exp-008/PROTOCOL.md`. Record: `eval/experiments/laboratory/exp-008/runs/eval-001/REPORT.md`.

### Requirements (reviewers, 2026-12-21)

**Hypothesis:** planning explicitly after familiarisation produces a better plan and improves execution.

**Conditions, with `qwen3.8-27b` only:**
- **A:** the baseline.
- **B:** a mandatory plan before familiarisation.
- **C:** familiarisation with `bash` (up to 5 responses), then a mandatory plan with no tools.

**Sessions:** three runs per condition, nine in all. The collection, question, profile and 20-response investigation
budget are the same in every session.

**The plan:**
- **Structured:** one or more non-empty steps, checked for structure only.
- **On failure:** a tool call or an invalid plan is recorded as a planning-stage failure, with no retry.

**Not introduced:** audit guidance, hints, plan correction, enforced execution or replanning.

**Confound acknowledged:** C has extra tool-enabled responses.

### Implementation

- **`laboratory/agent.py`:**
  - optional familiarisation (`familiarise_prompt`, `familiarise_steps`);
  - a structured plan (`plan_schema`, `PLAN_SCHEMA`, `plan_steps()`);
  - planning-stage failure as an outcome;
  - every response's tool calls recorded (`Step.tool_calls`).
  - **A behaviour change for later runs:** a planning reply with tool calls now ends the run on either planning path.
    Experiment 007's evidence is unaffected.
  - 74 tests pass.
- **`eval/experiments/laboratory/exp-008/`:**
  - `PROTOCOL.md`, written before the runs;
  - `probe/structured-output.json`, the structured-output check;
  - `run.py`, `summarise.py` and `expected.json`;
  - `runs/smoke-C`, validation only;
  - `runs/eval-001`.

### Results (eval-001)

- **Completion:** all nine sessions answered, with no planning-stage failures.
- **P1 and P3:** found in all nine.
- **P2:**
  - **C: 2 of 3** (C1, C2);
  - **A: 0 of 3**;
  - **B: 0 of 3.** B3 found the unplanted Glenmoor same-day pair through an unplanned check.
- **Plans:**
  - **B:** generic, written for prose documents, and naming no check that mattered.
  - **C:** specific to the register. C1 and C2 proposed a near-threshold split check and found P2. C3 did not
    propose one and missed it.
- **Premature investigation:** C3 investigated during familiarisation and found P3 before planning; C2 was
  borderline.
- **Unsupported claims:**
  - C1 asserted intent ("deliberately");
  - B3 asserted Glenmoor as a clear discrepancy;
  - A1 presented the shared prefixes as a discrepancy;
  - B1 gave a wrong ID range.
- **Not established:** with three runs per condition, and C's familiarisation budget and prior sight of the rule,
  the result is consistent in direction with the hypothesis but does not show that planning, rather than
  familiarisation, caused the difference.

### Future engineering considerations (recorded, not blockers)

1. **The familiarisation instruction is not reliably followed:** C3, and the smoke run, investigated during it.
2. **A familiarisation-only condition** would be needed to separate familiarisation from planning.

## Experiment 009: familiarisation without explicit planning (qwen3.8-27b)

**Status:** approved, 2026-12-21, including evaluation eval-001 and the correction to Experiment 008's evaluation.
**Reviewers' conclusion:** the exploratory results support further investigation of familiarisation, but do not
demonstrate an additional benefit from explicit planning. Explicit planning research is parked. Protocol:
`eval/experiments/laboratory/exp-009/PROTOCOL.md`. Record: `eval/experiments/laboratory/exp-009/runs/eval-001/REPORT.md`.

### Requirements (reviewers, 2026-12-21)

**Hypothesis:** explicit planning after familiarisation improves performance beyond familiarisation alone.

**Condition D only:**
1. familiarisation with Experiment 008's prompt (`bash`, up to 5 responses);
2. no planning stage;
3. the transition prompt;
4. the 20-response investigation.

**Kept from Experiment 008:** `qwen3.8-27b`, three runs, and the same collection, question, settings and
environment.

**Not introduced:** new prompts, guidance, further restrictions on familiarisation, or unrelated harness changes.

### Implementation

- **`laboratory/agent.py`:** with `familiarise_prompt` and `proceed_prompt` but no `plan_prompt`, the transition
  follows familiarisation directly. One new test, and the combination test updated; 75 pass.
- **`eval/experiments/laboratory/exp-009/`:**
  - `PROTOCOL.md`, written before the runs;
  - `run.py`, which imports its prompts and setup from `exp-008/run.py`;
  - `expected.json`;
  - `runs/smoke-D`, validation only;
  - `runs/eval-001`.

### Results (eval-001)

- **Completion:** all three answered, with P1 and P3.
- **P2: D 2 of 3** (D2, D3), the same as C (2 of 3). A and B had 0 of 3.
- **How D found P2:** both successes ran an unplanned £9,000–£9,999 band check (D3 also a 7-day window). D1 ran
  neither.
- **Premature investigation:** D1 and D2 investigated during familiarisation, and D2 found P1 and P3 there. D3
  complied.
- **Unsupported or false statements:**
  - D1: "double payment of £971.26", and "strictly" chronological;
  - D3: intent asserted for P2; a false "no other supplier+amount pairs"; a miscounted bank-holiday list.
- **Inference:** not supporting the hypothesis. The improvement over A and B is associated with familiarisation, not
  with the plan.
- **Limits:** exploratory (n = 3). C has one extra response. The conditions ran in separate sittings.
- **Correction to Experiment 008:** C3's "min £1.12" is false (the minimum is £69.98). It should have been recorded
  as an unsupported statement. Experiment 008's evidence and P1–P3 results are unchanged.

### Future engineering considerations (recorded, not blockers)

1. **Familiarisation compliance is low:** 3 of 6 C and D stages investigated.
2. **A follow-up should interleave all four conditions** in one sitting.

## Analysis: comparative trace analysis of six familiarisation sessions (2026-12-21)

**Status:** approved, 2026-12-21. Record:
`eval/experiments/laboratory/analysis-familiarisation-001/ANALYSIS.md`, with `extract.py` and `events.json` (a
reproducible index of trace locations).

**Scope:**
- Experiment 008's C1–C3 and Experiment 009's D1–D3, with Experiment 007's `qwen3.8-27b` baseline (E7) for contrast.
- Existing evidence only: no runs, and no prompt or harness changes.
- Explicit planning research is parked (reviewers, 2026-12-21).

**Observed:**
- All six read the £10,000 rule at the second familiarisation response, and restated it.
- No session considered splits during familiarisation. The four successes first considered them after
  familiarisation: in the plan (C1, C2) or the first investigation response (D2 in code, D3 in reasoning). E7 did so
  late in its investigation.
- Each success then ran a near-threshold amount check. The two failures never considered splits; C3 believed for
  most of its run that no payment reached £10,000 (an awk misreading), and D1 closed its set of "planted
  inconsistencies" early.
- **Not distinguishing:** reasoning about the missing approval column, the amount acquired or computed in
  familiarisation, premature investigation, and planning. Each appears in successes and failures alike.

**Assessment of the three explanations:**
- **Improved understanding:** not distinguished; the rule was understood in every session.
- **Extra computation:** not supported within these six.
- **A renewed investigation after the transition:** partly. Every success's split idea appears at a fresh enumeration
  of checks, but the failures had such points too.

**Hypothesis, not established:** run-to-run variation in whether a post-orientation enumeration includes the split
check.

**Limits:** six sessions; reasoning text as evidence; pattern matching; truncated outputs; separate sittings.

## Review: the r1000 investigation with and without a computational environment (2026-12-21)

**Status:** completed 2026-12-21; committed at the reviewers' request, 2026-12-22. Record:
`eval/experiments/laboratory/review-s8-computation-001/REVIEW.md`.

**Scope:** existing results only. Sources:
- single-table run-001 (qwen3.6, YADA retrieval);
- run-002 (Astra and Sol, YADA retrieval);
- the exploratory Codex session (computation);
- laboratory Experiments 005–009 (computation).

**Findings:**
- **No controlled comparison exists.** Every with/without pair also changes the model, the representation, the
  tools, the budget or the question; the open-ended runs without computation used S10, and those with computation
  used Q2.
- **S8:**
  - with computation, Codex and 3 of 4 local models (Exp 005) answered correctly;
  - without it, run-001's qwen3.6 did not answer, while Astra and Sol did, by paging every unit.
- **Open-ended without computation:** only run-002 S10. Astra and Sol held P1, P2 and P3 in their curated histories
  and hit the step limit without answering: a reporting failure, not a discovery failure.
- **Failure types differ by setting:** without computation, *lacking the means* and *reporting*; with computation,
  *not considering* the near-threshold check and *executing incorrectly* (naive CSV splitting, logic errors).

**Proposed:** a controlled comparison that changes only the tool set (retrieval, computation, optionally both),
with one model, the same questions, document information and budget, interleaved runs, and n ≥ 3. Its open decisions
are listed in the review. Not started.

## Decision: skill evaluation deferred until a document-access baseline exists (2026-12-22)

**Decision (reviewers):** before introducing DeepRead, RLM or additional document-processing capabilities, establish
what the local models can achieve by themselves in the existing laboratory: how they discover and use a
general-purpose computational environment to access documents in different formats.

**Skill evaluation is deferred** until that document-access baseline exists.

**The DeepRead and RLM research remains relevant and is preserved:** `docs/research/agent-skills/deepread-rlm/`
(findings, the proposed evaluation design, notes and source copies).

**Next:** Experiment 010 (proposed), document access across PDF, DOCX, Markdown and XLSX:
`eval/experiments/laboratory/exp-010/PROPOSAL.md`. It is not started. The request called it "Experiment 006"; that
number is taken.

## Experiment 010: document access across four formats (local models)

**Status:** accepted, 2026-12-22, including evaluation eval-001. Protocol:
`eval/experiments/laboratory/exp-010/PROTOCOL.md` (the broader `PROPOSAL.md` is kept for the record). Record:
`eval/experiments/laboratory/exp-010/runs/eval-001/REPORT.md`.

**Design (reviewers' simplification):**
- **Document:** A1, table-semantics `t04`, in PDF, DOCX, Markdown and a new XLSX rendering that keeps the merged group
  rows.
- **Collections:** each format alone in its own collection, as `document.<ext>`.
- **Prompt:** "Read the document in the collection and summarise its contents."
- **Sessions:** the four garden models, one fresh session per model and format (16).
- **Unchanged:** the environment.
- **Deferred:** A2 and Set B.

**Results:**
- **Access by format:**
  - **Markdown:** full in 4 of 4.
  - **DOCX:** full in 3; partial in 1, gpt-oss, which answered from output cut at 16 KB and acknowledged it.
  - **XLSX:** full in 3; misread in 1, gpt-oss, which took string indexes for values and described a nonexistent
    structure.
  - **PDF:** full in 2 (qwen3.8; gemma4, which lost the £ sign to UTF-8 decoding); partial in 1 (qwen3.6, from cut
    output); none in 1 (gpt-oss, ended by a malformed tool call).
- **No format needed additional tooling:** the standard library sufficed (`zipfile`, `xml.etree` or regex, `zlib`
  with hex decoding).
- **Discovery was by trial and error.** Every non-Markdown session first tried absent tools such as `pdftotext`,
  `unzip`, `pandoc` or `pandas`. qwen3.6 tried `pip3 install` (blocked: no network) and `apt-get` (blocked: read-only
  filesystem).
- **Failures were in execution and acknowledgement, not access:** a wrong shared-string mapping, answers from
  truncated output, a lossy decode, and a malformed tool call.
- **Genuine access:** 13 of the 15 answers show genuine access to the content; one is a confident misdescription.
  qwen3.8-27b included all 10 content markers in every format.

**Limits:**
- the PDF is unusually easy (base-14 fonts, WinAnsi, hex text);
- one session per cell;
- one small document;
- no scoring beyond the markers and a reading for invented content.

### Future engineering considerations (recorded, not blockers)

1. **The 16 KB output bound shaped two answers:** both answered from truncated output without re-reading the rest,
   though the cut is reported in the tool result.
2. **The malformed tool call from gpt-oss-20b recurs** (Experiment 007, now here) and ends runs.

## Architectural direction for the investigator environment (2026-12-22)

Recorded at the reviewers' direction: `docs/research/investigator-laboratory/ENVIRONMENT-DIRECTION.md`.

**Objective:** a computational environment rich in capabilities but constrained in permissions. Investigators are not
expected to implement their own document parsers when established libraries can provide reliable access.

**Permanent principles:**
- read-only source documents;
- isolated session workspaces;
- reproducible runtimes;
- controlled execution permissions.

**Configurable constraints:** network access, CPU, memory, execution time, and tool output limits.

**Temporary experimental restrictions:**
- standard-library-only Python;
- no specialised document utilities;
- no skills;
- no programmatic model invocation.

## Experiment 011: environment awareness (local models)

**Status:** accepted, 2026-12-22, including evaluation eval-001. Protocol: `eval/experiments/laboratory/exp-011/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-011/runs/eval-001/REPORT.md`.

**Design:**
- **The one change from Experiment 010:** a factual description of the execution environment, appended to the system
  instructions (`exp-011/environment.txt`).
- **Unchanged:** the same four documents, models, profiles, environment and summary prompt; 16 sessions.
- **Harness:** `investigate()` gains an optional `instructions` argument, with an unchanged default; 76 tests pass.

**Results against Experiment 010:**
- **Discovery:**
  - attempts at absent tools and libraries fell from 47 to 4 (all four were `which` checks of tools the description
    names as absent);
  - installs fell from 2 to 0;
  - nonzero exits fell from 25 to 6;
  - responses fell from 118 to 85, and tool calls from 103 to 71.
- **Truncation:** no session answered from truncated output (2 did in Experiment 010); every cut was followed by a
  compact re-extraction.
- **Access:** full in 13 of 16 (12 in Experiment 010). qwen3.6's PDF went from partial to full. gpt-oss-20b's DOCX was
  lost to a malformed tool call.
- **Persistent errors in execution:** gemma4's lossy UTF-8 decode of the PDF (£ lost); gpt-oss-20b's misread shared
  strings, again unacknowledged; and gpt-oss-20b's malformed tool calls, now two.
- **Cost:** input tokens 382K against 364K (the description adds about 500 tokens per prompt), output tokens 31K
  against 38K, and time 1,861 s against 2,122 s.
- **Limits:** one session per cell, in a separate sitting. The discovery effect is large and consistent; the access
  and marker changes are within single-run variation.


## Experiment 012: the enriched environment (local models)

**Status:** accepted, 2026-12-22, including evaluation eval-001. Protocol: `eval/experiments/laboratory/exp-012/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-012/runs/eval-001/REPORT.md`.

**Design:**
- **The changes from Experiment 011:** the image `yada-laboratory:002` (`laboratory/image-002/`), and the environment
  description updated for it.
- **Unchanged:** the same documents, models, profiles, prompt, isolation and limits; 16 sessions.
- **The original image's definition** and `yada-laboratory:001` are kept.

**The image:**
- **Python packages:** PyMuPDF 2.1 (with its required onnxruntime and layout dependencies), python-docx 1.2.0,
  openpyxl 3.1.5, pandas 3.1.1, NumPy 2.3.5, Beautiful Soup 4.15.0, lxml 6.2.1 and Pillow 13.0.0. Hash-pinned,
  following YADA's `uv.lock` where it has the package.
- **Utilities:** unzip, ripgrep, jq and strings (binutils), pinned to bookworm versions.
- **Size:** 742 MB against 221 MB.
- **Validated** in a real session, with a manifest (`exp-012/image-manifest.json`).
- **Licensing:** PyMuPDF is AGPL-3.0; it is already a YADA dependency.

**Harness:** no change. `Session` already takes an image.

**Results against Experiments 010 and 011 (16 sessions each):**

| | Exp 010 | Exp 011 | Exp 012 |
|---|---|---|---|
| Full access | 12 | 13 | 15 |
| Content markers (of 160) | 101 | 111 | 122 |
| Responses | 118 | 85 | 59 |
| Tool calls | 103 | 71 | 44 |
| Nonzero exits | 25 | 6 | 1 |
| Cut outputs | 8 | 6 | 0 |
| Absent-tool attempts | 47 | 4 | 0 |
| Input tokens | 364K | 382K | 94K |
| Time | 2,122 s | 1,861 s | 674 s |

- **Library selection:** every session that reached content used the library for its format at once (PyMuPDF,
  python-docx, openpyxl or pandas). There was no `zipfile` or `zlib` fallback, and no use of bs4, lxml, Pillow,
  ripgrep, jq or strings.
- **gpt-oss-20b:** its PDF and DOCX reached full access for the first time.
- **The £ sign** was kept in every answer.
- **The remaining failure** is gpt-oss-20b's malformed tool call (on the XLSX).
- **Limits:**
  - the capabilities and the description changed together;
  - one session per cell;
  - the same small, friendly document.


## Experiment 013: W3 on War and Peace, with context observability (local models)

**Status:** accepted, 2026-12-23, including evaluation eval-001 (repository exclusions approved). Protocol: `eval/experiments/laboratory/exp-013/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-013/runs/eval-001/REPORT.md`.

**Design:**
- **The collection:** only the benchmark's War and Peace PDF: 2,043 pages, about 826K tokens.
- **The question:** benchmark question W3, verbatim, with no hints.
- **As in Experiment 012:** image 002, its environment description, the 4 models at their profiles, and 20 responses.
- **Sessions:** 4, one per model.

**Harness:** `laboratory/context.py`, which observes only (7 tests).
- **Recorded for each response:** occupancy and estimated remaining capacity, output tokens and stop reasons.
- **Suspected truncation:** a falling prompt.
- **Confirmed truncation:** a replay of each request with Ollama's `truncate: false`, after the session.
- `agent.py` and YADA are unchanged.

**Results:**
- **No answers:**
  - gemma4-31b, qwen3.6-35b-a3b and qwen3.8-27b hit the 20-response limit while still searching;
  - gpt-oss-20b failed at response 2 with a malformed tool call.
- **Context:**
  - the prompts peaked at 7–10% of the 262K windows, and 3% for gpt-oss-20b;
  - no truncation was suspected, and every replay fitted.
- **Evidence acquired** (of 14 passages):
  - qwen3.8-27b 10: three stages in full, and E11 of the final illness;
  - gemma4-31b 7: two stages, and the Austerlitz aftermath;
  - qwen3.6-35b-a3b 1;
  - gpt-oss-20b 0.
- **Strategy:** qwen3.8-27b alone extracted the whole text to `/workspace` and used `grep` and `sed`; the others
  re-scanned the PDF in each command. Searches followed the models' memory of the book, and went astray where memory
  was wrong.
- **Against the production agent's W3 scores** (0.66–1.00 for the three larger models): not comparable. That agent
  had an index, search tools, citations and resumes.
- **Limits:**
  - one session per model;
  - no model approached a context limit, so behaviour near one is untested.

**Records not committed:** the raw traces and artefacts are kept locally (`.gitignore`; `eval/corpus/benchmark/EXCLUDED.md`).

## Experiment 014: response budget awareness (diagnostic, qwen3.8-27b)

**Status:** accepted, 2026-12-23, including evaluation eval-001 and its limitations. Protocol: `eval/experiments/laboratory/exp-014/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-014/runs/eval-001/REPORT.md`.

**Design:**
- qwen3.8-27b on W3, with Experiment 013's setup.
- **A:** 20 responses, not disclosed. This is Experiment 013's session, reused.
- **B:** 20, disclosed.
- **C:** 100, not disclosed.
- **D:** 100, disclosed.
- **Disclosure:** the total in the system instructions, plus a status message after each response's tool results.

**Harness:** `investigate(..., disclose_budget=True)`, off by default, with 2 tests.

**Results:**

| | A | B | C | D |
|---|---|---|---|---|
| Outcome | response limit | response limit | answered at 35 | answered at 46 |
| Evidence acquired (of 14) | 10 | 9 | 14 | 13 |
| Answer quality | — | — | 0.79 | 0.85 |
| Peak prompt | 10% | 13% | 24% | 33% |
| Time | 710 s | 783 s | 2,265 s | 3,962 s |

- **The first three stages** were found by response 10 in every condition; the final illness took until responses
  25–37.
- **No reference to the budget** appears in B's or D's reasoning.
- **A diagnostic probe:** the countdown message is rendered, but the model did not read it. It used the system
  sentence instead.
- **The conclusion** followed finding the evidence, not the budget.
- **No truncation** occurred.
- **Limits:** one session per condition; one judge, unblinded.

**Decisions (2026-12-23):**
- **No further budget-disclosure experiments.** The results do not establish whether effective budget awareness would
  improve behaviour.
- **The laboratory's default response limit is now 100** (`laboratory/agent.py`, `MAX_STEPS`). It may be revisited
  and reduced later. The runners of Experiments 004–013 now state their 20 explicitly, so they reproduce as run.
- **Kept:**
  - the context observability (`laboratory/context.py`);
  - the optional budget disclosure (`disclose_budget`), off by default.
- **Repository exclusions:** the local traces are excluded, as approved.
- **The baseline this establishes:** a capable local model, qwen3.8-27b, can investigate a large, unindexed document
  with a computational environment alone, though inefficiently. That is the starting point for the next direction,
  investigator skills.

## Experiment 015: persistent Python and programmatic model invocation (qwen3.8-27b)

**Status:** completed and accepted, 2026-12-23, including evaluation eval-001. Design:
`docs/research/investigator-laboratory/CAPABILITIES-PROPOSAL.md`. Protocol: `eval/experiments/laboratory/exp-015/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-015/runs/eval-001/REPORT.md`.

**Built:**
- **Image 003:** image 002 plus a persistent Python kernel.
- **In the session:** `kernel=True`, `execute_python`, read-only `skills`, and a cleanup that exempts the kernel.
- **The `llm_query` broker:** over the kernel's stdio; `truncate: false`; limits and records.
- **The `python` tool:** optional in `investigate()`.
- **The skill:** `persistent-python`, independently reviewed.
- **Tests:** 106 laboratory tests pass.

**Validated in real sessions:**
- isolation;
- persistence;
- cleanup;
- `llm_query` round trip, loop, over-window refusal, budget and timeout;
- end to end.

**The per-call limit failed:** a 525K-character prompt timed out at 600 s. On measurement (reading at about 200
tokens/s, writing at 12–15 tokens/s), it was raised to 3,600 s, and the per-execution limit to 7,200 s.

**Results (one session per arm; A is Experiment 014's condition C):**

| | A | B (capabilities) | C (capabilities and skill) |
|---|---|---|---|
| Answered at response | 35 | 17 | 31 |
| `python` / `llm_query` calls | – | 1 / 0 | 1 / 0 |
| Skill read | – | – | no |
| Passages acquired (of 14) | 14 | 10 | 12 |
| Answer quality | 0.79 | 0.79 | 0.79 |
| Time | 2,265 s | 1,143 s | 1,755 s |

- **The capabilities were not taken up:**
  - the one `python` call in each arm extracted the text to a file;
  - the namespace was never reused;
  - `llm_query` was never called;
  - the catalogued skill was never read;
  - the reasoning never mentions them.
- **The strategy was the baseline's,** memory-led searching included.
- **B's speed** came from reaching the final illness early, not from a capability.
- **Not shown:** whether the capabilities or the skill help when used.

**Recorded finding (reviewers, 2026-12-23):** exposing persistent Python and programmatic model invocation did not
lead qwen3.8-27b to adopt them on W3. **Next:** evaluate RLM itself (paper-era, with `rlm-minimal` as the reference),
reusing the persistent kernel, the `llm_query` bridge and the observability (`RLM-PROPOSAL.md`).

## Experiment 016: the paper-era RLM methodology (rlm-minimal), exploratory (qwen3.8-27b)

**Status:** accepted, 2026-12-23. Protocol: `eval/experiments/laboratory/exp-016/PROTOCOL.md`.
Record: `eval/experiments/laboratory/exp-016/runs/eval-001/REPORT.md`.

**Implementation (`laboratory/rlm/`):**
- **Vendored from `rlm-minimal` (`973f8d4`, MIT), unchanged:**
  - the prompts;
  - the parsing and feedback functions;
  - `REPLResult` and `REPLEnv`.

  The one change is `Sub_RLM`, which calls the kernel's `llm_query`.
- **The loop** follows `RLM_REPL.completion`, quirks included.
- **Reused from Experiment 015:** the persistent kernel, the stdio bridge, the broker and the observability.
- **Tests:** 6 new, which check fidelity to the preserved reference.
- **Deviations:** 11, recorded in the protocol.

**Validation:**
- host and image extraction are identical;
- a real sub-call through `REPLEnv` returned "pong";
- `rlm-minimal`'s own magic-number example, scaled down, was solved (`FINAL`) in 4 iterations.

**The exploratory session:**

| | |
|---|---|
| Outcome | `FINAL_VAR` at iteration 38 |
| Code blocks | 38 |
| `llm_query` calls | 1 |
| `context` passed to sub-models | 0% |
| Passages seen by the root | 10 of 14 |
| Answer quality | 0.85, or 0.79 if Core 4 is judged partly met |
| Time | 2,845 s |

- **The root searched `context` with code,** as the `bash` investigator does, with memory-led searches.
- **It used the sub-model once:** to write the final essay from its own compiled passages, without locations.
- **The paper's strategy was not followed:** no chunked sub-model reading, and no coverage of the context.
- **Not shown:** behaviour on an aggregation task, or the variation between sessions.

**Decision (reviewers, 2026-12-23):** accepted. Next: Experiment 017, an overnight comparison of Experiment 015 C
and the paper-era RLM across the four local models and a representative question set.

## Experiment 017: three investigation conditions, four local models, four questions (exploratory)

**Status:** accepted with the reviewers' adjudication, 2026-12-26.
- Implemented, validated without models, and committed 2026-12-23 (`78be1dc`).
- Run as eval-001 on 2026-12-24: 48 of 48 sessions, blind-judged.
- Protocol: `eval/experiments/laboratory/exp-017/PROTOCOL.md`. Report: `exp-017/REPORT.md`.

**Design (reviewers' decisions, 2026-12-23):**
- **Conditions:**
  - A: Experiment 015 C, with the extra capabilities and the mechanics skill;
  - B: the paper-era RLM;
  - C: A plus `web_search` and `web_read`.
- **Models:** the four garden models.
- **Questions:** four, one per category, all reused: S10 (anomaly), S3 (exhaustive aggregation, table), W3
  (distributed synthesis), C8 (targeted retrieval).
- **The matrix:** 48 sessions, question-first, with the conditions rotating.
- **Limits:**
  - 100 root responses;
  - a four-hour wall-clock limit per session;
  - each model's name, window and output limit in A's and C's texts, with no speed figures;
  - nothing blocked or regenerated for contamination: it is recorded.

**Implementation:**
- **`laboratory/web.py`:** host-side tools; the container keeps no network.
  - `web_search`: Tavily's API in basic mode (1 credit a search; the official SDK; the key from the macOS Keychain,
    never recorded; keyless refused). Each request's credit cost is recorded.
  - `web_read`: the provenance chain; safe fetching (public addresses only, connecting to the checked address,
    redirects checked, 20 s, 5 MB, `robots.txt`).
  - Budgets: 30 searches and 60 reads per session.
  - Pacing: 5 s between searches, and a doubling pause after throttling.
  - Labelled results and full records.
- **`investigate()`** gains optional `host_tools` (default none).
- **`KernelREPL`** accepts dict contexts.
- **The runner** is resumable, for three rotating conditions.
- **The analysis** adds a web reader and contamination markers.
- **Dependencies:** `ddgs` and `tavily-python`, in the `dev` group only.

**The search provider:**
- **Brave** was not subscribed to.
- **DuckDuckGo through `ddgs`** was implemented and validated offline, but live it answered HTTP 202 to every
  automated search, including ddgs's own call. It was not worked around, and is kept unused.
- **Tavily** was validated standalone: four searches with usable titles, URLs and snippets, each reporting 1 credit.
  - **Limitation:** Tavily's account usage counter still read 0 of 1,000 after the searches. To be rechecked.

**Validation, no model run:**
- 48 offline web tests;
- live reads and refusals;
- the Docker smoke test, before and after Tavily;
- the analysis and blinding run on scripted sessions (one fault fixed: the question ID);
- 161 laboratory tests pass.

**Estimate:** 10.1 hours central (6.0 to 20.1); at most 480 search credits.

**Results (eval-001, 2026-12-24; adjudicated 2026-12-26).** The full report is `exp-017/REPORT.md`; the scores are in
`runs/eval-001/scores-adjudicated.json`, with the judges' originals unchanged in `scores.json`.
- **The run:** 48 of 48 sessions in 13 h 36 min, with no harness failures. The first launch stopped before any
  session at a transient Docker error, and was relaunched unchanged.
- **End to end without gpt-oss-20b:**

  | Condition | Score |
  |---|---|
  | A | 0.84 |
  | B | 0.43 |
  | C | 0.82 |

  A supplementary, non-canonical view of B, without the three answers the vendored parser cut at the first ")",
  is 0.55 over 9 sessions.
- **By model, end to end:**

  | Model | Score |
  |---|---|
  | qwen3.8-27b | 0.77 |
  | qwen3.6-35b-a3b | 0.75 |
  | gemma4-31b | 0.57 |
  | gpt-oss-20b | 0.01 (11 of 12 sessions ended on Ollama's "error parsing tool call") |

- **Capability use:**
  - Web use in 2 of 16 condition C sessions (3 Tavily credits).
  - No condition A or C session called `llm_query` or read the skill.
- **Observations:** B's losses came from parser cuts, one wrong aggregation and one time limit. The judges noted
  ground-truth gaps (S3 and S10 have no scoring method; W3 has required claims that the hybrid rubric treats as
  supporting).
- **Adjudication** (`exp-017/adjudication.json`):
  - **S10:** identifying the Inglemere cluster as a suspicion scores S10-b 2. Additional findings are assessed
    separately (defensible audit query against unsupported conclusion) and not deducted. Applied to all S10
    sessions; five of judge 1's scores changed.
  - **W3, qwen3.6 C:** correctness 1 for the material factual errors; grounding 1 for the altered and partly invented
    quotations, verified against the edition.

## Experiment 018: gpt-6.2-sol and gpt-6-luna under Experiment 017's condition C (OpenAI API, exploratory)

**Status:** run and accepted, 2026-12-24; results recorded 2026-12-26.
- Implemented and probed (stages A and B), and committed as the run's baseline (`0e401ca`).
- Proposal, stage records and the final configuration: `eval/experiments/laboratory/exp-018/PROPOSAL.md`.
- Report: `exp-018/REPORT.md`.

**Design (reviewers' decisions, 2026-12-24):**
- **Models:** `gpt-6.2-sol` and `gpt-6-luna`, through our OpenAI API account (not Codex), both at `high` effort.
- **Condition:** Experiment 017's condition C, unchanged. The same `run_session`, loop, instructions, tools,
  Docker environment, skill, web tools and budgets; only the model client and the `llm_query` backend differ.
- **Questions:** S10, S3, W3 and C8, one session per model, eight in all.
- **Bounds:** the common bounds, a 262,144-token window and 16,384 output. The window is enforced before each
  request with OpenAI's own token count, which equalled the bill in every probe.
- **Spending:** a $25 run-level ceiling, recursive calls included. Prices rechecked 2026-12-24; estimate $3–6.
- **Judging:** pooled with Experiment 017's condition C answers, two blind judges per question.
- **Web use:** classified automatically as method, answer discovery or verification. The reviewers read every web
  query in its context before drawing conclusions, because methodological research can name question-specific
  terms.

**Laboratory changes (production YADA unchanged):**
- `laboratory/openai_lab.py`: the pre-request window guard, the cost ledger (cache writes included) and ceiling,
  and the OpenAI `llm_query` broker;
- `laboratory/profiles/`: the laboratory's own copies of the two model profiles;
- a `QueryBroker` protocol in `laboratory/llm_query.py`, and four optional sub-call record fields.

**Probe findings:**
- cache writes are billed automatically, at 1.25 times the input rate;
- both models reason little at `high` on simple steps;
- Sol sometimes declines a tool it is offered.

**Results (eval-001, 2026-12-24).** The full report is `exp-018/REPORT.md`; the scores are in
`runs/eval-001/scores.json`; costs are in `runs/eval-001/ledger.jsonl`.
- **The run:** 8 of 8 answered, in 5.9 minutes, for $0.18 (ceiling $25).
  - All 54 requests were counted before sending; each count equalled the bill.
  - No harness failure.
- **Pooled blind judging,** with Experiment 017's condition C answers, two judges per question, no disagreement over
  1 point. Mean component score of answered sessions:

  | Model | Score |
  |---|---|
  | gpt-6.2-sol | 0.98 |
  | gpt-6-luna | 0.92 |
  | qwen3.8-27b | 1.00 (3 of 4 answered) |
  | qwen3.6-35b-a3b | 0.93 |
  | gemma4-31b | 0.85 |

  Answer quality on W3 and C8: Sol 0.94 and 0.96; Luna 0.81 and 0.81 (weak grounding).
- **Capability use:** no web call, no `llm_query`, and the skill never read, by either model.
  - Luna used the persistent kernel (S10).
  - Sol used bash only, with its own reusable module.
- **Investigation:** both models read W3's relevant passages through text extraction and `rg` in 8–12 responses.
- **Cautions:** one session per cell; these texts are known to the models; snapshots are not pinned; times are not
  comparable with local runs.
- **Consistency:** Experiment 017's adjudication was applied to the same W3 answer in the pool (correctness 1,
  grounding 1).

