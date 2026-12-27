"""Shared semantics for screens, reports and assistant tools."""

import numpy as np
import pandas as pd


def money(n):
    return f"${n:,.0f}"


def pct(n):
    return "N/A" if pd.isna(n) else f"{n:.1f}%"


def ratio(n, d):
    return 100 * n / d if d else np.nan


def rank(df, key, values):
    return (
        df.groupby(key, as_index=False)[values]
        .sum()
        .sort_values(values[0], ascending=False)
    )


class Analysis:
    def __init__(self, data, start, end):
        self.start, self.end = a, b = pd.Timestamp(start), pd.Timestamp(end)
        self.period = f"{a.date()} to {b.date()}"

        def window(df):
            return df[df.date.between(a, b)].copy()

        def join(df, key, cols):
            return df.join(data[key].set_index("id")[cols], on=key.rstrip("s") + "_id")

        products = data["products"]
        orders = join(
            join(data["orders"], "products", ["product", "cost"]),
            "customers",
            ["customer", "region"],
        )
        orders["revenue"] = np.where(
            orders.status == "Completed", orders.quantity * orders.unit_price, 0
        )
        orders["cogs"] = np.where(
            orders.status == "Completed", orders.quantity * orders.cost, 0
        )
        orders["gross"] = orders.revenue - orders.cogs
        self.orders = window(orders)
        sales = self.orders.query("status=='Completed'")
        self.products = rank(sales, "product", ["revenue", "quantity", "gross"])
        self.products["margin_pct"] = 100 * self.products.gross / self.products.revenue
        self.regions = rank(sales, "region", ["revenue"])
        self.customers = rank(sales, "customer", ["revenue"])
        self.expenses = window(data["expenses"])
        self.categories = rank(self.expenses, "category", ["amount"])
        months = pd.date_range(a.replace(day=1), b, freq="MS")

        def monthly(df, key):
            return (
                df.groupby(df.date.dt.to_period("M").dt.to_timestamp())[key]
                .sum()
                .reindex(months, fill_value=0)
            )

        trend = pd.DataFrame(
            {
                "revenue": monthly(sales, "revenue"),
                "cogs": monthly(sales, "cogs"),
                "expenses": monthly(self.expenses, "amount"),
            }
        )
        trend["profit"] = trend.revenue - trend.cogs - trend.expenses
        self.yearly = trend.groupby(trend.index.year.rename("year")).sum().reset_index()
        trend["growth_pct"] = (
            trend.revenue.pct_change(fill_method=None).replace(
                [np.inf, -np.inf], np.nan
            )
            * 100
        )
        self.trend = trend.rename_axis("month").reset_index()
        inv = data["invoices"]
        pay = data["payments"]
        self.invoices = inv[inv.date <= b].copy()
        self.invoices["paid"] = (
            self.invoices.id.map(pay[pay.date <= b].groupby("invoice_id").amount.sum())
            .fillna(0)
            .astype(int)
        )
        self.invoices["balance"] = self.invoices.amount - self.invoices.paid
        self.open = self.invoices.query("balance>0")
        self.payments = window(pay)
        self.ledger = pd.concat(
            [
                df[["date", col]].rename(columns={col: "amount"}).assign(type=t)
                for df, col, t in [
                    (sales, "revenue", "Income"),
                    (sales, "cogs", "Cost of sales"),
                    (self.expenses, "amount", "Operating expense"),
                ]
            ]
        ).sort_values("date")
        self.ledger.loc[self.ledger.type != "Income", "amount"] *= -1
        moves = join(data["movements"], "products", ["product"])
        self.moves = window(moves)
        self.stock = products.copy()

        def balances(mask):
            return (
                products.id.map(moves[mask].groupby("product_id").change.sum())
                .fillna(0)
                .astype(int)
            )

        self.stock["units"] = balances(moves.date <= b)
        self.stock["value"] = self.stock.units * self.stock.cost
        self.stock["availability"] = np.select(
            [self.stock.units == 0, self.stock.units < self.stock.minimum],
            ["Out", "Low"],
            "Available",
        )
        self.low = self.stock.query("units<minimum").sort_values("units")
        self.out = self.low.query("units==0")
        opening = balances(
            (moves.date < a) | ((moves.date == a) & (moves.reason == "Opening"))
        )
        avg = (self.stock.value.sum() + (opening * products.cost).sum()) / 2
        self.staff = join(data["employees"], "departments", ["department"])
        self.departments = (
            self.staff.groupby("department", as_index=False)
            .agg(employees=("id", "size"), average_salary=("salary", "mean"))
            .sort_values("employees", ascending=False)
        )
        self.attendance = window(data["attendance"]).join(
            self.staff.set_index("id").department, on="employee_id"
        )
        self.rates = self.attendance.groupby(
            "department", as_index=False
        ).present.mean()
        self.rates["attendance_pct"] = self.rates.pop("present") * 100
        self.jobs = window(join(data["recruitment"], "departments", ["department"]))
        po = join(
            join(data["purchases"], "products", ["product"]), "suppliers", ["supplier"]
        )
        po = po[po.date <= b].copy()
        po.loc[po.received > b, "received"] = pd.NaT
        po["value"] = po.quantity * po.unit_cost
        po["status"] = np.select(
            [po.received <= po.due, po.received.notna(), po.due < b],
            ["On time", "Late", "Delayed"],
            "Pending",
        )
        self.pending = po[po.received.isna()]
        self.delayed = self.pending.query("status=='Delayed'")
        self.purchases = window(po)
        delivered = self.purchases.dropna(subset=["received"])
        self.suppliers = (
            delivered.assign(on_time=100 * (delivered.status == "On time"))
            .groupby("supplier", as_index=False)
            .agg(delivered=("id", "size"), on_time_pct=("on_time", "mean"))
            .sort_values("on_time_pct", ascending=False)
        )
        self.buytrend = (
            monthly(self.purchases, "value").rename_axis("month").reset_index()
        )
        revenue, cogs, expenses, profit = trend[
            ["revenue", "cogs", "expenses", "profit"]
        ].sum()
        prior = orders.loc[
            orders.date.between(
                a - (b - a) - pd.Timedelta(days=1), a, inclusive="left"
            ),
            "revenue",
        ].sum()
        growth = (
            ratio(revenue - prior, prior)
            if a - (b - a) - pd.Timedelta(days=1) >= moves.date.min()
            else np.nan
        )
        self.kpi = {
            "Sales": {
                "Revenue": money(revenue),
                "Total orders": f"{len(self.orders):,}",
                "Completed": f"{len(sales):,}",
                "Average order": money(revenue / len(sales)) if len(sales) else "N/A",
                "Sales growth": pct(growth),
            },
            "Inventory": {
                "Stock units": f"{self.stock.units.sum():,}",
                "Below minimum": len(self.low),
                "Out of stock": len(self.out),
                "Inventory value": money(self.stock.value.sum()),
                "Turnover": f"{cogs / avg:.2f}x" if avg else "N/A",
            },
            "Finance": {
                "Income": money(revenue),
                "Cost of sales": money(cogs),
                "Operating expenses": money(expenses),
                "Total expenses": money(cogs + expenses),
                "Net profit": money(profit),
                "Profit margin": pct(ratio(profit, revenue)),
                "Outstanding": money(self.open.balance.sum()),
            },
            "People": {
                "Employees": len(self.staff),
                "Active": int((self.staff.status == "Active").sum()),
                "Average salary": money(self.staff.salary.mean())
                if len(self.staff)
                else "N/A",
                "Attendance": pct(self.attendance.present.mean() * 100),
            },
            "Procurement": {
                "Purchase value": money(self.purchases.value.sum()),
                "Purchase orders": len(self.purchases),
                "Pending deliveries": len(self.pending),
                "Overdue": len(self.delayed),
                "On time": pct((delivered.status == "On time").mean() * 100),
            },
        }
        self.overview = {
            k: v
            for section, items in self.kpi.items()
            for k, v in items.items()
            if k
            in [
                "Revenue",
                "Net profit",
                "Total orders",
                "Employees",
                "Inventory value",
                "Pending deliveries",
            ]
        }
        self.alerts = self.recommendations()

    def recommendations(self):
        result = []

        def flag(issue, evidence, impact, action):
            result.append(
                {
                    "issue": issue,
                    "evidence": evidence,
                    "impact": impact,
                    "action": action,
                }
            )

        for r in self.low.itertuples():
            flag(
                r.product,
                f"{r.units} units vs minimum {r.minimum}",
                "Potential missed orders",
                f"Check inbound stock before ordering {r.minimum - r.units} units.",
            )
        if len(self.delayed):
            flag(
                "Late inbound",
                f"{len(self.delayed)} overdue purchases",
                "Possible shortages",
                "Confirm revised dates with suppliers.",
            )
        if (
            len(self.trend) > 1
            and self.trend.growth_pct.iloc[-1] < 0
            and self.end.is_month_end
            and (len(self.trend) > 2 or self.start.day == 1)
        ):
            flag(
                "Revenue decline",
                pct(self.trend.growth_pct.iloc[-1]) + " month over month",
                "Lower sales volume or prices",
                "Compare regional sales and discounts.",
            )
        for r in self.products.query("margin_pct<15").itertuples():
            flag(
                r.product,
                pct(r.margin_pct) + " gross margin",
                "Thin contribution to overhead",
                "Review cost and discount limits.",
            )
        for category, g in self.expenses.groupby("category"):
            if len(g) >= 4 and g.amount.max() > 1.75 * g.amount.median():
                flag(
                    category,
                    money(g.amount.max()) + " vs median " + money(g.amount.median()),
                    "Unusual spending may reduce profit",
                    "Verify the largest entry against its invoice.",
                )
        return result
