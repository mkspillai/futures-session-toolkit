const test=require('node:test'),assert=require('node:assert/strict'),A=require('./analytics.js');
const t=(id,gross,fees=0,side='long')=>({id,gross,fees,side,entry:'2026-12-21T14:30:00Z',exit:'2026-12-21T14:40:00Z'});
test('net averages and extremes include fees',()=>{const m=A.summarize([t('1',1100,100),t('2',2100,100),t('3',-400,100)]);assert.equal(m.averageWinner,1500);assert.equal(m.averageLoser,-500);assert.equal(m.largestWinner,2000);assert.equal(m.largestLoser,-500);assert.equal(m.payoffRatio,3);assert.equal(m.averageDurationMs,600000);});
test('flat trades reset streaks and ordering is deterministic',()=>{const m=A.summarize([t('5',-1),t('2',1),t('1',1),t('3',0),t('4',-1)]);assert.equal(m.maxWinStreak,2);assert.equal(m.maxLossStreak,2);});
test('empty and one-sided results are defined',()=>{assert.equal(A.summarize([]).averageDurationMs,null);assert.equal(A.summarize([t('1',1)]).payoffRatio,null);assert.equal(A.summarize([t('1',-1)]).largestWinner,null);});
test('group totals reconcile and preserve separate sides',()=>{const g=A.breakdown([t('1',100,10),t('2',-50,10,'short')],x=>x.side);assert.equal(g.length,2);assert.equal(g.reduce((n,x)=>n+x.netPnl,0),30);});
