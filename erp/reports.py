from io import BytesIO
from textwrap import wrap

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


def pdf(a, section):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle("Northline | " + section)

    def page():
        c.setFillColorRGB(0.06, 0.18, 0.25)
        c.rect(0, 735, 600, 110, fill=1, stroke=0)
        c.setFillColorRGB(0.42, 0.91, 0.78)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, 804, "NORTHLINE    /    BUSINESS INTELLIGENCE")
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 22)
        c.drawString(40, 763, section + " report")
        c.setFont("Helvetica", 10)
        c.drawRightString(550, 765, a.period)
        c.setFillColorRGB(0.12, 0.27, 0.34)
        c.drawString(
            40,
            30,
            "USD   /   Training workspace   /   Synthetic baseline + local imports",
        )
        c.drawRightString(550, 30, str(c.getPageNumber()))
        return 704

    y = page()

    def line(value, bold=False):
        nonlocal y
        for part in wrap(value, 80 if bold else 97):
            if y < 65:
                c.showPage()
                y = page()
            c.setFont("Helvetica-Bold" if bold else "Helvetica", 12 if bold else 10)
            c.drawString(40, y, part)
            y -= 19

    if section == "Executive":
        line("Executive summary", True)
        line(
            f"Completed orders generated {a.overview['Revenue']} in sales. After cost of sales and operating expenses, net profit was {a.overview['Net profit']} ({a.kpi['Finance']['Profit margin']} margin)."
        )
        line(
            f"Closing receivables were {a.kpi['Finance']['Outstanding']}. {len(a.low)} products closed below their minimum stock level."
        )
        y -= 10
    for name, items in a.kpi.items():
        if section not in ["Executive", name]:
            continue
        line(name, True)
        for k, v in items.items():
            line(f"{k}    {v}")
        y -= 10
    line("Company-wide priorities", True)
    for item in a.alerts:
        line(" / ".join(item.values()))
    line(
        "Sales use completed orders. Profit deducts standard cost and operating expenses. Stock, outstanding payments and pending deliveries are end-date balances. Staffing uses the fixed roster."
    )
    c.save()
    return buf.getvalue()
