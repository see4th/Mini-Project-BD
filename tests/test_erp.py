import json
from types import SimpleNamespace as Obj

import pandas as pd
import pytest
import sqlalchemy as sa

from erp.analytics import Analysis
from erp.assistant import answer, route
from erp.db import connect, initialize, meta, read
from erp.eda import inspect_numeric
from erp.imports import import_rows, quality
from erp.reports import pdf


@pytest.fixture(scope="module")
def data():
    engine = connect("sqlite://")
    initialize(engine)
    initialize(engine)
    return read(engine)


@pytest.fixture(scope="module")
def a(data):
    return Analysis(data, "2025-01-01", "2025-12-31")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def test_relations(data):
    assert len(data) == 13 and len(data["orders"]) == 9646
    sold = data["orders"].query("status=='Completed'")
    assert len(sold) == len(data["invoices"])
    assert (sold.quantity * sold.unit_price).sum() == data["invoices"].amount.sum()
    m = data["movements"]
    assert m.query("reason=='Shipment'").change.sum() == -sold.quantity.sum()
    assert (
        m.query("reason=='Receipt'").change.sum()
        == data["purchases"].dropna().quantity.sum()
    )
    assert m.groupby("product_id").change.cumsum().min() >= 0


def test_known_values(data):
    d = {k: v.copy() for k, v in data.items()}
    # Two shipped units at $50, one pending and one cancelled line, $30 standard cost.
    d["orders"] = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "date": [pd.Timestamp("2025-05-02")] * 3,
            "product_id": [1] * 3,
            "customer_id": [1] * 3,
            "quantity": [2, 3, 4],
            "unit_price": [50] * 3,
            "status": ["Completed", "Pending", "Cancelled"],
        }
    )
    d["products"].loc[0, "cost"] = 30
    d["expenses"] = pd.DataFrame(
        {"date": [pd.Timestamp("2025-05-04")], "category": ["Rent"], "amount": [10]}
    )
    b = Analysis(d, "2025-05-01", "2025-05-31")
    assert b.kpi["Sales"]["Average order"] == "$100"
    assert b.kpi["Finance"]["Net profit"] == "$30"
    assert b.kpi["Finance"]["Profit margin"] == "30.0%"
    assert b.ledger.amount.sum() == 30
    assert b.kpi["Sales"]["Total orders"] == "3"


def test_snapshot(data, a):
    b = Analysis(data, "2024-01-01", "2024-06-30")
    assert b.purchases.received.dropna().max() <= b.end
    assert b.invoices.balance.sum() == b.invoices.amount.sum() - b.payments.amount.sum()
    assert a.trend.profit.sum() == a.ledger.amount.sum() == 733655
    assert a.stock.value.sum() == 294420
    assert a.kpi["People"]["Employees"] == 25
    assert a.purchases.value.sum() == 4389098
    assert a.regions.revenue.sum() == 7155462


def test_no_sales(data):
    b = Analysis(data, "2025-01-05", "2025-01-05")
    assert b.kpi["Finance"]["Profit margin"] == "N/A"
    assert b.kpi["People"]["Attendance"] == "N/A"
    assert b.products.empty


def test_recommendations(a):
    assert {"USB dock", "Conference hub", "Marketing", "Revenue decline"} <= {
        r["issue"] for r in a.alerts
    }
    assert all(len(r) == 4 and all(r.values()) for r in a.alerts)


def test_import():
    engine = connect("sqlite://")
    initialize(engine, False)
    raw = b"id,date,category,amount,reference\n1,2025-01-05, Rent ,500,A1\n"
    assert import_rows(engine, "expenses", raw).category.iloc[0] == "Rent"
    import_rows(engine, "expenses", raw, True)
    for bad in [
        raw,
        raw.replace(b"500", b"-1"),
        raw.replace(b"Rent", b""),
        raw.replace(b"amount", b"total"),
        raw.replace(b"2025", b"2022"),
        raw.replace(b"A1", b"=SUM"),
    ]:
        with pytest.raises(ValueError):
            import_rows(engine, "expenses", bad, True)
    with engine.connect() as c:
        assert (
            c.scalar(sa.select(sa.func.count()).select_from(meta.tables["expenses"]))
            == 1
        )


def test_orders():
    engine = connect("sqlite://")
    initialize(engine)
    raw = b"id,date,customer_id,product_id,quantity,unit_price\n100001,2025-12-01,2,1,5,55"
    with pytest.raises(ValueError):
        import_rows(engine, "orders", raw.replace(b",2,", b",999,"), True)
    assert import_rows(engine, "orders", raw, True).iloc[0].status == "Pending"


def test_quality():
    assert quality(pd.DataFrame({"x": [1, None]})).missing.iloc[0] == 1
    assert inspect_numeric(pd.Series([1, 2, 2, 2, 200])).tolist() == [1, 200]


@pytest.mark.parametrize(
    "q,topic",
    [
        ("What are the total sales?", "sales"),
        ("how much revenue did we make", "sales"),
        ("Which products need restocking?", "low_stock"),
        ("What is the average salary?", "people"),
        ("Show outstanding payments", "outstanding"),
        ("Which supplier has the best performance?", "suppliers"),
        ("Which purchase orders are delayed?", "delayed"),
        ("Show monthly sales growth", "monthly"),
        ("Which product generates the highest revenue?", "products"),
        ("What is the net profit?", "finance"),
        ("Compare sales between regions", "regions"),
        ("What are the biggest business problems?", "recommendations"),
        ("What is the total inventory value?", "inventory"),
        ("Which products are out of stock?", "out_of_stock"),
    ],
)
def test_topics(q, topic):
    assert route(q) == topic


def test_answer(a):
    mode, text, _ = answer(a, "total sales")
    assert "Offline" in mode and a.overview["Revenue"] in text
    for q in ["", "DELETE orders", "x" * 501, "weather tomorrow"]:
        assert answer(a, q)[2] is None


def test_function_contract(a):
    calls = []

    def create(**kw):
        calls.append(kw)
        tool = kw["tools"][0]["function"]
        option = (
            "finance"
            if len(calls) == 1
            else tool["parameters"]["properties"]["choice"]["enum"][0]
        )
        call = Obj(
            id="abc",
            function=Obj(name=tool["name"], arguments=json.dumps({"choice": option})),
        )
        return Obj(choices=[Obj(message=Obj(tool_calls=[call]))])

    client = Obj(chat=Obj(completions=Obj(create=create)))
    mode, text, topic = answer(a, "What did we earn?", client=client)
    assert topic == "finance" and "AI-selected" in text and "AI-assisted" in mode
    assert "$733,655" in calls[1]["messages"][-2]["content"]
    assert "unavailable" in answer(a, "sales", client=object())[0]


def test_pdf(a):
    for name in ["Executive", *a.kpi]:
        report = pdf(a, name)
        assert report.startswith(b"%PDF") and len(report) > 1000


def test_period_and_injection(a):
    assert answer(a, "sales 2024")[0] == "Period check"

    def fake(**kwargs):
        call = Obj(
            id="abc",
            function=Obj(name="read_metric", arguments='{"choice":"arbitrary"}'),
        )
        return Obj(choices=[Obj(message=Obj(tool_calls=[call]))])

    client = Obj(chat=Obj(completions=Obj(create=fake)))
    assert answer(a, "sales", client=client)[0].startswith("Provider unavailable")


def test_role_gate(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setenv("ERP_VIEWER_PASSWORD", "viewer-test")
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.metric
    app.selectbox[0].select("Viewer")
    app.text_input[0].input("viewer-test")
    app.button[0].click().run()
    assert not app.exception and app.metric[0].value == "$7,155,462"
    assert "Data management" not in app.radio[0].options
