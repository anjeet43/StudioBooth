const stage = document.querySelector('#stage');
let settings, session=null, count=3, filter='Original', run=0, printing=false, timer, theme='cream-maroon', previewTheme='cream-maroon', previewCount=3;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,method='GET',body){
 const r=await fetch(path,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
 const data=await r.json(); if(!r.ok) throw Error(data.error||'Request failed'); return data;
}
function bind(id,fn){document.querySelector('#'+id).onclick=()=>Promise.resolve().then(fn).catch(error);}
function error(e){let el=document.querySelector('#error');if(!el){el=document.createElement('p');el.id='error';el.className='error';stage.append(el);}el.textContent=e.message;}
async function clear(){run++;clearTimeout(timer);if(session){let old=session;session=null;await api('/api/session/'+old,'DELETE').catch(()=>{});}}
function welcome(){
 stage.innerHTML='<section class="hero"><div><div class="eyebrow">TECHFEST / PHOTO STUDIO</div><h1>Welcome to<br>Ahouba <em>4.O</em></h1><p>Gather your friends and make a memory to keep.</p><div class="actions"><button class="primary" id="start">Start session →</button></div></div><div class="art"><img class="hero-strip" alt="Photo strip sample" src="/api/theme/cream-maroon/preview/3"></div></section>';
 bind('start',async()=>{session=(await api('/api/session','POST')).id;previewTheme=theme;previewCount=3;themePicker();});
}
function themePicker(){
 stage.innerHTML='<div class="eyebrow">01 / STUDIO COLLECTION</div><h2>Choose your theme.</h2><p>Browse the six designs and choose three or four photos.</p><div class="actions"><button id="three" aria-pressed="'+(previewCount===3)+'">3 photos</button><button id="four" aria-pressed="'+(previewCount===4)+'">4 photos</button></div><div class="theme-grid">'+settings.themes.map((t,i)=>'<button class="theme-tile '+(t.id===previewTheme?'selected':'')+'" id="theme'+i+'" aria-pressed="'+(t.id===previewTheme)+'"><img alt="" src="/api/theme/'+t.id+'/preview/'+previewCount+'"><span>'+esc(t.label)+'</span></button>').join('')+'</div><div class="actions"><button class="primary" id="use">Continue to camera →</button><button id="leave">Back</button></div>';
 settings.themes.forEach((t,i)=>bind('theme'+i,()=>{previewTheme=t.id;themePicker();}));
 bind('three',()=>{previewCount=3;themePicker();});bind('four',()=>{previewCount=4;themePicker();});
 bind('use',async()=>{theme=previewTheme;count=previewCount;await api('/api/session/'+session+'/layout','POST',{count,theme});camera();});
 bind('leave',async()=>{await clear();welcome();});
}
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let audioContext;
function prepareShutter(){
 try{
  const Audio=window.AudioContext||window.webkitAudioContext;
  if(!Audio)return;
  if(!audioContext)audioContext=new Audio();
  if(audioContext.state==='suspended')audioContext.resume().catch(()=>{});
 }catch(e){}
}
function shutter(){
 try{
  if(!audioContext||audioContext.state!=='running')return;
  const ctx=audioContext, t=ctx.currentTime;
  const buffer=ctx.createBuffer(1,Math.ceil(ctx.sampleRate*.075),ctx.sampleRate);
  const data=buffer.getChannelData(0);
  for(let i=0;i<data.length;i++)data[i]=(Math.random()*2-1)*Math.exp(-i/(data.length*.19));
  const source=ctx.createBufferSource(), filter=ctx.createBiquadFilter(), gain=ctx.createGain();
  source.buffer=buffer;filter.type='highpass';filter.frequency.value=1800;gain.gain.value=.22;
  source.connect(filter);filter.connect(gain);gain.connect(ctx.destination);source.start(t);
  source.onended=()=>{source.disconnect();filter.disconnect();gain.disconnect();};
 }catch(e){}
}
function camera(){
 stage.innerHTML='<div class="eyebrow">02 / CAMERA</div><h2>Ready for your close-up?</h2><p>Each pose gets a moment to settle in before the countdown.</p><div class="camera"><img id="live" alt="Live camera preview" hidden><div class="count" id="count"></div><div class="pose-label" id="pose">Ready · '+count+' photos</div></div><div class="actions"><button class="primary" id="capture">Take photos</button><button id="cancel">Cancel</button></div><p id="status" role="status" aria-live="polite"></p>';
 let next=0, busy=false;
 const captureButton=document.querySelector('#capture'), cameraStatus=document.querySelector('#status');
 cameraStatus.textContent='Camera off until you start capture.';
 async function waitForCamera(token){
  await api('/api/session/'+session+'/camera/start','POST');
  const live=document.querySelector('#live');live.hidden=false;live.src='/stream?run='+token;
  cameraStatus.textContent='Connecting to camera…';
  for(let i=0;i<30;i++){
   if(token!==run)return false;
   if((await api('/api/camera/status')).ready)return true;
   await pause(500);
  }
  throw Error('Camera unavailable. Check the connection and camera permission.');
 }
 async function stopCamera(){
  const live=document.querySelector('#live');
  if(live){live.removeAttribute('src');live.hidden=true;}
  if(session)await api('/api/session/'+session+'/camera/stop','POST').catch(()=>{});
 }
 bind('cancel',async()=>{await clear();welcome();});
 bind('capture',async()=>{
  if(busy)return;busy=true;
  prepareShutter();
  const token=++run, btn=document.querySelector('#capture');btn.disabled=true;
  const pose=document.querySelector('#pose'), display=document.querySelector('#count'), status=document.querySelector('#status');
  try{
   if(!await waitForCamera(token))return;
   while(next<count){
    if(token!==run)return;
    pose.textContent='Pose '+(next+1)+' / '+count;
    display.textContent='Get ready';
    status.textContent='Change your pose now.';
    await pause(settings.pose_delay*1000);
    for(let t=settings.countdown;t>0;t--){
     if(token!==run)return;
     display.textContent=t;status.textContent='Taking photo '+(next+1)+' soon.';
     await pause(1000);
    }
    if(token!==run)return;
    display.textContent='Capture';status.textContent='Saving photo…';
    const result=await api('/api/session/'+session+'/capture','POST',{index:next});
    if(token!==run)return;
    if(result.index!==next)throw Error('Capture could not be confirmed.');
    next++;display.textContent='✓';status.textContent='Photo '+next+' saved.';
    shutter();await pause(1000);
   }
   if(token===run){await stopCamera();filter='Original';review();}
  }catch(e){if(token===run){await stopCamera();btn.disabled=false;btn.textContent='Resume capture';display.textContent='';status.textContent=e.message;}}
  finally{busy=false;}
 });
}
function stripUrl(){return '/api/session/'+session+'/strip?filter=Original';}
let checkoutScript;
function loadCheckout(){
 if(window.Razorpay)return Promise.resolve();
 if(!checkoutScript)checkoutScript=new Promise((resolve,reject)=>{
  const script=document.createElement('script');script.src='https://checkout.razorpay.com/v1/checkout.js';
  script.onload=resolve;script.onerror=()=>{checkoutScript=null;script.remove();reject(Error('Could not load Razorpay. Check the internet connection.'));};
  document.head.append(script);
 });
 return checkoutScript;
}
function review(){
 stage.innerHTML='<div class="eyebrow">03 / PRINT PREVIEW</div><h2>Your photo strip.</h2><div class="review"><div class="preview"><img alt="Your completed photo strip" src="'+stripUrl()+'"></div><div><p>Check your strip and choose how many identical copies you want.</p><fieldset class="copy-picker"><legend>Number of copies</legend><div class="copy-options">'+[1,2,3].map(n=>'<label><input type="radio" name="copies" value="'+n+'" '+(n===1?'checked':'')+'><span>'+n+' '+(n===1?'copy':'copies')+' · ₹'+(settings.prices[n]/100)+'</span></label>').join('')+'</div></fieldset><div class="actions"><button id="retake">Retake photos</button><button class="primary" id="pay">Pay ₹100 &amp; print</button></div><p id="payment-status" role="status" aria-live="polite"></p></div></div>';
 bind('retake',async()=>{await clear();session=(await api('/api/session','POST')).id;await api('/api/session/'+session+'/layout','POST',{count,theme});camera();});
 const status=document.querySelector('#payment-status'), pay=document.querySelector('#pay');
 let working=false, ordered=false, copies=1;
 const copyInputs=[...document.querySelectorAll('input[name="copies"]')];
 function lockCopies(){copyInputs.forEach(input=>input.disabled=true);}
 copyInputs.forEach(input=>input.onchange=()=>{
  if(ordered)return;
  copies=Number(input.value);
  pay.textContent='Pay ₹'+(settings.prices[copies]/100)+' & print';
 });
 async function checkAndPrint(attempts){
  for(let i=0;i<attempts;i++){
   status.textContent='Checking payment with Razorpay…';
   const result=await api('/api/session/'+session+'/payment/status');
   if(result.printed)return true;
   if(result.paid){
    status.textContent='Payment confirmed. Sending to printer…';
    const animation=document.createElement('div');
    animation.className='printing-overlay';
    animation.innerHTML='<div class="printing-card"><div class="printer-illustration"><div class="paper-sheet"></div><div class="printer-body"></div></div><h2>Preparing your strip</h2><p>'+(settings.simulate_print?'Simulating the print…':'Sending your photos to the printer…')+'</p></div>';
    stage.append(animation);
    let result;
    try{
     result=await api('/api/session/'+session+'/print','POST');
     await pause(1400);
    }finally{animation.remove();}
    const title=result.simulated?'Print simulated.':'Your strip is on its way.';
    const detail=result.simulated?'Test payment confirmed. The strip is saved in the booth photos folder for inspection.':'Payment confirmed. Your print has been submitted.';
    stage.innerHTML='<section class="complete-panel"><div class="eyebrow">04 / COMPLETE</div><h2>'+title+'</h2><p>'+detail+'</p>'+
     '<div class="privacy-note"><strong>We care about your privacy.</strong><p>Temporary print files are removed after successful submission. Test outputs are kept locally for inspection.</p></div>'+
     '<div class="actions"><button class="primary" id="done">Finish</button></div></section>';
    bind('done',async()=>{await clear();welcome();});timer=setTimeout(async()=>{await clear();welcome();},settings.reset*1000);
    return true;
   }
   if(i+1<attempts)await pause(2000);
  }
  status.textContent='Payment is not confirmed yet. Check again before paying again.';
  return false;
 }
 async function runCheck(attempts){
  if(working)return;working=true;pay.disabled=true;
  try{await checkAndPrint(attempts);}catch(e){status.textContent=e.message;}
  finally{working=false;if(pay.isConnected){pay.disabled=false;pay.textContent='Check payment / retry print';}}
 }
 bind('pay',async()=>{
  if(working)return;working=true;pay.disabled=true;lockCopies();
  try{
   if(ordered){
    const state=await api('/api/session/'+session+'/payment/status');
    if(state.paid||state.pending){working=false;await runCheck(state.paid?1:15);return;}
   }
   await loadCheckout();
   const order=await api('/api/session/'+session+'/payment','POST',{copies});
   ordered=true;lockCopies();document.querySelector('#retake').disabled=true;
   const state=await api('/api/session/'+session+'/payment/status');
   if(state.paid||state.pending){working=false;await runCheck(state.paid?1:15);return;}
   const checkout=new window.Razorpay({
    key:order.key_id,order_id:order.order_id,amount:order.amount,currency:order.currency,
    name:'Ahouba Studio Booth',description:copies+' photo strip '+(copies===1?'copy':'copies'),
    theme:{color:'#62222d'},
    handler:()=>{working=false;runCheck(15);},
    modal:{ondismiss:()=>{working=false;runCheck(3);}}
   });
   checkout.on('payment.failed',()=>{status.textContent='Payment was unsuccessful. You can retry checkout.';});
   checkout.open();
  }catch(e){status.textContent=e.message;}
  finally{working=false;if(!ordered)copyInputs.forEach(input=>input.disabled=false);
   if(pay.isConnected){pay.disabled=false;if(ordered)pay.textContent='Retry checkout / check payment';}}
 });
}
api('/api/config').then(s=>{settings=s;welcome();}).catch(error);

window.addEventListener('pagehide',()=>{
 if(session&&navigator.sendBeacon)navigator.sendBeacon('/api/session/'+session+'/camera/stop');
});
