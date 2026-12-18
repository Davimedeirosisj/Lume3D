"""Prepare one centered, transparent reference without any network call."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

def cutout(source, target):
    with Image.open(source, formats=['PNG','JPEG','WEBP']) as raw:
        if raw.width * raw.height > 32_000_000 or min(raw.size) < 32:
            raise ValueError('Use uma imagem de pelo menos 32 px por lado e até 32 MP.')
        im = ImageOps.exif_transpose(raw).convert('RGBA')
    im.thumbnail((2048,2048), Image.Resampling.LANCZOS)
    a = np.asarray(im.getchannel('A'))
    method='transparência'
    if np.mean(a <= 8) < 0.01:
        import onnxruntime as ort
        method='U²-Net'
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=4
        sess=ort.InferenceSession(str(Path(__file__).parent/'models/u2net.onnx'), opts, providers=['CPUExecutionProvider'])
        x=np.asarray(im.convert('RGB').resize((320,320), Image.Resampling.LANCZOS),dtype=np.float32)
        if x.std(axis=(0,1)).max()<1:
            raise ValueError('Imagem sem contraste. Use um objeto em fundo liso.')
        x=(x/max(x.max(),1)-[.485,.456,.406])/[.229,.224,.225]
        y=sess.run(None,{sess.get_inputs()[0].name:x.transpose(2,0,1)[None].astype('f')})[0][0,0]
        if np.ptp(y)<0.08:
            raise ValueError('Objeto indefinido. Tente PNG com fundo transparente.')
        y=(y-y.min())/np.ptp(y)
        a=np.asarray(Image.fromarray(np.uint8(255*y)).resize(im.size, Image.Resampling.LANCZOS))
        a=np.clip((a.astype(float)-12)*255/231,0,255).astype('uint8')
    if np.count_nonzero(a>=128)<256:
        raise ValueError('Objeto pequeno ou transparente demais.')
    im.putalpha(Image.fromarray(a))
    im=im.crop(Image.fromarray(np.uint8(a>12)).getbbox())
    side=round(max(im.size)*1.24)
    canvas=Image.new('RGBA',(side,side))
    canvas.paste(im,((side-im.width)//2,(side-im.height)//2))
    canvas.resize((1024,1024),Image.Resampling.LANCZOS).save(target)
    return method

if __name__=='__main__':
    import sys
    print(cutout(*sys.argv[1:]))

