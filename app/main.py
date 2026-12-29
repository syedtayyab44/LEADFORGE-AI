import asyncio
import csv
import io
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from xml.sax.saxutils import escape
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from .config import get_settings
from .contact import discover_public_contacts
from .dashboard import DASHBOARD_HTML
from .db import get_db, init_db
from .emailer import send_lead_report
from .enrich import ai_categorize
from .models import Lead, SearchRun
from .locations import cities_for_country
from .schemas import LeadRunRequest
from .search import generate_search_queries, multi_query_search
from .verify import check_email, check_website_details, email_check_status, verification_status

app = FastAPI(
    title="LEADFORGE AI",
    version="1.3.0",
    description="Evidence-first business prospect discovery, qualification filters and transparent checks",
)


@app.on_event("startup")
def startup():
    init_db()


def opportunity_score(lead: Lead) -> int:
    """Digital/contact-gap priority; not predicted revenue or conversion likelihood."""
    score = 25
    if not lead.website:
        score += 35
    elif not lead.website_ok:
        score += 22
    if not lead.email:
        score += 20
    if not lead.phone:
        score += 10
    score += round((1 - max(0.0, min(1.0, lead.confidence or 0.0))) * 10)
    return min(100, max(0, score))


def evidence_score(lead: Lead) -> tuple[int, str]:
    """Score evidence coverage only; it is not a sales or mailbox-deliverability score."""
    score = 0
    reasons = []
    if lead.website_ok:
        score += 35
        reasons.append("+35 reachable website")
    if lead.email and lead.email_from_official_site and lead.email_syntax_ok and lead.mx_ok:
        score += 30
        reasons.append("+30 official-site email with syntax and MX checks")
    if lead.phone and lead.phone_status == "published_on_official_website_unverified":
        score += 15
        reasons.append("+15 phone published on official website (ownership not checked)")
    if lead.source_url:
        score += 10
        reasons.append("+10 source URL retained")
    if lead.contact_pages:
        score += 10
        reasons.append("+10 official contact/about page evidence")
    return min(score, 100), "; ".join(reasons) or "No verification evidence captured yet"


def serialize_lead(lead: Lead) -> dict:
    score, reasons = evidence_score(lead)
    return {
        "id": lead.id,
        "company": lead.company,
        "domain": lead.domain,
        "website": lead.website,
        "email": lead.email,
        "phone": lead.phone,
        "category": lead.category,
        "location": lead.location,
        "country": lead.country,
        "city": lead.city,
        "region": lead.region,
        "location_basis": lead.location_basis,
        "market_type": lead.target_market_type,
        "target_employee_range": lead.target_employee_range,
        "target_revenue_range": lead.target_revenue_range,
        "target_company_type": lead.target_company_type,
        "target_buyer_role": lead.target_buyer_role,
        "target_use_case": lead.target_use_case,
        "source_url": lead.source_url,
        "evidence": lead.evidence,
        "contact_pages": lead.contact_pages,
        "status": lead.status,
        "website_ok": bool(lead.website_ok),
        "website_status": lead.website_status or ("reachable" if lead.website_ok else "not_reachable"),
        "website_status_code": lead.website_status_code,
        "email_syntax_ok": bool(lead.email_syntax_ok),
        "mx_ok": bool(lead.mx_ok),
        "email_status": lead.email_status or email_check_status(lead.email, lead.email_syntax_ok, lead.mx_ok),
        "email_from_official_site": bool(lead.email_from_official_site),
        "mailbox_verified": False,
        "phone_status": lead.phone_status or ("not_found" if not lead.phone else "publicly_listed_unverified"),
        "linkedin_url": lead.linkedin_url,
        "linkedin_status": "linked_from_official_site" if lead.linkedin_url else "not_found",
        "confidence": round(float(lead.confidence or 0), 2),
        "evidence_score": score,
        "score_reasons": lead.score_reasons or reasons,
        "opportunity_score": opportunity_score(lead),
        "last_verified_at": lead.last_verified_at.isoformat() if lead.last_verified_at else None,
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
    }


def apply_lead_filters(
    db: Session,
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = None,
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
):
    query = db.query(Lead)
    if status:
        query = query.filter(Lead.status == status)
    if category:
        query = query.filter(Lead.category.ilike("%" + category.strip() + "%"))
    if country:
        query = query.filter(Lead.country.ilike("%" + country.strip() + "%"))
    if city:
        query = query.filter(Lead.city.ilike("%" + city.strip() + "%"))
    if market_type:
        query = query.filter(Lead.target_market_type == market_type)
    if employee_range:
        query = query.filter(Lead.target_employee_range == employee_range)
    if revenue_range:
        query = query.filter(Lead.target_revenue_range == revenue_range)
    if q:
        term = "%" + q.strip() + "%"
        query = query.filter(or_(
            Lead.company.ilike(term),
            Lead.domain.ilike(term),
            Lead.email.ilike(term),
            Lead.phone.ilike(term),
            Lead.location.ilike(term),
            Lead.category.ilike(term),
            Lead.city.ilike(term),
            Lead.country.ilike(term),
        ))
    return query


@app.get("/api/locations/cities")
def location_cities(country: str = Query(..., min_length=2, max_length=80)):
    """Return city choices scoped to the selected country."""
    return {"country": country, "cities": cities_for_country(country)}


@app.get("/api/health")
def health():
    settings = get_settings()
    if settings.database_url.startswith("postgresql"):
        storage = "postgresql"
    elif settings.database_url.startswith("sqlite") and "/tmp/" in settings.database_url:
        storage = "ephemeral_sqlite"
    else:
        storage = "sqlite"
    return {"ok": True, "service": "LEADFORGE AI", "version": app.version, "storage": storage}


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    total = db.query(func.count(Lead.id)).scalar() or 0
    verified = db.query(func.count(Lead.id)).filter(Lead.status == "verified_contact").scalar() or 0
    no_website = db.query(func.count(Lead.id)).filter(Lead.website.is_(None)).scalar() or 0
    with_email = db.query(func.count(Lead.id)).filter(Lead.email.is_not(None)).scalar() or 0
    with_phone = db.query(func.count(Lead.id)).filter(Lead.phone.is_not(None)).scalar() or 0
    with_contact = db.query(func.count(Lead.id)).filter(
        or_(Lead.email.is_not(None), Lead.phone.is_not(None))
    ).scalar() or 0
    reachable = db.query(func.count(Lead.id)).filter(Lead.website_ok.is_(True)).scalar() or 0
    mx_passed = db.query(func.count(Lead.id)).filter(Lead.mx_ok.is_(True)).scalar() or 0
    linkedin_sourced = db.query(func.count(Lead.id)).filter(Lead.linkedin_url.is_not(None)).scalar() or 0
    unique_companies = db.query(
        func.count(func.distinct(func.coalesce(Lead.domain, Lead.company)))
    ).scalar() or 0
    runs = db.query(func.count(SearchRun.id)).scalar() or 0
    discovered = db.query(func.coalesce(func.sum(SearchRun.found), 0)).scalar() or 0
    duplicates = db.query(func.coalesce(func.sum(SearchRun.duplicates_skipped), 0)).scalar() or 0
    invalid_links = db.query(func.coalesce(func.sum(SearchRun.invalid_links_skipped), 0)).scalar() or 0
    score_leads = db.query(Lead).all()
    average_evidence_score = round(sum(evidence_score(lead)[0] for lead in score_leads) / len(score_leads), 1) if score_leads else 0
    average_opportunity_score = round(sum(opportunity_score(lead) for lead in score_leads) / len(score_leads), 1) if score_leads else 0

    def grouped(column):
        rows = (
            db.query(column, func.count(Lead.id))
            .filter(column.is_not(None), column != "")
            .group_by(column)
            .order_by(func.count(Lead.id).desc())
            .limit(8)
            .all()
        )
        return [{"name": name, "count": count} for name, count in rows]

    return {
        "total": total,
        "unique_companies": unique_companies,
        "verified": verified,
        "needs_review": total - verified,
        "no_website": no_website,
        "with_email": with_email,
        "with_phone": with_phone,
        "with_contact": with_contact,
        "website_reachable": reachable,
        "email_mx_passed": mx_passed,
        "email_mailbox_verified": 0,
        "email_mailbox_not_checked": with_email,
        "phone_ownership_verified": 0,
        "linkedin_sourced": linkedin_sourced,
        "search_runs": runs,
        "discovered_results": discovered,
        "duplicates_skipped": duplicates,
        "invalid_links_skipped": invalid_links,
        "average_evidence_score": average_evidence_score,
        "average_opportunity_score": average_opportunity_score,
        "by_search_city": grouped(Lead.city),
        "by_industry": grouped(Lead.category),
        "by_country": grouped(Lead.country),
    }


@app.post("/api/leads/run")
async def run_leads(req: LeadRunRequest, db: Session = Depends(get_db)):
    extra_keywords = " ".join(
        part for part in (
            req.keywords,
            (req.employee_range + " employees") if req.employee_range else "",
            (req.revenue_range + " revenue") if req.revenue_range else "",
            req.company_type or "",
            req.buyer_role or "",
            req.use_case or "",
        ) if part
    )
    queries = generate_search_queries(
        category=req.category,
        city=req.city,
        country=req.country,
        market_type=req.market_type,
        keywords=extra_keywords,
    )
    query = " | ".join(queries)
    try:
        results = await multi_query_search(
            category=req.category,
            city=req.city,
            country=req.country,
            market_type=req.market_type,
            keywords=extra_keywords,
            limit=req.limit,
        )
    except Exception as exc:
        raise HTTPException(
            502, "Public search temporarily unavailable: " + type(exc).__name__ + ". Retry shortly."
        ) from exc

    saved = []
    skipped = 0
    invalid_links_skipped = 0
    candidates = []
    directory_hosts = (
        "google.com", "yelp.com", "facebook.com", "instagram.com", "linkedin.com",
        "yellowpages.com", "mapquest.com", "tripadvisor.com", "clutch.co",
        "glassdoor.com", "indeed.com", "crunchbase.com",
    )
    for item in results[:req.limit]:
        source = item.get("url", "")
        parsed = urlparse(source)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            invalid_links_skipped += 1
            continue
        domain = parsed.hostname.lower().removeprefix("www.")
        if any(domain == host or domain.endswith("." + host) for host in directory_hosts):
            skipped += 1
            continue
        duplicate = db.query(Lead).filter(Lead.domain == domain).first()
        if duplicate:
            skipped += 1
            continue
        candidates.append((item, source, domain, (item.get("title") or domain).strip()[:240],
                           item.get("content", "") or ""))

    semaphore = asyncio.Semaphore(12)

    async def process_candidate(candidate):
        item, source, domain, title, snippet = candidate
        website = urlparse(source).scheme + "://" + urlparse(source).netloc
        async with semaphore:
            website_ok, website_code = await check_website_details(website)
            contacts = (
                await discover_public_contacts(website)
                if website_ok
                else {"email": None, "phone": None, "linkedin_url": None, "evidence": "", "pages_checked": []}
            )
            # Only the official-site crawler can populate public contact fields.
            email = contacts["email"]
            syntax_ok, mx_ok = await asyncio.to_thread(check_email, email)
            email_from_official_site = bool(email)
            status = verification_status(email_from_official_site, website_ok, syntax_ok, mx_ok)
            email_status = email_check_status(email, syntax_ok, mx_ok)
            phone_status = (
                "published_on_official_website_unverified" if contacts["phone"] else "not_found"
            )
            category = await ai_categorize(title, snippet, req.category)
            evidence = (
                "Search result snippet:\\n" + snippet
                + "\\nOfficial-site contact evidence:\\n" + contacts["evidence"]
            )[:5000]
            confidence = round(
                0.35 * bool(website_ok)
                + 0.30 * bool(email_from_official_site and syntax_ok and mx_ok)
                + 0.15 * bool(contacts["phone"])
                + 0.10 * bool(source)
                + 0.10 * bool(contacts["pages_checked"]),
                2,
            )
            lead = Lead(
                company=title,
                domain=domain,
                website=website,
                email=email,
                phone=contacts["phone"],
                category=category,
                location=(req.full_location or req.country)[:180],
                country=req.country,
                city=req.city or None,
                target_market_type=req.market_type,
                target_employee_range=req.employee_range,
                target_revenue_range=req.revenue_range,
                target_company_type=req.company_type,
                target_buyer_role=req.buyer_role,
                target_use_case=req.use_case,
                location_basis="search_target",
                source_url=source,
                evidence=evidence,
                status=status,
                website_ok=website_ok,
                website_status="reachable" if website_ok else "not_reachable",
                website_status_code=website_code,
                email_syntax_ok=syntax_ok,
                mx_ok=mx_ok,
                email_status=email_status,
                email_from_official_site=email_from_official_site,
                phone_status=phone_status,
                linkedin_url=contacts["linkedin_url"],
                contact_pages="\\n".join(contacts["pages_checked"]),
                last_verified_at=datetime.now(timezone.utc),
                confidence=confidence,
            )
            lead.score_reasons = evidence_score(lead)[1]
            return lead

    processed = await asyncio.gather(*(process_candidate(candidate) for candidate in candidates))
    for lead in processed:
        db.add(lead)
        saved.append(lead)

    db.add(SearchRun(
        query=query, category=req.category, market_type=req.market_type,
        country=req.country, city=req.city, found=len(results), saved=len(saved),
        duplicates_skipped=skipped,
        invalid_links_skipped=invalid_links_skipped,
    ))
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(500, "Could not save leads. Check database configuration and retry.") from exc

    saved.sort(key=lambda lead: evidence_score(lead)[0], reverse=True)
    rows = [serialize_lead(lead) for lead in saved]
    emailed = False
    email_setup_required = False
    if req.send_email and rows:
        settings = get_settings()
        email_ready = all([
            settings.smtp_host, settings.smtp_username, settings.smtp_password,
            settings.smtp_from, settings.report_recipient,
        ])
        if email_ready:
            try:
                send_lead_report(rows)
                emailed = True
            except Exception as exc:
                raise HTTPException(500, "Leads saved but email delivery failed: " + type(exc).__name__) from exc
        else:
            email_setup_required = True

    return {
        "query": query, "found": len(results), "saved": len(rows), "skipped": skipped,
        "invalid_links_skipped": invalid_links_skipped,
        "emailed": emailed, "email_setup_required": email_setup_required, "leads": rows,
    }


@app.get("/api/leads")
def list_leads(
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = Query(None, pattern="^(B2B|B2C|Both)$"),
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
    sort: str = Query("newest", pattern="^(newest|opportunity|confidence|evidence|company)$"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = apply_lead_filters(db, status, category, country, city, market_type, employee_range, revenue_range, q)
    if sort == "company":
        query = query.order_by(Lead.company.asc())
    elif sort == "confidence":
        query = query.order_by(Lead.confidence.desc())
    else:
        query = query.order_by(desc(Lead.created_at))
    rows = [serialize_lead(lead) for lead in query.offset(offset).limit(limit).all()]
    if sort == "opportunity":
        rows.sort(key=lambda row: row["opportunity_score"], reverse=True)
    elif sort == "evidence":
        rows.sort(key=lambda row: row["evidence_score"], reverse=True)
    return rows


def csv_safe(value):
    if value is None:
        return ""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


@app.get("/api/leads/export.csv")
def export_csv(
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = Query(None, pattern="^(B2B|B2C|Both)$"),
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    leads = apply_lead_filters(db, status, category, country, city, market_type, employee_range, revenue_range, q).order_by(desc(Lead.created_at)).all()
    fields = [
        "company", "domain", "website", "email", "phone", "category",
        "country", "city", "region", "location", "location_basis", "market_type",
        "target_employee_range", "target_revenue_range", "target_company_type",
        "target_buyer_role", "target_use_case", "source_url", "contact_pages",
        "status", "website_status", "website_status_code", "email_status",
        "email_from_official_site", "phone_status", "linkedin_url",
        "confidence", "evidence_score", "score_reasons", "opportunity_score",
        "last_verified_at", "evidence",
    ]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for lead in leads:
        row = serialize_lead(lead)
        writer.writerow({key: csv_safe(row.get(key)) for key in fields})
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=leadforge-leads.csv"},
    )




EXPORT_FIELDS = [
    "company", "domain", "website", "email", "phone", "category",
    "country", "city", "region", "location", "location_basis", "market_type",
    "target_employee_range", "target_revenue_range", "target_company_type",
    "target_buyer_role", "target_use_case", "source_url", "contact_pages",
    "status", "website_status", "website_status_code", "email_status",
    "email_from_official_site", "phone_status", "linkedin_url",
    "confidence", "evidence_score", "score_reasons", "opportunity_score",
    "last_verified_at", "evidence",
)


def _filtered_export_leads(
    db: Session,
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = None,
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
):
    leads = apply_lead_filters(
        db, status, category, country, city, market_type,
        employee_range, revenue_range, q,
    ).all()
    leads.sort(key=lambda lead: evidence_score(lead)[0], reverse=True)
    return leads


@app.get("/api/leads/export.xlsx")
def export_xlsx(
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = Query(None, pattern="^(B2B|B2C|Both)$"),
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    """Export filtered lead records and evidence to an Excel workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    leads = _filtered_export_leads(
        db, status, category, country, city, market_type,
        employee_range, revenue_range, q,
    )
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "LEADFORGE Leads"
    sheet.append(EXPORT_FIELDS)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="35245F")
    for lead in leads:
        row = serialize_lead(lead)
        sheet.append([csv_safe(row.get(field)) for field in EXPORT_FIELDS])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column in sheet.columns:
        letter = column[0].column_letter
        max_length = max((len(str(cell.value or "")) for cell in column[:100]), default=12)
        sheet.column_dimensions[letter].width = min(max(max_length + 2, 12), 48)
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="leadforge-leads.xlsx"'},
    )


@app.get("/api/leads/export.pdf")
def export_pdf(
    status: str | None = None,
    category: str | None = None,
    country: str | None = None,
    city: str | None = None,
    market_type: str | None = Query(None, pattern="^(B2B|B2C|Both)$"),
    employee_range: str | None = None,
    revenue_range: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    """Export filtered leads with source and evidence snippets to a PDF report."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    leads = _filtered_export_leads(
        db, status, category, country, city, market_type,
        employee_range, revenue_range, q,
    )
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A3),
        rightMargin=18, leftMargin=18, topMargin=20, bottomMargin=20,
    )
    styles = getSampleStyleSheet()
    small = ParagraphStyle(
        "LeadForgeSmall", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=6.5, leading=8, spaceAfter=0,
    )
    story = [
        Paragraph("LEADFORGE AI — Evidence-first lead export", styles["Title"]),
        Paragraph(f"Records: {len(leads)} · Sorted by evidence score (highest first)", styles["Normal"]),
        Spacer(1, 10),
    ]
    data = [[
        "Company", "Category", "Location", "Website", "Public email",
        "Public phone", "Evidence", "Source URL", "Evidence snippet",
    ]]
    for lead in leads:
        row = serialize_lead(lead)
        def cell(value, max_chars=700):
            text_value = str(value or "")[:max_chars]
            return Paragraph(escape(text_value).replace("\n", "<br/>"), small)
        data.append([
            cell(row.get("company"), 160),
            cell(row.get("category"), 100),
            cell(", ".join(str(x) for x in (row.get("city"), row.get("country")) if x), 100),
            cell(row.get("website"), 180),
            cell(row.get("email"), 120),
            cell(row.get("phone"), 80),
            cell(f"{row.get('evidence_score', 0)}/100", 20),
            cell(row.get("source_url"), 220),
            cell(row.get("evidence"), 700),
        ])
    table = Table(
        data,
        repeatRows=1,
        colWidths=[95, 85, 90, 125, 105, 80, 48, 155, 250],
        hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#35245F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    doc.build(story)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="leadforge-leads.pdf"'},
    )


@app.post("/api/reports/email")
def email_report(db: Session = Depends(get_db)):
    leads = db.query(Lead).order_by(desc(Lead.created_at)).all()
    rows = [serialize_lead(lead) for lead in leads]
    try:
        send_lead_report(rows)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"sent": True, "count": len(rows)}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(DASHBOARD_HTML)
