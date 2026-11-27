"""Sincronización incremental V42. Carpeta fija; proteger el despliegue externamente si se requiere acceso restringido."""
import hashlib, io, json, logging, os, re, sys, tempfile, zipfile, unicodedata
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.parse import quote, urlsplit
from contextlib import contextmanager
S="ejenp_riesgos_procesos"
FOLDER="10aJxWii87Ykkaj6boPhjRFHPjPHuW-TB"
ENGINE="1a9Lt4MjswlQwlcg8ZVXD_3zOAr8Hayup"
ENGINE_SHA="ba82756bf2432be38fe18c9ff1a5c93879b93833870ec965b62b87ce0f697020"
FOLDER_URL="https://drive.google.com/drive/folders/"+FOLDER
MATRIX_URL="https://docs.google.com/spreadsheets/d/16OtDVsM80HACspi-baPUnuysdEDU1ZMF/edit"
RISK="V2_BPMN"
class Invalid(Exception): pass
class Conflict(Exception): pass
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(s):return " ".join(str(s or "").split())
def code(s):
    m=re.match(r"^(?:M\.?\s*)?(0?4(?:\.\d+)+|0?4)\b",clean(s),re.I)
    return "M"+".".join(str(int(x)) for x in m[1].split(".")) if m else None
def comparable(s):
    return clean("".join(c for c in unicodedata.normalize("NFD",clean(s).casefold()) if not unicodedata.combining(c)))
def same_origin(headers,production=None):
    # Defensa CSRF, no autenticación.
    if production is None:production=os.environ.get("VERCEL")=="1"
    host=headers.get("Host");origin=headers.get("Origin");site=headers.get("Sec-Fetch-Site")
    if not host or not origin or (site and site!="same-origin"):return False
    try:
        u=urlsplit(origin)
        return (u.scheme=="https" or (not production and u.scheme=="http")) and u.netloc.lower()==host.lower() and not (u.username or u.password or u.path or u.query or u.fragment)
    except ValueError:return False
def parse_date(s):return datetime.fromisoformat(s.replace("Z","+00:00"))
def unchanged(f,rows):
    return any(r["drive_id"]==f["id"] and r["archivo"]==f["name"] and r["tamano"]==int(f["size"]) and r["modificado"]==parse_date(f["modifiedTime"]) for r in rows)
def plan(files,rows,known_codes):
    result=[]
    for f in files:
        if unchanged(f,rows):continue
        c=code(f["name"])
        status="NUEVA_VERSION" if any(r["drive_id"]==f["id"] for r in rows) or c in known_codes else "PROCESO_NUEVO"
        result.append({"id":f["id"],"nombre":f["name"],"codigo":c,"estado":status})
    return result
def drive():
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    try:info=json.loads(os.environ["DRIVE_SERVICE_ACCOUNT_JSON"]);cred=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
    except Exception:raise Invalid("Configure la cuenta de servicio de Google Drive en Vercel.")
    return AuthorizedSession(cred)
def list_files(session):
    files=[];token=None
    while True:
        p={"q":f"'{FOLDER}' in parents and trashed = false","fields":"nextPageToken,incompleteSearch,files(id,name,size,modifiedTime,webViewLink,md5Checksum)","pageSize":1000,"supportsAllDrives":"true","includeItemsFromAllDrives":"true"}
        if token:p["pageToken"]=token
        r=session.get("https://www.googleapis.com/drive/v3/files",params=p,timeout=15);r.raise_for_status();data=r.json()
        if data.get("incompleteSearch"):raise Invalid("Drive devolvió un inventario incompleto.")
        for f in data.get("files",[]):
            if f.get("name","").lower().endswith(".bpm"):
                if not f.get("size") or not f.get("modifiedTime"):raise Invalid("Metadatos BPMN incompletos.")
                files.append(f)
        token=data.get("nextPageToken")
        if not token:return files
def download(session,id,limit):
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}",id):raise Invalid("Identificador inválido.")
    with session.get("https://www.googleapis.com/drive/v3/files/"+quote(id,safe=""),params={"alt":"media","supportsAllDrives":"true"},stream=True,timeout=25) as r:
        r.raise_for_status();buf=io.BytesIO()
        for chunk in r.iter_content(65536):
            buf.write(chunk)
            if buf.tell()>limit:raise Invalid("Archivo supera el tamaño permitido.")
        return buf.getvalue()
def adapt_engine_source(member,raw):
    # Adaptación equivalente a la del motor V42 reproducible: sólo lectores
    # Excel, sin modificar las funciones de extracción BPMN del paquete verificado.
    if not member.endswith(("generar_piloto_estricto_v37.py","generar_lote_v21.py")):return raw
    s=raw.decode("utf-8").replace("from artifact_tool import Blob, SpreadsheetFile","import openpyxl")
    s=s.replace("""    wb=SpreadsheetFile.import_xlsx(Blob.load(str(file)))
    output=[]
    for sheet_index in range(len(wb.worksheets.items)):
        sheet=wb.worksheets.get_item_at(sheet_index)
        for row in sheet.get_range('A1:D220').values:
            if len(row)>=4 and any(str(x or '').strip() for x in row):
                output.append(tuple(str(x or '') for x in row[:4]))
    return output""","""    wb=openpyxl.load_workbook(file,read_only=True,data_only=True)
    output=[]
    for sheet in wb:
        for row in sheet.iter_rows(min_row=1,max_row=220,max_col=4,values_only=True):
            if any(str(x or '').strip() for x in row):
                output.append(tuple(str(x or '') for x in row))
    wb.close()
    return output""")
    s=s.replace(""" wb=SpreadsheetFile.import_xlsx(Blob.load(str(path)))
 rows=wb.worksheets.get_item('Procesos y OEI').get_range('A1:B90').values""",""" wb=openpyxl.load_workbook(path,read_only=True,data_only=True)
 rows=list(wb['Procesos y OEI'].iter_rows(min_row=1,max_row=90,max_col=2,values_only=True))
 wb.close()""")
    if "SpreadsheetFile" in s or "artifact_tool" in s:raise Invalid("Adaptación del motor no reconocida.")
    return s.encode("utf-8")
def engine(session):
    # Se ejecuta sólo el código del paquete V40 original, fijado por SHA-256.
    root=Path(tempfile.gettempdir())/("v42_engine_openpyxl_"+ENGINE_SHA[:16])
    marker=root/".ready"
    if not marker.exists():
        raw=download(session,ENGINE,30*1024*1024)
        if sha(raw)!=ENGINE_SHA:raise Invalid("El motor V40 de Drive no coincide con el hash autorizado.")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for name,dest,prefix in [("Generador_Fichas_Laboral_V37_Pilotos_BASE.zip","base","Generador_V37/"),("Generador_Fichas_Laboral_V39_Adenda_Producto_Fin.zip","v39","Extensiones/")]:
                with zipfile.ZipFile(io.BytesIO(z.read(name))) as nested:
                    for member in nested.namelist():
                        if not member.startswith(prefix) or not member.endswith((".py",".json")):continue
                        path=Path(member)
                        if path.is_absolute() or ".." in path.parts:raise Invalid("Ruta inválida en motor.")
                        target=root/dest/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(adapt_engine_source(member,nested.read(member)))
        marker.write_text(ENGINE_SHA)
    for p in (root/"v39"/"Extensiones",root/"base"/"Generador_V37"):
        if str(p) not in sys.path:sys.path.insert(0,str(p))
    return root
def preflight_bpm(raw):
    # No ejecutar código ni resolver entidades del modelo suministrado.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[x for x in z.namelist() if x.endswith(".diag")]
        if len(names)!=1 or z.getinfo(names[0]).file_size>25*1024*1024:raise Invalid("Contenedor Bizagi ambiguo o excesivo.")
        with zipfile.ZipFile(io.BytesIO(z.read(names[0]))) as i:
            if i.getinfo("Diagram.xml").file_size>25*1024*1024:raise Invalid("XPDL excesivo.")
            xml=i.read("Diagram.xml")
            if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():raise Invalid("XPDL con entidades no permitido.")
def extract(raw,filename,root):
    from collections import OrderedDict
    import generar_piloto_fin_event_v39 as v39
    import generar_piloto_estricto_v37 as v37
    import registros_bpmn as rb
    from generar_fichas import load_xpdl,NS
    from generar_lote_v21 import get_main
    preflight_bpm(raw)
    if Path(filename).name!=filename:raise Invalid("Nombre de archivo inválido.")
    def key(s):return v37.clave_entrada(s)
    def doc_key(s):return re.sub(r"\s+emitid[oa]s?$","",v39.OLD_NORMALIZE(s)).strip()
    def groups(pairs,document,actor):
        result=OrderedDict()
        for p in pairs:
            n,a=clean(p[document]),clean(p[actor]);k=doc_key(n)
            if not k:raise Invalid("Documento vacío.")
            g=result.setdefault(k,{"documento":n,"actores":[],"pares":[],"variantes":[]})
            if n not in g["variantes"]:g["variantes"].append(n)
            if key(a) not in {key(x) for x in g["actores"]}:g["actores"].append(a)
            g["pares"].append(p)
        return list(result.values())
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/filename;path.write_bytes(raw)
        xml=load_xpdl(path);main=v39.get_main(xml);name=main.get("Name");c=code(name);fc=code(filename)
        if not c or c!=fc:raise Conflict("Código de archivo y modelo incompatible. Requiere conciliación manual.")
        model,_=v39.extraer_con_prioridad_fin(path);exception_error=None
        try:ex=v37.aplicar_prioridad_entrada(model,xml,c,root/"base"/"Generador_V37"/"excepciones_entrada_v33.json")
        except ValueError as e:exception_error=str(e);model,_=v39.extraer_con_prioridad_fin(path);ex=[]
        ins=groups(model["entradas"],"entrada","proveedor");outs=groups(model["productos"],"producto","receptor")
        pools={p.get("Id"):p for p in xml.xpath(".//x:Pool",namespaces=NS)}
        acts={a.get("Id"):a for a in main.xpath("./x:Activities/x:Activity",namespaces=NS)}
        local=set(acts)|{pid for pid,p in pools.items() if p.get("Process")==main.get("Id")}
        flows={f.get("Id"):f for f in xml.xpath(".//x:MessageFlow",namespaces=NS)}
        messages=[]
        for f in flows.values():
            a,b=f.get("Source"),f.get("Target")
            if (a in local)==(b in local):continue
            messages.append({"id":f.get("Id"),"nombre":clean(f.get("Name")),"direccion":"ENTRANTE" if b in local else "SALIENTE","source":a,"target":b})
        ing={doc_key(x["entrada"]) for x in model["entradas"]};out={doc_key(x["producto"]) for x in model["productos"]}
        for f in messages:
            label=doc_key(f["nombre"])
            if label:
                target=ing if f["direccion"]=="ENTRANTE" else out;target.add(label)
                for part in re.split(r"\s+o\s+(?=(?:Auto|Decreto|Acta|Sentencia|Mandato|Expediente|Oficio|Escrito)\b)",f["nombre"],flags=re.I):
                    if part.strip():target.add(doc_key(part))
                if f["direccion"]=="SALIENTE" and label==doc_key("Acta de audiencia con acuerdo conciliatorio"):target.add(doc_key("Acta de audiencia única con acuerdo conciliatorio"))
        for x in model["productos"]:
            if x.get("fuente_producto","").startswith("END_EVENT_NAME"):out.update(doc_key(p) for p in re.split(r"\s+o\s+",x["producto"]) if p.strip())
        proc,activities,pred,succ=rb._process_and_graph(xml,rb.XPDL_URI)
        if proc.get("Id")!=main.get("Id"):raise Conflict("Proceso principal ambiguo.")
        records=rb._xpdl_records(xml,proc,activities,pred,succ);records.sort(key=lambda x:x["orden"])
        producer_objects=defaultdict(set)
        for r in records:producer_objects[r["actividad_id"]].add(r["objeto_id"])
        final_ids={x["evento_fin_id"]:x["producto"] for x in model["productos"]};terminal={};amb=[]
        for r in records:
            a=r["actividad_id"];next_ids=succ.get(a,[]);fins=[f for f in next_ids if f in final_ids]
            if len(next_ids)==1 and len(fins)==1 and len(producer_objects[a])==1:
                terminal[r["objeto_id"]]={"evento_fin_id":fins[0],"producto_fin":final_ids[fins[0]],"transicion_ids":[t.get("Id") for t in main.xpath("./x:Transitions/x:Transition",namespaces=NS) if t.get("From")==a and t.get("To")==fins[0]]}
            elif fins:amb.append({"objeto_id":r["objeto_id"],"nombre":r["nombre"],"fines":fins,"motivo":"El productor tiene varios objetos o sucesores."})
        kept=[];excluded=[];seen=set()
        # Exclusión adicional ya aplicada al embargo: singular/plural de Oficio,
        # sólo para coincidencia completa de un mensaje externo.
        def oficio_variant(k):return re.sub(r"^oficios\b","oficio",k)
        for r in records:
            r=dict(r);r.pop("orden",None);k=doc_key(r["nombre"]);reason=None
            if k in ing:reason="ENTRADA_O_MENSAJE_INTERMEDIO_ENTRANTE"
            elif k in out:reason="PRODUCTO_O_MENSAJE_SALIENTE"
            elif any(oficio_variant(k)==oficio_variant(v) for v in ing|out):reason="MENSAJE_EXTERNO_VARIANTE_SINGULAR_PLURAL"
            elif r["objeto_id"] in terminal:reason="OBJETO_TERMINAL_POR_TRANSICION_DIRECTA";r["vinculo_terminal"]=terminal[r["objeto_id"]]
            elif k in seen:reason="DUPLICADO"
            if reason:excluded.append(dict(r,motivo=reason))
            else:kept.append(r);seen.add(k)
        objects={o.get("Id"):clean(o.get("Name")) for o in main.xpath("./x:DataObjects/x:DataObject",namespaces=NS)}
        excluded.extend({"objeto_id":oid,"nombre":n,"motivo":"SIN_ASOCIACION_DE_GENERACION_VERIFICABLE"} for oid,n in objects.items() if oid not in {r["objeto_id"] for r in records})
        for groups_,side,actor in ((ins,"Source","proveedor"),(outs,"Target","receptor")):
            for g in groups_:
                for p in g["pares"]:
                    flow=flows.get(p.get("flujo_id"));a=flow.get(side) if flow is not None else None
                    p.update(participante_id=a,participante_codigo=code(p[actor]),participante_tipo="POOL" if a in pools else ("ELEMENTO_EXTERNO" if a else None))
        roles=[{"id":x.get("Id"),"nombre":clean(x.get("Name"))} for pool in pools.values() if pool.get("Process")==main.get("Id") for x in pool.xpath(".//x:Lane",namespaces=NS) if clean(x.get("Name"))]
        obs=[]
        if exception_error:obs.append({"tipo":"EXCEPCION_HISTORICA_NO_REVALIDADA","detalle":exception_error})
        if not ins:obs.append({"tipo":"SIN_ENTRADAS_INICIALES","detalle":"No se identifican entradas conforme a V42."})
        if not outs:obs.append({"tipo":"SIN_PRODUCTO","detalle":"No se identifican productos verificables."})
        for g in outs:
            for p in g["pares"]:
                if not p.get("flujo_id"):obs.append({"tipo":"SIN_RECEPTOR","detalle":p})
        for p in model["evidencia_nombre_evento_fin"]:
            if not p["coincide_textualmente"] and doc_key(p["nombre_evento_fin"])!=doc_key(p["nombre_mensaje_original"]):obs.append({"tipo":"DIFERENCIA_FIN_MENSAJE","detalle":p})
        obs.extend({"tipo":"AMBIGUEDAD_TERMINAL","detalle":p} for p in amb)
        counts={k:len(xml.xpath(".//x:"+k,namespaces=NS)) for k in ["Pool","Lane","WorkflowProcess","Activity","StartEvent","EndEvent","IntermediateEvent","Task","SubFlow","Transition","MessageFlow","DataObject","Association","DataAssociation"]}
        return dict(codigo=c,codigo_archivo=fc,nombre_original=name,nombre=clean(re.sub(r"^\S+\s+","",name)),archivo=filename,sha256=sha(raw),bytes=len(raw),modelo_id=main.get("Id"),entradas=ins,productos=outs,registros=kept,roles=roles,exclusiones=excluded,mensajes=messages,observaciones=obs,excepciones=ex,fin_evidencia=model["evidencia_nombre_evento_fin"],conteo_xml=counts,regla="V42",nivel_derivado=str(c.count(".")).zfill(2))
@contextmanager
def database():
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(os.environ["DATABASE_IMPORT_URL"],connect_timeout=8,row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout='20s'")
            yield cur
def known(cur):
    cur.execute(f"SELECT drive_id,archivo,modificado,tamano FROM {S}.v42_fuente_bpm")
    rows=cur.fetchall();cur.execute(f"SELECT codigo_normalizado FROM {S}.proceso")
    return rows,{r["codigo_normalizado"] for r in cur.fetchall()}
def persist(cur,model,f,files,raw):
    from psycopg.types.json import Jsonb
    cur.execute("SELECT pg_advisory_xact_lock(hashtext('v42_importar_modelo'))")
    cur.execute(f"SELECT codigo,nombre FROM {S}.proceso WHERE codigo_normalizado=%s",(model["codigo"],));p=cur.fetchone()
    cur.execute(f"SELECT id,sha256 FROM {S}.v42_fuente_bpm WHERE drive_id=%s AND sha256=%s",(f["id"],model["sha256"]));same=cur.fetchone()
    if same:return {"estado":"SIN_CAMBIOS","observacion":"SHA-256 ya registrado"}
    cur.execute(f"SELECT matriz_sha256 FROM {S}.v42_ejecucion WHERE riesgos_version=%s AND matriz_sha256 IS NOT NULL ORDER BY id DESC LIMIT 1",(RISK,));ref=cur.fetchone()
    if not ref:raise Invalid("No hay matriz de equivalencias previamente verificada.")
    mh=ref["matriz_sha256"];new=p is None
    url=f.get("webViewLink") or "https://drive.google.com/file/d/"+f["id"]+"/view"
    if new:
        c="M."+model["codigo"][1:]
        cur.execute(f"INSERT INTO {S}.proceso(codigo,codigo_normalizado,nombre,especialidad,bpm_nombre,bpm_id,bpm_url) VALUES(%s,%s,%s,'LABORAL',%s,%s,%s)",(c,model["codigo"],model["nombre"],f["name"],f["id"],url))
        cur.execute(f"INSERT INTO {S}.v42_proceso_config(codigo,dueno_id,tipo_id,nivel_id,nivel_origen,estado) VALUES(%s,'ETIINLPT_ST','MISIONAL',%s,'JERARQUIA_PROVISIONAL','PENDIENTE_EXTRACCION')",(c,model["nivel_derivado"]))
        cur.execute(f"INSERT INTO {S}.v42_proceso_oei(codigo,oei_codigo) VALUES(%s,'OEI.01') ON CONFLICT DO NOTHING",(c,))
        model["observaciones"].append({"tipo":"OBJETIVO_Y_RIESGOS_PENDIENTES","detalle":"Nuevo código sin ficha histórica ni riesgos V2 verificados. No se inventan datos."})
    else:c=p["codigo"]
    meta={"id":f["id"],"title":f["name"],"size":int(f["size"]),"modified_time":f["modifiedTime"],"url":url,"carpeta_url":FOLDER_URL}
    if sum(code(x["name"])==model["codigo"] for x in files)>1:meta["bloqueo"]="MULTIPLES_FUENTES_MISMO_CODIGO"
    elif not new and comparable(p["nombre"])!=comparable(model["nombre"]):meta["bloqueo"]="IDENTIDAD_PENDIENTE_CONCILIACION"
    cur.execute(f"SELECT to_jsonb(e) AS e FROM {S}.v42_equivalencia e WHERE codigo=%s",(c,));model["equivalencias"]=[r["e"] for r in cur.fetchall()]
    if len(model["equivalencias"])!=1:model["observaciones"].append({"tipo":"EQUIVALENCIA_AMBIGUA_O_PENDIENTE","detalle":model["equivalencias"]})
    key="V42_WEB:"+sha((f["id"]+model["sha256"]).encode())
    cur.execute(f"INSERT INTO {S}.v42_ejecucion(clave,regla,carpeta_url,matriz_url,matriz_sha256,riesgos_version) VALUES(%s,'V42',%s,%s,%s,%s) ON CONFLICT DO NOTHING",(key,FOLDER_URL,MATRIX_URL,mh,RISK))
    cur.execute(f"SELECT id FROM {S}.v42_ejecucion WHERE clave=%s",(key,));eid=cur.fetchone()["id"]
    cur.execute(f"SELECT {S}.v42_importar_modelo(%s,%s,%s,'V42',%s,%s) AS id",(Jsonb(model),Jsonb(meta),eid,mh,RISK));x=cur.fetchone()["id"]
    cur.execute(f"INSERT INTO {S}.v42_archivo_bpm(fuente_id,contenido,sha256) SELECT fuente_id,%s,%s FROM {S}.v42_extraccion WHERE id=%s ON CONFLICT DO NOTHING",(raw,model["sha256"],x))
    cur.execute(f"UPDATE {S}.v42_ejecucion SET fecha_fin=now(),estado='COMPLETADO_CON_OBSERVACIONES',resumen=%s WHERE id=%s",(Jsonb({"modelos":1,"nuevo_proceso":new}),eid))
    cur.execute(f"SELECT extraccion_activa,estado FROM {S}.v42_proceso_config WHERE codigo=%s",(c,));z=cur.fetchone()
    return {"estado":"IMPORTADO_ACTIVO" if z["extraccion_activa"]==x else "CANDIDATO_PENDIENTE","codigo":model["codigo"],"extraccion":str(x),"observacion":meta.get("bloqueo") or ("Objetivo y riesgos pendientes" if new else z["estado"])}
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            if not same_origin(self.headers):return self.reply(403,{"error":"Solicitud de otro origen no permitida."})
            if not os.environ.get("DATABASE_IMPORT_URL") or not os.environ.get("DRIVE_SERVICE_ACCOUNT_JSON"):
                return self.reply(503,{"error":"Sincronización no configurada: requiere DATABASE_IMPORT_URL y DRIVE_SERVICE_ACCOUNT_JSON en Vercel."})
            if not self.headers.get("Content-Type","").startswith("application/json"):return self.reply(415,{"error":"Se requiere JSON."})
            size=int(self.headers.get("Content-Length","0"))
            if size<2 or size>8000:raise Invalid("Solicitud inválida.")
            payload=json.loads(self.rfile.read(size));action=payload.get("accion")
            if action not in ("inventario","importar"):raise Invalid("Acción inválida.")
            session=drive();files=list_files(session)
            if action=="inventario":
                with database() as cur:rows,codes=known(cur)
                changes=plan(files,rows,codes);return self.reply(200,{"total":len(files),"sin_cambios":len(files)-len(changes),"cambios":changes})
            f=next((x for x in files if x["id"]==payload.get("id")),None)
            if not f:raise Invalid("El archivo ya no pertenece a la carpeta oficial.")
            with database() as cur:rows,_=known(cur)
            if unchanged(f,rows):return self.reply(200,{"estado":"SIN_CAMBIOS"})
            raw=download(session,f["id"],20*1024*1024)
            if len(raw)!=int(f["size"]) or (f.get("md5Checksum") and hashlib.md5(raw).hexdigest()!=f["md5Checksum"]):raise Conflict("El archivo cambió durante la descarga; vuelva a consultar.")
            model=extract(raw,f["name"],engine(session))
            with database() as cur:result=persist(cur,model,f,files,raw)
            return self.reply(200,result)
        except Conflict as e:return self.reply(409,{"error":str(e)})
        except (Invalid,ValueError,zipfile.BadZipFile) as e:return self.reply(400,{"error":str(e) if isinstance(e,Invalid) else "Modelo o solicitud no válidos."})
        except Exception as e:
            logging.error("Sync V42: %s",type(e).__name__)
            return self.reply(502,{"error":"No se pudo sincronizar. Revise permisos de Drive, rol importador y fuentes."})
    def reply(self,status,data):
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","private, no-store");self.end_headers();self.wfile.write(json.dumps(data,ensure_ascii=False).encode())
