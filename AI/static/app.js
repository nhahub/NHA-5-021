const byId=id=>document.getElementById(id);
const formValues=form=>Object.fromEntries(new FormData(form));
async function request(path,body){
  const response=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||'Request failed');
  return data;
}
function show(output,title,detail){
  const heading=document.createElement('strong');heading.textContent=title;
  const text=document.createElement('span');text.textContent=detail;
  output.replaceChildren(heading,text);
}
function bindForm(id,output,handler){
  byId(id).addEventListener('submit',async event=>{
    event.preventDefault();
    const button=event.currentTarget.querySelector('button');
    button.disabled=true;output.textContent='Running…';
    try{await handler(event.currentTarget,output)}catch(error){show(output,'Unable to complete request',error.message)}
    finally{button.disabled=false}
  });
}
const margin=data=>`Decision margin: ${data.decision_score} · uncalibrated`;
bindForm('tab-form',byId('tab-output'),async(form,out)=>{
  const data=await request('/api/classify/tabular',formValues(form));show(out,data.classification,margin(data));
});
let imageData=null;
async function loadPlot(blob){
  if(blob.size>1_000_000)throw new Error('Choose a PNG under 1 MB.');
  const reader=new FileReader();
  imageData=await new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob)});
  byId('preview').src=imageData;byId('preview').hidden=false;byId('no-preview').hidden=true;
}
document.querySelectorAll('[data-example]').forEach(button=>button.addEventListener('click',async()=>{
  try{const r=await fetch('/examples/'+button.dataset.example+'.png');if(!r.ok)throw new Error('Example is unavailable');await loadPlot(await r.blob());byId('image-file').value='';}
  catch(error){show(byId('image-output'),'Unable to load example',error.message)}
}));
byId('image-file').addEventListener('change',async event=>{
  imageData=null;byId('preview').hidden=true;byId('no-preview').hidden=false;
  try{if(event.target.files[0])await loadPlot(event.target.files[0]);}
  catch(error){show(byId('image-output'),'Unable to load plot',error.message)}
});
bindForm('image-form',byId('image-output'),async(form,out)=>{
  if(!imageData)throw new Error('Select a plot or choose an example.');
  const data=await request('/api/classify/image',{image:imageData.split(',')[1]});show(out,data.classification,margin(data));
});
bindForm('priority-form',byId('priority-output'),async(form,out)=>{
  const data=await request('/api/priority',formValues(form));
  show(out,`${data.priority} · ${data.score}/100`,`Evidence coverage: ${Math.round(data.evidence_coverage*100)}%. ${data.interpretation}`);
});
bindForm('catalog-form',byId('catalog-results'),async(form,out)=>{
  const query=new URLSearchParams(formValues(form));
  const data=await request('/api/catalog?'+query);
  out.replaceChildren();
  if(!data.results.length){out.textContent='No matching candidates.';return}
  data.results.forEach(row=>{
    const item=document.createElement('div');item.className='result';
    const summary=document.createElement('span');summary.textContent=`${row.id} · ${row.mission} · ${row.disposition} · ${row.priority} ${row.score}/100`;
    const button=document.createElement('button');button.className='secondary';button.type='button';button.textContent='Inspect';
    button.onclick=()=>{const form=byId('priority-form');for(const name of ['mission','planet_radius','insolation','depth_ppm','magnitude'])form.elements[name].value=row[name]??'';form.requestSubmit();byId('priority').scrollIntoView()};
    item.append(summary,button);out.append(item);
  });
});
Promise.all([request('/api/health'),request('/api/metrics')]).then(([health,metrics])=>{
  byId('health').textContent='● Models online';
  byId('tab-accuracy').textContent=(metrics.models.tabular.test.accuracy*100).toFixed(1)+'%';
  byId('vision-accuracy').textContent=(metrics.models.visual.test.accuracy*100).toFixed(1)+'%';
}).catch(()=>{byId('health').textContent='Models unavailable'});
