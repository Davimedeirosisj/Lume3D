from typing import Any
import numpy as np
import trimesh
try:
    from pymeshlab import Mesh, MeshSet

    TEM_PYMESHLAB = True
except Exception:  # pragma: no cover - depende do ambiente
    TEM_PYMESHLAB = False


def _resumo_componente(parte: trimesh.Trimesh) -> dict[str, Any]:
    return {
        "faces": int(len(parte.faces)),
        "vertices": int(len(parte.vertices)),
        "volume": round(abs(float(parte.volume)), 9),
        "extents": [round(float(v), 6) for v in parte.extents],
        "watertight": bool(parte.is_watertight),
    }


def limpar_componentes(
    malha: trimesh.Trimesh,
    min_faces: int = 100,
    min_volume_relativo: float = 0.001,
) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    """Remove componentes abaixo dos limites de faces e volume.

    O volume de referência é a soma dos volumes absolutos. O objetivo é
    remover fragmentos soltos sem descartar a casca externa ou a cavidade
    interna, que costumam ser os dois maiores componentes.
    """
    partes = list(malha.split(only_watertight=False))
    if not partes:
        raise ValueError("Malha sem componentes")

    volumes = [abs(float(parte.volume)) for parte in partes]
    total = sum(volumes)
    manter: list[trimesh.Trimesh] = []
    removidos: list[dict[str, Any]] = []

    for parte, volume in zip(partes, volumes):
        if len(parte.faces) < min_faces or (
            total > 0 and volume < min_volume_relativo * total
        ):
            removidos.append(_resumo_componente(parte))
        else:
            manter.append(parte)

    if not manter:
        raise ValueError(
            "Nenhum componente passou pelos limites; reduza os limiares de limpeza"
        )

    limpa = (
        trimesh.util.concatenate(manter)
        if len(manter) > 1
        else manter[0].copy()
    )
    limpa = trimesh.Trimesh(
        vertices=limpa.vertices, faces=limpa.faces, process=True
    )

    return limpa, {
        "componentes_antes": len(partes),
        "componentes_depois": int(limpa.body_count),
        "componentes_removidos": len(removidos),
        "faces_antes": int(len(malha.faces)),
        "faces_depois": int(len(limpa.faces)),
        "min_faces_componente": int(min_faces),
        "min_volume_relativo": float(min_volume_relativo),
        "removidos": removidos,
    }


def _decimar_parte(parte: trimesh.Trimesh, alvo: int) -> trimesh.Trimesh:
    fonte = Mesh(vertex_matrix=parte.vertices, face_matrix=parte.faces)
    conjunto = MeshSet()
    conjunto.add_mesh(fonte)
    conjunto.meshing_decimation_quadric_edge_collapse(
        targetfacenum=alvo, preserveboundary=True, preservetopology=True, preservenormal=True, optimalplacement=False
    )
    atual = conjunto.current_mesh()
    return trimesh.Trimesh(
        vertices=atual.vertex_matrix(), faces=atual.face_matrix()
    )


def _integridade_preservada(
    original: trimesh.Trimesh, reduzida: trimesh.Trimesh
) -> bool:
    """Só aceita a redução se ela não piorar a topologia do componente."""
    if not original.is_watertight:
        return True
    if not reduzida.is_watertight:
        return False
    contagem = np.bincount(reduzida.edges_unique_inverse)
    return int((contagem == 1).sum()) == 0 and int((contagem > 2).sum()) == 0


def simplificar(
    malha: trimesh.Trimesh, alvo: int = 300000
) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    """Reduz faces por componente, elevando o alvo se a integridade quebrar."""
    if alvo <= 0 or len(malha.faces) <= alvo:
        return malha, {
            "aplicada": False,
            "faces_alvo": int(alvo),
            "motivo": "alvo desativado ou malha já abaixo do alvo",
        }
    if not TEM_PYMESHLAB:
        return malha, {
            "aplicada": False,
            "faces_alvo": int(alvo),
            "motivo": "pymeshlab não disponível",
        }

    try:
        partes = list(malha.split(only_watertight=False))
        total_faces = sum(len(parte.faces) for parte in partes)
        reduzidas: list[trimesh.Trimesh] = []
        ajustes: list[dict[str, Any]] = []
        for indice, parte in enumerate(partes):
            cota = max(4, int(round(alvo * len(parte.faces) / total_faces)))
            escolhida = parte.copy()
            fator_usado = None
            for fator in (1.0, 1.15, 1.35, 1.6, 2.0, 3.0):
                tentativa_alvo = min(len(parte.faces), int(round(cota * fator)))
                if tentativa_alvo >= len(parte.faces):
                    break
                reduzida = _decimar_parte(parte, tentativa_alvo)
                if _integridade_preservada(parte, reduzida):
                    escolhida = reduzida
                    fator_usado = fator
                    break
            if fator_usado is not None and fator_usado != 1.0:
                ajustes.append(
                    {
                        "componente": indice,
                        "fator": fator_usado,
                        "faces": int(len(escolhida.faces)),
                    }
                )
            reduzidas.append(escolhida)
        reduzida = (
            trimesh.util.concatenate(reduzidas)
            if len(reduzidas) > 1
            else reduzidas[0]
        )
        return reduzida, {
            "aplicada": True,
            "faces_alvo": int(alvo),
            "faces_antes": int(len(malha.faces)),
            "faces_depois": int(len(reduzida.faces)),
            "componentes_decimados": len(reduzidas),
            "ajustes_integridade": ajustes,
        }
    except Exception as erro:  # pragma: no cover - depende de geometria
        return malha, {
            "aplicada": False,
            "faces_alvo": int(alvo),
            "motivo": f"falha na decimação: {erro}",
        }



