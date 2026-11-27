import importlib.util
import io
import unittest
import zipfile
from pathlib import Path
from docx import Document
from docx.shared import Cm
spec=importlib.util.spec_from_file_location("ficha",Path(__file__).resolve().parents[1]/"api"/"ficha.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class TestFicha(unittest.TestCase):
    def test_group(self):
        a=[{"nombre":"A","proveedores":[{"nombre":"P"},{"nombre":"Q"}]},{"nombre":"B","proveedores":[{"nombre":"Q"},{"nombre":"P"}]},{"nombre":"C","proveedores":[{"nombre":"P"}]}]
        g=m.groups(a,"proveedores");self.assertEqual(len(g),2);self.assertEqual(g[0]["documentos"],["A","B"])
    def test_actor_title(self):
        self.assertEqual(m.actor_title("CALIFICACIÓN DE DEMANDA DE LA ESPECIALIDAD LABORAL EN JUZGADO"),"Calificación de Demanda de la Especialidad Laboral en Juzgado")
        self.assertEqual(m.actor_text({"codigo":"M.4.6.2.1","nombre":"NOTIFICACIÓN ELECTRÓNICA Y/O FÍSICA EN EL EJE"}),"M.4.6.2.1 Notificación Electrónica y/o Física en el EJE")
        self.assertEqual(m.actor_text({"codigo":"M4.1.1","nombre":"M4.1.1 RECEPCIÓN DEL EXPEDIENTE"}),"M4.1.1 Recepción del Expediente")
        self.assertEqual(m.actor_title("PODER JUDICIAL DEL PERÚ (PJ)"),"Poder Judicial del Perú (PJ)")
        self.assertEqual(m.groups([{"nombre":"AUTO EMITIDO","receptores":[{"nombre":"SALA SUPERIOR"}]}],"receptores")[0],{"documentos":["AUTO EMITIDO"],"actores":["Sala Superior"]})
    def test_full_process_names(self):
        catalog={"M4.6.2.1":["M4.6.2.1 NOTIFICACIÓN ELECTRÓNICA DE RESOLUCIÓN EN LA ESPECIALIDAD LABORAL EN JUZGADO Y SALA SUPERIOR.bpm"],"M4.2.6.4":["REALIZACIÓN DE AUDIENCIA DE VISTA DE ANULACIÓN DE LAUDOS ARBITRALES DE LA ESPECIALIDAD LABORAL"]}
        d={"entradas":[{"nombre":"Expediente","proveedores":[{"codigo":"M4.6.2.1","nombre":"M.4.6.2.1 NOTIFICACIÓN ELECTRÓNICA DE RESOLUCIÓN EN LA ESP. LABORAL EN JUZG. Y S.SUPERIOR"},{"codigo":"M4.6.2.1","nombre":"M4.6.2.1 NOTIFICACIÓN ELECTRÓNICA DE RESOLUCIÓN EN LA ESPECIALIDAD LABORAL EN JUZGADO Y SALA SUPERIOR"}]}],"productos":[{"nombre":"Auto","receptores":[{"codigo":"M4.2.6.4","nombre":"M4.2.6.4 REALIZACIÓN DE AUD. DE ACT. PROBATORIA DE ANUL. DE LAUDOS ARB. DE LA ESP. LABORAL"}]}]}
        m.resolve_actor_names(d,catalog)
        self.assertEqual(m.groups(d["entradas"],"proveedores")[0]["actores"],["M4.6.2.1 Notificación Electrónica de Resolución en la Especialidad Laboral en Juzgado y Sala Superior"])
        self.assertEqual(m.groups(d["productos"],"receptores")[0]["actores"],["M4.2.6.4 Realización de Audiencia de Actuación Probatoria de Anulación de Laudos Arbitrales de la Especialidad Laboral"])
        self.assertEqual(m.complete_name("REALIZACIÓN DE AUDIENCIA ÚNICA EN EL PROCESO ÚNICO DE EJECUCIÓN DE LA ESPECIALIDAD LABOR",[]),"REALIZACIÓN DE AUDIENCIA ÚNICA EN EL PROCESO ÚNICO DE EJECUCIÓN DE LA ESPECIALIDAD LABORAL")
        self.assertEqual(m.expand_process_name("RECEPC. Y DISTRIB.DE EXPEDIENTE JUDICIAL DE LA ESPEC LABORAL EN JUZGADO Y SALA SUPER."),"RECEPCIÓN Y DISTRIBUCIÓN DE EXPEDIENTE JUDICIAL DE LA ESPECIALIDAD LABORAL EN JUZGADO Y SALA SUPERIOR")
    def test_code(self):
        self.assertEqual(m.code("M.04.02.01.01"),"M4.2.1.1")
        with self.assertRaises(m.Blocked):m.code("../")
    def test_matrix_independent_cells(self):
        doc=Document();table=doc.add_table(rows=2,cols=4);table.style="Table Grid"
        ins=[{"documentos":["Entrada A"],"actores":["Proveedor 1","Proveedor 2","Proveedor 3"]},{"documentos":["Entrada B"],"actores":["Proveedor 4"]}]
        outs=[{"documentos":["Producto 1","Producto 2"],"actores":["Receptor 1","Receptor 2"]}]
        qa=m.write_matrix(table,ins,outs)
        self.assertEqual(qa["filas"],4)
        stream=io.BytesIO();doc.save(stream);result=Document(io.BytesIO(stream.getvalue())).tables[0]
        m.verify_matrix(result,ins,outs)
        self.assertEqual(result.cell(1,1).text,"Entrada A")
        self.assertEqual(result.cell(3,1).text,"Entrada A")
        self.assertEqual(result.cell(2,2).text,"- Producto 1\n- Producto 2")
        self.assertEqual(result.cell(3,3).text,"")
        self.assertEqual(qa["proveedores_celdas"],4)
        self.assertEqual(qa["receptores_celdas"],2)
    def test_matrix_empty_side_and_missing_actor(self):
        for ins,outs in [([], [{"documentos":["Producto"],"actores":["R1","R2"]}]),([{"documentos":["Entrada"],"actores":[]}],[]),([],[])]:
            table=Document().add_table(rows=2,cols=4)
            m.write_matrix(table,ins,outs);m.verify_matrix(table,ins,outs)
    def test_generation(self):
        xml=b'<Package Id="model"><WorkflowProcess Id="proc"><Activities><Activity Id="a" Name="Actividad"><NodeGraphicsInfos><NodeGraphicsInfo Width="100" Height="60"><Coordinates XCoordinate="30" YCoordinate="30"/></NodeGraphicsInfo></NodeGraphicsInfos></Activity></Activities></WorkflowProcess></Package>'
        inner=io.BytesIO()
        with zipfile.ZipFile(inner,"w") as z:z.writestr("Diagram.xml",xml)
        outer=io.BytesIO()
        with zipfile.ZipFile(outer,"w") as z:z.writestr("model.diag",inner.getvalue())
        bpm=outer.getvalue()
        doc=Document();s=doc.sections[0];s.page_width=Cm(29.7);s.page_height=Cm(21)
        s.header.add_table(rows=2,cols=5,width=Cm(27))
        for rows,cols in [(3,4),(2,4),(2,1),(2,2),(3,3)]:doc.add_table(rows=rows,cols=cols)
        doc.add_paragraph()
        tpl=io.BytesIO();doc.save(tpl)
        d={"codigo":"M4.2.1.1","nombre":"PROCESO DE PRUEBA","dueno":m.OWNER,"nivel":"03","tipo":"Misional","objetivo":"Verificar proceso.","objetivo_fuente":{"archivo_fuente":"fuente"},"oei":[{"codigo":"OEI.01","descripcion":m.OEI.split(": ",1)[1]}],"entradas":[{"nombre":"Entrada","proveedores":[{"nombre":"Proveedor"}]}],"productos":[{"nombre":"Producto","receptores":[{"nombre":"Receptor"}]}],"registros":[{"nombre_original":"Registro","objeto_id":"r","actividad_id":"a","evidencia":{"evidencia":True}}],"riesgos":[{"tipo":"DESEMPENO","numero":1,"enunciado":"Texto literal (art. 1)."}],"fuente":{"sha256":m.sha(bpm),"modelo_id":"model"},"modo":"fuente"}
        word,png,svg,trace=m.generate(d,bpm,tpl.getvalue(),{})
        self.assertEqual(Document(io.BytesIO(word)).tables[3].cell(0,1).text.splitlines()[1],"1. Texto literal (art. 1).")
        generated=Document(io.BytesIO(word))
        self.assertEqual(generated.tables[4].cell(2,0).text,m.SIGNATORY)
        self.assertEqual(generated.tables[4].cell(2,2).text,m.SIGNATORY)
        self.assertTrue(all(not c.text for c in generated.tables[4].rows[1].cells))
        self.assertTrue(trace["borrador"]) # Falta tipología de integridad.
        self.assertTrue(png.startswith(b"\x89PNG"));self.assertIn(b"Actividad",svg);self.assertEqual(trace["qa"]["registros"],1)
        with self.assertRaises(m.Blocked):m.diagram(bpm,"x","model")
        d.update(extraccion_id=None,fuente=None,cantidad_fuentes=2,objetivo=None,objetivo_fuente={},entradas=[],productos=[],registros=[],riesgos=[])
        word,png,svg,trace=m.generate(d,None,tpl.getvalue(),{})
        check=Document(io.BytesIO(word))
        self.assertTrue(trace["borrador"]);self.assertIsNone(png);self.assertIsNone(svg)
        self.assertIn(m.PENDING,check.tables[2].cell(1,0).text)
        self.assertIn(m.PENDING,check.tables[0].cell(1,1).text)
        self.assertIn("BPMN / identidad",[x["campo"] for x in trace["pendientes"]])
        self.assertIn("Riesgos de desempeño",[x["campo"] for x in trace["pendientes"]])
        self.assertTrue(any("INFORMACIÓN PENDIENTE" in p.text for p in check.paragraphs))
        self.assertEqual(check.tables[4].cell(2,0).text,m.SIGNATORY)
