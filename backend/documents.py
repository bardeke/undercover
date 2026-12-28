"""The policy wording and the claims manual, split into their numbered sections."""

import re
from typing import get_args

from backend.models import Contents, DocumentId, Section, SectionTitle
from backend.seed import DATA

DOCUMENTS: tuple[DocumentId, ...] = get_args(DocumentId)


def text(document_id: DocumentId) -> str:
    """Read one document, in Markdown."""
    return (DATA / f"{document_id}.md").read_text(encoding="utf-8")


def split(document_id: DocumentId) -> tuple[str, list[Section]]:
    """Split a document at its `## ` headings into its opening and its sections."""
    first, *parts = re.split(r"(?m)^(?=## )", text(document_id))
    sections = []
    for part in parts:
        number, title = part.splitlines()[0].removeprefix("## ").split(". ", 1)
        sections.append(
            Section(
                document_id=document_id,
                number=int(number),
                title=title,
                markdown=part,
            )
        )
    return first, sections


def contents(document_id: DocumentId) -> Contents:
    """Return a document's title, version, introduction and section titles."""
    first, sections = split(document_id)
    heading, introduction = first.split("\n", 1)
    version = introduction.split()[1].rstrip(".,")
    return Contents(
        document_id=document_id,
        title=heading.removeprefix("# "),
        version=version,
        introduction=introduction.strip(),
        sections=[SectionTitle(**section.model_dump()) for section in sections],
    )


def every_section() -> list[Section]:
    """Return the sections of the wording, then the sections of the manual."""
    return [section for document_id in DOCUMENTS for section in split(document_id)[1]]


def search(words: str) -> list[SectionTitle]:
    """Return the sections of both documents that contain every word, in any case."""
    wanted = words.lower().split()
    return [
        SectionTitle(**section.model_dump())
        for section in every_section()
        if all(word in section.markdown.lower() for word in wanted)
    ]
