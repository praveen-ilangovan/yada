# Known issues

Problems we know about and have not fixed yet. Agent-specific limitations are in
[agent-limitations.md](agent-limitations.md); the sessions lifecycle's accepted limitations, and work deferred from
it, are in [ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md).

## Library: accepted limitations (2026-12-02)

Accepted when the Library view was approved; to be revisited with a concrete need.

- A reopened membership popover (a document's collections) can briefly show cached data before it is read again.
- Failed expands by itself on a new failure only among the documents loaded: a document still processing beyond the
  loaded pages that fails does not expand it.
- Documents uploaded from outside the tab while its polling is idle appear when the tab regains focus, or on reload.

## Sessions: logs recorded before keys had entities (compatibility, 2026-12-10)

A session whose log was recorded before citation keys recorded their entities (before about 2026-11-28) cannot be read
by this version: its conversation, progress and details answer `409` ([ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md),
"Reading a conversation"). Such logs are kept as they are, never rewritten or decoded. In the library the
2026-12-10 audit read, 113 of 128 sessions are of this kind
([analysis-details-contract-audit.md](analysis-details-contract-audit.md)). Outside the structured-activity work of
2026-12-10; any fix is a separate decision.

## Resolved

Conversations failing when a cited document's source was missing from storage
(2026-12-04): section names are stored now ([ADR 0014](adr/0014-structural-metadata-is-stored.md)), so reading a
conversation does not read the source.
