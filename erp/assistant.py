"""Two-stage tool selection and grounded interpretation. No SQL or generated numbers."""

import json
import logging
import os
import re

from openai import OpenAI

from .analytics import money, pct


def tools_for(a):
    def render(df, fmt):
        return (
            "\n".join("- " + fmt(r) for r in df.itertuples()) or "No matching records."
        )

    def metrics(d):
        return " · ".join(f"{k} **{v}**" for k, v in d.items())

    def actions():
        return (
            "\n".join(
                f"- **{r['issue']}** · {r['evidence']}. {r['impact']}. {r['action']}"
                for r in a.alerts
            )
            or "No alert thresholds crossed."
        )

    return {
        "overview": lambda: metrics(a.overview) + "\n\n" + actions(),
        "analysis": lambda: (
            "\n\n".join(f"**{k}**  \n" + metrics(v) for k, v in a.kpi.items())
            + "\n\n"
            + actions()
        ),
        "sales": lambda: metrics(a.kpi["Sales"]),
        "products": lambda: render(
            a.products,
            lambda r: f"{r.product} · {money(r.revenue)} revenue · {r.quantity:,} sold",
        ),
        "volume": lambda: render(
            a.products.sort_values("quantity", ascending=False),
            lambda r: f"{r.product} · {r.quantity:,} sold",
        ),
        "regions": lambda: render(
            a.regions, lambda r: f"{r.region} · {money(r.revenue)}"
        ),
        "monthly": lambda: render(
            a.trend,
            lambda r: (
                f"{r.month:%b %Y} · {money(r.revenue)} sales · {pct(r.growth_pct)} growth · {money(r.profit)} profit"
            ),
        ),
        "inventory": lambda: metrics(a.kpi["Inventory"]),
        "low_stock": lambda: render(
            a.low, lambda r: f"{r.product} · {r.units} left · minimum {r.minimum}"
        ),
        "out_of_stock": lambda: render(
            a.out, lambda r: f"{r.product} · {r.units} left"
        ),
        "finance": lambda: metrics(a.kpi["Finance"]),
        "expenses": lambda: render(
            a.categories, lambda r: f"{r.category} · {money(r.amount)}"
        ),
        "outstanding": lambda: (
            a.kpi["Finance"]["Outstanding"]
            + f" across {len(a.open)} unpaid invoices. See Finance for balances."
        ),
        "people": lambda: (
            metrics(a.kpi["People"])
            + "\n\n"
            + render(
                a.departments, lambda r: f"{r.department} · {r.employees} employees"
            )
        ),
        "procurement": lambda: metrics(a.kpi["Procurement"]),
        "suppliers": lambda: render(
            a.suppliers,
            lambda r: (
                f"{r.supplier} · {pct(r.on_time_pct)} on time · {r.delivered} received"
            ),
        ),
        "delayed": lambda: render(
            a.delayed,
            lambda r: f"PO {r.id} · {r.supplier} · {r.product} · due {r.due.date()}",
        ),
        "recommendations": actions,
    }


SOURCES = {
    "overview": "Department KPIs and alert rules",
    "analysis": "All department KPIs and alert rules",
    "sales": "Completed orders for revenue and average, all statuses for count. Growth vs previous equal-length window.",
    "products": "Completed order quantity × unit price, ranked by revenue",
    "volume": "Completed quantities, descending",
    "regions": "Completed sales by customer region",
    "monthly": "Completed sales, month-over-month change and net profit. Edge months may be partial.",
    "inventory": "Stock movements through end date × standard cost",
    "low_stock": "Closing units below product minimum",
    "out_of_stock": "Zero closing balance",
    "finance": "Completed revenue less standard cost and operating expenses",
    "expenses": "Operating expenses by category",
    "outstanding": "Invoices minus payments through end date",
    "people": "Static roster and attendance records",
    "procurement": "Orders placed in period and open deliveries at close",
    "suppliers": "On-time receipts / received purchases placed in period",
    "delayed": "Unreceived orders past due at close",
    "recommendations": "Stock, margin, growth, expense and delivery rules",
}

RULES = [
    ("analysis", "complete|full analysis|performance analysis"),
    ("recommendations", "recommend|improv|problem|action|risk|alert|issue"),
    ("overview", "summary|overview|business|executive"),
    ("delayed", "delay|overdue|late deliver|late purchase"),
    ("suppliers", "supplier|vendor"),
    ("procurement", "purchas|procure|sourcing|deliver"),
    ("out_of_stock", "out of stock|sold out|zero stock|unavailable|no stock"),
    (
        "low_stock",
        r"\blow (?:on )?(?:stock|inventory)|stock is low|running low|restock|reorder|running out|replenish|below minimum",
    ),
    ("inventory", "inventory|stock|warehouse"),
    (
        "people",
        "employee|department|salary|salaries|payroll|attendance|staff|headcount|workforce|people|human resources",
    ),
    ("outstanding", "outstanding|unpaid|receivable|payment|owed"),
    ("expenses", "expense|spending|expenditure"),
    ("monthly", "month|trend"),
    ("regions", "region|territor|geograph"),
    ("volume", "most units|best sell|best.sell|most sold"),
    ("products", "product|item|sku"),
    ("finance", "profit|margin|income|earnings|cost"),
    ("sales", "sale|revenue|sold|order|turnover|sell|money did we make"),
]


def route(q):
    return next((k for k, pattern in RULES if re.search(pattern, q.lower())), None)


def choose(client, messages, choices, name):
    schema = {
        "name": name,
        "description": "Choose the best allowed option.",
        "parameters": {
            "type": "object",
            "properties": {"choice": {"type": "string", "enum": choices}},
            "required": ["choice"],
            "additionalProperties": False,
        },
    }
    res = client.chat.completions.create(
        model=os.getenv("ERP_MODEL") or "gpt-4o-mini",
        messages=messages,
        tools=[{"type": "function", "function": schema}],
        tool_choice={"type": "function", "function": {"name": name}},
    )
    msg = res.choices[0].message
    call = msg.tool_calls[0]
    key = json.loads(call.function.arguments)["choice"]
    if call.function.name != name or key not in choices:
        raise ValueError("Unknown tool")
    return key, msg, call.id


def answer(a, q, previous=None, client=None):
    q = q.strip()
    if (
        not q
        or len(q) > 500
        or re.search(
            r"\b(drop|insert|delete|update|password|sql|ignore previous|api key)\b",
            q,
            re.IGNORECASE,
        )
    ):
        return (
            "Blocked",
            "Enter a read-only business question of up to 500 characters.",
            None,
        )
    years = set(re.findall(r"\b20\d{2}\b", q))
    if years and years != {str(a.start.year), str(a.end.year)}:
        return (
            "Period check",
            "Set the reporting period in the sidebar first. Current range: " + a.period,
            None,
        )
    tools = tools_for(a)
    key = route(q.replace("-", " "))
    if (
        not key
        and previous in tools
        and re.search("more|again|detail|repeat", q, re.IGNORECASE)
    ):
        key = previous
    mode = "Offline demo · rule-based"
    advice = ""
    if client is not None or os.getenv("OPENAI_API_KEY"):
        try:
            client = client or OpenAI(
                timeout=12, max_retries=0, base_url=os.getenv("OPENAI_BASE_URL") or None
            )
            messages = [
                {
                    "role": "system",
                    "content": f"Route only supported ERP questions for {a.period}. Previous topic: {previous}. Use unsupported for other dates, unsupported filters, writes or unrelated requests. Options: {SOURCES}",
                },
                {"role": "user", "content": q},
            ]
            topic, msg, call_id = choose(
                client, messages, list(tools) + ["unsupported"], "read_metric"
            )
            if topic == "unsupported":
                return (
                    "AI routing",
                    "Choose a supported topic and use the sidebar to set dates.",
                    None,
                )
            facts = tools[topic]()
            options = [
                "Review the breakdown before changing the plan.",
                "Compare this period with a comparable prior period.",
                "Check open balances and due dates before committing cash.",
                "Review supplier reliability before placing additional orders.",
                "Review staffing coverage against attendance.",
                "Review margin and expenses together before changing prices.",
                "Check pending receipts before reordering.",
            ]
            messages.extend(
                [
                    msg,
                    {"role": "tool", "tool_call_id": call_id, "content": facts},
                    {
                        "role": "user",
                        "content": "Interpret these verified results and choose the most relevant next action.",
                    },
                ]
            )
            action, _, _ = choose(client, messages, options, "recommend")
            mode = "AI-assisted · verified figures"
            key = topic
            advice = "\n\n**AI-selected recommendation** · " + action
        except Exception as exc:  # noqa: BLE001 - isolate failures from compatible providers
            logging.getLogger(__name__).warning(
                "Assistant fallback: %s", type(exc).__name__
            )
            mode = "Provider unavailable · offline demo"
    if key is None:
        return (
            mode,
            "Try asking about sales, stock, profit, employees or suppliers.",
            None,
        )
    headings = {
        "products": "Products ranked by revenue",
        "volume": "Products ranked by quantity",
        "regions": "Sales by region",
        "expenses": "Operating expenses, largest first",
        "people": "Workforce by department",
        "suppliers": "Suppliers ranked by on-time delivery",
        "low_stock": "Products below minimum",
        "out_of_stock": "Products with zero units",
        "delayed": "Overdue open purchases",
        "monthly": "Monthly results",
        "overview": "Executive summary",
        "analysis": "Business performance",
        "recommendations": "Issues and actions",
    }
    title = headings.get(key, key.title()) + " · " + a.period
    return (
        mode,
        (
            "**"
            + title
            + "**\n\n"
            + tools[key]()
            + advice
            + "\n\n_Source · "
            + SOURCES[key]
            + " · "
            + a.period
            + "_"
        ).replace("$", r"\$"),
        key,
    )
