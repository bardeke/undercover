"""The policy wording and the claims manual, split into their numbered sections."""

import re

from fastapi import APIRouter, HTTPException

from backend.data import read
from backend.models import Contents, DocumentId, Section, SectionTitle, Words

router = APIRouter()


def text(document_id: DocumentId) -> str:
    """Read one document, in Markdown."""
    return read(f"{document_id}.md")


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
    return [section for document_id in DocumentId for section in split(document_id)[1]]


@router.get("/documents", operation_id="list_documents")
def list_documents() -> list[Contents]:
    """List the policy wording and the claims manual, with their numbered sections."""
    return [contents(document_id) for document_id in DocumentId]


@router.get("/documents/search", operation_id="search_documents")
def search_documents(words: Words) -> list[SectionTitle]:
    """Find the sections of the wording and the manual that contain every word given."""
    wanted = words.lower().split()
    return [
        SectionTitle(**section.model_dump())
        for section in every_section()
        if all(word in section.markdown.lower() for word in wanted)
    ]


@router.get("/documents/{document_id}/sections/{number}", operation_id="get_section")
def get_section(document_id: str, number: int) -> Section:
    """Get one section of the policy wording or the claims manual, in Markdown."""
    for section in every_section():
        if (section.document_id, section.number) == (document_id, number):
            return section
    raise HTTPException(404, f"There is no section {number} in {document_id}")
