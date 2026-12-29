const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const elements=new Map();
function element(id){
 if(!elements.has(id))elements.set(id,{id, isConnected:true, textContent:'', disabled:false,removeAttribute(){}});
 return elements.get(id);
}
let captures=[], failOnce=true, pending=[];
const settings={countdown:3,pose_delay:3,filters:['Original'],themes:[{id:'maroon',label:'Maroon'}],reset:20};
const context={
 document:{querySelector:s=>element(s.slice(1))},
 window:{addEventListener(){}}, console, encodeURIComponent,
 setTimeout:(fn)=>{if(fn.name!=="checkCamera")pending.push(fn);return pending.length;},clearTimeout:()=>{},
 fetch:async(path,opts)=>{
  let data=settings,ok=true;
  if(path==='/api/camera/status')data={ready:true};
  if(path.endsWith('/capture')){
   const index=JSON.parse(opts.body).index;
   if(index===1&&failOnce){failOnce=false;ok=false;data={error:'Camera unavailable'};}
   else{captures.push(index);data={index};}
  }
  return {ok,json:async()=>data};
 }
};
vm.createContext(context);
vm.runInContext(fs.readFileSync('static/app.js','utf8'),context);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function drain(){
 for(let n=0;n<100;n++){
  await tick();
  if(pending.length)pending.shift()();
  else {await tick();if(!pending.length)return;}
 }
 throw Error('Timer loop did not finish');
}
(async()=>{
 await drain();
 vm.runInContext("session='test';count=3;camera()",context);
 await drain();
 element('capture').onclick();
 await drain();
 assert.deepEqual(captures,[0]);
 assert.equal(element('capture').disabled,false);
 element('capture').onclick();
 await drain();
 assert.deepEqual(captures,[0,1,2]);
 console.log('Capture flow passed: three poses, failure and resume.');
})().catch(e=>{console.error(e);process.exitCode=1;});
