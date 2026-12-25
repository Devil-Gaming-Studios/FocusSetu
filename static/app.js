"use strict";
const $=id=>document.getElementById(id);
let tasks=[], result=null, source="MANUAL";
const STORE="focussetu.tasks.v1";
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function status(id,message,error=false){$(id).textContent=message;$(id).classList.toggle("error",error)}
function save(){try{localStorage.setItem(STORE,JSON.stringify({tasks,source}));}catch(_){}}
function invalidate(){result=null;$("results").hidden=true}
function field(label,type,value,listener,attrs={}){
 const row=el("label",label);const input=el("input");input.type=type;for(const [k,v] of Object.entries(attrs))input.setAttribute(k,v);input.value=value;input.addEventListener("input",()=>{listener(input.value);save();invalidate()});row.append(input);return row;
}
function renderTasks(){
 const box=$("taskList");box.replaceChildren();$("source").textContent=source;
 if(!tasks.length){box.append(el("div","No tasks yet. Add one manually or try the sample.","empty"));return}
 tasks.forEach((t,i)=>{
  const card=el("div",undefined,"task"+(t.done?" done":""));
  const title=field("Task","text",t.title,v=>t.title=v,{maxlength:160});title.className="title";card.append(title);
  card.append(field("Minutes","number",t.minutes,v=>t.minutes=Number(v),{min:5,max:1200}));
  card.append(field("Deadline (IST)","text",t.due,v=>t.due=v,{placeholder:"YYYY-MM-DDTHH:MM",maxlength:16}));
  const pr=el("label","Priority");const select=el("select");["high","normal","low"].forEach(p=>{const o=el("option",p);o.value=p;select.append(o)});select.value=t.priority;select.addEventListener("change",()=>{t.priority=select.value;save();invalidate()});pr.append(select);card.append(pr);
  const del=el("button","×","delete");del.setAttribute("aria-label","Remove "+(t.title||"task"));del.onclick=()=>{tasks.splice(i,1);save();invalidate();renderTasks()};card.append(del);
  if(t.note)card.append(el("p",t.note,"note"));
  const done=el("label","Completed","done-toggle");const check=el("input");check.type="checkbox";check.checked=t.done;check.onchange=()=>{t.done=check.checked;save();invalidate();renderTasks()};done.prepend(check);card.append(done);
  box.append(card);
 });
}
function addTask(){if(tasks.length>=30){status("status","Review or remove a task before adding more.",true);return}tasks.push({title:"",minutes:25,priority:"normal",due:"",note:"",done:false});source="EDITABLE TASKS";save();invalidate();renderTasks();$("taskList").lastElementChild?.querySelector("input")?.focus()}
async function api(path,data){
 const res=await fetch(path,data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
 const out=await res.json();if(!res.ok)throw new Error(out.error||"Request failed.");return out;
}
async function loadDemo(){
 if(tasks.length && !window.confirm("Replace your current task list with the offline example?"))return;
 $("demo").disabled=true;status("status","Loading sample...");
 try{const out=await api("/api/demo");tasks=out.tasks;source="OFFLINE SAMPLE";save();invalidate();renderTasks();$("notes").value="Sample: kal DSA graph practice (45 min), submit mini-project proposal, call teammate, review Java notes.";status("status","Loaded a sample fixture. No AI call was made. Review then build a plan.");$("taskList").scrollIntoView({behavior:"smooth",block:"nearest"})}catch(e){status("status",e.message,true)}finally{$("demo").disabled=false}
}
async function extract(){
 $("extract").disabled=true;status("status","Sarvam 105B is structuring your notes…");
 try{const out=await api("/api/extract",{text:$("notes").value,apiKey:$("key").value});$("key").value="";if(tasks.length+out.tasks.length>30)throw new Error("Too many tasks: remove some and try again.");tasks.push(...out.tasks);source="SARVAM 105B";save();invalidate();renderTasks();status("status","Added "+out.tasks.length+" extracted tasks. Check dates and estimated effort.")}catch(e){status("status",e.message,true)}finally{$("extract").disabled=false}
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
 $("export").disabled=!r.blocks.length;$("results").scrollIntoView({behavior:"smooth",block:"start"});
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
try{const stored=JSON.parse(localStorage.getItem(STORE)||"null");if(stored&&Array.isArray(stored.tasks)){tasks=stored.tasks.slice(0,30);source=stored.source||"SAVED TASKS"}}catch(_){}
$("manual").onclick=addTask;$("addTask").onclick=addTask;$("demo").onclick=loadDemo;$("extract").onclick=extract;$("plan").onclick=plan;$("export").onclick=exportCalendar;["start","end","days","chunk"].forEach(id=>$(id).addEventListener("input",invalidate));
renderTasks();
