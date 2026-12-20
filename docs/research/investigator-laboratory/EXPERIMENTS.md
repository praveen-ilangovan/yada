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
