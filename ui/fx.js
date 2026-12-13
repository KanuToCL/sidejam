'use strict';
// Post-ML return racks. Knobs are shared by the two independent parameter banks.
const fx=(()=>{
  const percent=v=>v+'%';
  const hz=v=>Math.round(40*400**(v/100));
  const types=[
    ['Parametric EQ','mint',[
      ['Frequency',0,100,.1,54,v=>hz(v)>=1000?(hz(v)/1000).toFixed(2)+' kHz':hz(v)+' Hz'],
      ['Gain',-12,12,.1,0,v=>(v>0?'+':'')+v+' dB'],['Q',.3,8,.1,1,v=>v.toFixed(1)]
    ]],
    ['Delay','blue',[
      ['Time',40,1500,1,375,v=>v+' ms'],['Feedback',0,85,1,35,percent],['Mix',0,60,1,19,percent]
    ]],
    ['Reverb','jam',[
      ['Decay',.3,6,.1,1.8,v=>v.toFixed(1)+' s'],['Mix',0,60,1,22,percent]
    ]]
  ];
  const defaults=()=>types.map(([, ,params],i)=>({on:false,alt:i===1,values:params.map(p=>p[4])}));
  const buses=[defaults(),defaults()];
  let bus=0,monitor=false,lastTap=0,pending=false,dirty=false;
  function parameters([eq,delay,rev]){
    const [freq,gain,q]=eq.values,[time,feedback,dm]=delay.values,[decay,rm]=rev.values;
    return [hz(freq),eq.on?gain:0,q,time,feedback/100,delay.on?dm/100:0,+delay.alt,+rev.alt,decay,rev.on?rm/100:0];
  }
  function spec(){return {jam:parameters(buses[0]),mic:parameters(buses[1]),monitor}}
  async function send(){
    $('#fxTab').classList.toggle('lit',monitor||buses.flat().some(p=>p.on));
    if(!api||!busy)return;
    if(pending){dirty=true;return}
    pending=true;
    try{await api.effects(spec())}catch(e){fail(e)}
    finally{pending=false;if(dirty){dirty=false;send()}}
  }
  function draw(canvas,i,params,color){
    const c=canvas.getContext('2d'),[x,y,q]=params.values;
    c.setTransform(2,0,0,2,0,0);c.clearRect(0,0,310,100);
    c.fillStyle='#242933';
    for(let s=1;s<12;s++) c.fillRect(s*310/12,0,.7,100);
    for(let s=1;s<6;s++) c.fillRect(0,s*100/6,310,.7);
    c.fillStyle=c.strokeStyle=color;
    if(i===0){
      const center=hz(x), A=10**(y/40);
      c.lineWidth=2;c.beginPath();
      for(let j=0;j<=310;j++){
        const f=40*400**(j/310);
        const ratio=f/center;
        const t=(q*(ratio-1/ratio))**2;
        const db=10*Math.log10((t+A*A)/(t+1/(A*A)));
        c.lineTo(j,50-db*3.4);
      }
      c.stroke();c.beginPath();c.arc(x*3.1,50-y*3.4,4,0,Math.PI*2);c.fill();
    }else if(i===1){
      for(let k=0;k<46;k++){
        const a=k===0?38:40*Math.sqrt(q/60)*(y/100)**((k-1)/2);
        const pos=12+k*(7+x*.114);
        if(pos>305)break;
        c.fillStyle=k?'#77b7ff':'#d6e6ff';
        const ping=k>0&&params.alt;
        c.fillRect(pos,ping&&k%2===0?50:50-a,3,ping?a:2*a);
      }
    }else{
      for(let k=0;k<148;k++){
        const peak=36*Math.exp(-k/(12+10*x))*(.48+.65*Math.sin(k*57)**2);
        c.globalAlpha=.38+y/100;
        c.fillRect(9+2*k,50-peak,params.alt?1.6:1,peak*(1.4+.8*Math.cos(k*11)**2));
      }
      c.globalAlpha=1;
    }
  }
  const modules=types.map(([title,tint,params],i)=>{
    const node=document.createElement('div');
    node.className='module';
    const color=getComputedStyle(document.documentElement).getPropertyValue('--'+tint).trim();
    node.style.setProperty('--tone',color);
    node.innerHTML=`<div class="moduleTitle"><small>0${i+1}</small>${title}<button aria-label="Toggle ${title}" title="Bypass / enable">${icon('power')}</button></div>
      <canvas class="fxScope" width="620" height="200"></canvas><div class="fxModes"></div><div class="bank"></div>`;
    $('#processors').append(node);
    const power=node.querySelector('button'),modes=node.querySelector('.fxModes'),bank=node.querySelector('.bank');
    const dials=params.map(([name,...rest])=>dial([name,tint,...rest],bank));
    const param=()=>buses[bus][i];
    function display(){
      const p=param();
      node.classList.toggle('enabled',p.on);
      power.classList.toggle('selected',p.on);
      power.setAttribute('aria-pressed',String(p.on));
      dials.forEach((d,k)=>d.set(p.values[k],false));
      [...modes.children].forEach((el,k)=>el.classList.toggle('selected',k===+p.alt));
      draw(node.querySelector('canvas'),i,p,color);
    }
    function edit(changes){Object.assign(param(),changes);display();send()}
    power.onclick=()=>edit({on:!param().on});
    bank.oninput=()=>edit({on:true,values:dials.map(d=>d.get())});
    if(i===0)modes.textContent='Bell  /  ±12 dB';
    else (i===1?['Stereo','Ping pong']:['Room','Plate']).forEach((label,j)=>{
      const b=document.createElement('button');b.textContent=label;
      b.onclick=()=>edit({on:true,alt:!!j});modes.append(b);
    });
    if(i===1){
      const tap=document.createElement('button');
      tap.textContent='Tap';tap.title='Tap twice to set delay time';
      tap.onclick=()=>{
        const now=performance.now(),delta=now-lastTap;
        if(lastTap&&delta>=40&&delta<=1500)dials[0].set(delta);
        lastTap=now;
        tap.animate([{color:'#77b7ff',borderColor:'#77b7ff'},{color:'#fff'}],300);
      };
      modes.append(tap);
    }
    return display;
  });
  function display(){
    modules.forEach(fn=>fn());
    toggle('#fxMic',bus===1);toggle('#fxJam',bus===0);
    toggle('#monitorMic',monitor);
    $('#monitorMic span').textContent=monitor?'Mic monitor on':'Mic monitor off';
    $('#fxNote').textContent=takes?'Playback FX apply to the selected mix or part. Saved WAVs stay dry.':
      bus===0?'Jam FX process the model return only. Loop playback stays dry.':
      'Headphones only. The mic return adds monitoring delay. The model still gets dry audio.';
  }
  function open(on){
    $('#rack').hidden=!on;
    toggle('#fxTab',on);
    if(takes)bus=0;
    display();showMode();
  }
  $('#fxTab').onclick=()=>open($('#rack').hidden);
  $('#fxBack').onclick=()=>open(false);
  $('#fxJam').onclick=()=>{bus=0;display()};
  $('#fxMic').onclick=()=>{bus=1;display()};
  $('#fxClear').onclick=()=>{buses[bus]=defaults();display();send()};
  $('#monitorMic').onclick=()=>{
    if(!monitor && bus===0){bus=1;display();notify('Use headphones. Click Mic monitor again to enable the delayed return.');return}
    monitor=!monitor;display();send();
  };
  return {spec,open};
})();
