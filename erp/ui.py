import pandas as pd
import plotly.express as px
import streamlit as st

COLORS = ["#11796b", "#5169c6", "#e08a3b", "#b24759", "#61a9bf"]


def metrics(items, n=4):
    pairs = list(items.items())
    for i in range(0, len(items), n):
        cols = st.columns(n)
        for col, (name, value) in zip(cols, pairs[i : i + n]):
            col.metric(name, value, border=True)


def plot(title, df, x, y, kind="bar", key=None):
    with st.container(border=True):
        st.markdown("**" + title + "**")
        if df.empty:
            st.caption("No records in this period.")
            return
        fig = getattr(px, kind)(
            df, x=x, y=y, color_discrete_sequence=COLORS, template="plotly_white"
        )
        if kind == "line":
            fig.update_traces(line_width=3, mode="lines+markers", marker_size=6)
        fig.update_layout(
            height=280,
            margin={"t": 15, "l": 0, "r": 10, "b": 0},
            legend={"orientation": "h", "title": None, "y": 1.15},
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font={"color": "#445b70"},
            hovermode="x unified",
        )
        fig.update_xaxes(title=None, showgrid=False)
        fig.update_yaxes(title=None, gridcolor="#e7ecf0", rangemode="tozero")
        st.plotly_chart(fig, theme=None, width="stretch", key=key or title)


def pair(left, right):
    a, b = st.columns(2)
    with a:
        plot(*left)
    with b:
        plot(*right)


def grid(label, frame):
    st.subheader(label)
    df = frame.sort_values("date", ascending=False) if "date" in frame else frame
    query = st.text_input(
        "Search " + label.lower(),
        key="filter" + label,
        placeholder="Search any column…",
    )
    if query:
        df = df[
            df.astype(str)
            .apply(lambda col: col.str.contains(query, case=False, regex=False))
            .any(axis=1)
        ]
    st.dataframe(
        df, hide_index=True, width="stretch", height=min(375, 45 + 36 * len(df))
    )


def alerts(a):
    st.subheader("Business alerts")
    if not a.alerts:
        st.success("No thresholds crossed.")
    for item in a.alerts:
        with st.container(border=True):
            st.markdown(
                "**" + item["issue"] + "** · " + item["evidence"].replace("$", r"\$")
            )
            st.caption(item["impact"] + " · " + item["action"])


def department(a, page):
    metrics(a.kpi[page], 4 if page in ["People", "Finance"] else 5)
    if page == "Sales":
        pair(
            ("Monthly revenue", a.trend, "month", "revenue", "line"),
            ("Regional revenue", a.regions, "region", "revenue"),
        )
        plot("Revenue by product", a.products, "product", "revenue")
        grid("Top customers", a.customers)
        grid("Sales orders", a.orders)
    elif page == "Inventory":
        pair(
            ("Units on hand", a.stock, "product", "units"),
            (
                "Stock value",
                a.stock.groupby("warehouse", as_index=False).value.sum(),
                "warehouse",
                "value",
            ),
        )
        grid("Reorder list", a.low)
        grid("Product availability", a.stock)
        grid("Stock movements", a.moves)
    elif page == "Finance":
        pair(
            (
                "Financial trends",
                a.trend,
                "month",
                ["revenue", "profit", "expenses"],
                "line",
            ),
            ("Operating costs", a.categories, "category", "amount"),
        )
        grid("Outstanding invoices", a.open)
        grid("Payments received", a.payments)
        grid("Financial transactions", a.ledger)
        grid("Expense detail", a.expenses)
    elif page == "People":
        pair(
            ("Employees by team", a.departments, "department", "employees"),
            ("Average annual pay", a.departments, "department", "average_salary"),
        )
        grid("Attendance by team", a.rates)
        grid("Recruitment", a.jobs)
    else:
        pair(
            ("Purchasing trend", a.buytrend, "month", "value", "line"),
            ("On-time delivery (%)", a.suppliers, "supplier", "on_time_pct"),
        )
        grid("Supplier performance", a.suppliers)
        grid("Open purchases", a.pending)
        grid("Purchase orders", a.purchases)


def overview(a):
    metrics(a.overview, 3)
    left, right = st.columns([1.9, 1])
    with left:
        plot(
            "Revenue and net profit   /   USD",
            a.trend,
            "month",
            ["revenue", "profit"],
            "line",
        )
        st.subheader("Recent activity")
        events = pd.concat(
            [
                df[["date", field, value]]
                .rename(columns={field: "detail", value: "USD"})
                .assign(activity=title)
                for df, field, value, title in [
                    (
                        a.orders.query("status=='Completed'"),
                        "customer",
                        "revenue",
                        "Sale",
                    ),
                    (a.purchases, "supplier", "value", "Purchase"),
                    (a.expenses, "category", "amount", "Expense"),
                ]
            ]
        )
        st.dataframe(
            events.sort_values("date", ascending=False).head(8)[
                ["date", "activity", "detail", "USD"]
            ],
            hide_index=True,
            width="stretch",
        )
    with right:
        alerts(a)
