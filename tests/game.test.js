"use strict";
const test=require("node:test"); const a=require("node:assert/strict"); const {progress}=require("../static/game.js");
test("new player starts at level one",()=>a.deepEqual(progress([]),{cleared:0,total:0,xp:0,level:1,inLevel:0,toNext:200,badge:"FIRST QUEST AWAITS"}));
test("only checked tasks earn XP, no coercion",()=>{const p=progress([{done:1},{done:true},{done:false}]);a.equal(p.xp,50);a.equal(p.cleared,1);a.equal(p.toNext,150)});
test("exact level boundary and next quest",()=>{const quests=Array.from({length:5},()=>({done:true}));a.equal(progress(quests.slice(0,4)).level,2);a.equal(progress(quests.slice(0,4)).inLevel,0);a.equal(progress(quests).xp,250);a.equal(progress(quests).inLevel,50)});
test("unchecking or removing reverses XP",()=>{const quests=[{done:true},{done:true}];a.equal(progress(quests).xp,100);quests[0].done=false;a.equal(progress(quests).xp,50);quests.pop();a.equal(progress(quests).xp,0)});
test("progress is reconstructed from saved tasks",()=>{const quests=[{title:"A",done:true},{title:"B",done:false}];a.deepEqual(progress(JSON.parse(JSON.stringify(quests))),progress(quests))});

test("practice does not affect XP or rank",()=>a.deepEqual(progress([{done:true,demo:true}]),progress([])));
test("timer uses elapsed seconds and caps single session",()=>{const {timerSeconds}=require("../static/game.js");a.equal(timerSeconds({seconds:30,startedAt:1000},61000),90);a.equal(timerSeconds({seconds:30,startedAt:0},61000),30);a.equal(timerSeconds({seconds:0,startedAt:10},999999999),10800)});
