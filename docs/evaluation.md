# Evaluation record

Tested locally on Windows with Python 3.13.7, SQLite and the dependency versions in requirements.txt. Use a fresh synthetic database to reproduce baseline figures.

|Check|Observed result|
|---|---|
|python -m pytest -q|27 passed|
|python -m pip check|No broken requirements|
|Ruff check and format|Passed, 12 Python files formatted|
|Browser walkthrough|All nine views rendered in Playwright Chromium. Regional chat answer, EDA chart, CSV preview and download payloads verified.|
|PDF generation|All six scopes generated PDF bytes|
|Authentication|Viewer login returned the expected revenue and omitted the admin page|
|Model integration|Local contract tests exercised two tool calls, an unknown choice and provider failure. No external API request was validated.|

## Independent checks

The known-value fixture in tests/test_erp.py has a completed sale of two units at $50 and standard cost of $30 each. Two other orders are pending and cancelled. One $10 operating expense leaves $30 net profit on $100 of sales, a 30% margin and three total orders. The test compares the ledger total and the calculated KPIs.

The 2025 fixture also checks regional totals against $7,155,462, reconciles monthly profit to $733,655 in signed transactions, and checks $294,420 in stock and $4,389,098 in purchases. Across the full sample, shipment quantities equal completed sales quantities and receipt quantities match delivered purchases. The browser test checks the visible dashboard revenue. The assistant test verifies that the same metric appears in the answer.

## Repeat the UI check

Use a clean offline sample with login disabled. In the project environment, install Playwright separately for UI testing. These commands assume the environment is activated.

```powershell
python -m pip install playwright
python -m playwright install --only-shell chromium
python -m streamlit run app.py --server.headless=true --server.port=8517
```

In another terminal using the same environment, run `python tests/browser_check.py`. This refreshes screenshots. The script previews a CSV without confirming it. The import transaction tests use a separate in-memory database.

The installed Chrome channel canceled a headless download during initial testing. The final test used Playwright's bundled Chromium headless shell and verified the PDF signature and CSV revenue column. Desktop browser settings can affect downloads.

## Interpretation

Passing the test cases demonstrates consistency on a finite training set. It does not measure performance on unseen company data, concurrent users, other database drivers or provider availability. To evaluate a live model later, prepare a held-out list of paraphrases, record expected tool, chosen tool, fallback rate, latency and numerical agreement with the dashboard. Separate wrong routing from calculation errors. Avoid sending private records.
