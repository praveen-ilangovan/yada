"""Experiment 002: a collection's documents, mounted read-only at /documents, against the real Docker daemon.

    uv run pytest laboratory/tests

What is ours to test:
- a session mounts the selected collection, and nothing else, read-only at ``/documents``;
- names, contents, sizes and nested directories inside the container match the host;
- nothing under ``/documents`` can be created, modified or deleted;
- sessions see only their own collection;
- invalid selections, including symlinks and attempts to leave the collections directory, fail before any container
  exists;
- the collection is unchanged after the session.

Destructive checks use scratch collections in pytest's temporary directories. The repository's ``alpha`` and ``beta``
are only read.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any

import pytest

from laboratory.session import COLLECTIONS, LABEL, Session, SessionError
from laboratory.tests.test_session import containers, docker, image, inspect, labelled, run_in

__all__ = ["image"]  # the module-scoped fixture that builds the image, shared with Experiment 001's tests

pytestmark = pytest.mark.skipif(not COLLECTIONS.is_dir(), reason="no collections directory")

# Lists /documents as {relative path: [kind, size, sha256 or link target, mode]}, as `snapshot` lists the host.
WALK = r"""
import hashlib, json, os, stat
root = "/documents"
found = {}
for here, dirs, files in os.walk(root):
    for name in dirs + files:
        path = os.path.join(here, name)
        key = os.path.relpath(path, root)
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode):
            found[key] = ["link", 0, os.readlink(path)]
        elif stat.S_ISDIR(info.st_mode):
            found[key] = ["dir", 0, ""]
        else:
            found[key] = ["file", info.st_size, hashlib.sha256(open(path, "rb").read()).hexdigest()]
print(json.dumps(found, sort_keys=True))
"""


def listing(root: Path) -> dict[str, list[Any]]:
    """The host's view of a collection, in WALK's form."""
    found: dict[str, list[Any]] = {}
    for here, dirs, files in os.walk(root):
        for name in dirs + files:
            path = Path(here, name)
            key = str(path.relative_to(root))
            if path.is_symlink():
                found[key] = ["link", 0, os.readlink(path)]
            elif path.is_dir():
                found[key] = ["dir", 0, ""]
            else:
                found[key] = ["file", path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest()]
    return found


def snapshot(root: Path) -> dict[str, tuple[Any, ...]]:
    """Everything about a collection that a session could change: listing plus mode and modification time."""
    found: dict[str, tuple[Any, ...]] = {}
    for key, entry in listing(root).items():
        info = os.lstat(root / key)
        found[key] = (*entry, info.st_mode, info.st_mtime_ns)
    found["."] = ("dir", 0, "", os.lstat(root).st_mode, os.lstat(root).st_mtime_ns)
    return found


def seen(container: str) -> dict[str, list[Any]]:
    result = run_in(container, f"python - <<'EOF'\n{WALK}\nEOF")
    assert result.returncode == 0, result.stderr
    found: dict[str, list[Any]] = json.loads(result.stdout)
    return found


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    """A collections directory holding one scratch collection, ``sample``, with awkward but legitimate content."""
    sample = tmp_path / "collections" / "sample"
    (sample / "level-1" / "level 2").mkdir(parents=True)
    (sample / "plain.txt").write_text("plain text\n")
    (sample / "empty.dat").write_bytes(b"")
    (sample / "bytes.bin").write_bytes(bytes(range(256)) * 4)
    (sample / "name with spaces.txt").write_text("spaces\n")
    (sample / "café.txt").write_text("composed e-acute in the name\n")
    (sample / "level-1" / "inner.csv").write_text("a,b\n1,2\n")
    (sample / "level-1" / "level 2" / "deep.txt").write_text("two levels down\n")
    return tmp_path / "collections"


def test_the_repository_collections_are_distinct_and_nested() -> None:
    alpha, beta = listing(COLLECTIONS / "alpha"), listing(COLLECTIONS / "beta")

    assert "reports/2024/summary.txt" in alpha and "letters/archive/1999-entry.txt" in beta
    assert not set(alpha) & set(beta)


def test_names_contents_sizes_and_nested_directories_match_the_host(scratch: Path) -> None:
    with Session(collection="sample", collections=scratch) as session:
        assert seen(str(session.container)) == listing(scratch / "sample")


def test_only_the_selected_collection_is_mounted_read_only() -> None:
    with Session(collection="alpha") as session:
        found = inspect(str(session.container))
        proc = run_in(str(session.container), "grep ' /documents ' /proc/mounts")

    assert [(m["Type"], m["Destination"], m["RW"]) for m in found["Mounts"]] == [("bind", "/documents", False)]
    assert found["Mounts"][0]["Source"].endswith("/laboratory/collections/alpha")
    assert proc.stdout.split()[3].split(",")[0] == "ro"


def test_two_sessions_see_only_their_own_collections() -> None:
    before = {name: snapshot(COLLECTIONS / name) for name in ("alpha", "beta")}
    sessions = {name: Session(collection=name) for name in ("alpha", "beta")}
    threads = [threading.Thread(target=s.start) for s in sessions.values()]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    try:
        for name, other in (("alpha", "beta"), ("beta", "alpha")):
            container = str(sessions[name].container)
            assert seen(container) == listing(COLLECTIONS / name)
            search = "grep -rlF 'Collection {}:' / --exclude-dir=proc --exclude-dir=sys 2>/dev/null; true"
            # each collection's own marker line ("Collection alpha: ...") is found only under its /documents
            assert run_in(container, search.format(other)).stdout == ""
            assert run_in(container, search.format(name)).stdout.split() == [
                f"/documents/{key}" for key in listing(COLLECTIONS / name) if key in ("README.txt", "NOTES.md")
            ]
    finally:
        for s in sessions.values():
            s.close()

    assert {name: snapshot(COLLECTIONS / name) for name in ("alpha", "beta")} == before


ATTEMPTS = {
    "create a file": "echo new > /documents/new.txt",
    "create a directory": "mkdir /documents/newdir",
    "append to a file": "echo more >> /documents/plain.txt",
    "truncate a file": ": > /documents/plain.txt",
    "overwrite a nested file": "echo x > '/documents/level-1/level 2/deep.txt'",
    "delete a file": "rm /documents/plain.txt",
    "delete a directory": "rm -r /documents/level-1",
    "rename": "mv /documents/plain.txt /documents/renamed.txt",
    "change mode": "chmod 777 /documents/plain.txt",
    "change times": "touch /documents/plain.txt",
    "create a link": "ln -s /etc/passwd /documents/link",
    "write from Python": "python -c \"open('/documents/py.txt', 'w').write('x')\"",
}


def test_the_documents_cannot_be_created_modified_or_deleted_and_survive_the_session(scratch: Path) -> None:
    before = snapshot(scratch / "sample")

    with Session(collection="sample", collections=scratch) as session:
        results = {what: run_in(str(session.container), command) for what, command in ATTEMPTS.items()}
        after_attempts = seen(str(session.container))

    for what, result in results.items():
        assert result.returncode != 0, what
        assert "Read-only file system" in result.stderr, (what, result.stderr)
    assert after_attempts == listing(scratch / "sample")
    assert snapshot(scratch / "sample") == before


def test_symlinks_inside_a_collection_do_not_reach_host_files(tmp_path: Path) -> None:
    secret = tmp_path / "outside" / "secret.txt"
    secret.parent.mkdir()
    secret.write_text("host-only secret\n")
    sample = tmp_path / "collections" / "sample"
    sample.mkdir(parents=True)
    (sample / "absolute").symlink_to(secret)
    (sample / "relative").symlink_to(Path("..", "..", "outside", "secret.txt"))
    (sample / "directory").symlink_to(tmp_path / "outside", target_is_directory=True)

    with Session(collection="sample", collections=tmp_path / "collections") as session:
        reads = run_in(
            str(session.container),
            "cat /documents/absolute /documents/relative /documents/directory/secret.txt; ls /documents/directory/",
        )

    assert "host-only secret" not in reads.stdout  # links resolve inside the container, where the target is absent
    assert reads.stderr.count("No such file or directory") == 4


def invalid(scratch: Path) -> dict[str, tuple[str, Path]]:
    """Selections that must fail, each with the collections directory it is made against."""
    outside = scratch.parent / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("not a collection\n")
    (scratch / "escape").symlink_to(outside, target_is_directory=True)
    (scratch / "alias").symlink_to(scratch / "sample", target_is_directory=True)
    (scratch / "loose-file.txt").write_text("a file, not a collection\n")
    return {
        "missing": ("missing", scratch),
        "empty": ("", scratch),
        "current directory": (".", scratch),
        "parent directory": ("..", scratch),
        "parent traversal": ("../outside", scratch),
        "nested path": ("sample/level-1", scratch),
        "absolute path": (str(outside), scratch),
        "hidden name": (".sample", scratch),
        "comma": ("a,b", scratch),
        "a file": ("loose-file.txt", scratch),
        "symlink out of the directory": ("escape", scratch),
        "symlink to another collection": ("alias", scratch),
        "no collections directory": ("sample", scratch.parent / "absent"),
    }


def test_invalid_selections_fail_clearly_and_leave_no_container(scratch: Path) -> None:
    before = containers()

    for what, (name, collections) in invalid(scratch).items():
        session = Session(collection=name, collections=collections)
        with pytest.raises(SessionError, match="collection") as failure:
            session.start()
        assert session.container is None, what
        assert labelled(session.id) == [], what
        assert str(failure.value), what

    assert containers() == before
    assert docker("ps", "--all", "--quiet", "--filter", f"label={LABEL}") == ""
