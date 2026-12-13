'use strict';
// UI state, native update queue, beat display, and tap/transport controls.
// Only the output device clock makes sound. No Web Audio or JS click timers.
const clickTrack=(()=>{
  const defaults={enabled:false,bpm:120,beats:4,unit:4,division:1,accent:true,tone:'wood',level:-18};
  const state={...defaults};
  const root=$('#metronome'),panel=$('#clickPanel'),menu=$('#clickMenu');
  const tempo=$('#tempo'),gains=[$('#clickGain'),$('#panelGain')],strip=$('#beatStrip');
  const fields={beats:'#beats',unit:'#beatUnit',division:'#division',tone:'#clickTone'};
  let taps=[],connected=false,sending=false,dirty=false,restart=false;
  let lastPulse=0,running=false;
  for(let n=1;n<=12;n++)$('#beats').add(new Option(n,n));
  for(const n of [2,4,8,16])$('#beatUnit').add(new Option(n,n));

  function spec(){return {...state}}
  async function send(sync=false){
    if(!connected)return;
    restart=restart||sync;
    dirty=true;
    if(sending)return;
    sending=true;
    try{
      while(connected&&dirty){
        const reset=restart;
        dirty=restart=false;
        await api.click_track(spec(),reset);
      }
    }catch(error){fail(error)}
    finally{sending=false}
  }
  function connect(mode,initial){
    connected=['live','loop','listen'].includes(mode);
    if(Object.keys(defaults).some(k=>state[k]!==initial[k]))send();
  }
  function disconnect(){
    connected=dirty=restart=running=false;
    lastPulse=0;
    indicate({});
  }
  function indicate(snapshot){
    running=connected&&snapshot.busy&&['Live','Playing'].includes(snapshot.status);
    const beat=running&&state.enabled?snapshot.beat:0;
    $('#clickSync').disabled=!running||!state.enabled;
    Array.from(strip.children).forEach((el,i)=>el.classList.toggle('current',i+1===beat));
    if(beat&&snapshot.pulse!==lastPulse){
      lastPulse=snapshot.pulse;
      if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
        const color=beat===1&&state.accent?'var(--mint)':'var(--blue)';
        $('#clickToggle i').animate([{boxShadow:'0 0 9px 3px '+color,background:color},{}],130);
      }
    }
  }

  function display(){
    const {enabled,bpm,beats,level,accent}=state;
    for(const id of ['#clickToggle','#clickPower'])$(id).setAttribute('aria-pressed',String(enabled));
    $('#clickPower').textContent=enabled?'On':'Off';
    $('#clickBpm').textContent=String(bpm);
    menu.setAttribute('aria-label','Metronome settings, '+bpm+' BPM, '+beats+'/'+state.unit);
    tempo.value=bpm;
    const db=level===-60?'Mute':String(level).replace('-','−')+' dB';
    $('#clickDb').textContent=$('#panelDb').textContent=db;
    for(const gain of gains){
      gain.value=level;
      gain.setAttribute('aria-valuetext',db);
    }
    for(const [key,id] of Object.entries(fields))$(id).value=state[key];
    $('#clickAccent').setAttribute('aria-pressed',String(accent));
    $('#clickAccent').textContent=accent?'Accent on':'Accent off';
    if(strip.children.length!==beats){
      strip.replaceChildren(...Array.from({length:beats},()=>document.createElement('span')));
    }
    strip.classList.toggle('accent',accent);
    $('#clickSync').disabled=!running||!enabled;
    if(!enabled)for(const bar of strip.children)bar.classList.remove('current');
  }
  function update(changes){
    Object.assign(state,changes);
    display();
    send();
  }
  function setTempo(value){
    const bpm=Math.max(30,Math.min(300,Math.round(value*10)/10));
    update({bpm:Number.isFinite(bpm)?bpm:state.bpm});
  }
  function tap(){
    const now=performance.now(),delta=now-taps.at(-1);
    if(delta>2200)taps=[];
    if(delta<150)return;
    taps.push(now);
    if(taps.length>5)taps.shift();
    if(taps.length>=2)setTempo(60000*(taps.length-1)/(now-taps[0]));
  }
  function toggleClick(){update({enabled:!state.enabled})}
  function show(open){
    panel.hidden=!open;
    menu.setAttribute('aria-expanded',String(open));
    if(open){tempo.focus();tempo.select()}
  }
  function shortcut(e){
    if(e.key==='Escape'&&!panel.hidden){show(false);menu.focus();return true}
    if(!$('#overlay').hidden||e.ctrlKey||e.altKey||e.metaKey)return false;
    if(!root.contains(e.target)&&['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return false;
    if(e.code==='Space'&&root.contains(e.target)&&e.target.matches(':focus-visible'))return true;
    if(!['KeyM','KeyT'].includes(e.code))return false;
    if(!e.repeat)(e.code==='KeyM'?toggleClick:tap)();
    e.preventDefault();
    return true;
  }
  menu.onclick=()=>show(panel.hidden);
  menu.onwheel=e=>{e.preventDefault();setTempo(state.bpm-Math.sign(e.deltaY)*(e.shiftKey ? .1 : 1))};
  $('#clickClose').onclick=()=>{show(false);menu.focus()};
  document.addEventListener('pointerdown',e=>{if(!root.contains(e.target))show(false)});
  document.addEventListener('focusin',e=>{if(!root.contains(e.target))show(false)});
  $('#clickPower').onclick=$('#clickToggle').onclick=toggleClick;
  $('#quickTap').onclick=$('#clickTap').onclick=tap;
  $('#clickMinus').onclick=e=>setTempo(state.bpm-(e.shiftKey ? .1 : 1));
  $('#clickPlus').onclick=e=>setTempo(state.bpm+(e.shiftKey ? .1 : 1));
  tempo.onchange=()=>setTempo(tempo.valueAsNumber);
  tempo.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();tempo.blur()}};
  for(const gain of gains){
    gain.oninput=()=>update({level:gain.valueAsNumber});
    gain.ondblclick=()=>update({level:defaults.level});
  }
  for(const [key,id] of Object.entries(fields)){
    $(id).onchange=e=>update({[key]:key==='tone'?e.target.value:+e.target.value});
  }
  $('#clickAccent').onclick=()=>update({accent:!state.accent});
  $('#clickSync').onclick=()=>send(true);
  $('#clickReset').onclick=()=>{taps=[];update({...defaults,enabled:state.enabled})};
  display();
  return {spec,connect,disconnect,indicate,shortcut};
})();
