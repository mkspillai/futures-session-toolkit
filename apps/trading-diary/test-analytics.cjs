const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('./analytics.js');

const t = (id, gross, fees = 0, side = 'long', extra = {}) => ({
  id,
  gross,
  fees,
  side,
  entry: '2026-12-21T14:30:00Z',
  exit: '2026-12-21T14:40:00Z',
  ...extra,
});

test('net averages and extremes include fees', () => {
  const m = A.summarize([t('1', 1100, 100), t('2', 2100, 100), t('3', -400, 100)]);
  assert.equal(m.averageWinner, 1500);
  assert.equal(m.averageLoser, -500);
  assert.equal(m.largestWinner, 2000);
  assert.equal(m.largestLoser, -500);
  assert.equal(m.payoffRatio, 3);
  assert.equal(m.averageDurationMs, 600000);
});

test('flat trades reset streaks and ordering is deterministic', () => {
  const m = A.summarize([t('5', -1), t('2', 1), t('1', 1), t('3', 0), t('4', -1)]);
  assert.equal(m.maxWinStreak, 2);
  assert.equal(m.maxLossStreak, 2);
});

test('empty and one-sided results are defined', () => {
  assert.equal(A.summarize([]).averageDurationMs, null);
  assert.equal(A.summarize([t('1', 1)]).payoffRatio, null);
  assert.equal(A.summarize([t('1', -1)]).largestWinner, null);
});

test('group totals reconcile and preserve separate sides', () => {
  const g = A.breakdown([t('1', 100, 10), t('2', -50, 10, 'short')], x => x.side);
  assert.equal(g.length, 2);
  assert.equal(g.reduce((n, x) => n + x.netPnl, 0), 30);
});

test('orders mixed timezone offsets by UTC instant and breaks ties deterministically', () => {
  const trades = [
    t('c', 10, 0, 'long', { entry: '2026-12-21T14:25:00Z', exit: '2026-12-21T14:30:00Z' }), // 3rd: 14:30Z (+10)
    t('b', -10, 0, 'long', { entry: '2026-12-21T09:15:00-05:00', exit: '2026-12-21T09:20:00-05:00' }), // 2nd: 14:20Z (-10)
    t('a', 10, 0, 'long', { entry: '2026-12-21T19:30:00+05:30', exit: '2026-12-21T19:40:00+05:30' }), // 1st: 14:10Z (+10)
  ];
  const snapshot = trades.map(x => ({ ...x }));
  const m = A.summarize(trades);
  assert.equal(m.maxWinStreak, 1);
  assert.equal(m.maxLossStreak, 1);
  assert.equal(m.averageDurationMs, 400000);
  assert.deepEqual(trades, snapshot);

  const tiedA = A.summarize([
    t('2', -10, 0, 'long', { entry: '2026-12-21T09:00:00-05:00', exit: '2026-12-21T09:30:00-05:00' }), // 14:30Z
    t('1', 10, 0, 'long', { entry: '2026-12-21T14:00:00Z', exit: '2026-12-21T14:30:00Z' }), // 14:30Z
  ]);
  const tiedB = A.summarize([
    t('1', 10, 0, 'long', { entry: '2026-12-21T14:00:00Z', exit: '2026-12-21T14:30:00Z' }),
    t('2', -10, 0, 'long', { entry: '2026-12-21T09:00:00-05:00', exit: '2026-12-21T09:30:00-05:00' }),
  ]);
  assert.deepEqual(tiedA, tiedB);

  const grouped = A.breakdown([
    t('2', -10, 0, 'short', { entry: '2026-12-21T09:15:00-05:00', exit: '2026-12-21T09:20:00-05:00' }),
    t('1', 20, 0, 'long', { entry: '2026-12-21T14:00:00Z', exit: '2026-12-21T14:10:00Z' }),
    t('3', 15, 0, 'short', { entry: '2026-12-21T14:00:00Z', exit: '2026-12-21T14:05:00Z' }),
    t('4', 15, 0, 'short', { entry: '2026-12-21T14:25:00Z', exit: '2026-12-21T14:30:00Z' }),
  ], x => x.side);
  assert.deepEqual(grouped.map(g => g.label), ['long', 'short']);
  assert.equal(grouped[1].maxWinStreak, 1);
  assert.equal(grouped[1].maxLossStreak, 1);
});

test('rejects missing values, invalid collections and invalid key functions', () => {
  for (const bad of [
    null,
    undefined,
    'not-a-trade',
    { ...t('1', 100, 0), fees: undefined },
    { ...t('1', 100, 0), gross: undefined },
    t('1', null, 0),
    t('1', 100, null),
    t('', 100, 0),
    t('   ', 100, 0),
    { ...t('1', 100, 0), id: 1 },
    { ...t('1', 100, 0), entry: undefined },
    { ...t('1', 100, 0), exit: undefined },
    { ...t('1', 100, 0), entry: null },
    { ...t('1', 100, 0), exit: null },
  ]) {
    assert.throws(() => A.summarize([bad]));
  }
  assert.throws(() => A.summarize(null));
  assert.throws(() => A.summarize('abc'));
  assert.throws(() => A.breakdown([t('1', 100, 0)], null));
  assert.throws(() => A.breakdown(null, x => x.side));
});

test('rejects malformed amounts, negative fees and out-of-range cents', () => {
  for (const bad of [
    t('1', 10.5, 0),
    t('1', 100, 0.5),
    t('1', '100', 0),
    t('1', 100, '10'),
    t('1', NaN, 0),
    t('1', 100, NaN),
    t('1', Infinity, 0),
    t('1', 100, -1),
    t('1', 1e11 + 1, 0),
    t('1', -1e11 - 1, 0),
    t('1', 0, 1e11 + 1),
  ]) {
    assert.throws(() => A.summarize([bad]));
  }
});

test('rejects invalid timestamps including naive, impossible dates and bad offsets', () => {
  const invalid = [
    'invalid',
    '2026-12-21T14:30:00',
    '2026-12-21 14:30:00Z',
    '2026-02-30T14:30:00Z',
    '2026-13-01T14:30:00Z',
    '2026-12-21T24:00:00Z',
    '2026-12-21T12:60:00Z',
    '2026-12-21T12:00:60Z',
    '2026-12-21T14:30:00+25:00',
    '2026-12-21T14:30:00+05:60',
    1766327400000,
  ];
  for (const stamp of invalid) {
    assert.throws(() => A.summarize([t('1', 100, 0, 'long', { entry: stamp })]));
    assert.throws(() => A.summarize([t('1', 100, 0, 'long', { exit: stamp })]));
  }
});

test('rejects reversed durations and allows zero-duration equivalent instants', () => {
  assert.throws(() => A.summarize([
    t('1', 100, 0, 'long', { entry: '2026-12-21T15:00:00Z', exit: '2026-12-21T14:40:00Z' }),
  ]));
  assert.throws(() => A.summarize([
    t('1', 100, 0, 'long', { entry: '2026-12-21T14:30:00Z', exit: '2026-12-21T09:20:00-05:00' }),
  ]));
  const zero = A.summarize([
    t('1', 100, 0, 'long', { entry: '2026-12-21T14:30:00Z', exit: '2026-12-21T09:30:00-05:00' }),
  ]);
  assert.equal(zero.averageDurationMs, 0);
});

test('large totals stay exact after crossing the safe integer range and cancelling',()=>{
  const rows=Array.from({length:45036},(_,i)=>t('loss'+i,-1e11,1e11));
  rows.push(t('odd',-1));
  for(let i=0;i<100;i++)rows.push(t('win'+i,1e11));
  assert.equal(A.breakdown(rows,x=>x.side)[0].netPnl,-8997200000000001);
});
test('50,000 allowed maximum-loss trades retain exact totals without throwing',()=>{
  const rows=Array.from({length:50000},(_,i)=>t(String(i),-1e11,1e11));
  const g=A.breakdown(rows,x=>x.side)[0];
  assert.equal(g.netPnl,-10000000000000000n);
  assert.equal(g.averageLoser,-2e11);
  assert.equal(g.maxLossStreak,50000);
});
