"""Prompt assembly: the layers in their order, the System Instructions in their sections, nothing added or lost."""

from yada.agent.prompt import (
    COMPLETION_CRITERIA,
    EVIDENCE_AND_GROUNDING,
    IDENTITY_AND_PURPOSE,
    INVESTIGATION_PRINCIPLES,
    KEYS,
    SYSTEM_INSTRUCTIONS,
    Layer,
    assemble,
    system_instructions,
)
from yada.llm import ToolSpec

COLLECTION = "Research (2 document(s))"
TOOL = ToolSpec("lookup", "Look up a passage.", {"type": "object", "properties": {}})


def test_the_layers_are_assembled_in_their_fixed_order() -> None:
    assert [layer.name for layer in sorted(Layer)] == [
        "SYSTEM_INSTRUCTIONS",
        "WORKING_ENVIRONMENT",
        "TOOL_DEFINITIONS",
        "CONVERSATION",
        "INVESTIGATION_STATE",
    ]


def test_the_system_instructions_sections_come_in_their_order() -> None:
    names = [section.name for section in SYSTEM_INSTRUCTIONS]
    assert names == [
        "Identity & Purpose",
        "Investigation Principles",
        "Evidence & Grounding",
        "Completion Criteria",
    ]
    sections = (
        IDENTITY_AND_PURPOSE,
        INVESTIGATION_PRINCIPLES,
        EVIDENCE_AND_GROUNDING,
        COMPLETION_CRITERIA,
    )
    assert system_instructions() == "\n\n".join(section.text for section in sections)
    assert IDENTITY_AND_PURPOSE.text.startswith("Identity & Purpose\n\nYou are YADA")


def test_a_first_turns_system_message_is_the_instructions_then_the_environment() -> None:
    prompt = assemble(COLLECTION, [TOOL], state="[coverage]")

    assert prompt.system == f"{system_instructions()}\n\nThe collection: {COLLECTION}\n\n{KEYS}"
    assert prompt.tools == (TOOL,) and prompt.state == "[coverage]"


def test_the_summary_of_earlier_turns_is_the_conversations_so_the_system_message_never_changes() -> None:
    first = assemble(COLLECTION, [TOOL])
    later = assemble(COLLECTION, [TOOL], memory='- Turn 1: "Q?" (answered)')

    assert later.system == first.system and first.summary == ""
    assert later.summary == (
        "Earlier in this conversation (their keys are still valid; read an FEU or block again for its details):\n"
        '- Turn 1: "Q?" (answered)'
    )


def test_the_operational_contracts_are_stated_where_the_model_sees_them() -> None:
    assert KEYS in assemble(COLLECTION, []).system  # how everything is keyed: in the working environment
    assert all(key in KEYS for key in ("[D#] documents", "[H#] sections", "[S#] FEUs or blocks", "[N#] notes"))
    system = assemble(COLLECTION, []).system  # the final answer: a reply without tool calls, citing keys
    assert "a reply without tool calls is taken as your final answer" in system
    assert "Cite the FEUs and blocks your answer rests on by their keys in square brackets" in system
