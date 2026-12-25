"use strict";
const $=id=>document.getElementById(id);
let tasks=[], result=null, source="MANUAL"; let timer={seconds:0,startedAt:0,quest:""}, focusSeconds=0, player={};
let STORE="", GAME_STORE="", TAB_STORE="", activePlayer=""; let refreshPending=null, started=false;let resendUntil=0;
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function status(id,message,error=false){$(id).textContent=message;$(id).classList.toggle("error",error)}
function save(){try{localStorage.setItem(STORE,JSON.stringify({tasks,source}));}catch(_){}}
function invalidate(){result=null;$("results").hidden=true}
function field(label,type,value,listener,attrs={}){
 const row=el("label",label);const input=el("input");input.type=type;for(const [k,v] of Object.entries(attrs))input.setAttribute(k,v);input.value=value;input.addEventListener("input",()=>{listener(input.value);save();invalidate()});row.append(input);return row;
}
function renderProgress(){
 const p=FocusGame.progress(tasks);
 $("level").textContent="LVL "+String(p.level).padStart(2,"0");
 $("xpTotal").textContent=p.xp+" XP";
 $("xpBar").value=p.inLevel;
 $("xpNext").textContent=p.toNext+" XP to level "+(p.level+1);
 $("questCleared").textContent=p.cleared+" / "+p.total;
 $("badgeEarned").textContent="★ "+p.badge;
}
function renderTasks(){
 renderProgress();renderTimerOptions();
 const box=$("taskList");box.replaceChildren();$("source").textContent=source;
 if(!tasks.length){box.append(el("div","No tasks yet. Add one manually or try the sample.","empty"));return}
 tasks.forEach((t,i)=>{
  const card=el("div",undefined,"task"+(t.done?" done":""));
  const flag=el("div",t.demo?(t.done?"✓ PRACTICE COMPLETE":"PRACTICE QUEST · NO XP"):(t.done?"✓ QUEST CLEARED":"QUEST "+String(i+1).padStart(2,"0")+" · +50 XP"),"quest-flag");card.append(flag);
  const title=field("Task","text",t.title,v=>{t.title=v;renderTimerOptions()},{maxlength:160});title.className="title";card.append(title);
  card.append(field("Minutes","number",t.minutes,v=>t.minutes=Number(v),{min:5,max:1200}));
  const deadline=el("div",undefined,"deadline-control");
  const dueField=field("Deadline (IST)","text",t.due,v=>t.due=v,{placeholder:"YYYY-MM-DDTHH:MM",maxlength:16});
  const choose=el("button","▦ Calendar / clock","picker-trigger");choose.type="button";
  choose.setAttribute("aria-label","Choose deadline for "+(t.title||"quest"));
  const dueInput=dueField.children[0];choose.onclick=()=>openPicker(dueInput.value,"date",value=>{dueInput.value=value;t.due=value;save();invalidate()});
  deadline.append(dueField,choose);card.append(deadline);
  const pr=el("label","Priority");const select=el("select");["high","normal","low"].forEach(p=>{const o=el("option",p);o.value=p;select.append(o)});select.value=t.priority;select.addEventListener("change",()=>{t.priority=select.value;save();invalidate()});pr.append(select);card.append(pr);
  const del=el("button","×","delete");del.setAttribute("aria-label","Remove "+(t.title||"task"));del.onclick=()=>{tasks.splice(i,1);save();invalidate();renderTasks()};card.append(del);
  if(t.note)card.append(el("p",t.note,"note"));
  const done=el("label",t.demo?(t.done?"Practice complete · undo?":"Complete practice quest"):(t.done?"Quest complete · undo?":"Complete quest · +50 XP"),"done-toggle");const check=el("input");check.type="checkbox";check.checked=t.done;check.setAttribute("aria-label","Complete quest: "+(t.title||"Untitled"));check.onchange=()=>{const levelBefore=FocusGame.progress(tasks).level;t.done=check.checked;save();invalidate();renderTasks();const p=FocusGame.progress(tasks);$("gameFeedback").textContent=t.demo?(t.done?"PRACTICE CLEARED · no XP awarded":"Practice reopened"):t.done?(p.level>levelBefore?"LEVEL UP! ":"QUEST CLEARED! ")+"+50 XP · "+p.xp+" total XP":"Quest reopened · XP updated";$("taskList").children[i]?.querySelector(".done-toggle input")?.focus()};done.prepend(check);card.append(done);
  box.append(card);
 });
}
function addTask(){if(tasks.length>=30){status("status","Review or remove a task before adding more.",true);return}tasks.push({title:"",minutes:25,priority:"normal",due:"",note:"",done:false});source="EDITABLE TASKS";save();invalidate();renderTasks();$("taskList").lastElementChild?.querySelector("input")?.focus()}
async function requestApi(path,data){
 const headers={"Content-Type":"application/json"};
 if(activePlayer)headers["X-FocusSetu-Player"]=activePlayer;
 const res=await fetch(path,{method:data===undefined?"GET":"POST",headers,body:data===undefined?undefined:JSON.stringify(data),credentials:"same-origin",cache:"no-store"});
 const out=await res.json();if(!res.ok){const err=new Error(out.error||"Request failed.");err.code=res.status;throw err}return out;
}
async function refreshSession(){
 if(!refreshPending)refreshPending=requestApi("/api/auth",{action:"refresh"}).finally(()=>{refreshPending=null});
 return refreshPending;
}
async function api(path,data){
 try{return await requestApi(path,data)}catch(e){
  if(e.code!==401||path==="/api/auth"||!activePlayer)throw e;
  try{const renewed=await refreshSession();if(renewed.playerId!==activePlayer)throw new Error("Account changed");}
  catch(_){location.reload();throw new Error("Sign in again to continue.")}
  return requestApi(path,data);
 }
}
async function loadDemo(){
 if(tasks.length && !window.confirm("Replace your current task list with the offline example?"))return;
 $("demo").disabled=true;status("status","Loading sample...");
 try{const out=await api("/api/demo");tasks=out.tasks.map(t=>({...t,demo:true}));source="OFFLINE SAMPLE";save();invalidate();renderTasks();$("notes").value="Sample: kal DSA graph practice (45 min), submit mini-project proposal, call teammate, review Java notes.";status("status","Loaded a sample fixture. No AI call was made. Review then build a plan.");$("taskList").scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"nearest"})}catch(e){status("status",e.message,true)}finally{$("demo").disabled=false}
}
async function checkAI(){try{const out=await api("/api/health");$("aiMode").textContent=out.serverKeyConfigured===true?"AI ONLINE · Powered by Sarvam. Limited daily requests.":"Shared AI is unavailable. Use manual quests or tutorial mode."}catch(e){$("aiMode").textContent="AI availability could not be checked. Manual and tutorial modes remain available."}}
async function extract(){
 $("extract").disabled=true;status("status","Sarvam 105B is structuring your notes…");
 try{const out=await api("/api/extract",{text:$("notes").value});if(tasks.length+out.tasks.length>30)throw new Error("Too many tasks: remove some and try again.");tasks.push(...out.tasks);source="SARVAM 105B";save();invalidate();renderTasks();status("status","Added "+out.tasks.length+" extracted tasks. Check dates and estimated effort.")}catch(e){status("status",e.message,true)}finally{$("extract").disabled=false}
}
function formatTime(iso){return iso.slice(11,16)}
function showPlan(r){
 result=r;$("results").hidden=false;
 const m=$("metrics");m.replaceChildren();
 [[r.pendingTasks,"Pending tasks"],[r.scheduledMinutes+"m","Planned focus"],[r.unscheduledMinutes+"m","Unscheduled"]].forEach(([num,name])=>{const b=el("div",undefined,"metric");b.append(el("strong",num),el("small",name));m.append(b)});
 const risks=$("risks");risks.replaceChildren();r.risks.forEach(x=>risks.append(el("div",x.title+" · "+x.minutes+" min: "+x.reason,"risk")));
 const blocks=$("blocks");blocks.replaceChildren();let prev="";
 r.blocks.forEach(b=>{const day=b.start.slice(0,10);if(day!==prev){const local=new Date(day+"T12:00:00+05:30");blocks.append(el("h3",new Intl.DateTimeFormat("en-IN",{weekday:"long",day:"numeric",month:"short",timeZone:"Asia/Kolkata"}).format(local),"day-title"));prev=day}const row=el("div",undefined,"block "+b.priority);row.append(el("time",formatTime(b.start)+" – "+formatTime(b.end)),el("strong",b.title),el("small",b.minutes+" min"));blocks.append(row)});
 if(!r.blocks.length)blocks.append(el("div","No feasible focus blocks yet. Adjust your tasks or available hours.","empty"));
 $("export").disabled=!r.blocks.length;$("results").scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"});
}
async function plan(){
 $("plan").disabled=true;status("planStatus","Building your focus timeline…");
 try{const r=await api("/api/plan",{tasks,settings:{start:$("start").value,end:$("end").value,days:Number($("days").value),chunk:Number($("chunk").value)}});showPlan(r);status("planStatus","Plan ready. Review risks and export calendar if useful.")}catch(e){status("planStatus",e.message,true)}finally{$("plan").disabled=false}
}
function utc(iso){return new Date(iso).toISOString().replace(/[-:]/g,"").replace(/\.\d{3}Z$/,"Z")}
function escapeIcs(s){return s.replace(/\\/g,"\\\\").replace(/\r?\n/g,"\\n").replace(/;/g,"\\;").replace(/,/g,"\\,")}
function exportCalendar(){
 if(!result?.blocks.length)return;
 const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//FocusSetu//Focus sessions//EN","CALSCALE:GREGORIAN"];
 result.blocks.forEach((b,i)=>lines.push("BEGIN:VEVENT","UID:"+crypto.randomUUID()+"@focussetu","DTSTAMP:"+utc(new Date().toISOString()),"DTSTART:"+utc(b.start),"DTEND:"+utc(b.end),"SUMMARY:"+escapeIcs(b.title),"DESCRIPTION:FocusSetu planned session "+(i+1),"END:VEVENT"));
 lines.push("END:VCALENDAR");const url=URL.createObjectURL(new Blob([lines.join("\r\n")+"\r\n"],{type:"text/calendar;charset=utf-8"}));
 const a=el("a");a.href=url;a.download="focussetu-plan.ics";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}

function saveGame(){try{localStorage.setItem(GAME_STORE,JSON.stringify({timer,focusSeconds,player}));}catch(_){}}
function readGame(){try{const data=JSON.parse(localStorage.getItem(GAME_STORE)||"null");if(data){timer=data.timer||timer;focusSeconds=Math.max(0,Math.floor(Number(data.focusSeconds)||0));player=data.player||{};}}catch(_){}}
function renderTimerOptions(){
 const select=$("focusQuest"),previous=select.value;select.replaceChildren();
 const defaultOption=el("option","Choose a quest or add one first");defaultOption.value="";select.append(defaultOption);
 tasks.filter(t=>!t.demo&&!t.done&&t.title.trim()).forEach((t,i)=>{const o=el("option",t.title);o.value=t.title;select.append(o)});
 if([...select.options].some(o=>o.value===previous))select.value=previous;
 if(timer.quest&&![...select.options].some(o=>o.value===timer.quest)){const o=el("option",timer.quest+" (session)");o.value=timer.quest;select.append(o);}
 if(timer.quest)select.value=timer.quest;
 renderTimer();
}
function renderTimer(){
 const seconds=FocusGame.timerSeconds(timer), mins=Math.floor(seconds/60), sec=seconds%60;
 $("focusClock").textContent=String(mins).padStart(2,"0")+":"+String(sec).padStart(2,"0");
 $("focusState").textContent=timer.startedAt?"FOCUSING":timer.quest?"PAUSED":"READY TO PLAY";
 $("focusQuest").disabled=!!timer.quest;
 $("timerStart").disabled=!!timer.startedAt||(!$("focusQuest").value&&!timer.quest);
 $("timerStart").textContent=timer.quest?"▶ Resume focus":"▶ Start focus";
 $("timerPause").disabled=!timer.startedAt;$("timerFinish").disabled=!timer.quest;
 $("focusTotal").textContent=Math.floor(focusSeconds/60)+"m";
}
function startTimer(){if(timer.startedAt)return;const quest=timer.quest||$("focusQuest").value;if(!quest)return;timer={quest,seconds:timer.seconds||0,startedAt:Date.now()};saveGame();renderTimer();}
function pauseTimer(){if(!timer.startedAt)return;timer.seconds=FocusGame.timerSeconds(timer);timer.startedAt=0;saveGame();renderTimer();}
function finishTimer(){if(!timer.quest)return;const seconds=FocusGame.timerSeconds(timer);focusSeconds+=seconds;timer={quest:"",seconds:0,startedAt:0};saveGame();renderTimerOptions();status("timerFeedback",seconds>=60?"FOCUS SESSION RECORDED · "+Math.floor(seconds/60)+" min":"Focus session recorded · "+seconds+" sec; leaderboard counts whole minutes.");}
function renderBoard(rows){const box=$("boardList");box.replaceChildren();if(!rows.length){box.append(el("div","No players have published stats yet.","empty"));return}
 const table=el("table",undefined,"score-table");const header=el("tr");["Rank","Nickname","Focus min","Goals","Level","XP"].forEach(x=>header.append(el("th",x)));table.append(header);
 rows.forEach((r,i)=>{const tr=el("tr");[i+1,r.nickname,r.minutes,r.goals,r.level,r.xp].forEach(v=>tr.append(el("td",v)));table.append(tr)});box.append(table);
}
function renderFeed(posts){const box=$("feedList");box.replaceChildren();if(!posts.length){box.append(el("div","No community achievements posted yet.","empty"));return}posts.forEach(p=>{const card=el("article",undefined,"feed-post");card.append(el("strong",p.nickname+" · LVL "+p.level),el("p",p.status||"Achievement unlocked!"),el("small",p.goals+" goals · "+p.minutes+" min focus · "+p.xp+" XP"));if(p.playerId===player.publicId){const b=el("button","Delete my post");b.onclick=()=>board("removePost",p.postId);card.append(b)}box.append(card)});}
async function shareAchievement(){const p=FocusGame.progress(tasks),text="FocusSetu Arcade: Level "+p.level+" | "+p.cleared+" quests cleared | "+Math.floor(focusSeconds/60)+" recorded focus minutes";try{if(navigator.share){await navigator.share({title:"FocusSetu achievement",text,url:location.origin})}else{await navigator.clipboard.writeText(text+" "+location.origin);status("boardStatus","Achievement text copied.")}}catch(e){if(e.name!=="AbortError")status("boardStatus","Sharing unavailable on this device.",true)}}
async function board(action="list",postId=""){
 try{
  status("boardStatus",action==="list"?"Loading shared leaderboard…":"Saving leaderboard choice…");
  const p=FocusGame.progress(tasks);let result;
  if(action==="list")result=await api("/api/leaderboard");
  else {
   if(action==="publish"||action==="post"){let nickname=$("nickname").value.trim();if(!nickname)throw new Error("Enter a nickname first.");player.nickname=nickname;saveGame();}
   result=await api("/api/leaderboard",{action,nickname:player.nickname,minutes:Math.floor(focusSeconds/60),goals:p.cleared,status:$("playerStatus").value,postId});
   player.publicId=result.playerId||player.publicId;if(action==="publish")player.published=true;if(action==="remove")player.published=false;saveGame();
  }
  renderBoard(result.players||[]);renderFeed(result.posts||[]);status("boardStatus",action==="publish"?"Your stats are published.":action==="remove"?"Your entry and posts were removed.":action==="post"?"Achievement posted.":action==="removePost"?"Post deleted.":"Live leaderboard · ranked by recorded minutes");
 }catch(e){$("boardList").replaceChildren(el("div","Shared leaderboard unavailable. Your own progress remains saved locally.","empty"));status("boardStatus",e.message,true);$("feedList").replaceChildren(el("div","No shared feed connection.","empty"))}
}

const zones=["tracker","timer","rank","social"];
function selectZone(zone,focus=false){
 if(!zones.includes(zone))zone="tracker";
 for(const id of zones){const active=id===zone;$("tab-"+id).setAttribute("aria-selected",String(active));$("tab-"+id).setAttribute("tabindex",active?"0":"-1");$("panel-"+id).hidden=!active}
 $("socialProfile").hidden=!(zone==="rank"||zone==="social");
 try{localStorage.setItem(TAB_STORE,zone)}catch(_){}
 if(focus)$("tab-"+zone).focus();
}
for(const id of zones){const tab=$("tab-"+id);tab.onclick=()=>selectZone(id);tab.addEventListener("keydown",e=>{let next=zones.indexOf(id);if(e.key==="ArrowRight")next=(next+1)%zones.length;else if(e.key==="ArrowLeft")next=(next+zones.length-1)%zones.length;else if(e.key==="Home")next=0;else if(e.key==="End")next=zones.length-1;else return;e.preventDefault();selectZone(zones[next],true)})}


function enterArcade(uid){
 if(started)return;started=true;activePlayer=uid;
 STORE="focussetu.tasks.v2."+uid;GAME_STORE="focussetu.game.v2."+uid;TAB_STORE="focussetu.tab.v2."+uid;
 try{const stored=JSON.parse(localStorage.getItem(STORE)||"null");if(stored&&Array.isArray(stored.tasks)){tasks=stored.tasks.slice(0,30);source=stored.source||"SAVED TASKS";if(source==="OFFLINE SAMPLE")tasks.forEach(t=>t.demo=true)}}catch(_){}
$("manual").onclick=addTask;$("addTask").onclick=addTask;$("demo").onclick=loadDemo;$("extract").onclick=extract;$("plan").onclick=plan;$("export").onclick=exportCalendar;["start","end","days","chunk"].forEach(id=>$(id).addEventListener("input",invalidate));
readGame();player.publicId=activePlayer;delete player.token;$("nickname").value=player.nickname||""; $("focusQuest").onchange=renderTimer; $("timerStart").onclick=startTimer; $("timerPause").onclick=pauseTimer; $("timerFinish").onclick=finishTimer; $("publishStats").onclick=()=>board("publish"); $("removeStats").onclick=()=>board("remove"); $("refreshBoard").onclick=()=>board();$("refreshFeed").onclick=()=>board();$("publishPost").onclick=()=>board("post");$("shareAchievement").onclick=shareAchievement; renderTasks();setInterval(renderTimer,1000);board();checkAI();


 try{selectZone(localStorage.getItem(TAB_STORE))}catch(_){selectZone("tracker")}
 $("loginGate").hidden=true;$("arcade").hidden=false;$("signout").hidden=false;
}
async function authenticate(action){
 if((action==="resend"||action==="forgot")&&Date.now()<resendUntil){status("authStatus","Wait 60 seconds before requesting another email.",true);return}
 for(const id of ["signin","signup","verifyCode","resendCode","forgotPassword"])$(id).disabled=true;status("authStatus","Connecting to sign-in service…");
 try{
  const payload={action,email:$("authEmail").value};if(action==="signup"||action==="signin")payload.password=$("authPassword").value;if(action==="verify")payload.code=$("authCode").value;
  if(action==="resend"||action==="signup"||action==="forgot")resendUntil=Date.now()+60000;
  const data=await requestApi("/api/auth",payload);
   $("authPassword").value="";$("authCode").value="";
  if(data.authenticated)enterArcade(data.playerId);else status("authStatus",data.message||"Sign in to continue.");
 }catch(e){status("authStatus",e.message,true)}finally{for(const id of ["signin","signup","verifyCode","resendCode","forgotPassword"])$(id).disabled=false; if(Date.now()<resendUntil){$("resendCode").disabled=true;setTimeout(()=>{$("resendCode").disabled=false},Math.max(0,resendUntil-Date.now()))}}
}
async function boot(){
 // Read only whether the provider returned an error or confirmation redirect; discard all query/fragment values.
 const redirect=!!(location.hash||location.search);
 const recoveryFailed=/(?:[?&])error=recovery_failed(?:&|$)/.test(location.search||"");
 const oauthFailed=/(?:[?&])error=oauth_failed(?:&|$)/.test(location.search||"");
 const failed=/(?:[?#&])error(?:_code|_description)?=/.test((location.search||"")+(location.hash||""));
 if(redirect)history.replaceState(null,"",location.pathname||"/");
 try{const health=await requestApi("/api/health");if(health.emailConfirmationRequired===true){$("resendControls").hidden=false;$("confirmationHint").textContent="New players: check your latest email and open the confirmation link, then return to sign in."}if(health.githubOAuth===true)$("githubLogin").hidden=false;if(health.otpConfirmation===true){$("otpFields").hidden=false;$("confirmationHint").textContent="Enter the verification code from your latest email, then verify."}}catch(_){}
 try{let out;try{out=await requestApi("/api/auth")}catch(e){if(e.code!==401)throw e;out=await refreshSession()}if(out.recovery){$("loginGate").hidden=true;$("recoveryGate").hidden=false;return}if(out.authenticated)enterArcade(out.playerId)}
 catch(e){status("authStatus",e.code===401?(recoveryFailed?"Reset link expired or opened in another browser. Request a new one.":oauthFailed?"GitHub sign-in failed or expired. Try again.":failed?"Confirmation link invalid or expired. Enter your email and request a new message when the provider rate limit allows.":redirect?"If your email was confirmed, sign in now.":"Sign in or create an account to play."):e.message,e.code!==401)}
}
$("authForm").onsubmit=e=>{e.preventDefault();authenticate("signin")};
$("signup").onclick=()=>authenticate("signup");
$("forgotPassword").onclick=()=>authenticate("forgot");
$("recoveryForm").onsubmit=async e=>{e.preventDefault();const password=$("newPassword").value;if(password!==$("confirmPassword").value){status("recoveryStatus","Passwords must match.",true);return}$("resetPassword").disabled=true;try{const out=await requestApi("/api/auth",{action:"reset",password});$("newPassword").value="";$("confirmPassword").value="";$("recoveryGate").hidden=true;$("loginGate").hidden=false;status("authStatus",out.message)}catch(err){status("recoveryStatus",err.message,true)}finally{$("resetPassword").disabled=false}};
$("cancelRecovery").onclick=async()=>{try{await requestApi("/api/auth",{action:"cancelRecovery"});location.reload()}catch(e){status("recoveryStatus",e.message,true)}};
$("githubLogin").onclick=async()=>{try{const data=await requestApi("/api/auth",{action:"github"});location.assign(data.redirect)}catch(e){status("authStatus",e.message,true)}};
$("verifyCode").onclick=()=>authenticate("verify");
$("resendCode").onclick=()=>authenticate("resend");
$("signout").onclick=async()=>{try{if(timer.startedAt)pauseTimer();await requestApi("/api/auth",{action:"signout"});location.reload()}catch(e){alert("Unable to sign out. Try again.")}};
if(typeof document.addEventListener==="function")document.addEventListener("visibilitychange",async()=>{if(!document.hidden&&activePlayer){try{const out=await requestApi("/api/auth");if(out.playerId!==activePlayer)location.reload()}catch(e){if(e.code===401){try{const renewed=await refreshSession();if(renewed.playerId!==activePlayer)location.reload()}catch(_){location.reload()}}}}});
boot();

// Calendar and clock are deliberately in IST, not the browser's local timezone.
let pickerState=null;
const two=n=>String(n).padStart(2,"0");
function istToday(){const parts=new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());const get=k=>parts.find(p=>p.type===k).value;return get("year")+"-"+get("month")+"-"+get("day")}
function validDate(s){if(!/^\d{4}-\d{2}-\d{2}$/.test(s))return false;const d=new Date(s+"T00:00:00Z");return !Number.isNaN(d.getTime())&&d.toISOString().slice(0,10)===s}
function renderCalendar(){
 const [year,month]=pickerState.month.split("-").map(Number);const date=new Date(Date.UTC(year,month-1,1));
 $("pickerMonth").textContent=new Intl.DateTimeFormat("en-IN",{month:"long",year:"numeric",timeZone:"UTC"}).format(date);
 const box=$("calendarDays");box.replaceChildren();for(let i=0;i<date.getUTCDay();i++)box.append(el("span"));
 const count=new Date(Date.UTC(year,month,0)).getUTCDate();
 for(let day=1;day<=count;day++){const iso=year+"-"+two(month)+"-"+two(day);const b=el("button",String(day));b.type="button";b.setAttribute("aria-label",iso);b.setAttribute("aria-pressed",String($("pickerDate").value===iso));b.onclick=()=>{$("pickerDate").value=iso;renderCalendar();const chosen=box.children[date.getUTCDay()+day-1];chosen.focus()};box.append(b)}
}
function moveMonth(delta){const [y,m]=pickerState.month.split("-").map(Number);const day=new Date(Date.UTC(y,m-1+delta,1));pickerState.month=day.toISOString().slice(0,7);renderCalendar()}
function renderDial(){
 const h=Number($("pickerHour").value),m=Number($("pickerMinute").value),isPM=h>=12;
 const mode=pickerState.mode;
 for(const [id,on] of [["hoursDial",mode==="hour"],["minutesDial",mode==="minute"],["pickerAM",!isPM],["pickerPM",isPM]])$(id).setAttribute("aria-pressed",String(on));
 const box=$("clockDial");box.replaceChildren();const center=el("strong",two(h)+":"+two(m),"clock-center");box.append(center);
 for(let i=0;i<12;i++){const val=mode==="hour"?(i||12):i*5;const b=el("button",mode==="hour"?String(val):two(val),"dial-pos-"+i);b.type="button";b.setAttribute("aria-label",mode==="hour"?"Hour "+val+(isPM?" PM":" AM"):"Minute "+two(val));b.setAttribute("aria-pressed",String(mode==="hour"?h%12===i:m===val));b.onclick=()=>{if(mode==="hour"){$("pickerHour").value=String(i+(isPM?12:0));pickerState.mode="minute"}else $("pickerMinute").value=String(val);renderDial();$("clockDial").children[i+1].focus()};box.append(b)}
}
function togglePickerTime(){$("pickerTime").hidden=pickerState.kind==="date"&&!$("pickerHasTime").checked}
function openPicker(value,kind,commit){
 const date=kind==="date"&&validDate(value.slice(0,10))?value.slice(0,10):istToday();
 const raw=kind==="time"?value:value.includes("T")?value.split("T")[1]:"23:59";
 let [hour,minute]=raw.split(":").map(Number);if(!Number.isInteger(hour)||hour<0||hour>23||!Number.isInteger(minute)||minute<0||minute>59){hour=18;minute=0}
 pickerState={kind,commit,month:date.slice(0,7),mode:"hour"};
 $("pickerTitle").textContent=kind==="date"?"Choose quest deadline":"Choose daily time";
 $("pickerDate").value=date;$("pickerHour").value=String(hour);$("pickerMinute").value=String(minute);
 $("pickerHasTime").checked=kind==="time"||value.includes("T");$("pickerCalendar").hidden=kind==="time";$("pickerClear").hidden=kind==="time";$("pickerError").textContent="";
 if(kind==="date")renderCalendar();togglePickerTime();renderDial();$("dateTimePicker").showModal();
}
function applyPicker(){
 if(!pickerState)return;const {kind,commit}=pickerState;
 const day=$("pickerDate").value,withTime=kind==="time"||$("pickerHasTime").checked;
 const h=Number($("pickerHour").value),m=Number($("pickerMinute").value);
 if(kind==="date"&&!validDate(day)){$("pickerError").textContent="Choose a valid date.";return}
 if(withTime&&($("pickerHour").value===""||$("pickerMinute").value===""||!Number.isInteger(h)||h<0||h>23||!Number.isInteger(m)||m<0||m>59)){$("pickerError").textContent="Enter an hour 0–23 and minute 0–59.";return}
 const time=two(h)+":"+two(m);commit(kind==="time"?time:day+(withTime?"T"+time:""));$("dateTimePicker").close();
}
$("prevMonth").onclick=()=>moveMonth(-1);$("nextMonth").onclick=()=>moveMonth(1);
$("pickerDate").addEventListener("input",()=>{if(validDate($("pickerDate").value)){pickerState.month=$("pickerDate").value.slice(0,7);renderCalendar()}});
$("pickerHasTime").onchange=togglePickerTime;
$("hoursDial").onclick=()=>{pickerState.mode="hour";renderDial()};$("minutesDial").onclick=()=>{pickerState.mode="minute";renderDial()};
for(const [id,offset] of [["pickerAM",0],["pickerPM",12]])$(id).onclick=()=>{$("pickerHour").value=String(Number($("pickerHour").value)%12+offset);renderDial()};
for(const id of ["pickerHour","pickerMinute"])$(id).addEventListener("input",renderDial);
$("pickerApply").onclick=applyPicker;$("pickerClear").onclick=()=>{if(pickerState?.kind==="date"){pickerState.commit("");$("dateTimePicker").close()}};
$("pickerCancel").onclick=$("pickerClose").onclick=()=>$("dateTimePicker").close();
for(const [button,id] of [["startPicker","start"],["endPicker","end"]])$(button).onclick=()=>openPicker($(id).value,"time",value=>{$(id).value=value;invalidate()});
