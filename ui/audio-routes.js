'use strict';
// WASAPI port numbers can move. Only stable endpoint + pair IDs survive a refresh.
const audioRoutes=(()=>{
  let pending=null,forced=false,queued=false,timer,failed=false;
  const refreshButton=$('#refreshAudio');
  const rate=hz=>hz/1000+' kHz';

  function reconcile(select,kind,next,hint){
    const ports=kind+'s',ids=kind+'Ids',before=routing[ports],after=next[ports];
    const labels=Object.keys(after);
    if(before&&labels.length===Object.keys(before).length&&labels.every(label=>
      before[label]===after[label]&&routing[ids]?.[label]===next[ids]?.[label]))return false;

    // Read the selection after the scan: the musician may have just changed it.
    const previous=routing[ids]?.[select.value];
    const chosen=before
      ? labels.find(label=>previous!=null&&next[ids]?.[label]===previous)
      : labels.find(label=>hint&&label.includes(hint))||labels[0];
    const choices=labels.map(label=>new Option(label+' · '+rate(after[label]),label));
    if(!chosen){
      const empty=new Option('Choose '+kind,'');
      empty.disabled=true;
      choices.unshift(empty);
    }
    select.replaceChildren(...choices);
    select.value=chosen||'';
    return true;
  }
  function apply(next,hints={}){
    const inputChanged=reconcile($('#ins'),'input',next,hints.input);
    const outputChanged=reconcile($('#outs'),'output',next,hints.output);
    Object.assign(routing,next);
    if(inputChanged||outputChanged)routeLabels();
  }
  function mismatch(){
    const input=routing.inputs?.[$('#ins').value],output=routing.outputs?.[$('#outs').value];
    return input&&output&&input!==output?
      'Input: '+rate(input)+' · Output: '+rate(output)+'. Match sample rates for Live.':'';
  }
  function check(mode){
    const live=mode==='live'||mode==='loop';
    if((live||mode==='mic')&&!$('#ins').value)return 'Connect and select a WASAPI input.';
    if((live||mode==='listen')&&!$('#outs').value)return 'Connect and select a WASAPI output.';
    return live?mismatch():'';
  }

  async function scan(force){
    do{
      forced=force;
      queued=false;
      if(force){
        refreshButton.disabled=true;
        $('#refreshAudio span').textContent='Refreshing…';
      }
      try{
        const snapshot=await api.refresh_audio(force);
        if(snapshot&&!busy)apply(snapshot);
        failed=false;
      }catch(error){
        if(!busy&&(force||!failed))fail(error);
        failed=true;
      }
      force=queued;
    }while(force&&!busy&&!document.hidden);
  }
  function refresh(force=false){
    if(busy||document.hidden||!api?.refresh_audio)return;
    if(pending){
      // A settings request during a cheap background check needs one full scan.
      if(force&&!forced)queued=true;
      return pending;
    }
    pending=scan(force).finally(()=>{
      if(forced){
        refreshButton.disabled=busy;
        $('#refreshAudio span').textContent='Refresh devices';
      }
      pending=null;
    });
    return pending;
  }
  function start(snapshot,hints){
    apply(snapshot,hints);
    if(snapshot.audioError)fail(snapshot.audioError);
    clearInterval(timer);
    timer=setInterval(()=>refresh(),2000);
  }
  refreshButton.onclick=()=>refresh(true);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&routing.inputs)refresh()});
  return {start,refresh,check,mismatch,get pending(){return pending}};
})();
