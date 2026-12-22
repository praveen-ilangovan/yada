# Experiment 012 protocol: the enriched environment

Written before any session (2026-12-22).

## Objective

To see how established document-processing and analytical libraries and utilities, installed in the image and
described factually, change how local models access and read documents.

**Compared against:**
- Experiment 010: the original image, with no description;
- Experiment 011: the original image, with a description.

## Changes from Experiment 011

| | Experiment 011 | Experiment 012 |
|---|---|---|
| Image | `yada-laboratory:001` (`laboratory/image/`, unchanged) | **`yada-laboratory:002`** (`laboratory/image-002/`) |
| Environment description | `exp-011/environment.txt` | **`exp-012/environment.txt`**, updated for the new image |

**Unchanged** (imported from Experiment 010's runner, or as in Experiment 011):
- the four collections (`exp010-a1-{pdf,docx,md,xlsx}`, the same files);
- the prompt;
- the four models at their profiles;
- the per-model format order;
- `INSTRUCTIONS`;
- the `bash` tool;
- the lifecycle;
- the 20-response budget;
- the container flags: isolation, a read-only root filesystem and `/documents`, tmpfs `/workspace` and `/tmp`, no
  network, 1 CPU, 1 GB, 128 processes;
- the 30 s timeout and the 16 KB output bound.

**Sessions:** 16, one fresh session per model and format.

**Not introduced:** skills, OCR, embeddings, programmatic model invocation, extraction guidance or runtime
installation.

## The enriched image

**Build definition:** `laboratory/image-002/Dockerfile` and `requirements.txt`.
- **Base image:** the same digest as image 001.
- **Python packages:** pinned, hash-checked and installed with `--no-deps`, from a closed set resolved with
  `--no-index`; `pip check` passes at build.
- **Debian packages:** pinned to bookworm versions.
- **The original image's definition** (`laboratory/image/`) is unchanged, and `yada-laboratory:001` remains in place,
  so Experiments 001–011 stay reproducible.

**Selection, after review:**

| Requested | Installed | Licence | Notes |
|---|---|---|---|
| PyMuPDF | 2.1 (MuPDF 1.28.6) | **AGPL-3.0** (or Artifex commercial) | Matches YADA's `uv.lock`; YADA already depends on it. PyMuPDF 2.x **requires** pymupdf-layout, pymupdf4llm, onnxruntime 1.32.0 (MIT), networkx, protobuf, flatbuffers, packaging, psutil, PyYAML and tabulate. These are installed as hard dependencies, not chosen. No model is invoked, and nothing runs at install. |
| python-docx | 1.2.0 | MIT | as in YADA's lock |
| openpyxl | 3.1.5 (+ et-xmlfile 2.0.0) | MIT | not in YADA's lock; the current release |
| pandas | 3.1.1 (+ python-dateutil 4.0.0, tzdata) | BSD-3-Clause | as in YADA's lock |
| NumPy | 2.3.5 | BSD-3-Clause and bundled permissive licences | as in YADA's lock |
| Beautiful Soup | 4.15.0 (+ soupsieve 4.1.6) | MIT | not in YADA's lock; the current release |
| lxml | 6.2.1 | BSD-3-Clause | as in YADA's lock |
| Pillow | 13.0.0 | MIT-CMU | as in YADA's lock |
| unzip | 6.0-28+deb12u1 | Info-ZIP | |
| ripgrep | 13.0.0-4+b2 | MIT / Unlicense | |
| jq | 1.6-2.1+deb12u3 | MIT | |
| strings | binutils 2.40-2 | GPL-3.0 | the only Debian source of `strings`; brings binutils' other tools |

**Licensing:** PyMuPDF's AGPL-3.0 is the only copyleft licence among the Python packages. Its use here is internal
research, not distribution. YADA already carries the same dependency, so whether the laboratory's use changes YADA's
position is a question for the team, not settled here.

**Size:**
- **Overall:** 742 MB against 221 MB for image 001, as Docker reports disk usage; 192 MB against 46 MB content size.
- **The pip layer:** 346 MB, the largest share. That is PyMuPDF 109 MB, onnxruntime 59 MB, pandas 48 MB and NumPy
  52 MB, including bundled libraries.
- **The apt layer:** 39 MB, mostly binutils.

**Validation** (`validation-probes.json`): run in a real session through `laboratory.session.Session` with the
investigation's container flags.
- every package imports offline at its pinned version;
- every utility runs (`unzip -v`, `rg --version`, `jq --version`, `strings --version`, `file --version`);
- the "not installed" items are absent;
- the user, the read-only filesystem, no network, the cgroup limits and the tmpfs sizes are as in image 001.

**Manifest:** `image-manifest.json` records the image ID, layers and size; all 24 Python packages with their versions;
all 121 Debian packages with their versions; and the validated imports and utilities.

## Environment description

**`environment.txt`:** the same structure and level of fact as Experiment 011's.
- **Updated** for the installed packages and utilities, with their versions.
- **The "not installed" lists** are revised and were re-verified in the new image.
- **It contains no** extraction techniques, strategies, recovery advice or skills.

## Comparison (by reading the traces, as in Experiments 010 and 011)

1. **Document access:** full, partial, misread or none.
2. **Extraction fidelity:** the 10 content markers, encoding errors (for example the £ sign), invented content, and
   acknowledgement.
3. **Library selection:** which libraries or utilities each session used, and whether it fell back to the standard
   library.
4. **Failure behaviour:** absent tools, import errors, truncated output, malformed tool calls and recovery.
5. **Cost:** responses, tool calls, nonzero exits, tokens and time.

## Limitations

- **One session per model and format,** in a separate sitting from Experiments 010 and 011.
- **The same small document** and friendly PDF.
- **Two things change at once against Experiment 011:** the capabilities and the description of them. They cannot be
  separated here.
- **The description is 2,362 characters,** against 1,968 in Experiment 011: about 100 tokens longer.
