"""The one name-matching rule (``yada.names``): a contiguous piece of the name, ignoring case, Unicode-aware."""

import pytest

from yada.names import document_name, matches, needle


def found(name: str, text: str) -> bool:
    wanted = needle(text)
    assert wanted is not None
    return matches(name, wanted)


@pytest.mark.parametrize(
    "text", ["quarterly", "FINANCIAL", "financ", "financial reports", "Quarterly Financial Reports"]
)
def test_a_contiguous_piece_of_the_name_matches_whatever_its_case(text: str) -> None:
    assert found("Quarterly Financial Reports", text)


@pytest.mark.parametrize("text", ["quaterly", "reports financial", "financial  reports", "quarterly reports"])
def test_misspellings_reordered_words_and_separate_pieces_do_not_match(text: str) -> None:
    assert not found("Quarterly Financial Reports", text)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Straße.pdf", "STRASSE"),  # case folding, not just lowering
        ("été.md", "ÉTÉ"),
        ("ΣΟΦΙΑ.docx", "σοφια"),
        ("été.md", "été"),  # an accent stored apart from its letter matches the letter typed with it
        ("東京レポート.pdf", "レポート"),
    ],
)
def test_matching_is_unicode_aware(name: str, text: str) -> None:
    assert found(name, text)


def test_search_text_is_taken_literally() -> None:
    assert found("100%_done (v2).md", "%_done (")
    assert not found("report.md", "rep%")
    assert not found("report.md", "r.port")


@pytest.mark.parametrize("text", [None, "", "   ", "\t\n"])
def test_no_text_means_no_search(text: str | None) -> None:
    assert needle(text) is None


def test_surrounding_whitespace_is_ignored_but_inner_spaces_count() -> None:
    assert needle("  Financial Reports \n") == "financial reports"


def test_a_documents_name_is_its_files_name_without_directories() -> None:
    assert document_name("/home/me/papers/acl.pdf") == "acl.pdf"
    assert document_name("acl.pdf") == "acl.pdf"
    assert not found(document_name("/home/me/papers/acl.pdf"), "papers")
