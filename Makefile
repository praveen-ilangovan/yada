BACKEND := apps/backend

.PHONY: install test check fuzz clean

## Synchronise backend dependencies.
install:
	uv --directory $(BACKEND) sync

## Run the backend test suite.
test:
	uv --directory $(BACKEND) run pytest

## Verify the lockfile is current, then run the tests.
check:
	uv --directory $(BACKEND) lock --check
	uv --directory $(BACKEND) run pytest

## Run the extended differential fuzz suite (slow; see AGENT_GUIDELINES.md).
fuzz:
	uv --directory $(BACKEND) run pytest -m fuzz

## Remove Python and test caches from the backend (keeps .venv and uv.lock).
clean:
	find $(BACKEND) -path $(BACKEND)/.venv -prune -o \
		-type d \( -name __pycache__ -o -name .pytest_cache \) -print -exec rm -rf {} +
