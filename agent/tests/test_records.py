import pytest
from pydantic import ValidationError

from agent import api
from agent.records import Claim
from backend.tests import calls


def test_every_record_the_agent_reads_matches_the_backend(client):
    for summary in api.list_claims():
        claim = api.get_claim(summary.claim_id)
        api.get_policy(claim.policy_id)
        api.get_claim_history(claim.customer_id)
    for contents in api.list_documents():
        for title in contents.sections:
            assert api.get_section(title.document_id, title.number).title == title.title
    assert api.get_instructions().claim.startswith("# Working a claim")


def test_a_field_the_agent_doesnt_know_is_refused(client):
    claim = calls.get_claim(client, "CLM-1001").json()
    with pytest.raises(ValidationError, match="new_field"):
        Claim.model_validate({**claim, "new_field": "anything"})
