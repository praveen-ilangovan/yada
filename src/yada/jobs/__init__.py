"""Background jobs (ADR 0006): a queue in YADA's database and one worker that runs its jobs one at a time.

Nothing here knows any domain. A job names an operation on a resource; the executor (``yada.executor``) resolves
it and calls the service that performs it, and the service keeps its own state and events.
"""
