from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, ClassVar, Self

from app.services import gemini_service


def _supplier() -> SimpleNamespace:
    return SimpleNamespace(
        supplier_code="SUP-TR-01",
        name="Anka Metal",
        country=SimpleNamespace(name="Türkiye"),
        region="EMEA",
        industry="Metal",
    )


def _score() -> SimpleNamespace:
    return SimpleNamespace(
        year=2026,
        financial_score=52,
        delivery_score=49,
        quality_score=58,
        regulatory_score=61,
        sustainability_score=44,
        erp_transactions=180,
        incidents_count=6,
        mcdm_score=52.85,
        risk_category="High",
        formula_version="MCDM_V1",
    )


def _settings(
    api_key: str | None = "test-key",
    *,
    anthropic_api_key: str | None = None,
    claude_api_key: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        gemini_api_key=api_key,
        gemini_model="gemini-test",
        gemini_api_base_url="https://gemini.example/v1beta",
        gemini_timeout_seconds=1,
        anthropic_api_key=anthropic_api_key,
        claude_api_key=claude_api_key,
        claude_model="claude-test-model",
        active_ai_api_key=anthropic_api_key or claude_api_key or api_key,
    )


class FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.is_success = True

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self.payload


class FakeClient:
    requests: ClassVar[list[dict[str, Any]]] = []

    def __init__(self, timeout: float) -> None:
        self.timeout = timeout

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def post(self, url: str, *, headers: dict[str, str], json: dict[str, Any]) -> FakeResponse:
        self.__class__.requests.append({"url": url, "headers": headers, "json": json, "timeout": self.timeout})
        recommendations = [
            {
                "recommendation_type": "DELIVERY_ACTION",
                "title": "Teslimat planını sıkılaştır",
                "message": "Düşük teslimat skoru için haftalık termin takibi başlatın.",
                "severity": "HIGH",
            },
            {
                "type": "SUSTAINABILITY_ACTION",
                "title": "Kanıtları yenile",
                "message": "Sürdürülebilirlik belgelerini tedarikçiden tekrar isteyin.",
                "severity": "unexpected",
            },
        ]
        if "anthropic.com" in url:
            return FakeResponse({"content": [{"type": "text", "text": json_module_dumps(recommendations)}]})
        return FakeResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json_module_dumps(recommendations),
                                }
                            ]
                        }
                    }
                ]
            }
        )


def json_module_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def test_generate_gemini_recommendations_posts_expected_payload(monkeypatch) -> None:
    FakeClient.requests = []
    monkeypatch.setattr(gemini_service.httpx, "Client", FakeClient)

    result = gemini_service.generate_gemini_recommendations(_supplier(), _score(), _settings())

    assert result == [
        {
            "type": "DELIVERY_ACTION",
            "title": "Teslimat planını sıkılaştır",
            "message": "Düşük teslimat skoru için haftalık termin takibi başlatın.",
            "severity": "HIGH",
        },
        {
            "type": "SUSTAINABILITY_ACTION",
            "title": "Kanıtları yenile",
            "message": "Sürdürülebilirlik belgelerini tedarikçiden tekrar isteyin.",
            "severity": "MEDIUM",
        },
    ]
    request = FakeClient.requests[0]
    assert request["url"] == "https://gemini.example/v1beta/models/gemini-test:generateContent"
    assert request["headers"] == {"x-goog-api-key": "test-key"}
    assert request["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "Anka Metal" in request["json"]["contents"][0]["parts"][0]["text"]


def test_generate_gemini_recommendations_without_api_key_returns_empty_list() -> None:
    assert gemini_service.generate_gemini_recommendations(_supplier(), _score(), _settings(api_key=None)) == []


def test_generate_recommendations_uses_claude_when_anthropic_key_present(monkeypatch) -> None:
    FakeClient.requests = []
    monkeypatch.setattr(gemini_service.httpx, "Client", FakeClient)

    result = gemini_service.generate_gemini_recommendations(
        _supplier(), _score(), _settings(api_key=None, anthropic_api_key="sk-ant-test-key")
    )

    assert result == [
        {
            "type": "DELIVERY_ACTION",
            "title": "Teslimat planını sıkılaştır",
            "message": "Düşük teslimat skoru için haftalık termin takibi başlatın.",
            "severity": "HIGH",
        },
        {
            "type": "SUSTAINABILITY_ACTION",
            "title": "Kanıtları yenile",
            "message": "Sürdürülebilirlik belgelerini tedarikçiden tekrar isteyin.",
            "severity": "MEDIUM",
        },
    ]
    request = FakeClient.requests[0]
    assert request["url"] == "https://api.anthropic.com/v1/messages"
    assert request["headers"]["x-api-key"] == "sk-ant-test-key"
    assert request["headers"]["anthropic-version"] == "2023-06-01"
    assert request["json"]["model"] == "claude-test-model"
    assert request["json"]["max_tokens"] == 1024
    assert request["json"]["messages"][0]["role"] == "user"
    assert "Anka Metal" in request["json"]["messages"][0]["content"]


def test_generate_recommendations_uses_claude_for_sk_ant_key_in_gemini_field(monkeypatch) -> None:
    FakeClient.requests = []
    monkeypatch.setattr(gemini_service.httpx, "Client", FakeClient)

    gemini_service.generate_gemini_recommendations(_supplier(), _score(), _settings(api_key="sk-ant-migrated"))

    assert FakeClient.requests[0]["url"] == "https://api.anthropic.com/v1/messages"


def test_parse_recommendations_handles_markdown_fenced_json() -> None:
    payload = [
        {
            "recommendation_type": "INCIDENT_REVIEW",
            "title": "Olay analizi",
            "message": "Kök neden analizi planlayın.",
            "severity": "LOW",
        }
    ]
    fenced = "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"

    assert gemini_service._parse_recommendations(fenced) == [
        {
            "type": "INCIDENT_REVIEW",
            "title": "Olay analizi",
            "message": "Kök neden analizi planlayın.",
            "severity": "LOW",
        }
    ]


def test_parse_recommendations_returns_empty_for_non_list_json() -> None:
    assert gemini_service._parse_recommendations(json.dumps({"recommendation_type": "X", "title": "T", "message": "M"})) == []
