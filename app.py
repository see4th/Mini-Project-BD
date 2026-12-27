"""Northline | local ERP intelligence workspace."""

import hmac
import logging
import os
from io import BytesIO

import pandas as pd
import streamlit as st

from erp.analytics import Analysis
from erp.assistant import answer
from erp.db import connect, initialize, read
from erp.imports import FIELDS, import_rows, quality
from erp.reports import pdf
from erp.sample import END, START
from erp.ui import alerts, department, grid, overview, plot

st.set_page_config(
    page_title="Northline | ERP", page_icon=":material/analytics:", layout="wide"
)
st.markdown(
    """<style>
.block-container{max-width:1520px;padding:3.6rem 3.8% 4rem}
[data-testid=stSidebar]{border:0}
[data-testid=stSidebar] [role=radiogroup]{gap:4px}
[data-testid=stSidebar] [role=radiogroup] label{padding:9px 12px;border-radius:8px;width:100%}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#235369;color:#8bf2d6}
[data-testid=stSidebar] [role=radiogroup] label:hover{background:#25475b}
[data-testid=stMetric],[data-testid=stVerticalBlockBorderWrapper]{background:white;border-radius:14px;border-color:#dfe7ec}
[data-testid=stMetric]{padding:17px 19px;box-shadow:0 3px 8px #102d4005}
[data-testid=stMetricValue]{font-weight:650;font-size:clamp(20px,2vw,34px);letter-spacing:-.04em}
h1{letter-spacing:-.045em;font-size:2.1rem}
h3{font-size:1.16rem}
.eyebrow{color:#137664;letter-spacing:.15em;font-size:11px;font-weight:750}
.brand{font-size:25px;font-weight:750;letter-spacing:-.04em;margin-bottom:24px}
.brand span{color:#65e8c8}
</style>""",
    unsafe_allow_html=True,
)


def login():
    passwords = {
        role: os.getenv("ERP_" + role.upper() + "_PASSWORD")
        for role in ["Admin", "Viewer"]
    }
    if not any(passwords.values()):
        return "Admin"
    if "role" not in st.session_state:
        with st.form("login"):
            role = st.selectbox("Role", passwords.keys())
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in"):
                if passwords[role] and hmac.compare_digest(
                    pw.encode(), passwords[role].encode()
                ):
                    st.session_state.role = role
                    st.rerun()
                st.error("Invalid credentials.")
        st.stop()
    if st.sidebar.button("Sign out"):
        st.session_state.clear()
        st.rerun()
    return st.session_state.role


@st.cache_resource
def database():
    engine = connect()
    initialize(engine)
    return engine


def chat(a):
    st.caption(
        "AI tools · questions and selected results go to your provider."
        if os.getenv("OPENAI_API_KEY")
        else "Offline demo · local rules and verified calculations. No API key configured."
    )
    st.info(
        "Questions use the sidebar period and company-wide totals. Change the dates here before asking about another period."
    )
    history = st.session_state.setdefault("history", [])
    suggested = None
    for col, q in zip(
        st.columns(3),
        [
            "Compare sales by region",
            "Which products need restocking?",
            "Generate an executive summary",
        ],
    ):
        if col.button(q, width="stretch"):
            suggested = q
    if st.button("Clear conversation"):
        history.clear()

    def show(q, mode, text):
        st.chat_message("user").text(q)
        with st.chat_message("assistant"):
            st.caption(mode)
            st.markdown(text)

    for q, mode, text, _ in history:
        show(q, mode, text)
    question = (
        st.chat_input(
            "Ask about sales, stock, finance, staff or purchases…", max_chars=500
        )
        or suggested
    )
    if question:
        with st.spinner("Checking ERP records…"):
            result = answer(a, question, history[-1][-1] if history else None)
        history.append((question, *result))
        del history[:-30]
        show(question, *result[:2])


def reports(a):
    section = st.selectbox("Report scope", ["Executive", *a.kpi])
    frames = {
        "Executive": {"Monthly results": a.trend, "Annual results": a.yearly},
        "Sales": {"Orders": a.orders, "Products": a.products, "Regions": a.regions},
        "Inventory": {"Balances": a.stock, "Movements": a.moves},
        "Finance": {"Ledger": a.ledger, "Outstanding": a.open, "Expenses": a.expenses},
        "People": {"Team summary": a.departments, "Attendance": a.rates},
        "Procurement": {"Purchases": a.purchases, "Suppliers": a.suppliers},
    }
    label = st.selectbox("Analytical table", frames[section].keys())
    df = frames[section][label]
    l, r = st.columns(2)
    l.download_button(
        "Download PDF report",
        pdf(a, section),
        section + ".pdf",
        "application/pdf",
        on_click="ignore",
        type="primary",
    )
    r.download_button(
        "Download CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        label + ".csv",
        "text/csv",
        on_click="ignore",
    )
    st.dataframe(df, hide_index=True, width="stretch")
    if section == "Executive":
        st.markdown(answer_summary(a))
        alerts(a)


def answer_summary(a):
    return " · ".join(f"**{k}** {v}" for k, v in a.overview.items()).replace("$", r"\$")


def manage(engine, data, a):
    upload, inspect, eda = st.tabs(
        ["Import CSV", "Data quality", "Explore distributions"]
    )
    with upload:
        name = st.selectbox("Append to", ["expenses", "orders"])
        st.caption(
            "New orders enter as pending. Use existing customer and product IDs. Expenses affect profit immediately. Use unique IDs and whole USD."
        )
        example = (
            "100001,2025-12-31,Freight,120,SHIP-100001"
            if name == "expenses"
            else "100001,2025-12-31,1,2,3,250"
        )
        st.download_button(
            "CSV template",
            ",".join(FIELDS[name]) + "\n" + example + "\n",
            name + ".csv",
        )
        file = st.file_uploader(
            "CSV · up to 1,000 rows",
            type="csv",
            key=name + str(st.session_state.get("version", 0)),
        )
        if file:
            try:
                raw = file.getvalue()
                preview = pd.read_csv(BytesIO(raw), keep_default_na=False)
                st.dataframe(preview.head(20))
                st.caption(
                    f"Missing cells: {int((preview.astype(str).apply(lambda s: s.str.strip()) == '').sum().sum())} · Duplicate rows: {preview.duplicated().sum()}"
                )
                clean = import_rows(engine, name, raw)
                st.success(f"{len(clean)} validated rows")
                if st.button("Confirm import", type="primary"):
                    import_rows(engine, name, raw, True)
                    st.session_state.version = st.session_state.get("version", 0) + 1
                    st.session_state.notice = (
                        "Import complete. These IDs cannot be imported again."
                    )
                    st.rerun()
            except (ValueError, UnicodeError, OverflowError) as exc:
                st.error(str(exc)[:220])
        st.divider()
        st.caption(
            "Generate a separate fresh sample database. Your working data stays unchanged."
        )
        if st.button("Generate sample ERP data"):
            import tempfile
            from pathlib import Path

            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "sample.db"
                demo = connect("sqlite:///" + str(path))
                initialize(demo)
                demo.dispose()
                st.download_button(
                    "Save sample database", path.read_bytes(), "sample.db"
                )
    with inspect:
        st.caption("All dates · blank receipt dates represent open deliveries.")
        name = st.selectbox("Source table", sorted(data))
        df = data[name]
        st.write(f"{len(df):,} records · {df.duplicated().sum()} exact duplicates")
        st.dataframe(quality(df))
        grid("Source records", df)
    with eda:
        from erp.eda import histogram, inspect_numeric

        series = {
            "Sales": a.orders.query("status=='Completed'").revenue,
            "Stock": a.stock.units,
            "Salary": a.staff.salary,
            "Purchases": a.purchases.value,
            "Expenses": a.expenses.amount,
        }
        s = series[st.selectbox("Measure", series.keys())]
        if len(s):
            l, r = st.columns([2, 1])
            l.pyplot(histogram(s))
            r.dataframe(s.describe())
            out = inspect_numeric(s)
            st.caption(
                f"{len(out)} potential outliers beyond 1.5 × IQR. Retained for review."
            )
            st.dataframe(out)
        plot("Monthly growth (%)", a.trend, "month", "growth_pct")
        st.dataframe(a.yearly, hide_index=True)


def main():
    role = login()
    pages = [
        "Overview",
        "Sales",
        "Inventory",
        "Finance",
        "People",
        "Procurement",
        "AI assistant",
        "Reports",
    ]
    if role == "Admin":
        pages.append("Data management")
    with st.sidebar:
        st.markdown(
            '<div class="brand"><span>◩</span> Northline</div>', unsafe_allow_html=True
        )
        page = st.radio("WORKSPACE", pages)
        st.divider()
        dates = st.date_input(
            "Reporting period",
            (END.replace(month=1, day=1), END),
            min_value=START,
            max_value=END,
        )
        st.caption(f"{role}  ·  Synthetic baseline + imports")
    if len(dates) != 2:
        st.info("Select an end date.")
        st.stop()
    st.markdown(
        '<div class="eyebrow">NORTHLINE   /   BUSINESS INTELLIGENCE</div>',
        unsafe_allow_html=True,
    )
    st.title(
        {
            "Overview": "Executive overview",
            "People": "Human resources",
            "AI assistant": "AI business assistant",
            "Reports": "Reports & exports",
        }.get(page, page)
    )
    st.caption(
        f"{dates[0]:%d %b %Y} — {dates[1]:%d %b %Y}   •   USD   •   Balances at close   •   Fixed employee roster"
    )
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))
    with st.spinner("Reading business records…"):
        engine = database()
        data = read(engine)
        a = Analysis(data, *dates)
    if page == "Overview":
        overview(a)
    elif page == "AI assistant":
        chat(a)
    elif page == "Reports":
        reports(a)
    elif page == "Data management":
        manage(engine, data, a)
    else:
        department(a, page)


try:
    main()
except Exception as exc:  # noqa: BLE001 - UI boundary hides confidential exception details
    logging.getLogger(__name__).error("Workspace error: %s", type(exc).__name__)
    st.error(
        "Unable to load this view. Check database access, duplicate IDs and input format, then retry."
    )
