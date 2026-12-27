"""Reproducible fictional office equipment distributor. All money in whole USD."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from random import Random

from .db import meta

START = date(2024, 1, 1)
END = date(2025, 12, 31)


def generate():
    rng = Random(76)
    rows = defaultdict(list)

    def add(name, *values, key=None):
        i = key or len(rows[name]) + 1
        rows[name].append(
            dict(zip(meta.tables[name].columns.keys(), (i, *values), strict=True))
        )
        return i

    for name in [
        "Summit",
        "Aster",
        "Harbor",
        "Juniper",
        "Cedar",
        "Orion",
        "Willow",
        "Redwood",
        "Vela",
        "Linden",
    ]:
        for j, region in enumerate(["West", "South", "East", "North"]):
            add(
                "customers",
                name + " " + ["Labs", "Studio", "Group", "Works"][j],
                region,
            )
    for name in [
        "Atlas Supply",
        "Pine Industrial",
        "Drift Logistics",
        "Keystone",
        "Elm Partners",
    ]:
        add("suppliers", name)
    for dep, n in zip(
        ["Sales", "Inventory", "Finance", "People", "Procurement"], [8, 6, 4, 3, 4]
    ):
        d = add("departments", dep)
        for i in range(n):
            add(
                "employees",
                d,
                rng.randrange(37, 82) * 1200,
                "Active" if i else "On leave",
            )
    catalog = [
        ("Flex desk", 320),
        ("Arc chair", 165),
        ("LED task light", 37),
        ("USB dock", 78),
        ("27-inch display", 205),
        ("Monitor arm", 49),
        ("Quiet keyboard", 52),
        ("Web camera", 66),
        ("Mesh router", 109),
        ("Laptop stand", 28),
        ("Conference hub", 410),
        ("Paper shredder", 84),
        ("Laser printer", 235),
        ("Travel headset", 88),
        ("Locking cabinet", 151),
        ("Desk mat", 16),
    ]
    stock = {}
    for name, cost in catalog:
        p = add(
            "products",
            name,
            cost,
            round(cost * (1.11 if name == "USB dock" else rng.uniform(1.48, 1.82))),
            rng.randrange(35, 80),
            rng.choice(["Denver", "Austin", "Portland"]),
        )
        stock[p] = rng.randrange(140, 240)
        add("movements", p, START, stock[p], "Opening")
    arrivals = defaultdict(list)
    for offset in range((END - START).days + 1):
        day = START + timedelta(days=offset)
        for p, q in arrivals.pop(day, []):
            stock[p] += q
            add("movements", p, day, q, "Receipt")
        if day.day == monthrange(day.year, day.month)[1]:
            for category, value in [
                ("Payroll", sum(e["salary"] // 12 for e in rows["employees"])),
                ("Rent", 8900),
                ("Freight", rng.randrange(6, 16) * 1000),
                ("Marketing", 37000 if day == END else rng.randrange(5, 12) * 1000),
            ]:
                add("expenses", day, category, value, f"{day}-{category}")
        if day.day == 12:
            add(
                "recruitment",
                rng.randint(1, 5),
                day,
                rng.choice(["Associate", "Analyst", "Lead"]),
                rng.choice(["Filled", "Closed", "Open"]),
            )
        if day.weekday() >= 5:
            continue
        for e in rows["employees"]:
            if e["status"] == "Active":
                add("attendance", e["id"], day, int(rng.random() > 0.045))
        count = (
            rng.randint(12, 21) + (day.year - 2024) * 3 + (4 if day.month == 11 else 0)
        )
        for _ in range(count):
            p = rng.randint(1, len(catalog))
            product = rows["products"][p - 1]
            q = rng.randint(1, 12)
            status = "Cancelled" if rng.random() < 0.045 else "Completed"
            if stock[p] < q or (offset > 723 and rng.random() < 0.25):
                status = "Pending"
            price = round(product["price"] * rng.choice([0.95, 1, 1, 1, 1.05]))
            order = add(
                "orders",
                rng.choices(range(1, 41), weights=[4, 2, 3, 2] * 10)[0],
                p,
                day,
                q,
                price,
                status,
            )
            if status == "Completed":
                stock[p] -= q
                add("movements", p, day, -q, "Shipment")
                inv = add("invoices", order, day, q * price)
                paid = day + timedelta(days=rng.randint(1, 50))
                if paid <= END:
                    add("payments", inv, paid, q * price)
        for p, balance in stock.items():
            if balance > 110 or any(
                p == i for dt, items in arrivals.items() if dt > day for i, _ in items
            ):
                continue
            s = p % 5 + 1
            due = day + timedelta(days=10)
            received = due + timedelta(days=rng.choice([-3, -2, 0, 0, s, s + 2]))
            q = rng.randrange(120, 215)
            arrivals[received].append((p, q))
            add(
                "purchases",
                s,
                p,
                day,
                due,
                q,
                catalog[p - 1][1],
                received if received <= END else None,
            )
    return rows
