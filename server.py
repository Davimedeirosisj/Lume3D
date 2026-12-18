"""Lume 3D • single-user loopback server, one GPU worker."""
import asyncio, contextlib, json, os, re, sys, time, uuid, shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, UploadFile, Form, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT=Path(__file__).resolve().parent
JOBS=ROOT/'jobs'
GPU=ROOT/'.gpu/Scripts/python.exe'
BLENDER=Path(os.getenv('LUME_BLENDER',r'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'))
MIB=1024**2
IMAGES={'.png','.jpg','.jpeg','.webp'}
EXPORTS=['model.glb','model.stl','model.3mf','model.blend','report.json','recorte.png','bruto.glb']
jobs={}
pending=asyncio.Queue()

def save(j,**updates):
    j.update(updates)
    file=JOBS/j['id']/'job.json'
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(j,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    tmp.replace(file)

class Cancelled(Exception):
    pass

async def run(j,stage,*args):
    if j['status']=='cancelled':
        raise Cancelled
    save(j,status='running',stage=stage)
    folder=JOBS/j['id']
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
             PYTHONUTF8='1',HF_HOME=str(ROOT/'cache/hf'),TORCH_HOME=str(ROOT/'cache/torch'),
             TEMP=str(ROOT/'cache'),TMP=str(ROOT/'cache'),DO_NOT_TRACK='1')
    with (folder/'process.log').open('ab') as log:
        log.write(('\n'+stage+'\n').encode())
        log.flush()
        p=await asyncio.create_subprocess_exec(*map(str,args),cwd=ROOT,env=env,stdout=log,stderr=log,
                                              creationflags=0x08000000 if os.name=='nt' else 0)
        try:
            end=time.monotonic()+1500
            while p.returncode is None:
                if j['status']=='cancelled':
                    raise Cancelled
                if time.monotonic()>end:
                    raise RuntimeError('Tempo excedido nesta etapa. Tente uma qualidade menor.')
                await asyncio.sleep(.3)
        finally:
            if p.returncode is None:
                if os.name=='nt':
                    stop=await asyncio.create_subprocess_exec('taskkill.exe','/PID',str(p.pid),'/T','/F',
                        stdout=log,stderr=log,creationflags=0x08000000)
                    await stop.wait()
                else:
                    p.kill()
                await p.wait()
    if j['status']=='cancelled':
        raise Cancelled
    if p.returncode:
        lines=(folder/'process.log').read_text(encoding='utf8',errors='replace').strip().splitlines()
        msg=lines[-1][:230] if lines else ''
        if 'out of memory' in msg.lower():
            msg='Memória de vídeo insuficiente. Feche outros aplicativos ou selecione Rascunho.'
        if 'UnidentifiedImageError' in msg:
            msg='Imagem inválida ou danificada.'
        raise RuntimeError(f'{stage} — {msg} (código {p.returncode})')

async def execute(j):
    folder=JOBS/j['id']
    source=folder/('input'+Path(j['name']).suffix.lower())
    opts=[j['height'],j['color'],j['quality']]
    start=time.monotonic()
    if source.suffix in IMAGES:
        await run(j,'Recortando a imagem',sys.executable,'pipeline.py','cut',folder,source,*opts)
        await run(j,'Gerando a geometria na GPU',GPU,'gpu.py',folder,j['quality'],j['seed'])
        source=folder/'bruto.glb'
    await run(j,'Verificando a malha e exportando',sys.executable,'pipeline.py','finish',folder,source,*opts)
    rep=json.loads((folder/'report.json').read_text(encoding='utf8'))
    ready=False
    if BLENDER.exists():
        try:
            await run(j,'Preparando o arquivo editável',BLENDER,'--background','--factory-startup','--disable-autoexec',
                      '--python-exit-code','1','--python',ROOT/'blend.py','--',folder)
            ready=(folder/'model.blend').is_file()
        except (OSError,RuntimeError):
            pass
    if not ready:
        rep['warnings'].append('BLEND indisponível. Use o GLB para abrir no Blender.')
    if j.get('estimate'):
        if not rep['fits_a1'] or not rep['watertight'] or rep['intersecting_faces']!=0 or rep['nonmanifold_vertices']!=0 or not rep['volume_cm3']:
            rep['warnings'].append('Estimativa suspensa. Revise dimensões, volume e integridade da malha.')
        else:
            try:
                await run(j,'Calculando tempo e material na A1',sys.executable,'slice_a1.py',folder/'model.3mf',folder/'slice')
                rep['estimate']=json.loads((folder/'slice/estimate.json').read_text(encoding='utf8'))
            except (RuntimeError,OSError,ValueError):
                rep['warnings'].append('O Bambu Studio não confirmou a estimativa. Confira process.log e fatie manualmente.')
    rep['time_seconds']=round(time.monotonic()-start,2)
    rep['source']=j['name']
    (folder/'report.json').write_text(json.dumps(rep,indent=2,ensure_ascii=False),encoding='utf8')
    save(j,status='done',stage='Concluído',report=rep,
         files=[n for n in EXPORTS if (folder/n).is_file() and (n!='model.blend' or ready)])

async def worker():
    while True:
        j=await pending.get()
        try:
            if j['status']=='queued':
                await execute(j)
        except Cancelled:
            pass
        except Exception as ex:
            if j['status']!='cancelled':
                save(j,status='error',stage='Falha',error=str(ex)[:480])
        finally:
            pending.task_done()

@contextlib.asynccontextmanager
async def lifespan(app):
    global pending
    pending=asyncio.Queue()
    JOBS.mkdir(exist_ok=True)
    (ROOT/'cache').mkdir(exist_ok=True)
    jobs.clear()
    for path in JOBS.glob('*/job.json'):
        try:
            j=json.loads(path.read_text(encoding='utf8'))
            if j['id']!=path.parent.name or not re.fullmatch('[0-9a-f]{32}',j['id']):
                continue
            if j['status'] in ('queued','running'):
                save(j,status='error',stage='Interrompido',error='O servidor foi encerrado. Reenvie o arquivo.')
            jobs[j['id']]=j
        except (OSError,KeyError,ValueError):
            print('Histórico ilegível',path)
    task=asyncio.create_task(worker())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])

@app.middleware('http')
async def guard(req:Request, call_next):
    if req.method=='POST':
        origin=req.headers.get('origin')
        if (origin and origin!='http://'+req.headers.get('host','')) or req.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Origem externa bloqueada.'},403)
        n=req.headers.get('content-length','')
        if not n.isdigit() or int(n)>101*MIB or 'transfer-encoding' in req.headers:
            return JSONResponse({'detail':'Envio muito grande ou sem tamanho definido.'},413)
    response=await call_next(req)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; worker-src 'self' blob:; frame-ancestors 'none'"
    return response

@app.exception_handler(RequestValidationError)
async def invalid(req,exc):
    return JSONResponse({'detail':'Verifique arquivo, altura (5 a 256 mm), cor, semente e qualidade.'},422)

@app.get('/api/health')
def health():
    return dict(app='Lume 3D',engine='TripoSG',gpu_runtime=GPU.is_file(),blender=BLENDER.is_file(),
                weights=(ROOT/'engines/TripoSG/pretrained_weights/TripoSG/model_index.json').exists(),
                cutout=(ROOT/'models/u2net.onnx').exists())

@app.post('/api/jobs',status_code=202)
async def enqueue(file:UploadFile,height:float=Form(120,ge=5,le=256),color:str=Form('#E6C99B',pattern=r'^#[0-9a-fA-F]{6}$'),
                  estimate:bool=Form(False),quality:Literal['draft','standard','high']=Form('standard'), seed:int=Form(42,ge=0,le=2147483647)):
    name=Path(file.filename or '').name
    ext=Path(name).suffix.lower()
    if ext not in IMAGES|{'.glb','.stl'} or len(name)>220:
        raise HTTPException(422,'Use PNG, JPG, WEBP, STL ou GLB.')
    if not file.size or file.size>(24 if ext in IMAGES else 100)*MIB:
        raise HTTPException(413,'Use uma imagem de até 24 MiB ou malha de até 100 MiB, com conteúdo.')
    if pending.qsize()>=10 or shutil.disk_usage(JOBS).free<2*1024**3:
        raise HTTPException(503,'Fila cheia ou menos de 2 GiB disponíveis.')
    j=dict(id=uuid.uuid4().hex,name=name,created=datetime.now(timezone.utc).isoformat(),height=height,
           estimate=estimate,quality=quality,seed=seed,color=color,status='queued',stage='Na fila',error=None,files=[],report=None)
    folder=JOBS/j['id']
    folder.mkdir()
    with (folder/('input'+ext)).open('xb') as out:
        while data:=await file.read(MIB):
            out.write(data)
    save(j)
    jobs[j['id']]=j
    pending.put_nowait(j)
    return j.copy()

@app.get('/api/jobs')
async def history():
    return sorted(jobs.values(),key=lambda j:j['created'],reverse=True)

@app.get('/api/jobs/{key}')
async def status(key:str):
    if key not in jobs:
        raise HTTPException(404,'Tarefa não encontrada.')
    return jobs[key]

@app.post('/api/jobs/{key}/cancel')
async def cancel(key:str):
    j=await status(key)
    if j['status'] in ('queued','running'):
        save(j,status='cancelled',stage='Cancelado')
    return j

@app.get('/files/{key}/{name}')
async def result(key:str,name:str):
    j=await status(key)
    if name not in EXPORTS or name not in j['files'] or not (JOBS/key/name).is_file():
        raise HTTPException(404,'Resultado indisponível.')
    return FileResponse(JOBS/key/name,filename=name,media_type={'.glb':'model/gltf-binary','.3mf':'model/3mf','.stl':'model/stl'}.get(Path(name).suffix))

@app.get('/sample.glb')
def sample_mesh():
    return FileResponse(ROOT/'sample.glb',media_type='model/gltf-binary')

@app.get('/sample.png')
def sample_image():
    return FileResponse(ROOT/'sample.png')

app.mount('/vendor',StaticFiles(directory=ROOT/'vendor'))
app.mount('/addons',StaticFiles(directory=ROOT/'addons'))
app.mount('/',StaticFiles(directory=ROOT/'web',html=True))
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8764,access_log=False)

