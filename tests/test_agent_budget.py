"""Call budgets (AL-03): a call's prompt budget and output limit come from the model's operating bounds (its profile);
the policy's own output limit is only a fallback for a model that does not state one."""

import pytest

from yada.agent.budget import BudgetRequest, CallBudget, FixedBudget
from yada.llm import LlmModel, LlmModelUnavailableError

ANY_CALL = BudgetRequest(step=1, finalising=False)


def model(context_tokens: int, max_output_tokens: int | None) -> LlmModel:
    return LlmModel("fake", "m", "r", context_tokens, frozenset({"completion", "tools"}), {}, max_output_tokens)


def test_the_models_bounds_set_the_budget_whole() -> None:
    assert FixedBudget().budget(model(32_768, 4096), ANY_CALL) == CallBudget(27_648, 4096)  # run-005's
    assert FixedBudget().budget(model(45_056, 16_384), ANY_CALL) == CallBudget(27_648, 16_384)  # run-006's


def test_the_policys_defaults_never_restrict_a_model_that_states_its_bounds() -> None:
    # The AL-03 case: a large window is the prompt budget's, and a large output bound is the call's.
    budget = FixedBudget().budget(model(1_050_000, 128_000), ANY_CALL)

    assert budget == CallBudget(1_050_000 - 128_000 - 1024, 128_000)


def test_the_fallback_output_limit_applies_only_when_the_model_does_not_say() -> None:
    assert FixedBudget().budget(model(32_768, None), ANY_CALL) == CallBudget(27_648, 4096)
    assert FixedBudget(fallback_output_tokens=8192).budget(model(32_768, 2048), ANY_CALL).output_tokens == 2048


def test_every_call_gets_the_same_fixed_budget() -> None:
    budget = FixedBudget()
    calls = [BudgetRequest(1, False), BudgetRequest(30, False), BudgetRequest(31, True)]

    assert len({budget.budget(model(32_768, 4096), c) for c in calls}) == 1


def test_bounds_with_no_room_for_a_prompt_and_impossible_budgets_are_refused() -> None:
    with pytest.raises(LlmModelUnavailableError, match="leaves no room for a prompt"):
        FixedBudget().budget(model(5000, 4096), ANY_CALL)
    with pytest.raises(ValueError, match="must be positive"):
        FixedBudget(fallback_output_tokens=0)
    with pytest.raises(ValueError, match="must be positive"):
        FixedBudget(margin=-1)
