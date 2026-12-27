# Mini-Project-BD

## Northline · LLM Integration into ERP Systems

**An Intelligent Business Intelligence and Decision Support Platform**

Imagine running an office equipment store. Sales tracks what customers buy, the warehouse tracks what's left, and finance tracks what you earn. An ERP connects those records. Northline lets a manager ask a question about them in everyday language and check the answer against a chart or table.

![Executive dashboard](docs/Overview.png)

### Start on Windows

Use Python 3.13 (tested on 3.13.7). Double-click **Run.cmd** in the project folder. It creates a virtual environment and installs dependencies if the environment is absent. Keep the terminal open. Press Ctrl+C there to stop. The first installation needs internet access. The sample application runs locally without an API key.

For manual setup in PowerShell, open the project folder and run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m erp.db
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://127.0.0.1:8501 if your browser does not open. For later launches only the final command is needed. In VS Code, select the Python interpreter inside .venv. To use another port, append --server.port=8502. On macOS/Linux replace the Windows interpreter path with .venv/bin/python and use python3 for environment creation.

### A first tour

Keep the default 2025 dates to reproduce the examples. Choose a start and end date in the sidebar. Search boxes filter individual tables. Hover over chart points to see values.

|Page|What to try|
|---|---|
|Overview|Look at sales and profit together. Check why the Conference hub needs attention.|
|Sales|Compare regions, products, customers and individual orders.|
|Inventory|Find items below minimum and check receipts and shipments.|
|Finance|Trace profit back to expenses and the cost of goods sold. Review unpaid invoices.|
|People|Compare team sizes, annual pay, attendance and recruitment.|
|Procurement|Compare supplier punctuality and find orders still in transit.|
|AI assistant|Ask “Which product generates the highest revenue?” or “What are the biggest business problems?” Inspect the calculation source.|
|Reports|Pick a department or Executive, then download a PDF or the selected table as CSV.|
|Data management|Inspect missing values and distributions. Download a template, preview the CSV and confirm only if you want to change the local database.|

![Sales dashboard](docs/Sales.png)

### How the assistant works

Local demo mode uses phrase matching for supported business topics. It can misunderstand complex questions. Ask one question at a time. Dates come from the sidebar. Questions do not apply arbitrary customer, product or region filters. All results use Python calculations. Chat history is session-only.

For optional model access, copy .env.example to .env and configure OPENAI_API_KEY and ERP_MODEL. Set OPENAI_BASE_URL only for a trusted compatible Chat Completions service supporting forced function calls. Restart the app. The provider receives the question, period, previous topic and selected results, potentially including product and supplier names. Use synthetic data and expect provider charges. Never paste secrets into chat. A failed call falls back to labeled offline mode.

The model selects an approved analysis, reads its result, and chooses an action from a fixed set. Python renders the answer and every figure. This limits unsupported numerical claims. The assistant has no database credentials or SQL tool. Document retrieval is outside the scope of this structured-data demo.

![Assistant conversation](docs/AI.png)

### Local access

By default the app binds to loopback and opens in admin mode. To require login, set ERP_ADMIN_PASSWORD and/or ERP_VIEWER_PASSWORD to separate strong values in .env and restart. Only configured roles can sign in. A viewer can read reports and department data. Admin access adds raw data inspection and import. This is a teaching app for trusted local users. Keep it off public networks. Do not use confidential records.

### Developer guide

- [Dataset, generation and CSV rules](data/README.md)
- [Architecture and formulas](docs/design.md)
- [Tests and evaluation](docs/evaluation.md)
- [Academic report and two-presenter demo](docs/presentation.md)

Run `.\.venv\Scripts\python.exe -m pytest -q` from this folder. Keep local databases, imports, passwords and API keys outside commits. For collaboration, branch from updated main, agree on file ownership, review the diff and rerun tests before merging.
