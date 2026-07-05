from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import SupplierIQError
from app.models.recommendation import SupplierRecommendation
from app.models.supplier import Supplier
from app.models.supplier_score import SupplierYearlyScore
from app.schemas.recommendation import RecommendationListResponse, RecommendationOut, RecommendationUpdate
from app.services.gemini_service import generate_gemini_recommendations
from app.services.supplier_service import latest_year


def _to_out(recommendation: SupplierRecommendation) -> RecommendationOut:
    return RecommendationOut(
        id=recommendation.id,
        supplier_code=recommendation.supplier.supplier_code,
        supplier_name=recommendation.supplier.name,
        year=recommendation.year,
        recommendation_type=recommendation.recommendation_type,
        title=recommendation.title,
        message=recommendation.message,
        severity=recommendation.severity,  # type: ignore[arg-type]
        status=recommendation.status,  # type: ignore[arg-type]
        created_at=recommendation.created_at,
        updated_at=recommendation.updated_at,
    )


def _rules_for_score(supplier: Supplier, score: SupplierYearlyScore) -> list[dict[str, str]]:
    rules: list[dict[str, str]] = []
    if score.risk_category == "High":
        rules.append(
            {
                "type": "HIGH_RISK_REVIEW",
                "title": "Yüksek risk incelemesi başlat",
                "message": (
                    f"{supplier.name} yüksek risk kategorisinde. Düzeltici aksiyon planı ve "
                    "alternatif tedarik incelemesi başlatılmalı."
                ),
                "severity": "HIGH",
            }
        )
    if score.incidents_count >= 5:
        rules.append(
            {
                "type": "INCIDENT_REVIEW",
                "title": "Olay kök neden analizi yap",
                "message": (
                    f"{score.incidents_count} olay kaydedildi. Operasyon ve kalite ekipleriyle "
                    "kök neden analizi planlayın."
                ),
                "severity": "HIGH" if score.incidents_count >= 8 else "MEDIUM",
            }
        )
    if score.delivery_score < 60:
        rules.append(
            {
                "type": "DELIVERY_RECOVERY",
                "title": "Teslimat iyileştirme planı iste",
                "message": "Teslimat performansı 60 altında. Termin uyum hedefleri ve haftalık takip ritmi netleştirilmeli.",
                "severity": "MEDIUM",
            }
        )
    if score.sustainability_score < 60:
        rules.append(
            {
                "type": "SUSTAINABILITY_REVIEW",
                "title": "Sürdürülebilirlik kanıtlarını güncelle",
                "message": "Sürdürülebilirlik skoru zayıf. Güncel sertifika ve uyum kanıtları istenmeli.",
                "severity": "MEDIUM",
            }
        )
    if not rules:
        rules.append(
            {
                "type": "STANDARD_MONITORING",
                "title": "Standart izlemeyi sürdür",
                "message": f"{supplier.name} için ek risk aksiyonu gerekmiyor. Normal periyodik takip yeterli.",
                "severity": "LOW",
            }
        )
    return rules


def _recommendations_for_score(supplier: Supplier, score: SupplierYearlyScore) -> list[dict[str, str]]:
    return generate_gemini_recommendations(supplier, score, get_settings()) or _rules_for_score(supplier, score)


def generate_supplier_recommendations(db: Session, supplier_code: str, year: int | None) -> RecommendationListResponse:
    supplier = db.scalar(
        select(Supplier).options(joinedload(Supplier.country)).where(Supplier.supplier_code == supplier_code)
    )
    if not supplier:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier not found.", 404)
    selected_year = year or latest_year(db)
    if selected_year is None:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier score for the requested year was not found.", 404)
    score = db.scalar(
        select(SupplierYearlyScore).where(
            SupplierYearlyScore.supplier_id == supplier.id,
            SupplierYearlyScore.year == selected_year,
        )
    )
    if not score:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier score for the requested year was not found.", 404)
    for rule in _recommendations_for_score(supplier, score):
        recommendation = db.scalar(
            select(SupplierRecommendation).where(
                SupplierRecommendation.supplier_id == supplier.id,
                SupplierRecommendation.year == selected_year,
                SupplierRecommendation.recommendation_type == rule["type"],
            )
        )
        if not recommendation:
            recommendation = SupplierRecommendation(
                supplier=supplier,
                year=selected_year,
                recommendation_type=rule["type"],
                status="OPEN",
            )
            db.add(recommendation)
        recommendation.title = rule["title"]
        recommendation.message = rule["message"]
        recommendation.severity = rule["severity"]
    db.commit()
    return list_recommendations(db, supplier_code=supplier_code, year=selected_year, status_filter=None)


def list_recommendations(
    db: Session,
    *,
    supplier_code: str | None,
    year: int | None,
    status_filter: str | None,
) -> RecommendationListResponse:
    stmt = select(SupplierRecommendation).options(joinedload(SupplierRecommendation.supplier))
    count_stmt = select(func.count()).select_from(SupplierRecommendation).join(Supplier)
    if supplier_code:
        stmt = stmt.join(Supplier).where(Supplier.supplier_code == supplier_code)
        count_stmt = count_stmt.where(Supplier.supplier_code == supplier_code)
    if year is not None:
        stmt = stmt.where(SupplierRecommendation.year == year)
        count_stmt = count_stmt.where(SupplierRecommendation.year == year)
    if status_filter:
        stmt = stmt.where(SupplierRecommendation.status == status_filter)
        count_stmt = count_stmt.where(SupplierRecommendation.status == status_filter)
    recommendations = list(db.scalars(stmt.order_by(SupplierRecommendation.created_at.desc())))
    total = db.scalar(count_stmt) or 0
    return RecommendationListResponse(items=[_to_out(item) for item in recommendations], total=total)


def update_recommendation(db: Session, recommendation_id: int, payload: RecommendationUpdate) -> RecommendationOut:
    recommendation = db.scalar(
        select(SupplierRecommendation)
        .options(joinedload(SupplierRecommendation.supplier))
        .where(SupplierRecommendation.id == recommendation_id)
    )
    if not recommendation:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Recommendation not found.", 404)
    recommendation.status = payload.status
    db.commit()
    db.refresh(recommendation)
    return _to_out(recommendation)
