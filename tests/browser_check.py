"""Optional local visual regression run against a clean, offline sample instance."""

from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(
        accept_downloads=True, viewport={"width": 1440, "height": 1000}
    )
    page.goto("http://127.0.0.1:8517")

    def wait(label):
        page.get_by_text(label, exact=True).first.wait_for(timeout=25000)
        page.wait_for_timeout(950)
        assert not page.get_by_text("Unable to load", exact=False).count()

    wait("Business alerts")
    assert "$7,155,462" in page.locator("body").inner_text()
    for section, label in [
        ("Overview", "Business alerts"),
        ("Sales", "Top customers"),
        ("Inventory", "Reorder list"),
        ("Finance", "Outstanding invoices"),
        ("People", "Attendance by team"),
        ("Procurement", "Supplier performance"),
        ("AI assistant", "Clear conversation"),
        ("Reports", "Download PDF report"),
        ("Data management", "CSV template"),
    ]:
        if section != "Overview":
            page.get_by_text(section, exact=True).first.click()
        wait(label)
        if section == "AI assistant":
            page.get_by_text("Compare sales by region", exact=True).click()
            wait("Offline demo · rule-based")
        if section == "Reports":
            for text in ["Download PDF report", "Download CSV"]:
                with page.expect_download() as info:
                    page.get_by_text(text, exact=True).click()
                print(text, info.value.failure(), flush=True)
                payload = info.value.path().read_bytes()
                assert (
                    payload.startswith(b"%PDF")
                    if "PDF" in text
                    else b"revenue" in payload
                )
        if section in ["Overview", "Sales", "AI assistant"]:
            page.screenshot(path=str(Path("docs") / (section.split()[0] + ".png")))
        if section == "Data management":
            page.get_by_text("Explore distributions", exact=True).click()
            wait("Monthly growth (%)")
            page.get_by_text("Import CSV", exact=True).click()
            page.locator("input[type=file]").set_input_files(
                {
                    "name": "input.csv",
                    "mimeType": "text/csv",
                    "buffer": b"id,date,category,amount,reference\n100001,2025-12-31,Test,5,REF01",
                }
            )
            wait("Confirm import")
        print(section, "OK", flush=True)
    browser.close()
