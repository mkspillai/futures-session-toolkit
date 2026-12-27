"""Optional local browser end-to-end test: pip install playwright; install Chromium."""
import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), args=["--no-sandbox"], headless=True)
    page=b.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    page.set_default_timeout(12000)
    dialog_response={"accept":True}
    page.on("dialog",lambda d:d.accept() if dialog_response["accept"] else d.dismiss())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto((Path(__file__).parent/"index.html").as_uri())
    page.get_by_role("heading",name="Performance overview").wait_for()
    # The empty dashboard shortcut is cancellable and clearly labels synthetic data.
    demo=page.get_by_role("button",name="Try sample data",exact=True)
    demo.wait_for()
    dialog_response["accept"]=False
    demo.click()
    assert demo.is_visible()
    assert page.evaluate("localStorage.getItem(KEY) === null")
    dialog_response["accept"]=True
    demo.click()
    page.get_by_text("Sample data",exact=True).wait_for()
    assert not demo.is_visible()
    page.get_by_role("button",name="Start empty",exact=True).click()
    demo.wait_for()
    # Simulate a different tab saving records between rendering and activation.
    page.evaluate("localStorage.setItem(KEY,JSON.stringify(C.demo()))")
    demo.click()
    page.get_by_text("Saved diary changed in another tab. Reload before loading sample data.",exact=True).wait_for()
    assert page.evaluate("C.validate(JSON.parse(localStorage.getItem(KEY))).trades.length > 0")
    page.evaluate("localStorage.removeItem(KEY)")
    page.reload()
    demo.wait_for()
    # A real browser must enforce the built policy, not just parse its metadata.
    # Only synthetic, inert markers are used; no external host is contacted.
    page.evaluate("""() => {
        window.qaCspViolations=[];
        document.addEventListener('securitypolicyviolation',e=>qaCspViolations.push(e.effectiveDirective));
        const script=document.createElement('script');
        script.textContent='window.qaUnexpectedScript=1';
        document.head.append(script);
        const button=document.createElement('button');
        button.setAttribute('onclick','window.qaUnexpectedHandler=1');
        document.body.append(button);
        button.click();
        button.remove();
        fetch('data:text/plain,qa').catch(()=>{});
    }""")
    page.wait_for_function("""() => ['script-src-elem','script-src-attr','connect-src'].every(x=>qaCspViolations.includes(x))""")
    assert page.evaluate("typeof qaUnexpectedScript === 'undefined' && typeof qaUnexpectedHandler === 'undefined'")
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
    page.locator('[name=review]').fill("QA review. <b id=qaMarkup>literal</b>")
    page.get_by_role("button",name="Save",exact=True).click()
    page.get_by_text("QA review. <b id=qaMarkup>literal</b>",exact=True).wait_for()
    assert page.locator("#qaMarkup").count()==0
    page.get_by_role("button",name="Import & sync",exact=True).click()
    csv=b'id,instrument,side,quantity,entry_time,exit_time,gross_pnl,fees\nx,MES,long,1,2026-12-21T09:30:00-05:00,2026-12-21T09:35:00-05:00,40.00,1.00\n'
    page.locator('#csvFile').set_input_files({"name":"qa.csv","mimeType":"text/csv","buffer":csv})
    page.get_by_role("button",name="Preview file").click()
    page.get_by_role("button",name="Import 1 trades").click()
    page.get_by_role("button",name="Overview",exact=True).click()
    page.get_by_text("+$156.50",exact=True).first.wait_for()
    page.get_by_text("Avg winner",exact=True).wait_for()
    page.get_by_text("Payoff ratio",exact=True).wait_for()
    page.get_by_text("Max streaks",exact=True).wait_for()
    page.get_by_text("2W / 0L",exact=True).wait_for()
    page.get_by_role("heading",name="By side").wait_for()
    page.reload()
    page.get_by_text("+$156.50",exact=True).first.wait_for()
    assert not page.get_by_role("button",name="Try sample data",exact=True).is_visible()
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
    page.get_by_role("heading",name="By side").wait_for()
    page.get_by_role("cell",name="short",exact=True).first.wait_for()
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    # EOD touch can recover within the same day; a later daily close can breach.
    page.evaluate("""() => {
        state=C.blank();
        const a=C.account({id:'eod',name:'EOD QA',type:'Evaluation',starting:100000,drawdown:10000,mode:'eod'});
        state.accounts=[a];
        const trade=(id,day,minute,gross)=>C.trade({id,accountId:a.id,instrument:'MNQ',side:'long',quantity:1,entry:day+'T14:00:00Z',exit:day+'T14:'+minute+':00Z',gross,fees:0},state.accounts);
        state.trades=[trade('1','2026-12-21','01',-10000),trade('2','2026-12-21','02',15000)];
        view='accounts';render();
    }""")
    page.get_by_text("Recorded intraday threshold touch",exact=True).wait_for()
    page.get_by_text("Estimated next-day floor (latest day provisional) $950.00",exact=True).wait_for()
    page.evaluate("""() => {
        const base=state.trades[0];
        state.trades.push({...base,id:'3',entry:'2026-12-22T14:00:00.000Z',exit:'2026-12-22T14:01:00.000Z',gross:-10000});
        render();
    }""")
    page.get_by_text("Provisional closing breach",exact=True).wait_for()
    # Generate a valid synthetic worst-case history in the isolated browser (no storage writes).
    page.set_viewport_size({"width":1440,"height":1000})
    page.evaluate("""() => {
        state=C.blank();
        const a=C.account({id:'stress',name:'Stress test',type:'Evaluation',starting:5000000,target:300000,drawdown:200000});
        state.accounts=[a];
        const base=C.trade({id:'base',accountId:a.id,instrument:'MNQ',side:'long',quantity:1,entry:'2026-12-21T09:30:00Z',exit:'2026-12-21T09:40:00Z',gross:-1e11,fees:1e11},state.accounts);
        state.trades=Array.from({length:50000},(_,i)=>({...base,id:String(i)}));
        accountFilter='all';from='';to='';view='dashboard';render();
    }""")
    page.get_by_text("-$100,000,000,000,000.00",exact=True).first.wait_for()
    page.get_by_role("button",name="Accounts",exact=True).first.click()
    page.get_by_text("$100,000,000,003,000.00 remaining",exact=True).wait_for()
    assert not errors,errors
    print("Passed account, trade, diary, analytics, CSV, storage, backup/restore, sample, mobile and large-aggregate smoke tests")
    b.close()
