"""The domain layer must not depend on parser or adapter implementations."""

import ast
from pathlib import Path

import pytest

import yada.domain

DOMAIN_DIR = Path(yada.domain.__file__).parent
FORBIDDEN_PREFIX = "yada.features"


def absolute_imports(source: str, package: str) -> set[str]:
    """Imported module names in ``source``, with relative imports resolved against ``package``."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                modules.add(".".join([*base, node.module] if node.module else base))
            else:
                modules.add(node.module or "")
    return modules


def domain_package_of(path: Path) -> str:
    relative = path.parent.relative_to(DOMAIN_DIR)
    return ".".join(["yada", "domain", *relative.parts])


@pytest.mark.parametrize(
    "source",
    ["import yada.features.parser", "from yada.features import parser", "from ..features.parser import x"],
)
def test_detects_feature_imports(source: str) -> None:
    assert any(m.startswith(FORBIDDEN_PREFIX) for m in absolute_imports(source, "yada.domain"))


def test_domain_does_not_import_features() -> None:
    violations = {
        f"{path.relative_to(DOMAIN_DIR)}: {module}"
        for path in DOMAIN_DIR.rglob("*.py")
        for module in absolute_imports(path.read_text(encoding="utf-8"), domain_package_of(path))
        if module.startswith(FORBIDDEN_PREFIX)
    }

    assert not violations
