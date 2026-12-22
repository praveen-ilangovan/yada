# Architectural direction for the computational investigator environment (2026-12-22)

Recorded at the reviewers' direction after Experiment 010.

## Long-term objective

**A computational environment rich in capabilities but constrained in permissions.**

**Investigators are not expected to implement their own document parsers** when established libraries can provide
reliable access. Experiment 010 showed that local models can extract text from PDF, DOCX and XLSX with the Python
standard library alone. That is evidence of what is possible under a temporary restriction, not a design goal.

## Three kinds of property

### Permanent principles

These hold in every configuration.

| Principle | As implemented today (`laboratory/session.py`) |
|---|---|
| **Read-only source documents** | The selected collection is bind-mounted read-only at `/documents`; collections are real directories only, never arbitrary host paths |
| **Isolated session workspaces** | One container per session, created eagerly and removed with the session; writable `/workspace` and `/tmp` are tmpfs, discarded with the container |
| **Reproducible runtimes** | A pinned image (`yada-laboratory:001`, base image by digest), pulled never; its identity recorded with each run (root-filesystem layers) |
| **Controlled execution permissions** | A non-root user (uid 10001), no capabilities (`--cap-drop ALL`), `no-new-privileges`, read-only root filesystem, no sudo |

### Configurable constraints

These are set per experiment or deployment, and recorded with each run.

| Constraint | Current setting |
|---|---|
| **Network access** | none (`--network none`) |
| **CPU** | 1 CPU |
| **Memory** | 1 GB, no swap |
| **Execution time** | 30 s per command (then SIGTERM; SIGKILL 2 s later); 20 model responses per investigation |
| **Tool output limits** | 16,384 bytes per stream per command, with the full size reported |

The process limit (128) belongs with these.

### Temporary experimental restrictions

These are in place for the current experiments, and are expected to be lifted.

- **Standard-library-only Python:** no third-party packages are installed.
- **No specialised document utilities:** for example Poppler (`pdftotext`), pandoc, LibreOffice and `unzip`.
- **No skills.**
- **No programmatic model invocation** from within the environment, such as sub-model calls from code.

## Consequences for the experiments

- **Expected direction:** experiments that lift a temporary restriction (adding libraries, utilities, skills or model
  invocation) move towards the objective. They are not departures from the environment's design.
- **Permanent principles stay:** each such change must leave the permanent principles intact.
- **Recorded, not assumed:** a change to a configurable constraint is recorded per run.
- **Next:** Experiment 011 (environment awareness) keeps every restriction and only describes the environment to the
  model. The reviewers will then decide which capabilities to add for a richer document investigation environment.
