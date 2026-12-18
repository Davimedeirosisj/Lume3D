"""Cliente CLI para a mesma fila local da interface."""
import argparse,time,sys
from pathlib import Path
import httpx

def main():
    ap=argparse.ArgumentParser(description='Lume 3D • processar arquivo no estúdio aberto')
    ap.add_argument('entrada',type=Path)
    ap.add_argument('--altura',type=float,default=120)
    ap.add_argument('--cor',default='#ebdfc9')
    ap.add_argument('--qualidade',choices=['draft','standard','high'],default='standard')
    ap.add_argument('--semente',type=int,default=42)
    ap.add_argument('--estimar',action='store_true')
    args=ap.parse_args()
    with httpx.Client(base_url='http://127.0.0.1:8764',trust_env=False,timeout=120) as http:
        with args.entrada.open('rb') as f:
            response=http.post('/api/jobs',data=dict(height=args.altura,quality=args.qualidade,color=args.cor,
                seed=args.semente,estimate=args.estimar),files={'file':(args.entrada.name,f)})
        if response.is_error:
            sys.exit(response.json()['detail'])
        job=response.json()
        route='/api/jobs/'+job['id']
        stage=''
        try:
            while job['status'] in ('running','queued'):
                if job['stage']!=stage:
                    stage=job['stage']
                    print(stage,flush=True)
                time.sleep(2)
                job=http.get(route).raise_for_status().json()
        except KeyboardInterrupt:
            http.post(route+'/cancel').raise_for_status()
            sys.exit('Cancelamento solicitado.')
        if job['status']!='done':
            sys.exit(job['error'] or job['stage'])
        print(Path(__file__).resolve().parent/'jobs'/job['id'])
        print(*job['report']['warnings'],sep='\n')
        if estimate:=job['report'].get('estimate'):
            print('A1 • PLA sem suportes',estimate['grams'],'g',estimate['duration'])
if __name__=='__main__':
    try:
        main()
    except httpx.ConnectError:
        sys.exit('Abra o Lume 3D antes de usar o cliente.')

