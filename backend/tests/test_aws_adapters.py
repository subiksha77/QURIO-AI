import boto3
import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException

from backend.app import config
from backend.app.services import call_llm


def test_bedrock_adapter_uses_converse_api_without_exposing_provider_errors(monkeypatch):
    observed = {}

    class FakeBedrock:
        def converse(self, **kwargs):
            observed.update(kwargs)
            return {"output": {"message": {"content": [{"text": "{\"questions\":[]}"}]}}}

    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(config, "LLM_MODEL", "test-model-id")
    monkeypatch.setattr(config, "AWS_REGION", "ap-south-1")
    monkeypatch.setattr(boto3, "client", lambda service, region_name: FakeBedrock())

    result = call_llm([
        {"role": "system", "content": "Create a quiz."},
        {"role": "user", "content": "Use only the supplied lesson."},
    ], json_mode=True)

    assert result == '{"questions":[]}'
    assert observed["modelId"] == "test-model-id"
    assert observed["system"][0]["text"].startswith("Create a quiz.")
    assert "valid JSON" in observed["system"][1]["text"]
    assert observed["messages"][0]["role"] == "user"

    class FailingBedrock:
        def converse(self, **_kwargs):
            raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": "sensitive account detail"}}, "Converse")

    monkeypatch.setattr(boto3, "client", lambda _service, region_name: FailingBedrock())
    with pytest.raises(HTTPException) as error:
        call_llm([{"role": "user", "content": "hello"}])
    assert error.value.status_code == 502
    assert "sensitive account detail" not in str(error.value.detail)
