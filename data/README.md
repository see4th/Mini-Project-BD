# Northline training data

The local database northline.db is created at launch. No external dataset or customer records are included. The reproducible source is erp/sample.py (Python 3.13, seed 76). A clean run covers January 2024 through December 2025. The company distributes office equipment. All currency is whole USD. No personal names, tax, FX or returns.

|Table|Rows|Grain and relationships|
|---|---:|---|
|customers|40|One customer with region|
|products|16|One SKU with warehouse, standard cost, list price and minimum|
|orders|9,646|One product per customer order. Completed, pending or cancelled|
|movements|9,550|Signed opening, receipt or shipment per product|
|invoices|9,176|One invoice per completed order|
|payments|8,861|Payment against an invoice|
|expenses|96|Monthly category entry with unique reference|
|departments|5|One team|
|employees|25|Anonymous fixed roster with annual salary and status|
|attendance|10,460|One active employee per weekday|
|recruitment|24|Opening with current disposition|
|suppliers|5|One vendor|
|purchases|362|Single product order with supplier, due date and optional receipt|

All tables have integer id keys. Foreign keys end in _id. Sales vary by weekday, region and month. Stock decreases only on shipment. Replenishment arrives after a variable lead time. The generator includes a thin-margin product and unusual marketing spend for discussion. It models simplified demand, not an empirical sample of real businesses.

### Import contracts

Download a template under Data management. UTF-8, comma-separated, 1–1,000 records, positive integers, ISO dates in the sample period, no extra columns. Whitespace is trimmed. Imports append in one transaction and cannot be undone in the UI. Back up your local database before importing. ID is the source order identifier. Reusing a different ID for the same transaction can introduce a semantic duplicate.

- expenses takes id, date, category, amount and unique reference. A positive expense reduces profit.
- orders takes id, date, customer_id, product_id, quantity and unit_price. These orders are pending and change order count only. An import cannot fabricate a shipment, payment or recognized revenue.

The admin can generate a fresh downloadable SQLite sample independently of the working database. Running python -m erp.db initializes an unseeded database. Add --empty for schema only before first launch. The app seeds on first use when products are absent.
