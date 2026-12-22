from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Float, Boolean, UniqueConstraint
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
