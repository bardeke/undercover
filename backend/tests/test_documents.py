import pytest

from backend import documents


def test_list_documents(client):
    wording, manual = client.get("/api/documents").json()
    assert wording["document_id"] == "policy_wording"
    assert wording["title"] == "UnderCover Travel Insurance: Policy Wording"
    assert wording["version"] == "2026.1"
    assert wording["introduction"].startswith("Version 2026.1, for policies bought")
    assert [section["number"] for section in wording["sections"]] == list(range(1, 13))
    assert wording["sections"][0]["title"] == "Your plan"
    assert wording["sections"][-1]["title"] == "Definitions"
    assert manual["document_id"] == "claims_manual"
    assert manual["version"] == "2026.2"
    assert [section["number"] for section in manual["sections"]] == list(range(1, 15))
    assert manual["sections"][0]["title"] == "Purpose and scope"
    assert manual["sections"][-1]["title"] == "Records"


@pytest.mark.parametrize("document_id", documents.DOCUMENTS)
def test_the_sections_join_back_into_the_document(document_id):
    first, sections = documents.split(document_id)
    joined = first + "".join(section.markdown for section in sections)
    assert joined == documents.text(document_id)


def test_get_section(client):
    section = client.get("/api/documents/claims_manual/sections/9").json()
    assert section["document_id"] == "claims_manual"
    assert section["number"] == 9
    assert section["title"] == "Repeat claims"
    assert section["markdown"].startswith("## 9. Repeat claims")
    assert "third claim within any 12 month period" in section["markdown"]


def test_get_section_not_found(client):
    response = client.get("/api/documents/claims_manual/sections/15")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no section 15 in claims_manual"}
    assert client.get("/api/documents/handbook/sections/1").status_code == 404


def found(client, words):
    response = client.get("/api/documents/search", params={"words": words})
    return [(section["document_id"], section["number"]) for section in response.json()]


def test_search_documents(client):
    assert found(client, "monkey") == [("claims_manual", 7)]
    assert found(client, "Meals RECEIPTS") == [
        ("policy_wording", 3),
        ("claims_manual", 5),
        ("claims_manual", 10),
    ]
    assert found(client, "baboon") == []


def test_search_needs_words(client):
    assert client.get("/api/documents/search", params={"words": "  "}).status_code == (
        422
    )
    assert client.get("/api/documents/search").status_code == 422


def test_the_whole_policy_wording_is_gone(client):
    assert client.get("/api/policy-wording").status_code == 404
