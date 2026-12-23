from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def utcnow():
    return datetime.now(timezone.utc)

class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (UniqueConstraint("domain", "source_url", name="uq_lead_domain_source"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    company: Mapped[str] = mapped_column(String(240), index=True)
    domain: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    website: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), index=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    category: Mapped[str] = mapped_column(String(120), index=True, default="Uncategorized")
    location: Mapped[str] = mapped_column(String(180), default="")
    source_url: Mapped[str] = mapped_column(String(1200))
    evidence: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), index=True, default="discovered")
    website_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    email_syntax_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    mx_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    # These are search targets, not asserted company facts.
    target_market_type: Mapped[str] = mapped_column(String(12), default="B2B", index=True)
    country: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_employee_range: Mapped[str | None] = mapped_column(String(40), nullable=True)
    target_revenue_range: Mapped[str | None] = mapped_column(String(60), nullable=True)
    target_company_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    target_buyer_role: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_use_case: Mapped[str | None] = mapped_column(String(180), nullable=True)
    location_basis: Mapped[str] = mapped_column(String(40), default="search_target")
    # Each verification dimension remains independent.
    website_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    website_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    email_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    email_from_official_site: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    contact_pages: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    score_reasons: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SearchRun(Base):
    __tablename__ = "search_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    query: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(120), index=True)
    market_type: Mapped[str] = mapped_column(String(12), default="B2B")
    country: Mapped[str] = mapped_column(String(80), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    found: Mapped[int] = mapped_column(Integer, default=0)
    saved: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    invalid_links_skipped: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
