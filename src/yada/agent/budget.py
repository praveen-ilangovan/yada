"""Call budgets: how much one model call may send (its prompt) and receive (its output), within the model's bounds.

The model's safe operating bounds are its own (``LlmModel.context_tokens``, its context window, and
``LlmModel.max_output_tokens``), from its profile. A ``BudgetPolicy`` decides each call's ``CallBudget`` within them;
the harness asks it once for every call, with what it knows of the call (``BudgetRequest``), records the answer
(``CallBudgeted``) and enforces it: the room the call's round of tool results is given is taken from it, the context
built for the call holds at most ``prompt_tokens`` (compacting, or pausing when even that does not fit), and the model
is asked for at most ``output_tokens``. A resumed run keeps a recorded budget.

``FixedBudget``, the only policy for now, gives every call the whole of the model's bounds: its output bound as the
output limit, and the rest of its window, less a margin for the size estimate's error, as the prompt budget. Selecting
a profile therefore sets the budget; the policy's own output limit is a fallback for a model that does not state its
output bound, never a further restriction. A policy that allocates per call (by step, by phase) within the same
bounds needs only another ``BudgetPolicy``: the harness already asks for every call.
"""

from dataclasses import dataclass
from typing import Protocol

from yada.llm import LlmModel, LlmModelUnavailableError


@dataclass(frozen=True, slots=True)
class CallBudget:
    """One call's limits, in the model's tokens."""

    prompt_tokens: int
    """The most the call's context may hold (instructions, conversation, tool results, state), as estimated."""
    output_tokens: int
    """The most the model may answer with (reasoning included)."""


@dataclass(frozen=True, slots=True)
class BudgetRequest:
    """What the harness knows of the call it is about to make: what a policy may allocate by."""

    step: int
    """The call's number in the turn (1-based), across all its runs."""


class BudgetPolicy(Protocol):
    """Decides each call's budget within the model's bounds."""

    def budget(self, model: LlmModel, request: BudgetRequest) -> CallBudget:
        """The budget for the call ``request`` describes. Raises ``LlmModelUnavailableError`` if the model's bounds
        leave no room for a call."""
        ...


@dataclass(frozen=True, slots=True)
class FixedBudget:
    """The same limits for every call, from the model's bounds: its ``max_output_tokens`` as the output limit
    (``fallback_output_tokens`` when the model does not say), and its window less that and ``margin`` as the prompt
    budget."""

    fallback_output_tokens: int = 4096
    """The output limit for a model that does not state its output bound; never applied to one that does."""
    margin: int = 1024
    """Tokens of the window kept free besides the output, for the error of the context's size estimate."""

    def __post_init__(self) -> None:
        if self.fallback_output_tokens < 1 or self.margin < 0:
            raise ValueError("a budget's fallback output tokens must be positive, and its margin not negative")

    def budget(self, model: LlmModel, request: BudgetRequest) -> CallBudget:
        return self.within(model.context_tokens, model.max_output_tokens)

    def within(self, context_window: int, max_output_tokens: int | None) -> CallBudget:
        """The budget for a model with these bounds (``max_output_tokens`` ``None``: the model does not say)."""
        output = max_output_tokens if max_output_tokens is not None else self.fallback_output_tokens
        prompt = context_window - output - self.margin
        if prompt < 1:
            raise LlmModelUnavailableError(
                f"the model's context window ({context_window} tokens) leaves no room for a prompt after its "
                f"output limit ({output}) and a margin ({self.margin}); use a profile with a larger context_window "
                "or a smaller max_output_tokens"
            )
        return CallBudget(prompt, output)
