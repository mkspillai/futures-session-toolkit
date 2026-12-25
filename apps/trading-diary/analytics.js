/* MIT — advanced analytics, amounts in integer cents except averages. */
(function(root){
"use strict";
function summarize(trades){
 const rows=[...trades].sort((a,b)=>a.exit.localeCompare(b.exit)||a.id.localeCompare(b.id));
 let wins=0,losses=0,profit=0,loss=0,best=null,worst=null,ws=0,ls=0,maxWinStreak=0,maxLossStreak=0,duration=0;
 for(const t of rows){
  const n=t.gross-t.fees;
  duration+=Date.parse(t.exit)-Date.parse(t.entry);
  if(n>0){wins++;profit+=n;best=best===null?n:Math.max(best,n);ws++;ls=0;}
  else if(n<0){losses++;loss+=n;worst=worst===null?n:Math.min(worst,n);ls++;ws=0;}
  else {ws=0;ls=0;}
  maxWinStreak=Math.max(maxWinStreak,ws);maxLossStreak=Math.max(maxLossStreak,ls);
 }
 return {count:rows.length,wins,losses,averageWinner:wins?profit/wins:null,averageLoser:losses?loss/losses:null,largestWinner:best,largestLoser:worst,maxWinStreak,maxLossStreak,averageDurationMs:rows.length?duration/rows.length:null,payoffRatio:wins&&losses?(profit/wins)/(-loss/losses):null};
}
function breakdown(trades,key){
 const groups=new Map();
 for(const t of trades){const k=key(t);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(t);}
 return [...groups].map(([label,rows])=>({label,netPnl:rows.reduce((n,t)=>n+t.gross-t.fees,0),...summarize(rows)}));
}
const api={summarize,breakdown};
if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.DiaryAnalytics=api;
})(globalThis);
