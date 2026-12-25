const test=require('node:test'),assert=require('node:assert/strict'),C=require('./core.js');
function fixtures(){const s=C.blank();s.accounts=[C.account({id:'a',name:'Test',type:'Evaluation',starting:5000000,target:300000,drawdown:200000,mode:'eod'})];return s;}
function t(s,raw={}){return C.trade({id:'t'+Math.random(),accountId:'a',instrument:'MNQ',side:'long',quantity:2,entry:'2026-12-21T09:30:00-05:00',exit:'2026-12-21T09:40:00-05:00',gross:10000,fees:100,...raw},s.accounts);}
test('money uses integer cents, rejects malformed amounts',()=>{assert.equal(C.money('-12.39'),-1239);assert.equal(C.money('1.01'),101);assert.throws(()=>C.money('1.001'));assert.throws(()=>C.money('NaN'));});
test('blank and demo backups validate',()=>{assert.deepEqual(C.validate(C.blank()),C.blank());assert.equal(C.validate(C.demo()).trades.length,20);});
test('requires a valid account, side, quantity, chronology and timestamp offset',()=>{const s=fixtures();for(const x of [{accountId:'bad'},{side:'buy'},{quantity:1.5},{exit:'2026-12-20T09:40:00Z'},{entry:'2026-12-21T09:30:00'},{entry:'2026-02-30T09:30:00Z'},{fees:-1}])assert.throws(()=>t(s,x));});
test('metrics include commissions, breakevens, and realized drawdown',()=>{const s=fixtures();const m=C.metrics([t(s,{id:'1'}),t(s,{id:'2',gross:-5000,fees:100}),t(s,{id:'3',gross:100,fees:100})]);assert.equal(m.pnl,4800);assert.equal(m.gross,5100);assert.equal(m.fees,300);assert.equal(m.win,1);assert.equal(m.loss,1);assert.equal(m.flat,1);assert.equal(m.winRate,1/3);assert.equal(m.dd,5100);assert.equal(m.expectancy,1600);assert.equal(m.pf,9900/5100);});
test('empty and all-win profit factor',()=>{const s=fixtures();assert.equal(C.metrics([]).pf,null);assert.equal(C.metrics([t(s)]).pf,Infinity);});
test('static floor flags threshold touches',()=>{const s=fixtures(),a={...s.accounts[0],mode:'static'};const r=C.rules(a,[t(s,{gross:-200000,fees:0})],'America/New_York');assert.equal(r.room,0);assert.ok(r.breach);});
test('EOD trailing floor updates only on subsequent calendar day',()=>{const s=fixtures(),a=s.accounts[0];const r=C.rules(a,[t(s,{id:'1',gross:100000,fees:0}),t(s,{id:'2',entry:'2026-12-22T09:30:00-05:00',exit:'2026-12-22T09:40:00-05:00',gross:-50000,fees:0})],'America/New_York');assert.equal(r.floor,4900000);assert.equal(r.balance,5050000);assert.equal(r.room,150000);});
test('account rules exclude other accounts',()=>{const s=fixtures();s.accounts.push(C.account({id:'b',name:'Other',type:'Personal',starting:10000}));assert.equal(C.rules(s.accounts[0],[t(s,{accountId:'b'})],s.timezone).pnl,0);});
test('calendar dates honor reporting timezone',()=>{assert.equal(C.day('2026-12-22T01:00:00Z','America/New_York'),'2026-12-21');});
test('CSV supports BOM, CRLF, escaped quotes and multiline values',()=>{assert.deepEqual(C.parseCSV('\uFEFFa,b\r\n"quote ""yes""","line\nline"\r\n'),[['a','b'],['quote "yes"','line\nline']]);assert.throws(()=>C.parseCSV('a,b\n"bad'));assert.throws(()=>C.parseCSV('a,b\n"x"junk,2'));});
const header='id,instrument,side,quantity,entry_time,exit_time,gross_pnl,fees';
const row='x,MNQ,long,1,2026-12-21T09:30:00-05:00,2026-12-21T09:35:00-05:00,12.50,1.80';
test('preview validates rows without mutating state and deduplicates external IDs',()=>{const s=fixtures(),p=C.previewCSV(header+'\n'+row+'\n'+row+'\n'+row.replace('12.50','oops'),'a',s);assert.equal(p.accepted.length,1);assert.equal(p.duplicates.length,1);assert.equal(p.errors.length,1);assert.equal(s.trades.length,0);s.trades=p.accepted;assert.equal(C.previewCSV(header+'\n'+row,'a',s).duplicates.length,1);});
test('different external IDs preserve identical trade fields',()=>{const s=fixtures(),p=C.previewCSV(header+'\n'+row+'\n'+row.replace(/^x,/,'y,'),'a',s);assert.equal(p.accepted.length,2);});
test('without external IDs identical fields deduplicate',()=>{const s=fixtures(),r=row.replace(/^x,/ , ',');assert.equal(C.previewCSV(header+'\n'+r+'\n'+r,'a',s).duplicates.length,1);});
test('invalid headers and invalid account are handled',()=>{const s=fixtures();assert.throws(()=>C.previewCSV('x,y\n1,2','a',s));assert.equal(C.previewCSV(header+'\n'+row,'unknown',s).errors.length,1);});
test('export/import preserves gross and fees, protects formula strings',()=>{const s=fixtures(),x=t(s,{gross:-5000,notes:'=1+1'});const csv=C.exportCSV([x]);assert.ok(csv.includes("'=1+1"));const p=C.previewCSV(csv,'a',s);assert.equal(p.accepted[0].gross,x.gross);assert.equal(p.accepted[0].fees,x.fees);});
test('backup rejects duplicate IDs and dangling account references',()=>{const s=fixtures();const x=t(s);assert.throws(()=>C.validate({...s,trades:[x,x]}));assert.throws(()=>C.validate({...s,accounts:[],trades:[x]}));});
test('journal validates dates and account',()=>{const s=fixtures(),j={accountId:'a',date:'2026-12-21',mood:'Focused',discipline:'Yes'};assert.equal(C.journal(j,s.accounts).date,j.date);assert.throws(()=>C.journal({...j,date:'2026-02-30'},s.accounts));});
test('re-importing an exported manual trade skips its original ID',()=>{const s=fixtures();s.trades=[t(s,{id:'manual-001'})];assert.equal(C.previewCSV(C.exportCSV(s.trades),'a',s).duplicates.length,1);});

test('large aggregate totals, drawdown and account results are exact',()=>{
  const s=fixtures(), base=t(s,{id:'base',gross:-1e11,fees:1e11});
  const rows=Array.from({length:50000},(_,i)=>({...base,id:String(i).padStart(5,'0')}));
  const m=C.metrics(rows);
  assert.equal(m.pnl,-10000000000000000n);
  assert.equal(m.dd,10000000000000000n);
  assert.equal(m.curve.at(-1).value,m.pnl);
  assert.equal(C.group(rows,x=>x.side)[0].pnl,m.pnl);
  const r=C.rules(s.accounts[0],rows,s.timezone);
  assert.equal(r.pnl,m.pnl);
  assert.equal(r.remaining,10000000000300000n);
  assert.equal(r.progress,0);
  assert.ok(r.breach);
  assert.doesNotThrow(()=>JSON.stringify({...s,trades:rows}));
});
test('cancellation does not silently lose a cent',()=>{
  const s=fixtures(), base=t(s,{gross:-1e11,fees:1e11});
  const rows=Array.from({length:45036},(_,i)=>({...base,id:'loss'+i}));
  rows.push({...base,id:'odd',gross:-1,fees:0});
  for(let i=0;i<100;i++)rows.push({...base,id:'win'+i,gross:1e11,fees:0});
  assert.equal(C.metrics(rows).pnl,-8997200000000001);
  assert.equal(C.group(rows,x=>x.side)[0].pnl,-8997200000000001);
});

test('exact money text near supported limit and signed cents',()=>{
  for(const [raw,cents] of [['999999999.99',99999999999],['1000000000.00',100000000000],['-0.01',-1],['+000000000000001.09',109],['-0.00',0]])assert.equal(C.money(raw),cents);
  for(const raw of ['1000000000.01','-1000000000.01','1e3','1.001'])assert.throws(()=>C.money(raw));
});
test('equal close instants use matching ordinal ID order',()=>{
  const s=fixtures(),rows=[t(s,{id:'a',gross:-200,fees:0}),t(s,{id:'Z',gross:100,fees:0})];
  assert.deepEqual(C.ordered(rows).map(x=>x.id),['Z','a']);
  assert.equal(C.metrics(rows).dd,200);
});
const eodFixtures=require('../../tests/fixtures/eod-replay.json');
for(const f of eodFixtures)test('shared EOD replay: '+f.name,()=>{
  const a=C.account({id:'a',name:'Test',type:'Evaluation',starting:f.start,drawdown:f.distance,mode:'eod'});
  const rows=f.trades.map((r,i)=>C.trade({id:String(i),accountId:a.id,instrument:'MNQ',side:'long',quantity:1,entry:r.day+'T14:00:00Z',exit:r.day+'T14:'+String(i+1).padStart(2,'0')+':00Z',gross:r.gross,fees:r.fee},[a]));
  const r=C.rules(a,rows,'America/New_York');
  assert.equal(r.balance,f.recordedBalance); assert.equal(r.floor,f.floor); assert.equal(r.nextFloor,f.nextFloor);
  assert.equal(Boolean(r.touch),f.touch); assert.equal(Boolean(r.breach),f.breach); assert.equal(r.breachProvisional,f.provisional);
  // Compare each daily prefix with the Python fixture's expected daily floors.
  for(const row of f.daily){
    const prefix=rows.filter(t=>C.day(t.exit,'America/New_York')<=row.day);
    const p=C.rules(a,prefix,'America/New_York');
    assert.equal(p.balance,row.balance); assert.equal(p.floor,row.before); assert.equal(p.nextFloor,row.after); assert.equal(Boolean(p.breach),row.breached);
  }
});
