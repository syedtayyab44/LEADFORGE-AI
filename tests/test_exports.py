from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Lead


def test_excel_and_pdf_exports_apply_country_filter():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestSession() as db:
        db.add_all([
            Lead(company="London Plumbing Ltd", source_url="https://london.example/",
                 country="United Kingdom", city="London", category="Plumbing"),
            Lead(company="Lahore Electric Ltd", source_url="https://lahore.example/",
                 country="Pakistan", city="Lahore", category="Electrical"),
        ])
        db.commit()

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            excel = client.get("/api/leads/export.xlsx?country=United%20Kingdom")
            assert excel.status_code == 200
            assert "spreadsheetml" in excel.headers["content-type"]
            workbook = load_workbook(BytesIO(excel.content), read_only=True)
            rows = list(workbook.active.iter_rows(values_only=True))
            assert len(rows) == 2
            assert rows[1][0] == "London Plumbing Ltd"

            pdf = client.get("/api/leads/export.pdf?country=United%20Kingdom")
            assert pdf.status_code == 200
            assert pdf.headers["content-type"] == "application/pdf"
            assert pdf.content.startswith(b"%PDF-")
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
