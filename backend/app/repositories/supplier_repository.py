from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.country import Country
from app.models.supplier import Supplier


def get_or_create_country(db: Session, name: str, region: str | None = None) -> Country:
    country = db.scalar(select(Country).where(Country.name == name))
    if country:
        if region and not country.region:
            country.region = region
        return country
    country = Country(name=name, region=region)
    db.add(country)
    db.flush()
    return country


def get_or_create_supplier(db: Session, code: str, name: str, country: Country, region: str | None, industry: str | None) -> Supplier:
    supplier = db.scalar(select(Supplier).where(Supplier.supplier_code == code))
    if supplier:
        supplier.name = name
        supplier.country = country
        supplier.region = region
        supplier.industry = industry
        return supplier
    supplier = Supplier(supplier_code=code, name=name, country=country, region=region, industry=industry)
    db.add(supplier)
    db.flush()
    return supplier
