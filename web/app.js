const $ = id => document.getElementById(id);
const paths = {
  history:'M3 12a9 9 0 1 0 2.6-6.4L3 8m0-5v5h5m4-1v5l3 2',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2c-1 1-2 1-2 3m0 3h.01',
  upload:'M12 16V3m-5 5 5-5 5 5M4 14v5q0 2 2 2h12q2 0 2-2v-5',
  download:'M12 3v13m-5-5 5 5 5-5M4 16v3q0 2 2 2h12q2 0 2-2v-3',
  down:'M6 9l6 6 6-6',
  box:'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5m-9 5v10',
  solid:'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5m-9 5v10m3-11v9m3-11v9',
  wire:'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5m-9 5v10M3 17l9-5 9 5M3 7h18',
  close:'M6 6l12 12m0-12L6 18',
  dice:'M7 3h10q4 0 4 4v10q0 4-4 4H7q-4 0-4-4V7q0-4 4-4M8 8h.1m3.9 4h.1m3.9 4h.1M8 16h.1M16 8h.1',
  spark:'M10 4Q10 13 2 13q8 0 8 9 0-9 8-9-8 0-8-9ZM19 2v6m-3-3h6',
  shield:'M12 2Q7 5 4 5v6q0 7 8 11 8-4 8-11V5q-3 0-8-3ZM8 12l3 3 5-6',
  expand:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  fit:'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5m5-4a4 4 0 1 0 8 0 4 4 0 0 0-8 0',
  grid:'M4 4h16v16H4ZM4 9h16M4 15h16M9 4v16m6-16v16',
  spin:'M9 6C-2 7-1 16 12 16s14-9 3-10m-6 6 4 4-4 4'
};
const icon = key => '<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" width="'+(key==='upload'?22:key==='shield'?14:18)+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[key]+'"/></svg>';
document.querySelectorAll('[data-i]').forEach(node=>node.innerHTML=icon(node.dataset.i));
const el=(type,content,cls)=>{const node=document.createElement(type);node.textContent=content;if(cls)node.className=cls;return node};
const pressed=(button,value)=>button.setAttribute('aria-pressed',String(value));
const fmt=(n,digits=1)=>Number(n).toLocaleString('pt-BR',{maximumFractionDigits:digits});
function notice(msg=''){$('notice').textContent=msg;$('notice').hidden=!msg}
function error(msg=''){$('error').textContent=msg;$('error').hidden=!msg}
function onClick(id,fn){$(id).addEventListener('click',fn)}
const colors={'Marfim':'#ebdfc9','Argila':'#e79267','Mostarda':'#ebbd54','Sálvia':'#92bf99','Azul':'#77abee','Lavanda':'#b6a2ed','Grafite':'#525863'};
let tint=colors.Marfim, file=null, preview, viewer, selected=null, pending=localStorage.getItem('lume.pending');
for(const [name,value] of Object.entries(colors)){
  const b=el('button','','swatch');b.title=name;b.setAttribute('aria-label',name);b.type='button';b.dataset.color=value;
  b.style.setProperty('--color',value);b.onclick=()=>paint(value);$('swatches').append(b);
}
$('swatches').insertAdjacentHTML('beforeend','<label class="swatch custom" title="Escolher outra cor"><input id="tint" name="color" type="color" aria-label="Cor personalizada"></label>');
$('tint').oninput=e=>paint(e.target.value);
function paint(color){
  tint=color.toLowerCase();$('tint').value=tint;$('hex').textContent=tint.toUpperCase();
  document.querySelectorAll('[data-color]').forEach(b=>pressed(b,b.dataset.color===tint));
  $('tint').parentElement.classList.toggle('active',!Object.values(colors).includes(tint));
  if(!selected)viewer?.color(tint);
}
paint(tint);
function selectFile(next){
  error();
  if(next&&!/\.(png|jpe?g|webp|stl|glb)$/i.test(next.name)){selectFile(null);error('Escolha um PNG, JPG, WEBP, STL ou GLB.');return}
  const max=next&&/\.(stl|glb)$/i.test(next.name)?100:24;
  if(next?.size>max*1048576){selectFile(null);error('Arquivo muito grande. O limite para este formato é '+max+' MiB.');return}
  file=next;
  const mesh=!!file&&/\.(stl|glb)$/i.test(file.name);
  if(preview)URL.revokeObjectURL(preview);
  $('source').value='';$('thumbnail').removeAttribute('src');
  $('selected').hidden=!file;$('empty').hidden=!!file;$('meshIcon').hidden=!mesh;$('thumbnail').hidden=mesh||!file;
  $('imgOptions').hidden=$('seedLabel').hidden=mesh;$('meshHint').hidden=!mesh;
  $('form').elements.seed.disabled=mesh;
  if(file){
    $('filename').textContent=file.name;
    $('filesize').textContent=file.size>1048576?fmt(file.size/1048576)+' MB':fmt(file.size/1024)+' KB';
    if(!mesh)$('thumbnail').src=preview=URL.createObjectURL(file);
  }
  $('generate').querySelector('span').textContent=mesh?'Preparar modelo 3D':'Gerar modelo 3D';
}
$('source').onchange=e=>selectFile(e.target.files[0]||file);
onClick('clear',()=>selectFile(null));
onClick('sample',async()=>{
  try{
    const res=await fetch('/sample.png');if(!res.ok)throw Error();
    selectFile(new File([await res.blob()],'Exemplo.png',{type:'image/png'}));
  }catch{error('Não foi possível abrir a imagem de exemplo.')}
});
onClick('random',()=>$('form').elements.seed.value=crypto.getRandomValues(new Uint32Array(1))[0]>>>1);
for(const evt of ['dragover','drop'])window.addEventListener(evt,e=>e.preventDefault());
$('drop').ondragover=()=>$('drop').classList.add('hot');
$('drop').ondragleave=()=>$('drop').classList.remove('hot');
$('drop').ondrop=e=>{$('drop').classList.remove('hot');if(e.dataTransfer.files[0])selectFile(e.dataTransfer.files[0])};
document.querySelectorAll('dialog').forEach(d=>{
  d.querySelector('.close').onclick=()=>d.close();
  d.onclick=e=>{const rect=d.getBoundingClientRect();if(e.target===d&&(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom))d.close()};
});
onClick('help',()=>$('helpDialog').showModal());
onClick('history',()=>{$('historyDialog').showModal();refresh()});
const fileUrl=(job,name)=>job?'/files/'+encodeURIComponent(job.id)+'/'+encodeURIComponent(name):'/sample.glb';
function setMetrics(report={}){
  $('dimensions').textContent=report.dimensions?report.dimensions.map(x=>fmt(x)).join(' × ')+' mm':'—';
  $('faces').textContent=report.faces?fmt(report.faces,0):'—';
  $('closed').textContent=report.watertight==null?'Sem análise':report.watertight?'Fechada':'Aberta';
  const extra=[];
  if(report.components)extra.push(report.components+' componente'+(report.components>1?'s':''));
  if(report.volume_cm3!=null)extra.push(fmt(report.volume_cm3,2)+' cm³ de volume geométrico');
  if(report.inference?.seconds)extra.push(fmt(report.inference.seconds)+' s de geração');
  $('extra').textContent=extra.join(' · ');$('extra').hidden=!extra.length;
  const estimate=report.estimate;
  $('sliceResult').hidden=!estimate;
  $('sliceResult').textContent=estimate?'A1 · '+fmt(estimate.grams,2)+' g de PLA · '+estimate.duration+' · estimativa sem suportes':'';
  if(estimate?.with_support){
    const tree=estimate.with_support;
    $('sliceResult').textContent='A1 · Sem suportes '+fmt(estimate.grams,2)+' g / '+estimate.duration+'  •  Com suportes em árvore '+fmt(tree.grams,2)+' g / '+tree.duration;
  }
  const warnings=[...(report.warnings||[])];
  if(estimate?.support_error)warnings.push('Não foi possível estimar com suportes. Confira no Bambu Studio.');
  if(estimate?.with_support)for(const plate of estimate.with_support.plates || []) {
    if(plate.warning_message)warnings.push('Com suportes · '+plate.warning_message);
  }
  for (const plate of estimate?.plates || []) {
    if (plate.warning_message) warnings.push(/floating regions/i.test(plate.warning_message)
      ? 'Bambu Studio detectou regiões sem apoio. Reoriente a peça ou habilite suportes antes de imprimir.'
      : 'Bambu Studio · '+plate.warning_message);
  }
  $('warnings').hidden=!warnings.length;
  $('warnings').replaceChildren(...warnings.map(msg=>el('div',msg)));
}
function exportFiles(job){
  const links=[];
  const files={'model.3mf':'3MF · Impressão','model.stl':'STL · Geometria','model.glb':'GLB · Modelo 3D','model.blend':'BLEND · Blender','report.json':'JSON · Relatório','recorte.png':'PNG · Imagem recortada','bruto.glb':'GLB · Geração original'};
  for(const [name,label] of Object.entries(files)){
    if(job?!job.files.includes(name):name!=='model.glb')continue;
    const link=el('a',label,'file');link.href=fileUrl(job,name);link.download=(job?.name||'Exemplo').replace(/\.[^.]+$/,'')+'-'+name;
    link.insertAdjacentHTML('beforeend',icon('download'));links.push(link);
  }
  $('exports').replaceChildren(...links);$('download').disabled=!links.length;
}
onClick('download',()=>$('exportDialog').showModal());
let version=0;
async function show(job){
  const v=++version;selected=job;
  $('title').textContent=job?.name||'Exemplo 3D';$('title').title=$('title').textContent;
  setMetrics(job?.report||{});exportFiles(job);
  if(innerWidth<=820&&job)$('stage').scrollIntoView({block:'start'});
  if(!viewer)return;
  viewer.clear();notice('Carregando modelo…');
  try{
    const model=await viewer.load(fileUrl(job,'model.glb'));
    if(v!==version){viewer.dispose(model);return}
    const data=viewer.mount(model,job?.color||tint);
    if(!job?.report)setMetrics(data);
    notice();
  }catch(e){console.error(e);if(v===version)notice('Não foi possível exibir o modelo. Confira o arquivo GLB.')}
}
const state={running:'Em execução',queued:'Na fila',done:'Concluído',error:'Falha',cancelled:'Cancelado'};
const active=j=>j.status==='running'||j.status==='queued';
async function api(path='',options={}){
  const res=await fetch('/api/jobs'+path,{cache:'no-store',...options});
  const data=await res.json().catch(()=>null);
  if(!res.ok)throw Error(typeof data?.detail==='string'?data.detail:'Falha ao processar a solicitação. Confira os dados.');
  return data;
}
function track(id){
  pending=id;
  if(id)localStorage.setItem('lume.pending',id);else localStorage.removeItem('lume.pending');
}
async function cancel(id,button){
  button.disabled=true;
  try{await api('/'+encodeURIComponent(id)+'/cancel',{method:'POST'});refresh()}
  catch(e){error(e.message);$('historyDialog').close()}
  finally{button.disabled=false}
}
function historyList(jobs){
  const entries=jobs.map(j=>{
    const row=el('div','','job'+(j.id===selected?.id?' current':''));
    const meta=el('div');meta.append(el('strong',j.name),el('span',new Date(j.created).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'})+' · '+(state[j.status]||j.status)));
    if(j.error||active(j))meta.append(el('span',j.error||j.stage));
    row.append(meta);
    if(active(j)||j.status==='done'){
      const b=el('button',active(j)?'Cancelar':'Abrir','button');
      b.onclick=()=>{if(active(j))return cancel(j.id,b);track(null);show(j);$('historyDialog').close()};
      row.append(b);
    }
    return row;
  });
  $('jobs').replaceChildren(...(jobs.length?entries:[el('p','Seus modelos aparecerão aqui após o primeiro envio.')]));
}
let generation=0, first=true, lastList;
async function refresh(){
  const seq=++generation;
  try{
    const jobs=await api();if(seq!==generation)return;
    const tasks=jobs.filter(active);
    $('connection').textContent='Local ativo';$('connection').classList.add('ok');
    $('counter').textContent=tasks.length;$('counter').hidden=!tasks.length;
    const tracked=jobs.find(j=>j.id===pending);
    if(tracked&&!active(tracked)){
      if(tracked.status==='done')show(tracked);
      if(tracked.status==='error'){error(tracked.error||'A geração falhou.');if(innerWidth<=820)$('error').scrollIntoView({block:'center'})}
      if(first&&tracked.status!=='done')show(jobs.find(j=>j.status==='done')||null);
      track(null);
    }else if(first){
      const recent=jobs.find(j=>j.status==='done');show(recent||null);
    }
    first=false;
    const current=tasks.find(j=>j.id===pending)||tasks[0];
    $('activity').hidden=!current;
    if(current){
      $('jobName').textContent=current.name;$('progress').textContent=current.stage||state[current.status];
      $('cancel').onclick=()=>cancel(current.id,$('cancel'));
    }
    const listKey=JSON.stringify([selected?.id,jobs.map(j=>[j.id,j.status,j.stage,j.error])]);
    if(lastList!==listKey){lastList=listKey;historyList(jobs)}
  }catch(e){
    if(seq!==generation)return;
    $('connection').textContent='Sem conexão';$('connection').classList.remove('ok');
    if(first){first=false;show(null)}
  }
}
$('form').onsubmit=async e=>{
  e.preventDefault();error();
  if(!file){error('Escolha um arquivo ou use o exemplo.');$('source').focus();return}
  const data=new FormData(e.target);
  data.set('file',file);if(!data.has('seed'))data.set('seed','42');
  $('generate').disabled=true;
  try{
    const job=await api('',{method:'POST',body:data});track(job.id);await refresh();
    if(innerWidth<=820)$('activity').scrollIntoView({block:'nearest'});
  }catch(e){error(e.message)}
  finally{$('generate').disabled=false}
};
async function setupViewer(){
  const [T,{OrbitControls},{GLTFLoader}]=await Promise.all([
    import('three'),import('three/addons/controls/OrbitControls.js'),import('three/addons/loaders/GLTFLoader.js')
  ]);
  const target=$('canvas');
  const renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'high-performance'});
  renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  const canvas=renderer.domElement;
  canvas.setAttribute('aria-label','Modelo tridimensional. Arraste para girar e use a roda para aproximar.');
  target.append(canvas);
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(31,1,0.01,100);
  const orbit=new OrbitControls(camera,canvas);
  orbit.minDistance=.35;orbit.maxDistance=28;orbit.autoRotateSpeed=1.4;
  const loader=new GLTFLoader();
  const light=(color,power,x,y,z)=>{
    const l=new T.DirectionalLight(color,power);l.position.set(x,y,z);scene.add(l);return l;
  };
  scene.add(new T.HemisphereLight(0xf1f5ff,0xb4a393,1.13));
  const key=light(0xfff1df,2.35,-3,5,3.5);
  key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.normalBias=.005;
  Object.assign(key.shadow.camera,{left:-2,right:2,top:2,bottom:-2,near:.1,far:20});key.shadow.camera.updateProjectionMatrix();
  light(0xd1e1ff,.85,4,1,1);light(0xdce6ff,2.4,0,3,-4);
  const ground=new T.Group();
  const grid=new T.GridHelper(12,48,0x939dac,0x7b8492);
  grid.material.transparent=true;grid.material.opacity=.18;grid.material.depthWrite=false;
  const shadow=new T.Mesh(new T.PlaneGeometry(20,20),new T.ShadowMaterial({opacity:.3,depthWrite:false}));
  shadow.receiveShadow=true;shadow.rotation.x=-Math.PI/2;shadow.position.y=.001;
  ground.add(grid,shadow);scene.add(ground);
  const material=new T.MeshStandardMaterial({roughness:.69,metalness:.04,side:T.DoubleSide});
  let model=null,angle='persp',dirty=true;
  function render(){dirty=true}
  const views={persp:[-.28,.18,1],front:[0,0,1],side:[1,0,0],back:[0,0,-1],top:[0,1,.0001]};
  function mark(view){
    for(const b of document.querySelectorAll('[data-view]'))pressed(b,b.dataset.view===view);
  }
  function fit(view='persp'){
    angle=view;orbit.autoRotate=false;pressed($('spin'),false);mark(view);
    orbit.target.set(0,0,0);
    const distance=1/Math.tan(T.MathUtils.degToRad(camera.fov/2)) / Math.min(1,camera.aspect);
    camera.position.set(...views[view]).setLength(distance*(camera.aspect>1?(target.clientHeight<460?1.70:1.54):1.68));
    orbit.update();render();
  }
  orbit.addEventListener('change',render);
  orbit.addEventListener('start',()=>{orbit.autoRotate=false;pressed($('spin'),false);mark('')});
  for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>fit(b.dataset.view);
  onClick('fit',()=>fit());
  onClick('grid',()=>{grid.visible=!grid.visible;pressed($('grid'),grid.visible);render()});
  onClick('spin',()=>{orbit.autoRotate=!orbit.autoRotate;pressed($('spin'),orbit.autoRotate);mark('')});
  for(const id of ['solid','wire'])onClick(id,()=>{
    material.wireframe=id==='wire';material.needsUpdate=true;
    pressed($('solid'),!material.wireframe);pressed($('wire'),material.wireframe);render();
  });
  if(!document.fullscreenEnabled)$('expand').hidden=true;
  onClick('expand',async()=>{
    if(document.fullscreenElement)await document.exitFullscreen();
    else await $('stage').requestFullscreen();
  });
  let lastAspect;
  new ResizeObserver(()=>{
    const w=target.clientWidth,h=target.clientHeight;
    if(!w||!h)return;
    camera.aspect=w/h;camera.updateProjectionMatrix();
    renderer.setSize(w,h,false);
    if(!lastAspect||Math.abs(lastAspect-camera.aspect)>.2)fit(angle);
    lastAspect=camera.aspect;render();
  }).observe(target);
  function frame(){
    if(orbit.autoRotate)orbit.update();
    if(dirty){dirty=false;renderer.render(scene,camera)}
    requestAnimationFrame(frame);
  }
  function dispose(root){
    root.traverse(o=>{if(o.isMesh){
      o.geometry.dispose();
      for(const m of [].concat(o.material))if(m!==material)m?.dispose();
    }});
  }
  fit();frame();
  return {
    dispose,load:async url=>(await loader.loadAsync(url)).scene,
    clear(){
      if(model){scene.remove(model);dispose(model);model=null}
      ground.visible=false;render();
    },
    color(value){material.color.set(value);render()},
    mount(obj,value){
      const box=new T.Box3().setFromObject(obj);
      const center=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3());
      const scale=2/Math.max(size.x,size.y,size.z);
      if(!Number.isFinite(scale))throw Error('Modelo vazio');
      model=new T.Group();
      model.add(obj);model.scale.setScalar(scale);model.position.copy(center).multiplyScalar(-scale);
      let faces=0;
      obj.traverse(o=>{
        if(!o.isMesh)return;
        faces+=(o.geometry.index||o.geometry.attributes.position).count/3;
        if(!o.geometry.attributes.normal)o.geometry.computeVertexNormals();
        o.castShadow=o.receiveShadow=true;
        for(const m of [].concat(o.material))m?.dispose();
        o.material=material;
      });
      material.color.set(value);
      scene.add(model);ground.visible=true;ground.position.y=-size.y*scale/2-.002;
      renderer.shadowMap.needsUpdate=true;fit();
      return {dimensions:[size.x*1000,size.z*1000,size.y*1000],faces};
    }
  };
}
async function start(){
  try{viewer=await setupViewer()}
  catch(e){
    console.error(e);
    notice('Visualização indisponível. Confira o WebGL 2 e a aceleração gráfica do navegador. A geração e os downloads continuam disponíveis.');
    document.querySelectorAll('#stage button').forEach(b=>b.disabled=true);
  }
  await refresh();
  setInterval(()=>{if(!document.hidden)refresh()},3000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
}
start();




