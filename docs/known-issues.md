# Known issues

Problems we know about and have not fixed yet. Agent-specific limitations are in
[agent-limitations.md](agent-limitations.md); the sessions lifecycle's accepted limitations, and work deferred from
it, are in [ADR 0013](adr/0013-sessions-and-investigation-lifecycle.md).

None at the moment. Resolved: conversations failing when a cited document's source was missing from storage
(2026-12-04): section names are stored now ([ADR 0014](adr/0014-structural-metadata-is-stored.md)), so reading a
conversation does not read the source.
