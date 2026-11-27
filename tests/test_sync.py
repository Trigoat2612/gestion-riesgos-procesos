import importlib.util
import unittest
from pathlib import Path
from datetime import datetime,timezone
spec=importlib.util.spec_from_file_location("sincronizar",Path(__file__).resolve().parents[1]/"api"/"sincronizar.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class SyncTests(unittest.TestCase):
    def test_code(self):
        self.assertEqual(m.code("M.04.03.02.02 ejemplo.bpm"),"M4.3.2.2")
        self.assertEqual(m.code("M4.3.2.2 ejemplo.bpm"),"M4.3.2.2")
    def test_plan(self):
        a={"id":"A","name":"M4.1.1 ejemplo.bpm","size":"20","modifiedTime":"2026-11-27T00:00:00Z"}
        r={"drive_id":"A","archivo":a["name"],"tamano":20,"modificado":datetime(2026,11,27,tzinfo=timezone.utc)}
        b=dict(a,id="B",name="M4.9.1 nuevo.bpm")
        c=dict(a,modifiedTime="2026-11-27T01:00:00Z")
        self.assertEqual(m.plan([a],[r],{"M4.1.1"}),[])
        self.assertEqual(m.plan([b,c],[r],{"M4.1.1"}),[{"id":"B","nombre":b["name"],"codigo":"M4.9.1","estado":"PROCESO_NUEVO"},{"id":"A","nombre":c["name"],"codigo":"M4.1.1","estado":"NUEVA_VERSION"}])
    def test_engine_adapter(self):
        self.assertEqual(m.adapt_engine_source("Generador_V37/generar_lote_v21.py",b"from artifact_tool import Blob, SpreadsheetFile"),b"import openpyxl")
        self.assertEqual(m.adapt_engine_source("Extensiones/extraer.py",b"code"),b"code")
    def test_origin_without_password(self):
        self.assertTrue(m.same_origin({"Host":"app.vercel.app","Origin":"https://app.vercel.app","Sec-Fetch-Site":"same-origin"},True))
        self.assertFalse(m.same_origin({"Host":"app.vercel.app","Origin":"https://otro.example"},True))
        self.assertFalse(m.same_origin({"Host":"app.vercel.app"},True))
        self.assertFalse(m.same_origin({"Host":"app.vercel.app","Origin":"http://app.vercel.app"},True))
        self.assertTrue(m.same_origin({"Host":"localhost:3000","Origin":"http://localhost:3000"},False))
