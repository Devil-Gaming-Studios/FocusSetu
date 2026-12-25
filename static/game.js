"use strict";
// Deterministic game progress derived from the current persisted task log.
// No timer, points farming, or unverified streak claims.
(function(root){
  const XP_PER_QUEST=50, XP_PER_LEVEL=200;
  function progress(tasks) {
    const log=Array.isArray(tasks)?tasks.filter(t=>t && !t.demo):[];
    const cleared=log.filter(t=>t && t.done===true).length;
    const xp=cleared*XP_PER_QUEST;
    const level=1+Math.floor(xp/XP_PER_LEVEL);
    const inLevel=xp%XP_PER_LEVEL;
    const badge=cleared>=10?"QUEST MASTER":cleared>=4?"LEVEL UP":cleared>=1?"FIRST QUEST":"FIRST QUEST AWAITS";
    return {cleared,total:log.length,xp,level,inLevel,toNext:XP_PER_LEVEL-inLevel,badge};
  }
  function timerSeconds(timer,now=Date.now()) {
    const saved=Math.max(0,Math.floor(Number(timer?.seconds)||0));
    const elapsed=timer?.startedAt?Math.max(0,Math.floor((now-timer.startedAt)/1000)):0;
    return Math.min(10800,saved+elapsed);
  }
  const api={progress,timerSeconds,XP_PER_QUEST,XP_PER_LEVEL};
  if(typeof module!=="undefined" && module.exports)module.exports=api;
  else root.FocusGame=api;
})(typeof globalThis!=="undefined"?globalThis:this);
