"use strict";
const test=require("node:test"), assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
class E{constructor(tag="div"){this.tag=tag;this.children=[];this.value="";this.textContent="";this.className="";this.hidden=false;this.disabled=false;this.handlers={};this.classList={toggle:()=>{}}}
 append(...es){this.children.push(...es)}prepend(...es){this.children.unshift(...es)}replaceChildren(...es){this.children=es}setAttribute(k,v){this[k]=v}addEventListener(e,fn){this.handlers[e]=fn}focus(){}showModal(){this.open=true}close(){this.open=false}scrollIntoView(){}click(){}get lastElementChild(){return this.children.at(-1)}get options(){return this.children}querySelector(sel){if(sel==="input")return this.children.find(c=>c.tag==="input")||this.children.map(c=>c.querySelector?.(sel)).find(Boolean);if(sel===".done-toggle input")return this.children.find(c=>c.className==="done-toggle")?.children[0];return null}}
test("real application script: manual quest, timer, XP, local save, planner, opt-in privacy and sample",async()=>{
 const ids=Object.fromEntries([...fs.readFileSync("static/index.html","utf8").matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new E()]));
 const doc={getElementById:id=>ids[id],createElement:tag=>new E(tag)};
 const store=new Map(), calls=[];let clock=100000;
 const FakeDate=class extends Date{static now(){return clock}};
 const fetch=async(path,opts)=>{const payload=opts?.body?JSON.parse(opts.body):null;calls.push({path,payload});let data={};if(path==="/api/auth")data={authenticated:true,playerId:"public-id"};if(path==="/api/demo")data={tasks:[{title:"Practice",minutes:25,priority:"normal",due:"",note:"",done:false}]};if(path==="/api/plan")data={pendingTasks:1,scheduledMinutes:25,unscheduledMinutes:0,risks:[],blocks:[{start:"2026-12-26T18:00",end:"2026-12-26T18:25",title:"Real task",priority:"normal",minutes:25}]};if(path==="/api/leaderboard")data={players:[],posts:[],playerId:"public-id"};return{ok:true,json:async()=>data}};
 const context=vm.createContext({document:doc,localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},window:{confirm:()=>true,matchMedia:()=>({matches:true})},fetch,Date:FakeDate,Intl,crypto:{getRandomValues:a=>a.fill(7)},navigator:{clipboard:{writeText:async()=>{}}},location:{origin:"https://focussetu.vercel.app"},setInterval:()=>0,setTimeout:()=>0,console});
 vm.runInContext(fs.readFileSync("static/game.js","utf8"),context);vm.runInContext(fs.readFileSync("static/app.js","utf8"),context);
 await new Promise(resolve=>setImmediate(resolve));assert.equal(ids.arcade.hidden,false);assert.equal(ids.loginGate.hidden,true);
 ids.manual.onclick();const task=ids.taskList.children[0];const title=task.children.find(c=>c.className==="title").children[0];title.value="Real task";title.handlers.input();
 const control=task.children.find(c=>c.className==="deadline-control");control.children[1].onclick();assert.equal(ids.dateTimePicker.open,true);
 ids.pickerDate.value="2028-02-29";ids.pickerDate.handlers.input();assert.equal(ids.calendarDays.children.filter(e=>e.tag==="button").length,29);
 ids.nextMonth.onclick();assert.equal(ids.calendarDays.children.filter(e=>e.tag==="button").length,31);
 ids.prevMonth.onclick();assert.equal(ids.calendarDays.children.filter(e=>e.tag==="button").length,29);
 ids.pickerHasTime.checked=true;ids.pickerHasTime.onchange();ids.pickerHour.value="14";ids.pickerHour.handlers.input();ids.hoursDial.onclick();ids.clockDial.children[4].onclick();ids.clockDial.children[7].onclick();ids.pickerApply.onclick();
 assert.equal(control.children[0].children[0].value,"2028-02-29T15:30");assert.equal(JSON.parse(store.get("focussetu.tasks.v2.public-id")).tasks[0].due,"2028-02-29T15:30");
 control.children[1].onclick();ids.pickerHasTime.checked=false;ids.pickerHasTime.onchange();ids.pickerApply.onclick();assert.equal(control.children[0].children[0].value,"2028-02-29");
 control.children[1].onclick();ids.pickerClear.onclick();assert.equal(control.children[0].children[0].value,"");
 ids.start.value="18:00";ids.startPicker.onclick();ids.pickerAM.onclick();ids.hoursDial.onclick();ids.clockDial.children[9].onclick();ids.clockDial.children[4].onclick();ids.pickerApply.onclick();assert.equal(ids.start.value,"08:15");
 
 assert.equal(ids["panel-tracker"].hidden,false);ids["tab-timer"].onclick();assert.equal(ids["panel-tracker"].hidden,true);assert.equal(ids["panel-timer"].hidden,false);ids.focusQuest.value="Real task";ids.focusQuest.onchange();ids.timerStart.onclick();ids["tab-social"].onclick();clock+=65000;ids["tab-timer"].onclick();ids.timerPause.onclick();ids.timerFinish.onclick();assert.equal(ids.focusTotal.textContent,"1m");
 const box=ids.taskList.children[0].querySelector(".done-toggle input");box.checked=true;box.onchange();assert.equal(ids.xpTotal.textContent,"50 XP");
 ids["tab-rank"].onclick();assert.equal(ids.socialProfile.hidden,false);ids.nickname.value="Hero";await ids.publishStats.onclick();const last=calls.at(-1);assert.equal(last.payload.minutes,1);assert.equal(last.payload.goals,1);assert.equal(last.payload.nickname,"Hero");assert.ok(!JSON.stringify(last.payload).includes("Real task"));assert.ok(!("token" in last.payload));
 ids["tab-social"].onclick();assert.equal(ids["panel-rank"].hidden,true);ids.playerStatus.value="Level up";await ids.publishPost.onclick();assert.equal(calls.at(-1).payload.action,"post");
 ids["tab-tracker"].onclick();await ids.plan.onclick();assert.equal(ids.results.hidden,false);assert.ok(ids.blocks.children.length>0);assert.equal(calls.findLast(x=>x.path==="/api/plan").payload.settings.start,"08:15");
 await ids.demo.onclick();const practice=ids.taskList.children[0].querySelector(".done-toggle input");practice.checked=true;practice.onchange();assert.equal(ids.xpTotal.textContent,"0 XP");assert.equal(ids.focusTotal.textContent,"1m");assert.ok(JSON.parse(store.get("focussetu.tasks.v2.public-id")).tasks[0].demo);
});
