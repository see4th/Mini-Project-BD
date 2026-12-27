"""Strict append-only CSV contracts. Related records commit together."""

from io import BytesIO

import pandas as pd
import sqlalchemy as sa

from .db import meta
from .sample import END, START

FIELDS = {
    "expenses": ["id", "date", "category", "amount", "reference"],
    "orders": ["id", "date", "customer_id", "product_id", "quantity", "unit_price"],
}


def quality(df):
    return pd.DataFrame(
        {
            "type": df.dtypes.astype(str),
            "missing": df.isna().sum(),
            "unique": df.nunique(),
        }
    )


def validate(raw, name, conn):
    df = pd.read_csv(BytesIO(raw), dtype=str, keep_default_na=False).apply(
        lambda s: s.str.strip()
    )
    if sorted(df.columns) != sorted(FIELDS[name]) or not 1 <= len(df) <= 1000:
        raise ValueError("Use template columns and 1–1,000 rows.")
    if (df == "").any().any():
        raise ValueError("Fill in all missing fields.")
    for c in df:
        if c in ["reference", "category"]:
            if not df[c].str.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]{0,59}").all():
                raise ValueError("Invalid text in " + c)
        elif c == "date":
            df[c] = pd.to_datetime(df[c], format="%Y-%m-%d").dt.date
            if not df[c].between(START, END).all():
                raise ValueError("Use dates within 2024–2025.")
        else:
            if not df[c].str.fullmatch("[1-9][0-9]{0,8}").all():
                raise ValueError("Expected positive whole numbers in " + c)
            df[c] = df[c].astype("int64")
    t = meta.tables[name]
    for c in ["id"] + (["reference"] if name == "expenses" else []):
        if (
            df[c].duplicated().any()
            or conn.scalar(sa.select(t.c.id).where(t.c[c].in_(df[c].tolist())).limit(1))
            is not None
        ):
            raise ValueError("Duplicate " + c)
    if name == "orders":
        for field in ["customer", "product"]:
            if (
                not df[field + "_id"]
                .isin(conn.scalars(sa.select(meta.tables[field + "s"].c.id)).all())
                .all()
            ):
                raise ValueError("Unknown " + field)
        if (df[["quantity", "unit_price"]] > 100000).any().any():
            raise ValueError("Quantity or price above 100,000.")
        df["status"] = "Pending"
    return df


def import_rows(engine, name, raw, save=False):
    with engine.begin() as conn:
        df = validate(raw, name, conn)
        if save:
            conn.execute(meta.tables[name].insert(), df.to_dict("records"))
        return df
