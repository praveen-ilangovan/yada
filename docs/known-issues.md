# Known issues

Problems we know about and have not fixed yet. Agent-specific limitations are in
[agent-limitations.md](agent-limitations.md); the sessions lifecycle's accepted limitations, and work deferred from
it, are in [ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md).

## Conversations fail when source documents are missing from storage

**Where:** `GET /api/v1/sessions/{id}/conversation`

**What happens:** when a cited document's stored content or source file cannot be read, the conversation is refused
with a 500 (`no object is stored under ID …`). A library can end up like this when it is moved, deleted or only partly
restored.

**Expected:** historical conversations stay readable. Such sources are marked unavailable, as sources of deleted
documents already are, and the rest of the conversation is returned.

**Seen:** on a copy of the benchmark library without its document store, 5 sessions were affected (2026-12-02).
