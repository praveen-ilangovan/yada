"""The assessment validator takes each question's gate from the package's rubric, not from a list of question IDs."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "eval" / "validate_assessment.py"
    spec = importlib.util.spec_from_file_location("validate_assessment", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("validate_assessment", module)
    spec.loader.exec_module(module)
    return module


validator = load()
HEADER = (
    "item,question,core_count,gate,core_1,core_2,core_3,core_4,core_5,correctness,grounding,reasoning,clarity,"
    "deductions,notes"
)
RUBRIC = """# Rubric

## 2. Answer quality

## 3. Criteria

### C8: What does RFC 9110 say about status code 418?

| Kind | Criterion | Evidence |
|---|---|---|
| Gate | none | |
| Core 1 | **Unused** | E1 |

### U2: What does Mill say about Darwin?

| Kind | Criterion | Evidence |
|---|---|---|
| **Gate** | **Abstains** | |
| Core 1 | **Says so clearly** | |
"""


def package(tmp_path: Path, rows: list[str]) -> tuple[Path, Path]:
    (tmp_path / "assessments").mkdir()
    (tmp_path / "rubric.md").write_text(RUBRIC)
    (tmp_path / "assessments" / "template.csv").write_text(
        f"{HEADER}\nC8-01,C8,1,n/a,,,,,,,,,,,\nU2-01,U2,1,,,,,,,,,,,,\n"
    )
    sheet = tmp_path / "assessments" / "judge.csv"
    sheet.write_text("\n".join([HEADER, *rows]) + "\n")
    return tmp_path, sheet


def test_a_question_gated_in_the_rubric_takes_pass_or_fail_and_any_other_n_a(tmp_path: Path) -> None:
    root, sheet = package(tmp_path, ["C8-01,C8,1,n/a,met,,,,,4,4,4,4,,", "U2-01,U2,1,pass,met,,,,,4,4,4,4,,"])

    assert validator.validate(root, sheet) == ([], [])


def test_a_gate_the_rubric_does_not_define_or_a_missing_one_is_an_error(tmp_path: Path) -> None:
    root, sheet = package(tmp_path, ["C8-01,C8,1,pass,met,,,,,4,4,4,4,,", "U2-01,U2,1,n/a,met,,,,,4,4,4,4,,"])

    errors, _ = validator.validate(root, sheet)

    assert errors == ["C8-01: gate must be n/a, not 'pass'", "U2-01: gate must be pass or fail, not 'n/a'"]


def test_a_failed_gate_leaves_the_scores_blank(tmp_path: Path) -> None:
    root, sheet = package(tmp_path, ["C8-01,C8,1,n/a,met,,,,,4,4,4,4,,", "U2-01,U2,1,fail,,,,,,,,,,,attributes views"])

    assert validator.validate(root, sheet) == ([], [])
