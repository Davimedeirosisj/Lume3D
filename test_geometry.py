r"""Testes reais e isolados. Rode .venv\Scripts\python.exe -B -m unittest test_geometry."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh as tm
from geometry import process


class GeometryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.source = self.path / "input.stl"

    def run_mesh(self, mesh, height):
        mesh.export(self.source)
        return process(self.source, self.path, height, "#a7ccff")

    def test_export_axes_and_color(self):
        m = tm.creation.box([1, 2, 3])
        m.invert()
        result = self.run_mesh(m, 30)
        self.assertEqual(result, json.loads((self.path / "report.json").read_text(encoding="utf8")))
        self.assertEqual(result["volume_cm3"], 6.0)
        self.assertTrue(result["repairs"]["inverted"])
        self.assertEqual(result["warnings"], [])
        self.assertTrue(result["watertight"])
        self.assertEqual(result["components"], 1)
        self.assertEqual(result["thickness"]["minimum_mm"], 10)
        for ext in ("stl", "3mf"):
            mesh = tm.load_scene(self.path / ("model." + ext)).to_mesh()
            np.testing.assert_allclose(mesh.extents, [10, 20, 30])
            self.assertEqual(mesh.bounds[0, 2], 0)
            self.assertEqual(mesh.volume, 6000)
        with zipfile.ZipFile(self.path / "model.3mf") as arc:
            model = ET.fromstring(arc.read("3D/3dmodel.model"))
            self.assertEqual(model.get("unit"), "millimeter")
            self.assertEqual(model.find(".//{*}base").get("displaycolor"), "#a7ccff")
        glb = self.path / "model.glb"
        viewer = tm.load_scene(glb).to_mesh()
        np.testing.assert_allclose(viewer.extents, [0.01, 0.03, 0.02])
        np.testing.assert_array_equal(viewer.visual.vertex_colors[0], [167, 204, 255, 255])
        second = process(glb, self.path / "roundtrip", 60, "#112233")
        np.testing.assert_allclose(second["dimensions"], [20, 40, 60])
        with self.assertRaises(FileExistsError):
            process(glb, self.path, 20, "#112233")

    def test_thin_oversize(self):
        data = self.run_mesh(tm.creation.box([300, 0.44, 8]), 8)
        self.assertFalse(data["fits_a1"])
        self.assertGreater(data["thickness"]["below"], 0)

    def test_open_surface(self):
        m = tm.creation.box()
        m.update_faces(np.arange(11))
        data = self.run_mesh(m, 10)
        self.assertFalse(data["watertight"])
        self.assertEqual(data["boundary_edges"], 3)
        self.assertIsNone(data["volume_cm3"])
        self.assertTrue(data["warnings"])

    def test_intersection(self):
        m = tm.creation.box()
        data = self.run_mesh(m + m.copy().apply_translation([0.3, 0.5, 0.4]), 20)
        self.assertEqual(data["components"], 2)
        self.assertGreater(data["intersecting_faces"], 0)
        self.assertIsNone(data["volume_cm3"])

    def test_separate_component(self):
        m = tm.creation.box()
        data = self.run_mesh(m + m.copy().apply_translation([0, 0, 2]), 30)
        self.assertEqual(data["components"], 2)
        self.assertEqual(data["components_above_bed"], 1)
        self.assertEqual(data["volume_cm3"], 2)
        self.assertTrue(data["warnings"])

    def test_invalid_args(self):
        for h, color in [(0, "#123456"), (float("nan"), "#123456"), (1, "xxx")]:
            with self.assertRaises(ValueError):
                process(self.source, self.path, h, color)

    @unittest.skipUnless(os.getenv("TEST_BAMBU") == "1", "Habilite TEST_BAMBU=1 para fatiamento local")
    def test_bambu_cli(self):
        self.run_mesh(tm.creation.box([1, 2, 3]), 30)
        exe = Path(os.environ["ProgramFiles"]) / "Bambu Studio" / "bambu-studio.exe"
        run = subprocess.run([exe, "--slice", "0", "--outputdir", self.path, self.path / "model.3mf"],
                             cwd=self.path, capture_output=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr[-500:])
        result = json.loads((self.path / "result.json").read_text(encoding="utf8"))
        self.assertEqual(result["return_code"], 0)
        self.assertTrue(result["sliced_plates"])


if __name__ == "__main__":
    unittest.main()
