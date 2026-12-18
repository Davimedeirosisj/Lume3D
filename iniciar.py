"""Open the local studio or reuse its existing process."""
import json, time, webbrowser, sys, subprocess
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError
root=Path(__file__).resolve().parent
url='http://127.0.0.1:8764/'
def alive():
    try:
        with urlopen(url+'api/health',timeout=1) as r:
            return json.load(r).get('app')=='Lume 3D'
    except (OSError,URLError,ValueError):
        return False
if alive():
    webbrowser.open(url)
else:
    print('Lume 3D  |  '+url+'\nMantenha esta janela aberta. Use Ctrl+C para encerrar.')
    p=subprocess.Popen([sys.executable,'server.py'],cwd=root)
    try:
        for _ in range(90):
            if alive():
                webbrowser.open(url)
                break
            if p.poll() is not None:
                sys.exit('Servidor indisponível. Verifique a porta 8764.')
            time.sleep(.4)
        sys.exit(p.wait())
    except KeyboardInterrupt:
        p.wait(timeout=20)

