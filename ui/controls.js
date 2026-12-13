'use strict';
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
function fit() {
  const scale=Math.min(innerWidth/1080,innerHeight/716);
  $('#deck').style.zoom=scale;
}
fit();
addEventListener('resize', fit);

const knobs = [
  ['Input','mint',-30,12,1,0],
  ['Loop','blue',-30,0,1,-10],
  ['Jam','jam',-30,0,1,-5],
  ['Buffer','text',80,360,40,240],
];
function point(angle, r) {
  const a=angle*Math.PI/180;
  return [55+r*Math.sin(a),55-r*Math.cos(a)].join(' ');
}
function arc(end) {
  return `M${point(-138,44)} A44 44 0 ${end>42?1:0} 1 ${point(end,44)}`;
}
function dial([name,tint,min,max,step,initial,format],parent=$('#knobs')) {
  const box=document.createElement('div');
  box.className='knob';
  box.style.setProperty('--channel', 'var(--'+tint+')');
  box.tabIndex=0;
  box.setAttribute('role','slider');
  box.setAttribute('aria-label',name);
  box.setAttribute('aria-valuemin',min);
  box.setAttribute('aria-valuemax',max);
  box.title='Drag up or down · Wheel or arrow keys · Double-click to reset';
  const ticks=Array.from({length:37},(_,i)=>{
    const a=276*i/36-138;
    return 'M'+point(a,49)+'L'+point(a,i%3===0?54:51);
  }).join(' ');
  box.innerHTML=`<svg viewBox="0 0 110 110" fill="none" stroke-linecap="round">
    <path d="${ticks}" stroke="#737885" stroke-width="1.25"/>
    <path d="${arc(138)}" stroke="#424650" stroke-width="3"/>
    <path class="arc" stroke="var(--channel)" stroke-width="3.3"/>
    </svg><div class="dial"><b></b></div><div class="name">${name}</div><div class="value"></div>`;
  parent.append(box);
  let current, drag=null;
  function set(value,notify=true) {
    if (box.getAttribute('aria-disabled')==='true') return;
    current=+Math.max(min, Math.min(max, min+Math.round((value-min)/step)*step)).toFixed(3);
    const a=-138+276*(current-min)/(max-min);
    box.style.setProperty('--angle',a+'deg');
    box.querySelector('.arc').setAttribute('d',arc(a));
    const label=format?format(current):name==='Buffer'?current+' ms':current===min?'Mute':(current>0?'+':'')+current+' dB';
    box.querySelector('.value').textContent=label;
    box.setAttribute('aria-valuenow',current);
    box.setAttribute('aria-valuetext',label);
    if(notify) box.dispatchEvent(new Event('input',{bubbles:true}));
  }
  set(initial,false);
  box.onpointerdown=e=>{
    if(e.button!==0) return;
    box.setPointerCapture(e.pointerId);
    drag={y:e.clientY,value:current};
  };
  box.onpointermove=e=>{if(drag)set(drag.value+(drag.y-e.clientY)*(max-min)/(e.shiftKey?540:142))};
  box.onlostpointercapture=()=>drag=null;
  box.ondblclick=()=>set(initial);
  box.onwheel=e=>{e.preventDefault();set(current-Math.sign(e.deltaY)*step)};
  box.onkeydown=e=>{
    if (['ArrowLeft','ArrowDown','ArrowRight','ArrowUp'].includes(e.key)) {
      e.preventDefault();set(current+(/Up|Right/.test(e.key)?step:-step));
    }
    if(e.key==='Home')set(min);
    if(e.key==='End')set(max);
  };
  return {box,set,reset:()=>set(initial),get:()=>current};
}
const controls=knobs.map(k=>dial(k));
$('#reset').onclick=()=>controls.forEach(c=>c.reset());
function levels(){return controls.map(c=>c.get())}
