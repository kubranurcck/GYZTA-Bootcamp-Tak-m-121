from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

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


def _settings(api_key: str | None = "test-key") -> SimpleNamespace:
    return SimpleNamespace(
        gemini_api_key=api_key,
        gemini_model="gemini-test",
        gemini_api_base_url="https://gemini.example/v1beta",
        gemini_timeout_seconds=1,
    )


class FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self.payload


class FakeClient:
    requests: list[dict[str, Any]] = []

    def __init__(self, timeout: float) -> None:
        self.timeout = timeout

    def __enter__(self) -> "FakeClient":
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
