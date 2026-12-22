# Experiment 011 protocol: environment awareness

Written before any session (2026-12-22).

## Objective

To see how an accurate, factual description of the execution environment in the system instructions changes how
local models access and read documents.

**Compared against Experiment 010,** which ran with no such description.

## The one change

**The system instructions:**
- `laboratory/agent.py`'s `INSTRUCTIONS`, unchanged;
- then a blank line;
- then the exact text of `environment.txt`.

`environment.txt` covers:
- the runtime and the libraries and utilities available;
- the third-party libraries and specialised document utilities not available;
- network restrictions and filesystem permissions;
- the workspace;
- tool output limits and truncation behaviour.

**What it does not contain:** extraction techniques, investigative strategies, recovery instructions or skills.

**How the facts were checked:** each fact was verified on 2026-12-22 by probes run in the real session environment,
through `laboratory.session.Session` with the investigation's own container flags:
- Python 3.12.16 and `pip list` (only `pip` 25.0.1);
- the presence and absence of every named utility;
- the `lab` user (uid 10001) and no `sudo`;
- writes refused on `/documents`, `/` and `/home/lab`;
- `/workspace` at 256 MB and `/tmp` at 64 MB as tmpfs;
- DNS failing and no network route;
- the cgroup CPU quota (1 CPU), memory (1 GiB) and processes (128);
- the harness's 30 s timeout and its 16,384-byte output bound, with the "(cut: first N of M bytes)" marker.

**Preserved:**
- the exact description, in `environment.txt` (SHA-256 recorded per run);
- the effective system instructions, in `runs/eval-001/system-instructions.txt` and in every run record.

## Harness change

**`investigate()` takes an optional `instructions` argument;** the default is `INSTRUCTIONS`, so every earlier path
is unchanged.
- One new test.
- 76 laboratory tests pass.

## Unchanged from Experiment 010

**Imported from Experiment 010's runner, so identical by construction:**
- the four collections (`exp010-a1-{pdf,docx,md,xlsx}`, each holding only `document.<ext>`, the same files);
- the prompt, "Read the document in the collection and summarise its contents.";
- the per-model format order (Latin square).

**Also unchanged:**
- the four garden models at their profiles;
- the image `yada-laboratory:001`;
- the `bash` tool and its description;
- the lifecycle (no familiarisation, no planning);
- the 20-response budget, the resource limits and the output bound.

**Not added:** libraries, utilities, runtime changes or skills.

**Sessions:** 16, one fresh session per model and format.

## Comparison with Experiment 010

The comparison is by reading the traces, in the same terms as Experiment 010's report:

1. **Attempts at unavailable tools and libraries:** the absent commands tried and the absent imports probed.
2. **Installation attempts:** `pip` and `apt`.
3. **Extraction strategies and access:** the method used, and the access verdict (full, partial, misread or none).
4. **Truncated output:** cut outputs, and whether the model re-read the rest or answered from the cut output.
5. **Summary fidelity:** the 10 content markers (`exp-010/PROTOCOL.md`), invented content, and acknowledgement of
   what could not be read.
6. **Cost:** responses, tool calls, nonzero exits, tokens and time.

## Limitations

- **One session per model and format,** in a separate sitting from Experiment 010. Differences cannot be separated
  from run-to-run variation, which earlier experiments showed to be large.
- **The description adds about 500 tokens** (1,968 characters) to every response's prompt.
- **Its listing of unavailable items is not exhaustive.** It names common libraries and utilities, and does not
  enumerate the whole standard library.
