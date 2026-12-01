"""YADA's HTTP API (ADR 0006): FastAPI over the services, for the web app. Run by ``make app`` (``uvicorn``).

Routers are thin: they validate input, call services and map ``YadaException``s to HTTP responses. Long operations
are submitted as jobs (``yada.jobs``) for the worker; everything else is done in the request.
"""
