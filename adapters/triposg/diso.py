"""Shim local e independente para a interface usada por TripoSG.

O pacote PyPI `diso` é CC BY-NC 4.0, inadequado para uso comercial.
Este módulo implementa a superfície necessária para que
`triposg.inference_utils` seja importado. O caminho padrão do pipeline usa
`flash_extract_geometry`, que também chama `DiffDMC`. Esta classe fornece
extração por marching cubes com licença compatível.
"""

from __future__ import annotations

import numpy as np
import torch
from skimage import measure


class DiffDMC:
    """Implementação própria compatível com a chamada feita pelo TripoSG."""

    def __init__(self, dtype=torch.float32, level: float = 0.0, **kwargs):
        self.dtype = dtype
        self.level = float(level)
        self.device = None

    def to(self, device):
        self.device = device
        return self

    def __call__(self, sdf, deform=None, return_quads=False, normalize=False):
        if isinstance(sdf, torch.Tensor):
            volume = sdf.detach().to(device="cpu", dtype=torch.float32).numpy()
        else:
            volume = np.asarray(sdf, dtype=np.float32)

        volume = np.array(volume, dtype=np.float32, copy=True)

        if volume.ndim != 3:
            raise ValueError(f"SDF deve ter 3 dimensões; recebido {volume.ndim}")

        # O TripoSG marca células não amostradas com -10000 e depois as troca
        # por NaN. Como sdf = -grid_logits / octree_resolution, essas células
        # representam exterior; preenche-las com um valor positivo evita
        # vértices NaN no marching cubes.
        finitos = np.isfinite(volume)
        if finitos.any():
            valor_exterior = float(np.max(np.abs(volume[finitos]))) + 1.0
        else:
            valor_exterior = 1.0
        volume[~finitos] = valor_exterior

        verts, faces, _normals, _values = measure.marching_cubes(
            volume,
            level=self.level,
            spacing=(1.0, 1.0, 1.0),
            allow_degenerate=False,
        )

        vertices = torch.as_tensor(verts, dtype=torch.float32)

        # O TripoSG inverte as faces logo depois de DiffDMC. O marching cubes do
        # skimage já produz faces com normais para fora; invertemos aqui para
        # que a inversão do pipeline restaure a orientação correta na malha.
        faces = faces[:, ::-1]
        faces_tensor = torch.as_tensor(np.ascontiguousarray(faces), dtype=torch.int64)

        if self.device is not None:
            vertices = vertices.to(self.device)
            faces_tensor = faces_tensor.to(self.device)

        return vertices, faces_tensor
