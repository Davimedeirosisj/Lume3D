"""Estimate locally using only installed Bambu system profiles. No printer API."""
import json, re, subprocess, sys
from pathlib import Path

STUDIO=Path(r'C:\Program Files\Bambu Studio')
PROFILES=STUDIO/'resources/profiles/BBL'
PRESETS={'machine':'Bambu Lab A1 0.4 nozzle','process':'0.20mm Standard @BBL A1','filament':'Bambu PLA Basic @BBL A1'}

def preset(kind, name):
    data=json.loads((PROFILES/kind/(name+'.json')).read_text(encoding='utf-8-sig'))
    values={}
    if data.get('inherits'):
        values.update(preset(kind,data.pop('inherits')))
    for template in data.pop('include',[]):
        values.update(preset(kind,template))
    values.update(data)
    return values

def slice_local(model,output,supports=False):
    output.mkdir(parents=True,exist_ok=False)
    paths={}
    for kind,name in PRESETS.items():
        settings=preset(kind,name)
        settings['from']='system'
        settings[{'machine':'printer_settings_id','process':'print_settings_id','filament':'filament_settings_id'}[kind]]=[name] if kind=='filament' else name
        if kind=='process':
            settings['enable_prime_tower']='0'
            settings['enable_support']=str(int(supports))
            settings['support_type']='tree(auto)'
        paths[kind]=output/(kind+'.json')
        paths[kind].write_text(json.dumps(settings,ensure_ascii=False,indent=2),encoding='utf8')
    cmd=[STUDIO/'bambu-studio.exe','--slice','0','--outputdir',output,
         '--load-settings',str(paths['machine'])+';'+str(paths['process']),
         '--load-filaments',paths['filament'],model]
    with (output/'studio.log').open('wb') as log:
        p=subprocess.run(cmd,cwd=output,stdout=log,stderr=log,timeout=600)
    result=json.loads((output/'result.json').read_text(encoding='utf8'))
    if p.returncode or result.get('return_code')!=0 or not result.get('sliced_plates'):
        raise RuntimeError(result.get('error_string') or 'Consulte studio.log')
    gcode=next(output.glob('*.gcode'))
    with gcode.open(encoding='utf8',errors='replace') as fh:
        header=fh.read(180000)
    lines=[s for s in header.splitlines() if re.search(r'^; (?:printer_model|printer_settings_id|print_settings_id|filament_settings_id|layer_height|nozzle_diameter|enable_support|total estimated time|total filament weight|model printing time|sparse_infill_density|wall_loops)\b',s)]
    if not all(line in lines for line in ('; printer_model = Bambu Lab A1','; nozzle_diameter = 0.4','; layer_height = 0.2',f'; enable_support = {int(supports)}')):
        raise RuntimeError('Perfil A1 não confirmado. Não use estas estimativas.')
    grams=float(re.search(r'total filament weight \[g\] : ([0-9.]+)',header)[1])
    duration=re.search(r'total estimated time: ([^\r\n;]+)',header)[1].strip()
    summary={'grams':grams,'duration':duration,'settings':PRESETS,'headers':lines,'plates':result['sliced_plates']}
    if not supports and any('floating regions' in p.get('warning_message','').lower() for p in summary['plates']):
        try:
            summary['with_support']=slice_local(model,output/'tree',True)
        except (RuntimeError,ValueError,StopIteration,subprocess.SubprocessError,OSError) as exc:
            summary['support_error']=str(exc)
    (output/'estimate.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    print(*lines,sep='\n')
    return summary

if __name__=='__main__':
    slice_local(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())




