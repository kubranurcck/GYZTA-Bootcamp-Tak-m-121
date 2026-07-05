from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class CountryRiskProfile(Base):
    __tablename__ = "country_risk_profiles"
    __table_args__ = (
        CheckConstraint("political_score >= 0 AND political_score <= 100", name="ck_country_risk_political_range"),
        CheckConstraint("economic_score >= 0 AND economic_score <= 100", name="ck_country_risk_economic_range"),
        CheckConstraint("logistics_score >= 0 AND logistics_score <= 100", name="ck_country_risk_logistics_range"),
        CheckConstraint("natural_disaster_score >= 0 AND natural_disaster_score <= 100", name="ck_country_risk_natural_range"),
        CheckConstraint("trade_score >= 0 AND trade_score <= 100", name="ck_country_risk_trade_range"),
        CheckConstraint("currency_score >= 0 AND currency_score <= 100", name="ck_country_risk_currency_range"),
        CheckConstraint("category IN ('Low', 'Medium', 'High', 'Critical')", name="ck_country_risk_category"),
        CheckConstraint("trend IN ('Improving', 'Stable', 'Worsening')", name="ck_country_risk_trend"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id"), unique=True, nullable=False, index=True)
    political_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    economic_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    logistics_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    natural_disaster_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    trade_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    currency_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, default=35)
    category: Mapped[str] = mapped_column(String(20), nullable=False, default="Low")
    trend: Mapped[str] = mapped_column(String(20), nullable=False, default="Stable")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    country = relationship("Country", back_populates="risk_profile")
