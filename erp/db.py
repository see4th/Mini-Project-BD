"""Relational schema and atomic sample initialization."""

import os
from pathlib import Path

import pandas as pd
import sqlalchemy as sa
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
meta = sa.MetaData()


def table(name, **fields):
    def field(key, t):
        if isinstance(t, str):
            return sa.Column(key, sa.Integer, sa.ForeignKey(t + ".id"), nullable=False)
        return sa.Column(key, t, nullable=False)

    return sa.Table(
        name,
        meta,
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        *(field(k, v) for k, v in fields.items()),
    )


S, I, D = sa.String, sa.Integer, sa.Date
table("customers", customer=S, region=S)
table("products", product=S, cost=I, price=I, minimum=I, warehouse=S)
table(
    "orders",
    customer_id="customers",
    product_id="products",
    date=D,
    quantity=I,
    unit_price=I,
    status=S,
)
table("invoices", order_id="orders", date=D, amount=I)
table("payments", invoice_id="invoices", date=D, amount=I)
table("expenses", date=D, category=S, amount=I, reference=S)
table("departments", department=S)
table("employees", department_id="departments", salary=I, status=S)
table("attendance", employee_id="employees", date=D, present=I)
table("recruitment", department_id="departments", date=D, role=S, status=S)
table("suppliers", supplier=S)
table(
    "purchases",
    supplier_id="suppliers",
    product_id="products",
    date=D,
    due=D,
    quantity=I,
    unit_cost=I,
)
meta.tables["purchases"].append_column(sa.Column("received", D))
table("movements", product_id="products", date=D, change=I, reason=S)
for name, keys in [
    ("expenses", ["reference"]),
    ("attendance", ["employee_id", "date"]),
    ("invoices", ["order_id"]),
]:
    meta.tables[name].append_constraint(sa.UniqueConstraint(*keys))


def connect(url=None):
    engine = sa.create_engine(
        url
        or os.getenv("DATABASE_URL")
        or f"sqlite:///{ROOT / 'data' / 'northline.db'}"
    )
    if engine.dialect.name == "sqlite":

        @sa.event.listens_for(engine, "connect")
        def enable_fk(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")

    return engine


def initialize(engine, seed=True):
    meta.create_all(engine)
    with engine.begin() as conn:
        if (
            seed
            and conn.scalar(
                sa.select(sa.func.count()).select_from(meta.tables["products"])
            )
            == 0
        ):
            from .sample import generate

            rows = generate()
            for t in meta.sorted_tables:
                conn.execute(t.insert(), rows[t.name])


def read(engine):
    with engine.connect() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN")
        data = {
            t.name: pd.read_sql(t.select().order_by(t.c.id), conn)
            for t in meta.sorted_tables
        }
    for df in data.values():
        for col in {"date", "due", "received"} & set(df):
            df[col] = pd.to_datetime(df[col])
    return data


if __name__ == "__main__":
    import sys

    initialize(connect(), "--empty" not in sys.argv)
