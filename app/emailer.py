import csv, io, smtplib
from email.message import EmailMessage
from .config import get_settings

def send_lead_report(leads: list[dict], recipient: str | None = None) -> None:
    s = get_settings()
    target = recipient or s.report_recipient
    if not all([s.smtp_host, s.smtp_username, s.smtp_password, s.smtp_from, target]):
        raise RuntimeError("Configure SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM and REPORT_RECIPIENT.")
    output = io.StringIO()
    fields = ["company","category","location","website","email","phone","status","confidence","source_url","evidence"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(leads)
    msg = EmailMessage()
    msg["Subject"] = f"LEADFORGE AI: {len(leads)} lead discoveries"
    msg["From"] = s.smtp_from
    msg["To"] = target
    msg.set_content(
        f"Attached are {len(leads)} discovered business leads. Review source evidence before outreach. "
        "'verified_contact' means public contact evidence, reachable website, valid email syntax and MX passed; "
        "it does not guarantee mailbox ownership or deliverability."
    )
    msg.add_attachment(output.getvalue().encode("utf-8-sig"), maintype="text", subtype="csv", filename="leadforge-leads.csv")
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as server:
        if s.smtp_use_tls:
            server.starttls()
        server.login(s.smtp_username, s.smtp_password)
        server.send_message(msg)
