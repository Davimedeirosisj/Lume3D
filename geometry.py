"""Lume3D • geometria local. Coordenadas internas em milímetros, Z vertical."""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import trimesh as tm


MAX_FACES = 2_000_000
WALL_MM = 0.8
OUTPUTS = ("model.3mf", "model.glb", "model.stl", "report.json")


def _read(source: Path):
    ext = source.suffix.lower()
    if ext not in (".glb", ".stl"):
        raise ValueError("Selecione um arquivo STL ou GLB.")
    if ext == ".glb":
        with source.open("rb") as f:
            magic, version, size, n, chunk = struct.unpack("<4sIII4s", f.read(20))
            if (magic, version, chunk) != (b"glTF", 2, b"JSON") or size != source.stat().st_size or n > 16_777_216:
                raise ValueError("Cabeçalho GLB inválido ou incompatível.")
            doc = json.loads(f.read(n))
            if any("uri" in item for group in ("buffers", "images") for item in doc.get(group, [])):
                raise ValueError("Use um GLB autônomo com todos os recursos embutidos.")
            if any(a["count"] > 3 * MAX_FACES for a in doc.get("accessors", [])):
                raise ValueError("GLB muito grande. Simplifique a malha antes de enviar.")
    scene = tm.load_scene(source, process=False, skip_materials=True, resolver={})
    count = sum(len(getattr(scene.geometry[scene.graph[node][1]], "faces", ()))
                for node in scene.graph.nodes_geometry)
    if count < 1 or count > MAX_FACES:
        raise ValueError("A malha precisa conter de 1 até 2.000.000 de triângulos.")
    raw = scene.to_mesh()
    vertices = np.asarray(raw.vertices)
    if not np.isfinite(vertices).all() or raw.faces.min() < 0 or raw.faces.max() >= len(vertices):
        raise ValueError("Coordenadas ou índices de faces inválidos.")
    if ext == ".glb":
        vertices = vertices[:, [0, 2, 1]] * [1, -1, 1]
    return tm.Trimesh(vertices, raw.faces, process=False)


def _normalize(m, height):
    bounds = m.bounds
    if bounds is None or m.extents[2] < 1e-12:
        raise ValueError("A malha não tem altura mensurável no eixo vertical.")
    offset = bounds.mean(axis=0)
    offset[2] = bounds[0, 2]
    scale = height / m.extents[2]
    if m.extents.max() * scale > 100_000:
        raise ValueError("Proporções extremas. Confira os eixos e a altura.")
    m.vertices = (m.vertices - offset) * scale


def _prepare(m, height):
    original = len(m.faces)
    _normalize(m, height)
    # Coincidência dentro de 0,0000001 mm. Preserva peças e furos intencionais.
    m.merge_vertices(digits_vertex=7)
    unique = m.unique_faces()
    valid = m.nondegenerate_faces(height=1e-8)
    m.update_faces(unique & valid)
    m.remove_unreferenced_vertices()
    if not len(m.faces):
        raise ValueError("A malha contém somente faces degeneradas.")
    _normalize(m, height)
    rewound = not m.is_winding_consistent
    if rewound:
        tm.repair.fix_winding(m)
    inverted = bool(m.is_watertight and m.volume < 0)
    if inverted:
        m.invert()
    return dict(input_faces=original, removed=int(original - len(m.faces)),
                degenerate=int((~valid).sum()), duplicate=int((~unique & valid).sum()),
                winding_repaired=rewound, inverted=inverted)


def _inspect(m, warnings):
    try:
        import pymeshlab as ml
        ms = ml.MeshSet()
        ms.add_mesh(ml.Mesh(vertex_matrix=np.asarray(m.vertices), face_matrix=np.asarray(m.faces, dtype=np.int32)))
        ms.compute_selection_by_self_intersections_per_face()
        crossings = int(ms.current_mesh().selected_face_number())
        ms.compute_selection_by_non_manifold_per_vertex()
        singular = int(ms.current_mesh().selected_vertex_number())
    except Exception as exc:
        warnings.append(f"Teste de autointerseções e vértices indisponível ({type(exc).__name__}).")
        return None, None
    if crossings:
        warnings.append(f"{crossings} faces com possíveis autointerseções. Revise a geometria.")
    if singular:
        warnings.append(f"{singular} vértices não manifold. Verifique pontos de contato.")
    return crossings, singular


def _walls(m, warnings):
    # Amostragem por área. A distância até a próxima superfície depende da direção.
    try:
        count = 4096 if tm.ray.has_embree else 256
        p, ids = tm.sample.sample_surface(m, count, seed=42)
        direction = -m.face_normals[ids]
        hits, idx, _ = m.ray.intersects_location(p + direction * 0.001, direction, multiple_hits=False)
        d = np.linalg.norm(hits - p[idx], axis=1)
        if not len(d):
            raise ValueError("sem interseções")
        thin = d < WALL_MM - 1e-5
        if thin.any():
            threshold = f"{WALL_MM:.1f}".replace(".", ",")
            warnings.append(f"{int(thin.sum())} de {len(d)} medições abaixo de {threshold} mm. Confira as paredes no fatiador.")
        if len(d) < 0.99 * count:
            warnings.append("Parte dos raios não encontrou a superfície oposta. Confira o interior.")
        return dict(method="raios internos normais à superfície, por amostragem",
                    sampled=count, hits=len(d), minimum_mm=round(float(d.min()), 4),
                    threshold_mm=WALL_MM, below=int(thin.sum()),
                    thinnest_point_mm=p[idx[d.argmin()]].round(3).tolist())
    except Exception as exc:
        warnings.append(f"Não foi possível estimar a espessura ({type(exc).__name__}).")
        return None


def _audit(m, warnings):
    incidence = np.bincount(m.edges_unique_inverse)
    border, multiple = int((incidence == 1).sum()), int((incidence > 2).sum())
    if border or multiple:
        warnings.append(f"{border} arestas abertas e {multiple} com mais de duas faces. Repare antes de imprimir.")
    if not m.is_winding_consistent:
        warnings.append("Orientação de faces inconsistente.")
    if not m.is_volume:
        warnings.append("Volume fechado positivo não confirmado.")
    labels = tm.graph.connected_component_labels(m.face_adjacency, node_count=len(m.faces))
    components = int(labels.max() + 1)
    bottom = np.full(components, np.inf)
    np.minimum.at(bottom, labels, m.triangles[:, :, 2].min(axis=1))
    raised = int(np.sum(bottom > 0.01))
    if components > 1:
        warnings.append(f"{components} superfícies separadas, {raised} sem contato com a mesa. Verifique ilhas e cavidades.")
    if np.any(m.extents > 256.00001):
        warnings.append("A peça excede os 256 × 256 × 256 mm da A1 nesta orientação.")
    crossings, singular = _inspect(m, warnings)
    volume = None
    thickness = None
    if m.is_volume and not (crossings or singular):
        volume = round(float(m.volume / 1000), 6)
        thickness = _walls(m, warnings)
    else:
        warnings.append("Espessura não avaliada devido aos problemas geométricos.")
    return dict(dimensions=m.extents.round(5).tolist(), faces=int(len(m.faces)), vertices=len(m.vertices),
                components=components, components_above_bed=raised, watertight=bool(m.is_watertight),
                winding_consistent=bool(m.is_winding_consistent), boundary_edges=border,
                nonmanifold_edges=multiple, nonmanifold_vertices=singular, intersecting_faces=crossings,
                fits_a1=bool(np.all(m.extents <= 256.00001)), volume_cm3=volume, thickness=thickness)


def _write_3mf(m, path, color):
    # 3MF Core com material de exibição, independente dos perfis do fatiador.
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=3) as z:
        z.writestr("[Content_Types].xml", '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>''')
        z.writestr("_rels/.rels", '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model"/>
</Relationships>''')
        with z.open("3D/3dmodel.model", "w") as f:
            f.write(f'''<model unit="millimeter" xml:lang="pt-BR" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
<resources><basematerials id="1"><base name="PLA {color}" displaycolor="{color}"/></basematerials>
<object id="2" type="model" pid="1" pindex="0" name="Lume3D"><mesh><vertices>
'''.encode("ascii"))
            for data, pattern, prefix in ((m.vertices, '<vertex x="{:.12g}" y="{:.12g}" z="{:.12g}"/>\n', b""),
                                  (m.faces, '<triangle v1="{}" v2="{}" v3="{}"/>\n', b"</vertices><triangles>\n")):
                f.write(prefix)
                for i in range(0, len(data), 4096):
                    batch = data[i:i + 4096]
                    f.write((pattern * len(batch)).format(*batch.ravel().tolist()).encode("ascii"))
            f.write(b'''</triangles></mesh></object></resources>
<build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 128 128 0"/></build></model>''')


def process(source: Path, folder: Path, height: float, color: str) -> dict:
    """Gera prévias e relatório. O relatório não certifica a fabricação."""
    source, folder = Path(source), Path(folder)
    if not math.isfinite(height) or height <= 0:
        raise ValueError("Informe uma altura positiva em milímetros.")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError("Use uma cor hexadecimal no formato #RRGGBB.")
    folder.mkdir(exist_ok=True, parents=True)
    if any((folder / name).exists() for name in OUTPUTS):
        raise FileExistsError("Escolha uma pasta de saída sem resultados anteriores.")
    m = _read(source)
    repairs = _prepare(m, height)
    warnings = []
    report = _audit(m, warnings)
    report.update(warnings=warnings, repairs=repairs, color=color, units="mm", height_mm=height,
                  notes=["GLB em metros, Y vertical. STL e 3MF em milímetros, Z vertical.",
                         "Volume algébrico das superfícies, sujeito a sobreposições e cavidades. Não equivale ao consumo.",
                         "Espessura por amostragem. Confira as camadas, os suportes, o perfil e o filamento no fatiador.",
                         "Cor de visualização no GLB e 3MF. Sem vínculo com o AMS ou perfil de impressão."])
    _write_3mf(m, folder / "model.3mf", color)
    m.export(folder / "model.stl")
    glb = tm.Trimesh(m.vertices[:, [0, 2, 1]] * [0.001, 0.001, -0.001], m.faces, process=False)
    glb.visual.vertex_colors = np.array([*bytes.fromhex(color[1:]), 255], dtype=np.uint8)
    glb.export(folder / "model.glb", include_normals=True)
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
    return report
