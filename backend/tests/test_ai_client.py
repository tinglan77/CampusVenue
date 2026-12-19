from datetime import datetime, time

import httpx
import pytest

from app.core.config import Settings
from app.core.timezone import CAMPUS_TIMEZONE
from app.schemas.assistant import Requirements
from app.services.ai_client import AIUnavailableError, OpenAICompatibleAIClient

TEST_JWT_SECRET = "unit-test-only-jwt-secret-key-not-for-production-use"


def _settings(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "jwt_secret_key": TEST_JWT_SECRET,
        "ai_api_key": "test-model-key",
        "ai_api_base_url": "https://model.example/v1",
        "ai_model": "test-model",
        "ai_timeout_seconds": 1,
        "ai_max_retries": 1,
    }
    values.update(overrides)
    return Settings(**values)


def _completion(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": content}}]},
    )


def _parse(client: OpenAICompatibleAIClient):
    return client.parse_requirements(
        message="明天14点到16点，20个人开会，需要白板",
        current=None,
        current_datetime=datetime(2026, 12, 19, 10, 0, tzinfo=CAMPUS_TIMEZONE),
    )


def test_openai_compatible_client_parses_structured_requirements() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.read().decode()
        return _completion(
            '{"date":"2026-12-20","start_time":"14:00:00",'
            '"end_time":"16:00:00","people_count":20,'
            '"required_facilities":["白板"],"purpose":"会议"}'
        )

    client = OpenAICompatibleAIClient(
        _settings(),
        transport=httpx.MockTransport(handler),
    )
    patch = _parse(client)

    assert patch.date.isoformat() == "2026-12-20"
    assert patch.start_time == time(14)
    assert patch.people_count == 20
    assert patch.required_facilities == ["白板"]
    assert seen["auth"] == "Bearer test-model-key"
    assert "把握不准" not in seen["body"]


def test_client_does_not_retry_401() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": "invalid key"})

    client = OpenAICompatibleAIClient(
        _settings(),
        transport=httpx.MockTransport(handler),
        sleep_function=lambda _: None,
    )
    with pytest.raises(AIUnavailableError, match="401"):
        _parse(client)
    assert calls == 1


def test_client_retries_429_once_then_succeeds() -> None:
    calls = 0
    sleeps = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"error": "rate limited"})
        return _completion('{"people_count":20}')

    client = OpenAICompatibleAIClient(
        _settings(ai_max_retries=1),
        transport=httpx.MockTransport(handler),
        sleep_function=sleeps.append,
    )
    assert _parse(client).people_count == 20
    assert calls == 2
    assert sleeps == [1]


@pytest.mark.parametrize(
    "exception",
    [httpx.ReadTimeout("timeout"), httpx.ConnectError("network")],
)
def test_client_converts_timeout_and_network_errors(exception) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exception

    client = OpenAICompatibleAIClient(
        _settings(ai_max_retries=0),
        transport=httpx.MockTransport(handler),
        sleep_function=lambda _: None,
    )
    with pytest.raises(AIUnavailableError):
        _parse(client)


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        '{"rating":"five"}',
        '{"venue_id":123,"people_count":20}',
        "x" * 20001,
    ],
)
def test_client_rejects_invalid_oversized_or_forbidden_model_output(content: str) -> None:
    client = OpenAICompatibleAIClient(
        _settings(),
        transport=httpx.MockTransport(lambda request: _completion(content)),
    )
    with pytest.raises(AIUnavailableError):
        _parse(client)


def test_missing_or_placeholder_key_is_reported_unavailable() -> None:
    missing = OpenAICompatibleAIClient(_settings(ai_api_key=None))
    placeholder = OpenAICompatibleAIClient(
        _settings(ai_api_key="replace-with-your-model-api-key")
    )
    assert missing.is_configured() is False
    assert placeholder.is_configured() is False
    with pytest.raises(AIUnavailableError):
        _parse(missing)


def test_current_requirements_are_server_context_not_model_authority() -> None:
    current = Requirements(people_count=30, purpose="项目讨论")

    def handler(request: httpx.Request) -> httpx.Response:
        payload = __import__("json").loads(request.read())
        system_context = payload["messages"][0]["content"]
        assert '"people_count": 30' in system_context
        assert '"purpose": "项目讨论"' in system_context
        return _completion('{"people_count":15}')

    client = OpenAICompatibleAIClient(
        _settings(),
        transport=httpx.MockTransport(handler),
    )
    patch = client.parse_requirements(
        message="人数改成15个，时间不变",
        current=current,
        current_datetime=datetime(2026, 12, 19, 10, 0, tzinfo=CAMPUS_TIMEZONE),
    )
    assert patch.people_count == 15
    assert patch.date is None

