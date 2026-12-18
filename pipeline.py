"""CPU steps. Only generative output has specks pruned and face count reduced."""
import json,sys
from pathlib import Path
from cutout import cutout

def finish(folder, source, height, color, quality):
    from geometry import process
    details={}
    if source.name=='bruto.glb':
        import trimesh
        from scripts.clean import limpar_componentes, simplificar
        mesh=trimesh.load_mesh(source)
        mesh, removal=limpar_componentes(mesh, min_faces=24, min_volume_relativo=.00005)
        mesh, reduction=simplificar(mesh, {'draft':90000,'standard':240000,'high':520000}[quality])
        source=folder/'filtered.glb'
        mesh.export(source)
        details=json.loads((folder/'inference.json').read_text())
        details.update(cleaning=removal, reduction=reduction, cutout=(folder/'mask.txt').read_text(encoding='utf8'))
    rep=process(source,folder,height,color)
    if details:
        rep['inference']=details
        if details['cleaning']['componentes_removidos']:
            rep['notes'].append('A limpeza descartou fragmentos da geração. O bruto.glb preserva o resultado original.')
        (folder/'report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
        source.unlink()

if __name__=='__main__':
    mode,folder,source,height,color,quality=sys.argv[1:]
    folder=Path(folder)
    if mode=='cut':
        method=cutout(source,folder/'recorte.png')
        (folder/'mask.txt').write_text(method,encoding='utf8')
    else:
        finish(folder,Path(source),float(height),color,quality)

