'use strict';
// Dialogs, model selection, wave import and audio I/O options.
let api=null, library=[], selected='', routing={}, wav='', messageTimer;
function notify(msg,error=false){
  const n=$('#toast');
  clearTimeout(messageTimer);
  n.textContent=msg;n.hidden=false;n.classList.toggle('error',error);
  messageTimer=setTimeout(()=>n.hidden=true,error?8500:3200);
}
$('#toast').onclick=()=>$('#toast').hidden=true;
function fail(e){notify(e?.message||String(e),true)}
function hidePanel(){$('#overlay').hidden=true}
function panel(id){
  if(busy)return;
  $('#toast').hidden=true;
  const titles={models:'Model library',settings:'Audio & engine',presets:'Style presets',profile:'Connect on LinkedIn'};
  $('#modalTitle').textContent=titles[id];
  for(const key of Object.keys(titles))$('#'+key).hidden=key!==id;
  $('#overlay').hidden=false;
  $('#dismiss').focus();
  if(id==='settings')audioRoutes.refresh(true);
}
$('#dismiss').onclick=hidePanel;
$('#overlay').onclick=e=>{if(e.target===$('#overlay'))hidePanel()};
all('[data-open]').forEach(n=>n.onclick=()=>panel(n.dataset.open));
function badge(f){
  return ({'Q8_0':'Q8','F16':'FP16','F32':'FP32'})[f.precision]||f.precision;
}
function chooseModel(f){
  selected=f?.id||'';
  const base=f && /^mrt3\.gguf$|^magenta-rt3-base-(q8_0|f16)\.gguf$/i.test(f.name);
  $('#modelName').textContent=!f?'Add model':base?'MRT3 Base':f.name.slice(0,-5);
  $('#precision').textContent=f?badge(f):'—';
  $('#modelBtn').title=f?f.name+' · '+f.precision:'Choose a model';
  all('#modelList button').forEach((b,i)=>b.classList.toggle('selected',library[i]===f));
}
function catalog(data){
  const previous=selected;
  library=data.files;
  const list=$('#modelList');
  list.replaceChildren();
  for(const f of library){
    const row=document.createElement('button'), title=document.createElement('span');
    const size=document.createElement('small'), tag=document.createElement('em');
    title.textContent=f.name;
    size.textContent=(f.size/1e9).toFixed(2)+' GB  ·  '+f.precision;
    title.append(size);
    tag.textContent=badge(f);row.append(title,tag);row.title=f.id;
    row.onclick=()=>{chooseModel(f);hidePanel()};
    list.append(row);
  }
  chooseModel(library.find(f=>f.id===(data.selected||previous)) || (!previous?library[0]:null));
  $('#invalid').textContent=data.errors.join(' · ');
  if(previous && !selected)notify('The previous file is unavailable. Select another model.',true);
}
async function rescan(){
  try{catalog(await api.rescan())}catch(e){fail(e)}
}
$('#modelBtn').onclick=()=>{panel('models');rescan()};
$('#refresh').onclick=rescan;
$('#openModels').onclick=()=>api.show_folder('models').catch(fail);
$('#folder').onclick=()=>api.show_folder('takes').catch(fail);
function acceptFile(result){
  $('#drop').hidden=true;
  if(!result)return;
  if(result.error){fail(result.error);return}
  hidePanel();
  if(result.library){
    catalog(result.library);
    notify('Selected '+$('#modelBtn').title);
  }else if(result.wav){
    wav=result.wav;
    $('#wav span').textContent=wav;
    $('#wav').title=wav;
    if(takes)takeSource='wav';
    else loop=true;
    showMode();
  }
}
async function browse(kind){
  if(busy)return;
  try{acceptFile(await api.browse(kind))}catch(e){fail(e)}
}
$('#selectFile').onclick=()=>browse('model');
$('#wav').onclick=()=>browse('wav');
let dropTimeout;
document.addEventListener('dragover',e=>{
  e.preventDefault();
  clearTimeout(dropTimeout);
  $('#drop').hidden=false;
  dropTimeout=setTimeout(()=>$('#drop').hidden=true,250);
});
document.addEventListener('drop',e=>{e.preventDefault();$('#drop').hidden=true});
function options(node, list){
  node.replaceChildren(...list.map(s=>new Option(s,s)));
}
function routeLabels(){
  const input=$('#ins').value, output=$('#outs').value;
  const short=s=>s.replace(/^\d+\s+/,'').replace(/\s+/g,' ');
  $('#inPort span').textContent=short(input)||'Choose input';
  $('#outPort span').textContent=short(output).replace(/^(.+) · (\d+\+\d+)$/,'$2 · $1')||'Choose output';
  $('#inPort').title=input;$('#outPort').title=output;
  const remote=$('#gpu').value==='ssh';
  $('#processor span').textContent=!takes&&remote?'Remote SSH':'Local CUDA';
  $('#rate').textContent=(routing.outputs?.[output]/1000||'—')+' kHz';
  $('#routeWarning').textContent=takes?'':audioRoutes.mismatch();
  $('#routeHint').textContent=remote?
    'Live sends mic audio, loop audio and the style prompt to your configured SSH host. The same model must already be on the host.':
    'Use headphones at low volume. Match input and output sample rates. Enable Mic monitor in FX only if needed.';
}
for(const id of ['#ins','#outs','#gpu']) $(id).onchange=routeLabels;
