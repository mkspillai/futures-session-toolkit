/* MIT — advanced closed-trade analytics; amounts in integer cents except averages. */
(function (root) {
  "use strict";
  const MAX_CENTS = 1e11;
  const ISO_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,3}))?)?(Z|([+-])(\d{2}):(\d{2}))$/;
  const fail = (message) => { throw new Error(message); };
  const compareText = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  function parseTimestamp(value, label) {
    if (typeof value !== "string") {
      fail(label + " must be an ISO timestamp string with timezone.");
    }
    const match = ISO_RE.exec(value);
    if (!match) {
      fail(label + " needs an ISO timestamp with timezone (e.g. 2026-12-21T09:35:00-05:00).");
    }
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const hour = Number(match[4]);
    const minute = Number(match[5]);
    const second = match[6] === undefined ? 0 : Number(match[6]);
    if (month < 1 || month > 12) fail(label + " has an invalid date.");
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    const maxDay = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1];
    if (day < 1 || day > maxDay) fail(label + " has an invalid date.");
    if (hour > 23 || minute > 59 || second > 59) fail(label + " has an invalid time.");
    if (match[9] !== undefined) {
      const offsetHour = Number(match[10]);
      const offsetMinute = Number(match[11]);
      if (offsetHour > 23 || offsetMinute > 59) fail(label + " has an invalid timezone offset.");
    }
    const ms = Date.parse(value);
    if (!Number.isFinite(ms)) fail(label + " could not be parsed as a valid timestamp.");
    return ms;
  }

  function validateCents(value, label, allowNegative) {
    if (!Number.isSafeInteger(value) || Math.abs(value) > MAX_CENTS) {
      fail(label + " must be integer cents within supported range.");
    }
    if (!allowNegative && value < 0) {
      fail(label + " cannot be negative.");
    }
    return value;
  }

  function normalizeTrade(trade) {
    if (!trade || typeof trade !== "object") fail("Each trade must be an object.");
    if (typeof trade.id !== "string" || !trade.id.trim()) {
      fail("Trade id must be a non-empty string.");
    }
    const gross = validateCents(trade.gross, "Gross P&L", true);
    const fees = validateCents(trade.fees, "Fees", false);
    const net = gross - fees;
    if (!Number.isSafeInteger(net)) fail("Net P&L exceeds safe integer range.");
    const entryMs = parseTimestamp(trade.entry, "Entry time");
    const exitMs = parseTimestamp(trade.exit, "Exit time");
    if (exitMs < entryMs) fail("Exit time cannot be before entry time.");
    return { id: trade.id, net, exitMs, durationMs: exitMs - entryMs };
  }

  function requireTrades(trades) {
    if (!trades || typeof trades === "string" || typeof trades[Symbol.iterator] !== "function") {
      fail("Trades must be an iterable collection.");
    }
    return [...trades];
  }

  function summarizeNormalized(rows) {
    const ordered = [...rows].sort((a, b) => (a.exitMs - b.exitMs) || compareText(a.id, b.id));
    let wins = 0, losses = 0, profit = 0n, loss = 0n;
    let best = null, worst = null;
    let winStreak = 0, lossStreak = 0, maxWinStreak = 0, maxLossStreak = 0;
    let duration = 0n;
    for (const row of ordered) {
      duration += BigInt(row.durationMs);
      if (row.net > 0) {
        wins++;
        profit += BigInt(row.net);
        best = best === null ? row.net : Math.max(best, row.net);
        winStreak++;
        lossStreak = 0;
      } else if (row.net < 0) {
        losses++;
        loss += BigInt(row.net);
        worst = worst === null ? row.net : Math.min(worst, row.net);
        lossStreak++;
        winStreak = 0;
      } else {
        winStreak = 0;
        lossStreak = 0;
      }
      maxWinStreak = Math.max(maxWinStreak, winStreak);
      maxLossStreak = Math.max(maxLossStreak, lossStreak);
    }
    const count = ordered.length;
    const averageWinner = wins ? Number(profit) / wins : null;
    const averageLoser = losses ? Number(loss) / losses : null;
    return {
      count,
      wins,
      losses,
      averageWinner,
      averageLoser,
      largestWinner: best,
      largestLoser: worst,
      maxWinStreak,
      maxLossStreak,
      averageDurationMs: count ? Number(duration) / count : null,
      payoffRatio: wins && losses ? averageWinner / (-averageLoser) : null,
    };
  }

  function summarize(trades) {
    return summarizeNormalized(requireTrades(trades).map(normalizeTrade));
  }

  function breakdown(trades, key) {
    if (typeof key !== "function") fail("Breakdown key must be a function.");
    const groups = new Map();
    for (const trade of requireTrades(trades)) {
      const normalized = normalizeTrade(trade);
      const label = key(trade);
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(normalized);
    }
    return [...groups.entries()]
      .sort(([a], [b]) => compareText(String(a), String(b)))
      .map(([label, rows]) => {
        const sum = rows.reduce((total, row) => total + BigInt(row.net), 0n);
        const netPnl = sum >= BigInt(Number.MIN_SAFE_INTEGER) && sum <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(sum) : sum;
        return { label, netPnl, ...summarizeNormalized(rows) };
      });
  }

  const api = { summarize, breakdown };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.DiaryAnalytics = api;
})(globalThis);
