from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PAGES = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links_lead_somewhere(page: Path) -> None:
    text = re.sub(r"```.*?```|`[^`\n]*`", "", page.read_text(encoding="utf-8"), flags=re.S)
    for target in re.findall(r"\]\((?!https?://|#)([^)#\s]+)", text):
        assert (page.parent / target).exists(), target


def test_both_readmes_show_the_same_numbers() -> None:
    def numbers(name: str) -> list[str]:
        text = (ROOT / name).read_text(encoding="utf-8")
        return re.findall(r"\b[01]\.\d{3}\b", text)

    assert numbers("README.md") == numbers("README.tr.md")


def test_readme_numbers_are_the_measured_ones() -> None:
    read = lambda name: (ROOT / "data" / name).read_text(encoding="utf-8")  # noqa: E731
    measured = read("final.md") + read("answers.md") + read("answers_12b.md")
    for page in ("README.md", "README.tr.md"):
        for number in re.findall(r"\b[01]\.\d{3}\b", (ROOT / page).read_text(encoding="utf-8")):
            assert number in measured, number
