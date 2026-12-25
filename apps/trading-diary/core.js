/* Open Trading Diary — MIT. Pure data, CSV, and analytics functions. */
(function (root) {
  "use strict";
  const fail = m => { throw new Error(m); };
  const str = (x, max = 300) => String(x ?? '').trim().slice(0, max);
  const uid = () => globalThis.crypto?.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2);
  function money(v, label='Amount') {
    const s=String(v??'').trim();
    if(!/^[+-]?\d+(?:\.\d{1,2})?$/.test(s)) fail(label+' must be a number with up to two decimal places.');
    const negative=s.startsWith('-'),parts=s.replace(/^[+-]/,'').split('.');
    // Parse the decimal text directly rather than multiplying a binary float.
    const whole=parts[0].replace(/^0+(?=\d)/,'');if(whole.length>10)fail(label+' is out of range.');
    const n=BigInt(whole)*100n+BigInt((parts[1]||'').padEnd(2,'0'));
    if(n>100000000000n)fail(label+' is out of range.');
    return Number(negative?-n:n);
  }
  const cents = (n, label) => {
    if(!Number.isSafeInteger(n)||Math.abs(n)>1e11) fail(label+' must be integer cents.');
    return n;
  };
  const iso = (v, label) => {
    const s=str(v);
    if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,3})?)?(?:Z|[+-]\d{2}:\d{2})$/.test(s) || !Number.isFinite(Date.parse(s))) fail(label+' needs an ISO timestamp with timezone (e.g. 2026-12-21T09:35:00-05:00).');
    const y=Number(s.slice(0,4)), m=Number(s.slice(5,7)), d=Number(s.slice(8,10));
    if(d<1 || d>new Date(Date.UTC(y,m,0)).getUTCDate() || m<1 || m>12) fail(label+' has an invalid date.');
    return new Date(s).toISOString();
  };
  const date = (v) => { const s=str(v); if(!/^\d{4}-\d\d-\d\d$/.test(s)||!Number.isFinite(Date.parse(s))||new Date(s).toISOString().slice(0,10)!==s) fail('Invalid diary date.');return s; };
  const dayFormats=new Map();
  function day(t, tz='America/New_York') {
    let fmt=dayFormats.get(tz);if(!fmt){fmt=new Intl.DateTimeFormat('en-CA',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit'});if(dayFormats.size>=64)dayFormats.clear();dayFormats.set(tz,fmt);}
    const p=fmt.formatToParts(new Date(t));
    const a=Object.fromEntries(p.map(x=>[x.type,x.value])); return a.year+'-'+a.month+'-'+a.day;
  }
  function account(raw) {
    const name=str(raw.name,100), type=str(raw.type);
    if(!name) fail('Account name is required.');
    if(!['Evaluation','Funded','Personal'].includes(type)) fail('Invalid account type.');
    const starting=cents(raw.starting,'Starting balance');
    const target=cents(raw.target??0,'Profit target'), drawdown=cents(raw.drawdown??0,'Drawdown');
    if(starting<0||target<0||drawdown<0) fail('Account amounts cannot be negative.');
    const mode=raw.mode||'static';
    if(!['static','eod'].includes(mode)) fail('Invalid drawdown mode.');
    const id=str(raw.id||uid(),100);
    return {id,name,type,provider:str(raw.provider,100),starting,target,drawdown,mode};
  }
  function trade(raw, accounts) {
    const accountId=str(raw.accountId,100);
    if(!accounts.some(a=>a.id===accountId)) fail('Choose a valid account.');
    const instrument=str(raw.instrument,30).toUpperCase();
    if(!instrument) fail('Instrument is required.');
    const side=str(raw.side).toLowerCase();
    if(!['long','short'].includes(side)) fail('Side must be long or short.');
    const quantity=Number(raw.quantity);
    if(!Number.isInteger(quantity)||quantity<1||quantity>1000000) fail('Quantity must be a positive integer.');
    const entry=iso(raw.entry,'Entry time'), exit=iso(raw.exit,'Exit time');
    if(entry>exit) fail('Exit time cannot be before entry time.');
    const gross=cents(raw.gross,'Gross P&L'),fees=cents(raw.fees??0,'Fees');
    if(fees<0) fail('Fees cannot be negative.');
    const price = (v,label) => { if(v===undefined||v===null||v==='') return null; const n=Number(v);if(!Number.isFinite(n)||Math.abs(n)>1e9)fail('Invalid '+label);return n; };
    return {id:str(raw.id||uid(),100),externalId:str(raw.externalId,150),accountId,instrument,side,quantity,entry,exit,gross,fees,entryPrice:price(raw.entryPrice,'entry price'),exitPrice:price(raw.exitPrice,'exit price'),setup:str(raw.setup,80),notes:str(raw.notes,5000)};
  }
  function journal(raw,accounts) {
    const accountId=str(raw.accountId,100); if(!accounts.some(a=>a.id===accountId))fail('Choose a valid account.');
    const mood=str(raw.mood), discipline=str(raw.discipline);
    if(!['Calm','Focused','Anxious','Frustrated','Tired','Other'].includes(mood)||!['Yes','Partly','No'].includes(discipline))fail('Invalid journal mood or discipline.');
    return {id:str(raw.id||uid(),100),accountId,date:date(raw.date),mood,discipline,plan:str(raw.plan,5000),review:str(raw.review,5000)};
  }
  function blank(){return {version:1,timezone:'America/New_York',demo:false,accounts:[],trades:[],journal:[]};}
  function validate(raw) {
    if(!raw||raw.version!==1||!Array.isArray(raw.accounts)||!Array.isArray(raw.trades)||!Array.isArray(raw.journal))fail('Not a version 1 Trading Diary backup.');
    if(raw.accounts.length>1000||raw.trades.length>50000||raw.journal.length>50000)fail('Backup exceeds supported limits.');
    const timezone=str(raw.timezone||'America/New_York'); day(new Date(),timezone);
    const accounts=raw.accounts.map(account);
    function unique(rows,label){if(new Set(rows.map(r=>r.id)).size!==rows.length)fail('Duplicate '+label+' IDs.');return rows;}
    unique(accounts,'account');
    const trades=unique(raw.trades.map(t=>trade(t,accounts)),'trade');
    const external=trades.filter(t=>t.externalId).map(t=>JSON.stringify([t.accountId,t.externalId]));
    if(new Set(external).size!==external.length)fail('Duplicate external trade IDs.');
    return {version:1,timezone,demo:raw.demo===true,accounts,trades,journal:unique(raw.journal.map(j=>journal(j,accounts)),'journal')};
  }
  const net = t => t.gross-t.fees;
  const ascii = (a,b) => a<b?-1:a>b?1:0;
  const ordered = trades => [...trades].sort((a,b)=>Date.parse(a.exit)-Date.parse(b.exit)||ascii(a.id,b.id));
  // Keep every aggregate exact. Return numbers in the safe range for API compatibility;
  // larger derived totals remain BigInt. Persisted amounts are still integer numbers.
  const exact = n => n >= BigInt(Number.MIN_SAFE_INTEGER) && n <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(n) : n;
  const maxInt = (a,b) => a>b?a:b;
  function metrics(trades) {
    let pnl=0n,gross=0n,fees=0n,win=0,loss=0,flat=0,profits=0n,losses=0n,peak=0n,dd=0n;
    const curve=[{label:'Start',value:0}];
    for(const t of ordered(trades)){
      const n=BigInt(net(t));pnl+=n;gross+=BigInt(t.gross);fees+=BigInt(t.fees);
      if(n>0n){win++;profits+=n;}else if(n<0n){loss++;losses-=n;}else flat++;
      peak=maxInt(peak,pnl);dd=maxInt(dd,peak-pnl);curve.push({label:t.exit,value:exact(pnl)});
    }
    return {pnl:exact(pnl),gross:exact(gross),fees:exact(fees),win,loss,flat,count:trades.length,winRate:trades.length?win/trades.length:null,pf:losses?Number(profits)/Number(losses):profits?Infinity:null,expectancy:trades.length?Number(pnl)/trades.length:null,dd:exact(dd),curve};
  }
  function group(trades,key) {
    const map=new Map();for(const t of trades){const k=key(t);const x=map.get(k)||{label:k,pnl:0n,count:0};x.pnl+=BigInt(net(t));x.count++;map.set(k,x);}
    return [...map.values()].map(x=>({...x,pnl:exact(x.pnl)}));
  }
  function rules(a,trades,tz) {
    const rows=ordered(trades.filter(t=>t.accountId===a.id));
    const starting=BigInt(a.starting),drawdown=BigInt(a.drawdown),target=BigInt(a.target);
    let balance=starting,high=starting,floor=starting-drawdown,breach=null,touch=null,current='',lastExit=null;
    // EOD closes use the prior floor. Once the replay breaches, freeze its
    // floor; still show every recorded trade in account P&L/balance.
    function closeDay(){
      if(!drawdown||breach||!lastExit)return;
      if(balance<=floor){breach=lastExit;return;}
      high=maxInt(high,balance);floor=high-drawdown;
    }
    for(const t of rows){
      const d=day(t.exit,tz);
      if(current&&d!==current&&a.mode==='eod')closeDay();
      current=d;lastExit=t.exit;balance+=BigInt(net(t));
      if(drawdown&&balance<=floor&&!touch)touch=t.exit;
      if(a.mode==='static'&&touch&&!breach)breach=touch;
    }
    const lastDayFloor=floor;
    if(a.mode==='eod'&&current)closeDay();
    const nextFloor=floor,pnl=balance-starting;
    return {balance:exact(balance),pnl:exact(pnl),floor:drawdown?exact(lastDayFloor):null,nextFloor:drawdown?exact(nextFloor):null,room:drawdown?exact(balance-lastDayFloor):null,breach,touch,breachProvisional:a.mode==='eod'&&breach!==null&&breach===lastExit,progress:target?Math.max(0,Math.min(1,Number(pnl)/Number(target))):null,targetMet:target>0n&&pnl>=target,remaining:target?exact(maxInt(0n,target-pnl)):null};
  }
  function parseCSV(input) {
    const s=String(input).replace(/^\uFEFF/,'');if(s.length>10000000)fail('CSV exceeds 10 MB.');
    const rows=[];let row=[],cell='',quoted=false,closed=false;
    for(let i=0;i<s.length;i++){
      const c=s[i];
      if(quoted){if(c==='"'){if(s[i+1]==='"'){cell+='"';i++;}else{quoted=false;closed=true;}}else cell+=c;continue;}
      if(c===','||c==='\r'||c==='\n'){
        row.push(cell);cell='';closed=false;
        if(c!==','){if(c==='\r'&&s[i+1]==='\n')i++;rows.push(row);row=[];}
      } else if(c==='"'&&!cell&&!closed){quoted=true;}else{if(closed||c==='"')fail('Malformed CSV quoting.');cell+=c;}
    }
    if(quoted)fail('Unclosed CSV quote.');
    if(cell||row.length||closed){row.push(cell);rows.push(row);}
    return rows.filter(r=>r.some(x=>x.trim()!==''));
  }
  const fingerprint=t=>JSON.stringify([t.accountId,t.instrument,t.side,t.quantity,t.entry,t.exit,t.gross,t.fees,t.entryPrice,t.exitPrice]);
  function previewCSV(input,accountId,state){
    const rows=parseCSV(input);if(rows.length<2)fail('CSV must contain a header and at least one trade.');
    if(rows.length>50001)fail('CSV exceeds 50,000 rows.');
    const headers=rows.shift().map(h=>h.trim().toLowerCase());
    if(new Set(headers).size!==headers.length)fail('Duplicate CSV headers.');
    for(const h of ['instrument','side','quantity','entry_time','exit_time','gross_pnl'])if(!headers.includes(h))fail('Missing required column: '+h);
    const ids=new Set(state.trades.flatMap(t=>[t.externalId,t.id].filter(Boolean).map(id=>JSON.stringify([t.accountId,id]))));
    const keys=new Set(state.trades.map(fingerprint));
    const accepted=[],errors=[],duplicates=[];
    rows.forEach((r,i)=>{
      const line=i+2;
      try{
        if(r.length!==headers.length)fail('Column count does not match header.');
        const o=Object.fromEntries(headers.map((h,j)=>[h,r[j]]));
        const t=trade({accountId,externalId:o.id,instrument:o.instrument,side:o.side,quantity:o.quantity,entry:o.entry_time,exit:o.exit_time,gross:money(o.gross_pnl,'Gross P&L'),fees:money(o.fees||'0','Fees'),entryPrice:o.entry_price,exitPrice:o.exit_price,setup:o.setup,notes:o.notes},state.accounts);
        const k=JSON.stringify([t.accountId,t.externalId]), f=fingerprint(t);
        if(t.externalId?ids.has(k):keys.has(f)){duplicates.push(line);return;}
        accepted.push(t);if(t.externalId)ids.add(k);keys.add(f);
      }catch(e){errors.push({line,message:e.message});}
    });return {accepted,errors,duplicates};
  }
  const HEADER='id,instrument,side,quantity,entry_time,exit_time,entry_price,exit_price,gross_pnl,fees,setup,notes';
  function exportCSV(trades) {
    const q=v=>{let s=String(v??''); // neutralize formula injection in user-controlled strings
      if(typeof v==='string'&&/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;
      return '"'+s.replaceAll('"','""')+'"';};
    const dollars=n=>(n/100).toFixed(2);const num=n=>n===null?'':String(n);
    return HEADER+'\r\n'+trades.map(t=>[q(t.externalId||t.id),q(t.instrument),q(t.side),t.quantity,q(t.entry),q(t.exit),num(t.entryPrice),num(t.exitPrice),dollars(t.gross),dollars(t.fees),q(t.setup),q(t.notes)].join(',')).join('\r\n')+'\r\n';
  }
  function demo(){
    const s=blank();s.demo=true;
    s.accounts=[account({id:'sample-eval',name:'Sample evaluation',type:'Evaluation',provider:'Demo futures firm',starting:5000000,target:300000,drawdown:200000,mode:'eod'}),account({id:'sample-personal',name:'Sample personal',type:'Personal',provider:'Demo broker',starting:750000})];
    const amounts=[185,-90,320,-60,145,240,-140,385,-75,125,175,-120,260,95,-40,210,130,-115,340,85];
    for(let i=0;i<amounts.length;i++){
      const d=new Date();d.setUTCDate(d.getUTCDate()-amounts.length+i);d.setUTCHours(14,35,0,0);
      const e=new Date(d.getTime()+600000+(i%4)*300000);
      s.trades.push(trade({id:'sample-'+i,accountId:i%5===0?'sample-personal':'sample-eval',instrument:i%4===0?'MES':'MNQ',side:i%3===0?'short':'long',quantity:i%3+1,entry:d.toISOString(),exit:e.toISOString(),gross:amounts[i]*100,fees:180+i%3*180,setup:['Opening range','VWAP retest','Liquidity sweep'][i%3],notes:i%4===0?'Synthetic example: waited for confirmation.':''},s.accounts));
    }
    s.journal=[journal({id:'sample-note',accountId:'sample-eval',date:day(new Date(),s.timezone),mood:'Focused',discipline:'Yes',plan:'Wait for confirmation at planned levels. Keep risk predefined.',review:'Sample entry only. Reviewed trade quality separately from outcome.'},s.accounts)];return s;
  }
  const core={blank,validate,account,trade,journal,money,day,net,metrics,group,rules,parseCSV,previewCSV,exportCSV,HEADER,demo,uid,ordered};
  if(typeof module!=='undefined'&&module.exports)module.exports=core;else root.DiaryCore=core;
})(globalThis);
