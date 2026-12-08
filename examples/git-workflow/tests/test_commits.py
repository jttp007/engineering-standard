"""Conventional Commits 1.0.0, checked against the examples in the specification."""

from __future__ import annotations

import pytest

from changelab.commits import bump, parse


def test_breaking_change_footer() -> None:
    commit = parse(
        "feat: allow provided config object to extend other configs\n\n"
        "BREAKING CHANGE: `extends` key in config file is now used for extending other config files"
    )
    assert (commit.type, commit.breaking) == ("feat", True)
    assert commit.footers == (
        (
            "BREAKING CHANGE",
            "`extends` key in config file is now used for extending other config files",
        ),
    )


@pytest.mark.parametrize(
    ("message", "scope"),
    [
        ("feat!: send an email to the customer when a product is shipped", None),
        ("feat(api)!: send an email to the customer when a product is shipped", "api"),
        (
            "chore!: drop support for Node 6\n\n"
            "BREAKING CHANGE: use JavaScript features not available in Node 6.",
            None,
        ),
    ],
)
def test_bang_marks_a_breaking_change(message: str, scope: str | None) -> None:
    commit = parse(message)
    assert commit.breaking
    assert commit.scope == scope


def test_body_paragraphs_and_footers() -> None:
    commit = parse(
        "fix: prevent racing of requests\n\n"
        "Introduce a request id and a reference to latest request. Dismiss\n"
        "incoming responses other than from latest request.\n\n"
        "Remove timeouts which were used to mitigate the racing issue but are\n"
        "obsolete now.\n\n"
        "Reviewed-by: Z\n"
        "Refs: #123"
    )
    assert commit.type == "fix"
    assert commit.body.startswith("Introduce a request id")
    assert commit.body.endswith("obsolete now.")
    assert commit.footers == (("Reviewed-by", "Z"), ("Refs", "#123"))
    assert not commit.breaking


def test_hash_separator_footer_and_synonym_for_breaking_change() -> None:
    commit = parse(
        "fix(parser): accept tabs\n\nFixes #12\nBREAKING-CHANGE: tabs now count as indentation"
    )
    assert commit.footers == (("Fixes", "12"), ("BREAKING-CHANGE", "tabs now count as indentation"))
    assert commit.breaking


def test_types_are_case_insensitive() -> None:
    assert parse("FEAT: add Polish language").type == "feat"


def test_a_footer_shaped_line_in_a_middle_paragraph_is_body() -> None:
    commit = parse("docs: explain tokens\n\nNote: tokens expire.\n\nMore text.")
    assert commit.footers == ()
    assert commit.body == "Note: tokens expire.\n\nMore text."


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("feat:no space after colon", "space after the colon"),
        ("Add a feature", "<type>"),
        ("feat(): empty scope", "<type>"),
        ("feat: ", "<type>"),
        ("fix: a description\nbody on the next line", "blank line"),
        ("fix: x\n\nbreaking change: lowercase", "uppercase"),
    ],
)
def test_invalid_messages_say_which_rule_they_break(message: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        parse(message)


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (["docs: x", "chore: y"], None),
        (["fix: x", "docs: y"], "patch"),
        (["fix: x", "feat: y"], "minor"),
        (["feat: x", "refactor!: y"], "major"),
        (["fix: x\n\nBREAKING CHANGE: z"], "major"),
    ],
)
def test_bump(messages: list[str], expected: str | None) -> None:
    assert bump(messages) == expected


def test_one_invalid_message_stops_the_release_calculation() -> None:
    with pytest.raises(ValueError, match="first line"):
        bump(["fix: x", "updated stuff"])
