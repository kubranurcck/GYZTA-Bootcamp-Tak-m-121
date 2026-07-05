from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import Settings
from app.models.supplier import Supplier
from app.models.supplier_score import SupplierYearlyScore

logger = logging.getLogger(__name__)

ALLOWED_SEVERITIES = {"LOW", "MEDIUM", "HIGH"}


def _prompt_for_supplier(supplier: Supplier, score: SupplierYearlyScore) -> str:
    return f"""
You are SupplierIQ, a supplier risk management assistant for procurement teams.
Create concise supplier risk recommendations from the audited backend scores below.

Supplier:
- Code: {supplier.supplier_code}
- Name: {supplier.name}
- Country: {supplier.country.name if supplier.country else "Unknown"}
- Region: {supplier.region or "Unknown"}
- Industry: {supplier.industry or "Unknown"}

Selected year score:
- Year: {score.year}
- Financial: {score.financial_score}
- Delivery: {score.delivery_score}
- Quality: {score.quality_score}
- Regulatory: {score.regulatory_score}
- Sustainability: {score.sustainability_score}
- ERP transactions: {score.erp_transactions}
- Incidents: {score.incidents_count}
- MCDM score: {score.mcdm_score}
- Risk category: {score.risk_category}
- Formula version: {score.formula_version}

Return only JSON with this shape:
[
  {{
    "recommendation_type": "SHORT_UPPERCASE_CODE",
    "title": "short Turkish title",
    "message": "one or two Turkish sentences with concrete procurement action",
    "severity": "LOW|MEDIUM|HIGH"
  }}
]

Rules:
- Return 2 to 4 recommendations.
- Do not invent live news, legal facts, external country-risk data, or private information.
- Keep actions deterministic and auditable from the scores above.
- Use Turkish text for title and message.
""".strip()


def _extract_text(payload: dict[str, Any]) -> str:
    parts = payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    return "".join(str(part.get("text", "")) for part in parts).strip()


def _parse_recommendations(text: str) -> list[dict[str, str]]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    raw = json.loads(cleaned)
    if not isinstance(raw, list):
        return []
    recommendations: list[dict[str, str]] = []
    for item in raw[:4]:
        if not isinstance(item, dict):
            continue
        rec_type = str(item.get("recommendation_type") or item.get("type") or "").strip().upper()
        title = str(item.get("title") or "").strip()
        message = str(item.get("message") or "").strip()
        severity = str(item.get("severity") or "MEDIUM").strip().upper()
        if not rec_type or not title or not message:
            continue
        if severity not in ALLOWED_SEVERITIES:
            severity = "MEDIUM"
        recommendations.append(
            {
                "type": rec_type[:80],
                "title": title[:255],
                "message": message,
                "severity": severity,
            }
        )
    return recommendations


def generate_gemini_recommendations(
    supplier: Supplier,
    score: SupplierYearlyScore,
    settings: Settings,
) -> list[dict[str, str]]:
    if not settings.gemini_api_key:
        return []

    url = f"{settings.gemini_api_base_url.rstrip('/')}/models/{settings.gemini_model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": _prompt_for_supplier(supplier, score)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    try:
        with httpx.Client(timeout=settings.gemini_timeout_seconds) as client:
            response = client.post(url, headers={"x-goog-api-key": settings.gemini_api_key}, json=payload)
            response.raise_for_status()
        return _parse_recommendations(_extract_text(response.json()))
    except (httpx.HTTPError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        logger.warning("Gemini recommendation generation failed; falling back to rules.", exc_info=True)
        return []
