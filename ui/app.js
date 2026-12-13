'use strict';
// Deck state / transport / telemetry / native connection
let takes=false,loop=false,takeSource='demo',busy=false,listening=false,partOnly=false;
let pollTimer,gainTimer,sessionMode='';
const toggle=(selector,flag)=>$(selector).classList.toggle('selected',flag);
function iconLabel(node,iconName,text){
  node.querySelector('svg').outerHTML=icon(iconName);
  node.querySelector('span').textContent=text;
}
function showMode(){
  $('#deck').classList.toggle('takes',takes);
  const rack=!$('#rack').hidden;
  toggle('#liveTab',!takes&&!rack);toggle('#takesTab',takes&&!rack);
  toggle('#mic',!loop);toggle('#loop',loop);
  all('#sources button').forEach(b=>b.classList.toggle('selected',b.dataset.source===takeSource));
  const adjustable=['mic','text'].includes(takeSource);
  $('#durationNote').hidden=adjustable;$('#seconds').hidden=!adjustable;
  $('#durationNote').textContent=takeSource==='demo'?'Demo chords · 8 s':'Follow WAV duration';
  $('#wav').hidden=takes && takeSource!=='wav';
  $('#wav span').textContent=wav || (takes?'Choose WAV':'Load loop');
  $('#sourceNote').textContent=({wav:'',mic:'Record mic, then generate',demo:'Generate over demo chords',text:'Generate without audio'})[takeSource];
  if(takes&&rack){
    $('#wav').hidden=true;
    $('#sourceNote').textContent=$('#history').value?(partOnly?'Part only':'Mix')+'  ·  '+$('#history').value:'Render a take first';
  }
  iconLabel($('#go'),busy?'stop':'play',busy?'Stop':takes?(rack?'Listen':takeSource==='mic'?'Record take':'Render take'):'Start live');
  $('#preview').innerHTML=busy&&listening?icon('stop')+'Stop':icon('play')+'Listen';
  $('#preview').disabled=busy&&!listening||!$('#history').value;
  $('#go').disabled=!busy&&takes&&rack&&!$('#history').value;
  $('#mix').disabled=$('#part').disabled=busy||!$('#history').value;
  routeLabels();
}
function setPart(part){
  partOnly=part;
  toggle('#part',part);toggle('#mix',!part);
}
function refreshHistory(names){
  options($('#history'),names);
  if(!names.length)$('#history').add(new Option('No saved takes',''));
  setPart(false);
  showMode();
}
$('#part').onclick=()=>setPart(true);
$('#mix').onclick=()=>setPart(false);
$('#liveTab').onclick=()=>{takes=false;fx.open(false)};
$('#takesTab').onclick=()=>{takes=true;fx.open(false)};
$('#mic').onclick=()=>{loop=false;showMode()};
$('#loop').onclick=()=>{
  if(wav){loop=true;showMode()}else browse('wav');
};
[4,8,12,16,30,60].forEach(n=>$('#seconds').add(new Option(n+' seconds',n)));
$('#seconds').value=8;
all('#sources button').forEach(b=>b.onclick=()=>{
  takeSource=b.dataset.source;showMode();
  if (takeSource==='wav'&&!wav)browse('wav');
});
all('#roles button').forEach(b=>b.onclick=()=>{
  b.classList.toggle('selected');
  if(!$('#roles .selected'))notify('Auto: the model chooses the accompaniment.');
});
function lockDeck(on){
  busy=on;
  $('#deck').classList.toggle('busy',on);
  all('#deck button:not(#go,#preview,#reset,#fxTab,#rack button),input,textarea,select').forEach(n=>n.disabled=on);
  $(takes?'#takesTab':'#liveTab').disabled=false;
  controls[3].box.setAttribute('aria-disabled',String(on));
  showMode();
}
function settings(mode){
  return {
    mode,model:selected,style:$('#style').value.trim(),
    role:all('#roles .selected').map(b=>b.dataset.role).join('+')||'masked',
    input:$('#ins').value,output:$('#outs').value,remote:!takes&&$('#gpu').value==='ssh',
    seconds:+$('#seconds').value,levels:levels(),take:$('#history').value,part:partOnly,fx:fx.spec()
  };
}
async function toggleTransport(listen=false){
  if(!api)return;
  if(busy){
    $('#state').textContent='Stopping';
    await api.stop().catch(fail);return;
  }
  listen=listen||(takes&&!$('#rack').hidden);
  if(listen&&!$('#history').value){notify('Render a take first.');return}
  if(!listen&&!selected){panel('models');return}
  listening=listen;
  sessionMode=listen?'listen':takes?takeSource:loop?'loop':'live';
  if(sessionMode==='wav'&&!wav){browse('wav');return}
  $('#toast').hidden=true;
  const spec=settings(sessionMode);
  const needsInput=!takes||sessionMode==='mic', needsOutput=!takes||listen;
  if ((needsInput&&!spec.input)||(needsOutput&&!spec.output)){
    panel('settings');fail('Connect the required WASAPI devices and restart.');return;
  }
  if (!takes && routing.inputs[spec.input]!==routing.outputs[spec.output]){
    panel('settings');fail('Match the input and output sample rates.');return;
  }
  lockDeck(true);
  $('#state').textContent='Starting';
  $('#timer').innerHTML='00:00<span>.0</span>';
  try{
    await api.start(spec);
    await poll();
  }catch(e){lockDeck(false);$('#state').textContent='Stopped';fail(e)}
}
function formatTime(seconds){
  const pair=v=>String(Math.floor(v)).padStart(2,'0');
  return pair(seconds/60)+':'+pair(seconds%60)+'<span>.'+Math.floor(seconds*10)%10+'</span>';
}
async function poll(){
  try {
    const s=await api.poll();
    const timing=s.status==='Live'?'  ·  '+s.ms+' ms/frame  ·  '+s.misses+' missed':'';
    $('#state').textContent=s.status+timing;
    if(s.busy)$('#timer').innerHTML=formatTime(s.time);
    scope(...s.peaks,s.busy&&s.status==='Live'&&$('#rack').hidden);
    if(s.busy){pollTimer=setTimeout(poll,66);return}
    const before=$('#history').value;
    if(takes&&!listening) refreshHistory(await api.history());
    lockDeck(false);
    if(s.error)fail(s.error);
    else if(takes&&!listening&&before!==$('#history').value)notify('Take saved. Choose Mix or Part only, then Listen.');
  } catch(e) {
    await api.stop().catch(()=>{});
    lockDeck(false);fail(e);
  }
}
$('#knobs').addEventListener('input',()=>{
  clearTimeout(gainTimer);
  if(busy&&!takes)gainTimer=setTimeout(()=>api.adjust(levels().slice(0,3)).catch(fail),32);
});
$('#go').onclick=()=>toggleTransport();
$('#preview').onclick=()=>toggleTransport(true);
document.addEventListener('keydown',e=>{
  if(e.target.id==='creator'&&e.code==='Space')return;
  if(e.key==='Escape'&&!$('#overlay').hidden){hidePanel();return}
  if(e.key==='Escape'&&!$('#rack').hidden){fx.open(false);return}
  if(e.repeat||!$('#overlay').hidden||['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;
  if(e.code==='Space'){e.preventDefault();toggleTransport()}
});
async function boot(){
  api=window.pywebview.api;
  try{
    routing=await api.setup();
    options($('#ins'),Object.keys(routing.inputs));
    options($('#outs'),Object.keys(routing.outputs));
    if(routing.sshEnabled)$('#gpu').add(new Option('Remote SSH','ssh'));
    catalog(routing.library);
    refreshHistory(routing.takes);
    $('#deck').dataset.connected='true';
  }catch(e){fail(e)}
}
window.addEventListener('pywebviewready',boot);
