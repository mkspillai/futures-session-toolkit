"""Optional local browser end-to-end test: pip install playwright; install Chromium."""
import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), args=["--no-sandbox"], headless=True)
    page=b.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    page.set_default_timeout(12000)
    page.on("dialog",lambda d:d.accept())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto((Path(__file__).parent/"index.html").as_uri())
    page.get_by_role("heading",name="Performance overview").wait_for()
    page.get_by_role("button",name="Accounts",exact=True).first.click()
    page.get_by_role("button",name="+ Add account",exact=True).click()
    page.locator('[name=name]').fill("QA evaluation")
    page.locator('[name=target]').fill("3000")
    page.locator('[name=drawdown]').fill("2000")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_text("QA evaluation",exact=True).wait_for()
    page.get_by_role("button",name="Trades",exact=True).click()
    page.get_by_role("button",name="+ New trade",exact=True).click()
    page.locator('[name=instrument]').fill("MNQ")
    page.locator('[name=gross]').fill("120")
    page.locator('[name=fees]').fill("2.50")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_text("+$117.50",exact=True).wait_for()
    page.get_by_role("button",name="Journal",exact=True).click()
    page.get_by_role("button",name="+ Journal entry",exact=True).click()
    page.locator('[name=review]').fill("QA review.")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_text("QA review.",exact=True).wait_for()
    page.get_by_role("button",name="Import & sync",exact=True).click()
    csv=b'id,instrument,side,quantity,entry_time,exit_time,gross_pnl,fees\nx,MES,long,1,2026-12-21T09:30:00-05:00,2026-12-21T09:35:00-05:00,40.00,1.00\n'
    page.locator('#csvFile').set_input_files({"name":"qa.csv","mimeType":"text/csv","buffer":csv})
    page.get_by_role("button",name="Preview file").click()
    page.get_by_role("button",name="Import 1 trades").click()
    page.get_by_role("button",name="Overview",exact=True).click()
    page.get_by_text("+$156.50",exact=True).first.wait_for()
    page.reload()
    page.get_by_text("+$156.50",exact=True).first.wait_for()
    page.get_by_role("button",name="Settings",exact=True).click()
    with page.expect_download() as dl:
        page.get_by_role("button",name="Export JSON backup").click()
    with tempfile.TemporaryDirectory() as d:
        backup=Path(d)/"backup.json";dl.value.save_as(backup)
        page.get_by_role("button",name="Start empty",exact=True).click()
        page.locator('#restoreFile').set_input_files(backup)
        page.get_by_text("Backup restored",exact=True).wait_for()
        page.get_by_role("button",name="Overview",exact=True).click()
        page.get_by_text("+$156.50",exact=True).first.wait_for()
    page.get_by_role("button",name="Settings",exact=True).click()
    page.get_by_role("button",name="Load sample trades").click()
    page.get_by_role("button",name="Overview",exact=True).click()
    page.get_by_text("Sample data",exact=True).wait_for()
    page.screenshot(path="/tmp/trading-diary-desktop.png",full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path="/tmp/trading-diary-mobile.png",full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    assert not errors,errors
    print("Passed account, trade, diary, CSV, storage, backup/restore, sample and mobile smoke tests")
    b.close()
