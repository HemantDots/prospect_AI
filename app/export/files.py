import csv
import io

from openpyxl import Workbook

from app.models import Company

COLUMNS = ["Business name", "Website", "Industry", "Services", "Address", "Phone", "Segment", "Contact name", "Contact role",
           "Contact email", "Email status", "AI score", "Band", "Lead finding", "Fix", "Opening line"]
PHONE = COLUMNS.index("Phone")  # phonenumbers formats it as +61 …; a quote prefix would corrupt it


def _cell(v):
    """Text from other people's websites must not run as a formula when the client opens the file."""
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v


def rows(companies: list[Company]) -> list[list]:
    out = []
    for c in companies:
        if c.status == "excluded":
            continue
        ct, au = c.primary_contact, c.latest_audit
        lead = (au.primary_findings[0] if au and au.primary_findings else {})
        out.append([v if i == PHONE else _cell(v) for i, v in enumerate((c.name, c.website, c.industry, "; ".join(c.services), c.address, c.phone, c.segment,
                    ct.name if ct else "", ct.role if ct else "", ct.email if ct else "", ct.email_status if ct else "",
                    au.score if au else "", au.band if au else "", lead.get("name", ""), lead.get("fix", ""), au.opening_line if au else ""))])
    return out


def to_csv(companies: list[Company]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLUMNS)
    w.writerows(rows(companies))
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(companies: list[Company]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Prospects"
    ws.append(COLUMNS)
    for r in rows(companies):
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
