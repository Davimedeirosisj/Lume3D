"""Single inference process. All neural network weights are local."""
import json,sys,time
from pathlib import Path
from PIL import Image
import numpy as np
import torch,trimesh

ROOT=Path(__file__).resolve().parent
engine=ROOT/'engines/TripoSG'
sys.path[:0]=[str(ROOT/'adapters/triposg'),str(engine)]
from triposg.pipelines.pipeline_triposg import TripoSGPipeline

def generate(folder, quality, seed):
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA indisponível na GPU.')
    steps,depth={'draft':(15,8),'standard':(30,8),'high':(50,9)}[quality]
    start=time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    pipe=TripoSGPipeline.from_pretrained(str(engine/'pretrained_weights/TripoSG'),torch_dtype=torch.float16,local_files_only=True).to('cuda')
    ref=Image.open(folder/'recorte.png').convert('RGBA')
    rgb=Image.new('RGB',ref.size,'white')
    rgb.paste(ref,mask=ref.getchannel('A'))
    with torch.no_grad():
        result=pipe(image=rgb,generator=torch.Generator(device='cuda').manual_seed(seed),
                    num_inference_steps=steps,guidance_scale=7.,use_flash_decoder=True,flash_octree_depth=depth)
    vertices,faces=result.samples[0]
    if not len(faces) or not np.isfinite(vertices).all():
        raise ValueError('O motor não produziu uma superfície válida.')
    mesh=trimesh.Trimesh(vertices=vertices,faces=np.ascontiguousarray(faces))
    mesh.export(folder/'bruto.glb',include_normals=True)
    stats=dict(engine='TripoSG',gpu=torch.cuda.get_device_name(),steps=steps,depth=depth,seed=seed,
               seconds=round(time.perf_counter()-start,2),peak_allocated_gib=round(torch.cuda.max_memory_allocated()/2**30,3),
               raw_faces=len(mesh.faces))
    (folder/'inference.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    print(stats)

if __name__=='__main__':
    generate(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))

