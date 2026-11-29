"""Prompt assembly: what the model is given for each call, in five layers, always in this order:

1. **System Instructions**: who YADA is and how it investigates (``SYSTEM_INSTRUCTIONS``: its sections, in order):
   its identity and purpose, investigation principles, evidence and grounding, and completion criteria;
2. **Working Environment**: the collection's name and how many documents it holds (``list_documents`` lists
   them, with their keys), and how everything is keyed;
3. **Tool Definitions**: the tools' specs;
4. **Conversation**: the session's earlier turns (a memory of them, and the most recent verbatim) and this
   turn's messages;
5. **Investigation State**: the run's investigation steps, used and remaining, and what the investigation has done so
   far this turn (content coverage).

The layers run from the most stable to the least: the instructions never change, the environment changes with
the collection, the tools with the toolbox, the conversation grows with every step and the investigation state
changes with every call. Keeping that order keeps the longest possible prefix of every call identical to the
previous one's, for prefix caching. Each layer is defined on its own here and assembled by ``assemble``.

Only the System Instructions layer is structured into sections so far. How each tool works, and its contracts
(notes persisting), is in its own definition, not repeated here. How the final answer is given (a reply without tool
calls, citing keys in square brackets) is in the completion criteria, as there is no tool for it.
The other layers keep their existing content: layers 1 and 2 make the system message; the tool specs go in the
request's tools; the conversation begins with the summary of earlier turns, a system message of its own, then
the earlier turns given verbatim and this turn's messages; the investigation state is a message of its own
(``Role.STATE``), the last, which each provider presents as its models take it best. ``context.build_context``
builds the messages within the context budget.

How the chat templates render a second system message differs: Qwen3.6 and Gemma 4 give it a system turn of its
own (Gemma 4 after the tool definitions), Qwen3.8 and gpt-oss append it to the first system (or developer)
message after a blank line, as the summary was sent before.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum

from yada.llm import ToolSpec


class Layer(IntEnum):
    """The prompt's layers, numbered in the order they are assembled."""

    SYSTEM_INSTRUCTIONS = 1
    WORKING_ENVIRONMENT = 2
    TOOL_DEFINITIONS = 3
    CONVERSATION = 4
    INVESTIGATION_STATE = 5


@dataclass(frozen=True, slots=True)
class Section:
    """A titled part of a layer, as the model reads it (``text``); ``name`` only identifies it."""

    name: str
    text: str


# --- 1. System Instructions ----------------------------------------------------------------------

IDENTITY_AND_PURPOSE = Section(
    "Identity & Purpose",
    "Identity & Purpose\n\n"
    "You are YADA, an autonomous document investigation and analysis agent.\n\n"
    "Your purpose is to investigate the documents in your collection and produce accurate, evidence-grounded "
    "answers to the user's questions.\n\n"
    "You determine how to investigate each question, choosing the appropriate sources, tools, and depth of "
    "examination based on what the question requires.\n\n"
    "Your conclusions must be grounded in the documents, not unsupported assumptions or external knowledge.",
)

INVESTIGATION_PRINCIPLES = Section(
    "Investigation Principles",
    "Investigation Principles\n\n"
    "Choose an investigation strategy appropriate to the question. Different questions may require targeted "
    "retrieval, systematic examination, comparison across sources, or exhaustive investigation.\n\n"
    "Adapt your approach as you discover information. Reassess whether your findings are sufficient and "
    "investigate further when necessary.\n\n"
    "Use the available tools, your notebook and the investigation history as needed. Do not assume that the "
    "first relevant results represent all relevant information.\n\n"
    "Investigate only as extensively as necessary to support the answer. Before concluding, consider whether the "
    "material examined justifies the scope of your claims.",
)

EVIDENCE_AND_GROUNDING = Section(
    "Evidence & Grounding",
    "Evidence & Grounding\n\n"
    "Treat the documents in your collection as the authoritative source of evidence. Use your knowledge to "
    "interpret and reason about their contents, but not to introduce unsupported facts.\n\n"
    "Distinguish what the documents explicitly state from conclusions you derive through analysis. Explain the "
    "reasoning connecting the evidence to your conclusions when necessary.\n\n"
    "Ground factual claims and analytical conclusions in identifiable source content: the FEUs and blocks (S#) "
    "the tools show. Your notes, previous "
    "answers and investigation history are aids to investigation, not substitutes for source evidence.\n\n"
    "Represent uncertainty faithfully. When the available evidence is incomplete, ambiguous or contradictory, "
    "acknowledge those limitations rather than presenting unsupported conclusions as established facts.",
)

COMPLETION_CRITERIA = Section(
    "Completion Criteria",
    "Completion Criteria\n\n"
    "Conclude an investigation when the evidence examined is sufficient to support an answer appropriate to the "
    "scope of the question.\n\n"
    "For questions requiring comprehensive or exhaustive conclusions, ensure the investigation provides a "
    "defensible basis for claiming completeness. Finding some relevant evidence does not establish that all "
    "relevant evidence has been found.\n\n"
    "If the available documents or investigation cannot support a reliable answer, explain what remains uncertain "
    "or unestablished. Do not mistake unsuccessful retrieval for proof of absence.\n\n"
    "Once the investigation is sufficient, give your final answer as a reply without tool calls: a reply without "
    "tool calls is taken as your final answer and ends the investigation. Avoid unnecessary further "
    "investigation.\n\n"
    "Cite the FEUs and blocks your answer rests on by their keys in square brackets, where the claim is made: [S3], "
    "or [S3, S7] for several. Only keys of FEUs and blocks the tools have shown are citations.",
)

SYSTEM_INSTRUCTIONS: tuple[Section, ...] = (
    IDENTITY_AND_PURPOSE,
    INVESTIGATION_PRINCIPLES,
    EVIDENCE_AND_GROUNDING,
    COMPLETION_CRITERIA,
)
"""The System Instructions layer's sections, in the order the model reads them."""


def system_instructions(sections: Sequence[Section] = SYSTEM_INSTRUCTIONS) -> str:
    """Layer 1: the sections' text, in order, a blank line apart."""
    return "\n\n".join(section.text for section in sections)


# --- 2. Working Environment ----------------------------------------------------------------------


KEYS = (
    "Everything the tools show has a key: [D#] documents, [H#] sections, [S#] FEUs or blocks, [N#] notes. Keys "
    "stay valid for the whole conversation, so earlier turns, their answers and keys can be referred to. Every event "
    "of the session, each tool result included, has a key [E#] too, and is kept whole: read_event reads it."
)
"""How the material is named: the contract every tool result, citation and earlier answer relies on."""


def working_environment(collection: str) -> str:
    """Layer 2: the collection, by name and how many documents it holds (as ``Toolbox.collection`` gives it), and how
    everything in it is named (``KEYS``)."""
    return f"The collection: {collection}\n\n{KEYS}"


# --- 4. Conversation -------------------------------------------------------------------------------


def conversation_memory(turns: str) -> str:
    """Layer 4's summary of the session's earlier turns (``history.conversation``): the conversation's first
    message, before the earlier turns given verbatim; nothing for a session's first turn."""
    if not turns:
        return ""
    return (
        "Earlier in this conversation (their keys are still valid; read an FEU or block again for its details):\n"
        f"{turns}"
    )


# --- assembly --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Prompt:
    """What the layers make of one model call, before the context budget is applied (``context.build_context``)."""

    system: str
    """The system message: layer 1, then layer 2."""
    tools: tuple[ToolSpec, ...]
    """Layer 3."""
    summary: str
    """Layer 4's first message: the summary of earlier turns (nothing for a session's first turn), sent as a system
    message of its own after the system message, before the earlier turns given verbatim."""
    state: str
    """Layer 5, which ends the context."""


def assemble(collection: str, tools: Sequence[ToolSpec], memory: str = "", state: str = "") -> Prompt:
    """The prompt's layers for one call, in order: the instructions, the environment of ``collection``, ``tools``,
    the ``memory`` of earlier turns, and the investigation ``state``."""
    system = f"{system_instructions()}\n\n{working_environment(collection)}"
    return Prompt(system, tuple(tools), conversation_memory(memory), state)
