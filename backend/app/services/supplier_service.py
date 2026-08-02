from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import SupplierIQError
from app.models.supplier import Supplier
from app.models.supplier_score import SupplierYearlyScore
from app.models.supplier_workflow import SupplierRiskWorkflow
from app.schemas.dashboard import DashboardSummary, TopRiskSupplier
from app.schemas.supplier import CountryOut, SupplierDetail, SupplierListItem, SupplierListResponse, SupplierScoreOut, SupplierWorkflowOut, SupplierWorkflowUpdate


def latest_year(db: Session) -> int | None:
    return db.scalar(select(func.max(SupplierYearlyScore.year)))


def _score_out(score: SupplierYearlyScore) -> SupplierScoreOut:
    return SupplierScoreOut(
        year=score.year,
        financial_score=score.financial_score,
        delivery_score=score.delivery_score,
        quality_score=score.quality_score,
        regulatory_score=score.regulatory_score,
        sustainability_score=score.sustainability_score,
        erp_transactions=score.erp_transactions,
        incidents_count=score.incidents_count,
        mcdm_score=score.mcdm_score,
        risk_category=score.risk_category,
        formula_version=score.formula_version,
    )


def _country_out(supplier: Supplier) -> CountryOut:
    return CountryOut(name=supplier.country.name, iso_code=supplier.country.iso_code, region=supplier.country.region)


def _workflow_for_supplier(db: Session, supplier: Supplier) -> SupplierRiskWorkflow:
    if supplier.workflow:
        return supplier.workflow
    workflow = SupplierRiskWorkflow(supplier=supplier, status="ACTIVE", watchlist=False)
    db.add(workflow)
    db.flush()
    supplier.workflow = workflow
    return workflow


def _default_workflow_out() -> SupplierWorkflowOut:
    return SupplierWorkflowOut(status="ACTIVE", watchlist=False, owner=None, review_due_date=None, notes=None)


def _workflow_out(workflow: SupplierRiskWorkflow) -> SupplierWorkflowOut:
    return SupplierWorkflowOut(
        status=workflow.status,  # type: ignore[arg-type]
        watchlist=workflow.watchlist,
        owner=workflow.owner,
        review_due_date=workflow.review_due_date,
        notes=workflow.notes,
    )


def _workflow_out_for_supplier(supplier: Supplier) -> SupplierWorkflowOut:
    return _workflow_out(supplier.workflow) if supplier.workflow else _default_workflow_out()


def list_suppliers(
    db: Session,
    year: int | None,
    search: str | None,
    risk_category: str | None,
    country: str | None,
    sort_by: str,
    sort_direction: str,
    limit: int,
    offset: int,
) -> SupplierListResponse:
    selected_year = year or latest_year(db)
    if selected_year is None:
        return SupplierListResponse(items=[], total=0, limit=limit, offset=offset)

    sort_columns = {
        "mcdm_score": SupplierYearlyScore.mcdm_score,
        "financial_score": SupplierYearlyScore.financial_score,
        "delivery_score": SupplierYearlyScore.delivery_score,
        "quality_score": SupplierYearlyScore.quality_score,
        "regulatory_score": SupplierYearlyScore.regulatory_score,
        "sustainability_score": SupplierYearlyScore.sustainability_score,
        "incidents_count": SupplierYearlyScore.incidents_count,
        "supplier_code": Supplier.supplier_code,
    }
    if sort_by not in sort_columns:
        raise SupplierIQError("INVALID_QUERY_PARAMETER", f"Unsupported sort_by: {sort_by}.")

    stmt = (
        select(Supplier, SupplierYearlyScore)
        .join(SupplierYearlyScore)
        .options(joinedload(Supplier.country), joinedload(Supplier.workflow))
        .where(SupplierYearlyScore.year == selected_year)
    )
    count_stmt = select(func.count()).select_from(Supplier).join(SupplierYearlyScore).where(SupplierYearlyScore.year == selected_year)
    if search:
        pattern = f"%{search}%"
        predicate = or_(Supplier.supplier_code.ilike(pattern), Supplier.name.ilike(pattern))
        stmt = stmt.where(predicate)
        count_stmt = count_stmt.where(predicate)
    if risk_category:
        stmt = stmt.where(SupplierYearlyScore.risk_category == risk_category)
        count_stmt = count_stmt.where(SupplierYearlyScore.risk_category == risk_category)
    if country:
        stmt = stmt.where(Supplier.country.has(name=country))
        count_stmt = count_stmt.where(Supplier.country.has(name=country))
    order = asc(sort_columns[sort_by]) if sort_direction == "asc" else desc(sort_columns[sort_by])
    rows = db.execute(stmt.order_by(order).limit(limit).offset(offset)).all()
    total = db.scalar(count_stmt) or 0
    items = [
        SupplierListItem(
            supplier_code=supplier.supplier_code,
            name=supplier.name,
            country=_country_out(supplier),
            region=supplier.region,
            industry=supplier.industry,
            score=_score_out(score),
            workflow=_workflow_out_for_supplier(supplier),
        )
        for supplier, score in rows
    ]
    return SupplierListResponse(items=items, total=total, limit=limit, offset=offset)


def get_supplier_detail(db: Session, supplier_code: str, year: int | None) -> SupplierDetail:
    supplier = db.scalar(select(Supplier).options(joinedload(Supplier.country), joinedload(Supplier.workflow), selectinload(Supplier.yearly_scores)).where(Supplier.supplier_code == supplier_code))
    if not supplier:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier not found.", 404)
    history = sorted(supplier.yearly_scores, key=lambda score: score.year)
    selected_year_value = year or (history[-1].year if history else None)
    selected = next((score for score in history if score.year == selected_year_value), None)
    if not selected:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier score for the requested year was not found.", 404)
    return SupplierDetail(
        supplier_code=supplier.supplier_code,
        name=supplier.name,
        country=_country_out(supplier),
        region=supplier.region,
        industry=supplier.industry,
        selected_year=_score_out(selected),
        history=[_score_out(score) for score in history],
        workflow=_workflow_out_for_supplier(supplier),
    )


def update_supplier_workflow(db: Session, supplier_code: str, payload: SupplierWorkflowUpdate) -> SupplierWorkflowOut:
    supplier = db.scalar(select(Supplier).options(joinedload(Supplier.workflow)).where(Supplier.supplier_code == supplier_code))
    if not supplier:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Supplier not found.", 404)
    workflow = _workflow_for_supplier(db, supplier)
    fields = payload.model_fields_set
    if "status" in fields and payload.status is not None:
        workflow.status = payload.status
    if "watchlist" in fields and payload.watchlist is not None:
        workflow.watchlist = payload.watchlist
    if "owner" in fields:
        if payload.owner is None:
            workflow.owner = None
        else:
            workflow.owner = payload.owner.strip() or None
    if "review_due_date" in fields:
        workflow.review_due_date = payload.review_due_date
    if "notes" in fields:
        if payload.notes is None:
            workflow.notes = None
        else:
            workflow.notes = payload.notes.strip() or None
    db.commit()
    db.refresh(workflow)
    return _workflow_out(workflow)


def get_dashboard_summary(db: Session, year: int | None) -> DashboardSummary:
    selected_year = year or latest_year(db)
    if selected_year is None:
        return DashboardSummary(
            year=None,
            total_suppliers=0,
            high_risk_suppliers=0,
            average_mcdm_score=0,
            total_incidents=0,
            risk_distribution={"Low": 0, "Medium": 0, "High": 0},
            dimension_averages={"financial": 0, "delivery": 0, "quality": 0, "regulatory": 0, "sustainability": 0},
            top_risk_suppliers=[],
        )
    scores = db.scalars(select(SupplierYearlyScore).options(joinedload(SupplierYearlyScore.supplier).joinedload(Supplier.country)).where(SupplierYearlyScore.year == selected_year)).all()
    total = len(scores)
    if total == 0:
        return DashboardSummary(
            year=selected_year,
            total_suppliers=0,
            high_risk_suppliers=0,
            average_mcdm_score=0,
            total_incidents=0,
            risk_distribution={"Low": 0, "Medium": 0, "High": 0},
            dimension_averages={"financial": 0, "delivery": 0, "quality": 0, "regulatory": 0, "sustainability": 0},
            top_risk_suppliers=[],
        )
    distribution = {"Low": 0, "Medium": 0, "High": 0}
    for score in scores:
        distribution[score.risk_category] = distribution.get(score.risk_category, 0) + 1
    top = sorted(scores, key=lambda item: item.mcdm_score)[:5]
    return DashboardSummary(
        year=selected_year,
        total_suppliers=total,
        high_risk_suppliers=distribution.get("High", 0),
        average_mcdm_score=round(sum(score.mcdm_score for score in scores) / total, 1),
        total_incidents=sum(score.incidents_count for score in scores),
        risk_distribution=distribution,
        dimension_averages={
            "financial": round(sum(score.financial_score for score in scores) / total, 1),
            "delivery": round(sum(score.delivery_score for score in scores) / total, 1),
            "quality": round(sum(score.quality_score for score in scores) / total, 1),
            "regulatory": round(sum(score.regulatory_score for score in scores) / total, 1),
            "sustainability": round(sum(score.sustainability_score for score in scores) / total, 1),
        },
        top_risk_suppliers=[
            TopRiskSupplier(
                supplier_code=score.supplier.supplier_code,
                name=score.supplier.name,
                country=score.supplier.country.name,
                mcdm_score=score.mcdm_score,
                risk_category=score.risk_category,
                incidents_count=score.incidents_count,
            )
            for score in top
        ],
    )
