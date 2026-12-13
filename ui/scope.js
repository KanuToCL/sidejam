'use strict';
// A stylized ribbon display, not a frequency plot. Two actual peak meters below.
const scope=(()=>{
  const canvas=$('#scope'), c=canvas.getContext('2d',{alpha:false});
  const w=1040,h=254, center=127;
  canvas.width=w*2;canvas.height=h*2;c.scale(2,2);
  const cyan=[43,244,215],violet=[165,94,255];
  function glow(x,y,rx,ry,rgb,alpha){
    c.save();c.translate(x,y);c.scale(rx,ry);
    const g=c.createRadialGradient(0,0,0,0,0,1);
    g.addColorStop(0,'rgba('+rgb+','+alpha+')');g.addColorStop(1,'rgba('+rgb+',0)');
    c.fillStyle=g;c.fillRect(-1,-1,2,2);c.restore();
  }
  function background(){
    c.fillStyle='#070a10';c.fillRect(0,0,w,h);
    glow(310,130,440,208,[24,101,125],.18);
    glow(771,127,470,180,[76,42,138],.23);
    for(let i=0;i<41;i++){
      const x=20+i*25;
      c.fillStyle=i%4?'#b6e2ff08':'#b6e2ff11';
      c.fillRect(x,0,.5,h);
      for(let j=0;j<9;j++){
        c.fillStyle=i%4?'#deedff26':'#deedff3b';
        c.fillRect(x-.5,center+25*(j-4)-.5,1.1,1.1);
      }
    }
    for(let i=0;i<9;i++){
      c.fillStyle='#c2dfff07';c.fillRect(0,center+25*(i-4),w,.5);
    }
    c.fillStyle='#e7eaff28';
    for(let i=0;i<161;i++) {
      const x=20+i*6.25;
      const len=i%4?2:5;
      c.fillRect(x,center-len/2,.7,len);
    }
    let seed=15;
    function next(){seed=seed*16807%2147483647;return seed/2147483647}
    for(let i=0;i<2100;i++){
      const x=next()*w, y=center+((next()+next())-1)*126;
      c.fillStyle=x<500?'#70fff8':'#d6b7ff';
      c.globalAlpha=next()**3*.49;
      c.fillRect(x,y,1,1);
    }
    c.globalAlpha=1;
  }
  background();
  const base=document.createElement('canvas');
  base.width=canvas.width;base.height=canvas.height;
  base.getContext('2d').drawImage(canvas,0,0);
  const colors=c.createLinearGradient(0,0,w,0);
  ['#158f9c','#21d6d1','#45ffd5','#3efae5','#45c8ff','#6189ff','#8575ff','#b083ff','#d494ff','#ae62ff','#7052ee'].forEach((col,i)=>colors.addColorStop(i/10,col));
  const sq=x=>x*x;
  const bell=(x,pos,width)=>Math.exp(-sq((x-pos)/width));
  function paint(t=0,input=.52,jam=.55,idle=false) {
    c.drawImage(base,0,0,w,h);
    c.globalCompositeOperation='lighter';
    glow(300,111,270,82,cyan,.073);glow(715,111,270,90,violet,.11);
    glow(470,127,255,60,[48,126,255],.08);
    glow(135,127,170,7,cyan,.12);glow(910,127,178,8,violet,.16);
    c.strokeStyle=colors;
    // The portfolio's slow travelling gust bends whole columns together.
    // It never drives the audio meters or changes the live mesh.
    const windStrength=idle?Math.sin(.81*t):0;
    const drift=.52*Math.sin(t)+(idle ? .58*Math.sin(.68*t) : 0);
    const steps=460, points=[];
    for(let i=0;i<=steps;i++){
      const x=w*i/steps, u=x/w;
      const amp=(.77+input*.45)*bell(u,.302+.018*Math.sin(t),.133)*89
               +(.75+jam*.45)*bell(u,.695+.022*Math.sin(t+.5),.136)*94
               +bell(u,.51,.1)*28+ (bell(u,.128,.057)+bell(u,.88,.054))*17;
      const wind=windStrength*Math.sin(u*9-.67*t);
      const offset=(u-.5)*24+1.1*Math.sin(u*11+1+t*.4)+drift+.58*wind;
      points.push([x,amp*(1+.06*wind),offset,Math.sin(u*16+t),amp*.115*wind,.3*Math.cos(t+u*18)]);
    }
    for(let layer=0;layer<3;layer++){
      const n=[48,38,19][layer];
      for(let j=0;j<=n;j++){
        const f=j/n, p=f-.5;
        c.beginPath();
        for(const [x,a,b,k,lift,twist] of points){
          let y;
          if(layer===0) y=Math.sin(b+p*(2.5+1.7*k)+.4)*(1-.68*f)+.17*p;
          if(layer===1) y=-Math.sin(b*.82+p*(2.3-1.6*k)-.25+twist)*(.36+.44*f)-.15*p;
          if(layer===2) y=Math.cos(b*1.52+p*1.8-.9+t*.48)*(.2+.16*f);
          c.lineTo(x,center+lift+y*a);
        }
        c.globalAlpha=[.35,.27,.12][layer]*(1-.5*Math.sin(Math.PI*f));
        c.lineWidth=.85;
        if(j===0||j===n){
          c.globalAlpha=[.8,.66,.28][layer];
          c.lineWidth=1.2;
          c.shadowBlur=12;c.shadowColor='#809dea';
        }
        c.stroke(); c.shadowBlur=0;
      }
    }
    c.globalAlpha=1;c.globalCompositeOperation='source-over';
  }
  function peak(name,value) {
    const db=20*Math.log10(Math.max(.001,value));
    $(name).style.setProperty('--peak',Math.min(100,Math.max(0,100+db*100/60))+'%');
  }
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const deck=$('#deck'),rack=$('#rack'),overlay=$('#overlay');
  let active=false,frame=null,last=null,phase=0;
  function idleFrame(now){
    frame=requestAnimationFrame(idleFrame);
    if(last===null){last=now;return}
    const elapsed=now-last;
    if(elapsed<1000/30-.5)return;
    last=now;
    phase+=Math.min(.25,elapsed/1000)*.52;
    paint(phase,.52,.55,true);
  }
  function syncIdle(){
    const idle=!document.hidden && rack.hidden && overlay.hidden &&
      !deck.classList.contains('busy') && !reduced.matches;
    if(idle && frame===null)frame=requestAnimationFrame(idleFrame);
    if(!idle && frame!==null){
      cancelAnimationFrame(frame);
      frame=last=null;
    }
    if(reduced.matches && !active)paint();
  }
  const changes=new MutationObserver(syncIdle);
  changes.observe(deck,{attributeFilter:['class']});
  for(const panel of [rack,overlay])changes.observe(panel,{attributeFilter:['hidden']});
  document.addEventListener('visibilitychange',syncIdle);
  reduced.addEventListener('change',syncIdle);
  paint();
  syncIdle();
  return (a,b,running)=>{
    peak('#meterIn',a);peak('#meterJam',b);
    if (running) paint(performance.now()*.0015,Math.sqrt(a),Math.sqrt(b));
    else if (active) paint(reduced.matches?0:phase,.52,.55,true);
    active=running;
  };
})();
