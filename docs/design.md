# System design and methodology

```mermaid
flowchart TD
  S[Seeded synthetic generator] --> DB[(SQLite / 13 tables)]
  C[Admin CSV] --> V[Schema, range, key checks]
  V -->|atomic append| DB
  DB -->|SQLAlchemy snapshot| A[Pandas and NumPy analytics]
  A --> K[KPIs, trends and alert evidence]
  K --> UI[Streamlit and Plotly]
  K --> R[PDF and CSV]
  A --> E[Seaborn distributions and quality checks]
  Q[Question and period] --> N{Provider enabled?}
  N -->|yes| L[LLM function selection]
  N -->|no or failure| O[Offline phrase routing]
  L --> T[Allowlisted read-only tools]
  O --> T
  K --> T
  T --> B[Verified answer with source]
  T -->|selected result only| H[LLM action selection]
  H --> B
```

### Where to read the code

app.py coordinates access, filters, navigation, chat, imports and downloads. erp/db.py defines tables and reads a transaction snapshot. erp/sample.py generates records. erp/imports.py enforces CSV contracts. erp/analytics.py computes shared views and recommendations. erp/assistant.py handles prompts, tool validation, response formatting and provider fallback. erp/ui.py draws the dashboards. erp/eda.py supplies exploratory plots and erp/reports.py produces PDFs. tests contains repeatable checks.

### Data model

```mermaid
erDiagram
  customers ||--o{ orders : places
  products ||--o{ orders : sold
  orders ||--o| invoices : generates
  invoices ||--o{ payments : settles
  products ||--o{ movements : changes
  suppliers ||--o{ purchases : receives
  products ||--o{ purchases : replenishes
  departments ||--o{ employees : employs
  employees ||--o{ attendance : records
  departments ||--o{ recruitment : opens
  expenses {
    int id PK
    string reference UK
    date date
    int amount
  }
```

Operational expenses stand alone. The financial transaction view combines completed revenue with negative standard costs and expenses. Procurement increases inventory on receipt and does not count twice as a profit deduction. Stock movements link to products. Shipment and receipt totals are reconciled in tests.

### Metric dictionary

All filters include both dates. Historical balance calculations include earlier transactions. The fixed roster, salaries and recruiting dispositions do not reconstruct historical changes.

|Measure|Definition|
|---|---|
|Revenue and average|Sum quantity × unit price on completed orders. Divide by completed count for average. Total orders includes pending and cancelled.|
|Growth|Compare with immediately preceding window of equal days when fully covered. Monthly chart uses adjacent calendar buckets. Partial edge months can distort comparisons. Annual totals include selected dates only.|
|Gross and net|Gross = revenue − quantity × standard cost. Net = gross − operating expenses. Divide by revenue for the corresponding margin.|
|Outstanding|Invoiced through close less payments through close, regardless of start date.|
|Stock|Sum signed movements through close. Below minimum includes zero. Value = units × standard cost. Period turnover = cost of sales / mean opening and closing stock value.|
|Attendance|Present records divided by recorded active weekday shifts. On-leave employees count in roster and payroll.|
|Purchase value|Sum quantity × unit cost for purchase orders placed in range. Pending includes older open orders. Overdue means due before close and still open.|
|Punctuality|Among purchases placed in range and received by close, percentage received by due date. Compare sample sizes when ranking.|

Zero denominators produce N/A. Monetary displays round to whole USD. A low-margin flag uses gross margin below 15%. A category spike requires at least four entries and a maximum above 1.75 times the median. Other flags use stock minimums, late deliveries or falling sales across two complete months. Thresholds are teaching assumptions. Actions are suggestions, never automatic purchases.

### Reproducibility and limits

The training set is small enough to load on each rerun. SQLAlchemy can target a dedicated test database via DATABASE_URL with the matching driver installed. SQLite is the tested backend. The initializer creates tables and seeds when the product table is empty. Never point it at a production system. A production version would need migrations, stronger identity management, indexed server-side aggregation, audit events and privacy review.

The distribution explorer computes quartiles and reports observations outside Q1 − 1.5 IQR to Q3 + 1.5 IQR. It preserves extreme values because a valid large invoice can be important. The quality tab describes full source tables, while the distribution explorer uses filtered analytics. Missing receipt dates have operational meaning.
