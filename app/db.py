from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import get_settings

class Base(DeclarativeBase):
    pass

def make_engine():
    url = get_settings().database_url
    kwargs = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=kwargs, pool_pre_ping=True)

engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def init_db():
    from . import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # create_all does not alter existing tables; these additive migrations keep old DBs compatible.
    additions = {
        "target_market_type": "VARCHAR(12) NOT NULL DEFAULT 'B2B'",
        "country": "VARCHAR(80)", "city": "VARCHAR(100)", "region": "VARCHAR(100)",
        "target_employee_range": "VARCHAR(40)", "target_revenue_range": "VARCHAR(60)",
        "target_company_type": "VARCHAR(40)", "target_buyer_role": "VARCHAR(100)",
        "target_use_case": "VARCHAR(180)",
        "location_basis": "VARCHAR(40) NOT NULL DEFAULT 'search_target'",
        "website_status": "VARCHAR(30)", "website_status_code": "INTEGER",
        "email_status": "VARCHAR(40)",
        "email_from_official_site": "BOOLEAN NOT NULL DEFAULT FALSE",
        "phone_status": "VARCHAR(50)", "linkedin_url": "VARCHAR(1000)",
        "contact_pages": "TEXT", "last_verified_at": "TIMESTAMP", "score_reasons": "TEXT",
    }
    existing = {column["name"] for column in inspect(engine).get_columns("leads")}
    search_run_columns = {column["name"] for column in inspect(engine).get_columns("search_runs")}
    with engine.begin() as connection:
        for name, sql_type in additions.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE leads ADD COLUMN {name} {sql_type}"))
        if "invalid_links_skipped" not in search_run_columns:
            connection.execute(text("ALTER TABLE search_runs ADD COLUMN invalid_links_skipped INTEGER NOT NULL DEFAULT 0"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
