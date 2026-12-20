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
