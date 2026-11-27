"""Adaptador web V42: composición desde la extracción persistida, no reextracción."""
import hashlib
import io
import json
import logging
import math
import os
import re
import textwrap
import unicodedata
import zipfile
from copy import deepcopy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

S = "ejenp_riesgos_procesos"
OWNER = "Secretario Técnico del Equipo Técnico Institucional de Implementación de la Nueva Ley Procesal del Trabajo"
SIGNATORY = "Secretario Técnico del Equipo Institucional de Implementación de la Nueva Ley Procesal del Trabajo"
PENDING = "PENDIENTE DE COMPLETAR"
OEI = "OEI.01: Fortalecer la celeridad de la administración de justicia del Poder Judicial en beneficio de la sociedad"
RISK_VERSION = "V2_BPMN"
class Blocked(Exception): pass

def sha(data): return hashlib.sha256(data).hexdigest()
def clean(value): return " ".join(str(value or "").split())
def norm(value):
    return re.sub(r"\s+emitid[oa]s?$", "", clean(value).casefold()).strip()
def code(value):
    m = re.fullmatch(r"M?\.?0*4(?:\.\d+)+", str(value or ""), re.I)
    if not m: raise Blocked("Código de proceso no válido.")
    return "M4" + "".join("." + str(int(x)) for x in m.group().replace("M","").replace("m","").strip(".").split(".")[1:])
# Formato de presentación V42: sólo columnas de proveedor y receptor.
ACTOR_LOWER = frozenset("el la los las un una unos unas al del de a ante bajo con contra desde durante en entre hacia hasta mediante para por según sin sobre tras versus vía y e o u ni que".split())
ACTOR_ACRONYMS = frozenset("PJ EJE SIJ SINOE SINOJ SINOTEL SERNOT SINAREJ SUNAT SUNARP RENIEC CONADIS ASBANC NLPT CPC OEI GTI GSJ MCL MP FN TC DNI RUC PDF BPMN XPDL ETIINLPT PEJENP EJE-NP CSJ SIE SIGA REMAJU REDAM REDJUM REPEJ RUVA SERJUS CEJ MPE".split())
def actor_title(value):
    def word(match):
        w = match.group()
        if re.fullmatch(r"[A-Za-z]*\d[\w.]*", w) or re.fullmatch(r"[A-Z]\.", w):
            return w
        if w.casefold() in ACTOR_LOWER:
            return w.lower()
        if w.upper() in ACTOR_ACRONYMS:
            return w.upper()
        return w[:1].upper() + w[1:].lower()
    return re.sub(r"M\.?\d+(?:\.\d+)*|PO(?:\.\d+)+|[^\W\d_]+(?:\d[\w.]*)?|\d+(?:\.\d+)*", word, str(value), flags=re.UNICODE | re.IGNORECASE)
PROCESS_PREFIX = re.compile(r"^(M\.?0*4(?:\.\d+)+)(?=\s|$)\s*", re.I)
# Expansiones documentadas en las denominaciones del BPMN, archivo y matriz M4.
# No asignan equivalencias ni sustituyen una finalidad por otra.
PROCESS_ABBREVIATIONS = (
    (r"\bS\.\s*SUPE(?:RIOR)?\.?(?=\s|$)", "SALA SUPERIOR"),
    (r"\bSALA\s+SUPER\.?(?=\s|$)", "SALA SUPERIOR"),
    (r"\bSALA\s+S$", "SALA SUPERIOR"),
    (r"\bY\s+SS$", "Y SALA SUPERIOR"),
    (r"\bESP(?:EC)?\.?\s*(?=LAB(?:ORAL)?\b)", "ESPECIALIDAD "),
    (r"\bLAB\.?(?=\s|$)", "LABORAL"),
    (r"\bESPECIALIDAD\s+LABOR$", "ESPECIALIDAD LABORAL"),
    (r"\bJUZG?\.?(?=\s|$)", "JUZGADO"),
    (r"\bRECEPC\.(?=\s|$)", "RECEPCIÓN"),
    (r"\bDISTR(?:I|IB)?\.\s*", "DISTRIBUCIÓN "),
    (r"\bAUD\.\s*", "AUDIENCIA "),
    (r"\bACT\.\s*(?=PROBATORIA\b)", "ACTUACIÓN "),
    (r"\bANUL\.\s*", "ANULACIÓN "),
    (r"\bARB\.\s*", "ARBITRALES "),
    (r"\bLABRORAL\b", "LABORAL"),
    (r"\bLETRADADO\b", "LETRADO"),
)
def expand_process_name(value):
    name=clean(value)
    for pattern,full in PROCESS_ABBREVIATIONS:
        name=re.sub(pattern,full,name,flags=re.I)
    return clean(name)
def process_key(value):
    m=PROCESS_PREFIX.match(clean(value))
    if m: return code(m.group(1))
    try:return code(value)
    except Blocked:return None
def without_process_code(value):
    return PROCESS_PREFIX.sub("",clean(value),count=1)
def comparable_name(value):
    s=unicodedata.normalize("NFD",expand_process_name(without_process_code(value)).casefold())
    return clean("".join(ch for ch in s if not unicodedata.combining(ch)))
def complete_name(value,candidates):
    original=without_process_code(value)
    expanded=expand_process_name(original)
    # Coincidencia del contenido expandido, no sólo del código. Un código
    # reutilizado no autoriza cambiar el alcance del participante.
    for candidate in candidates:
        candidate=without_process_code(re.sub(r"\.bpm$","",clean(candidate),flags=re.I))
        if candidate and comparable_name(candidate)==comparable_name(expanded):
            return expand_process_name(candidate)
    return expanded
def resolve_actor_names(d,catalog):
    changes=[]
    for rows,key in ((d["entradas"],"proveedores"),(d["productos"],"receptores")):
        for r in rows:
            for p in r.get(key,[]):
                original=clean(p.get("nombre"))
                declared=process_key(p.get("codigo"))
                embedded=process_key(PROCESS_PREFIX.match(original).group(1)) if PROCESS_PREFIX.match(original) else None
                if declared and embedded and declared!=embedded:
                    changes.append({"columna":key,"original":original,"estado":"CODIGO_CONTRADICTORIO"})
                    continue
                c=declared or embedded
                if not c:continue
                name=complete_name(original,catalog.get(c,[]))
                if not name:
                    changes.append({"columna":key,"original":original,"codigo":c,"estado":"NOMBRE_PENDIENTE"})
                    continue
                p["nombre_presentacion"]=name
                p["codigo_presentacion"]=c
                changes.append({"columna":key,"original":original,"codigo":c,"nombre_presentacion":name,"estado":"COINCIDENCIA_DOCUMENTAL" if any(comparable_name(re.sub(r"\.bpm$","",clean(v),flags=re.I))==comparable_name(name) for v in catalog.get(c,[])) else "EXPANSION_TEXTUAL_SIN_REASIGNAR_IDENTIDAD"})
    d["normalizacion_nombres_procesos"]=changes

def actor_text(p):
    if p.get("nombre_presentacion") and p.get("codigo_presentacion"):
        return p["codigo_presentacion"]+" "+actor_title(p["nombre_presentacion"])
    name, c = clean(p.get("nombre")), clean(p.get("codigo"))
    # El código y la identidad de agrupación se mantienen independientes del estilo.
    if c and name.casefold().startswith(c.casefold()):
        return c + actor_title(name[len(c):])
    return (c+" " if c else "") + actor_title(name)
def groups(rows, key):
    # V42: identidad documental y agrupación sólo por conjunto COMPLETO de actores.
    docs = {}
    for r in rows:
        n = clean(r.get("nombre"))
        if not n: raise Blocked("Entrada o producto sin denominación.")
        g = docs.setdefault(norm(n), {"documento": n, "actores": {}})
        for p in r.get(key, []):
            a = actor_text(p)
            if a:
                original, c = clean(p.get("nombre")), clean(p.get("codigo"))
                identity = original if not c or original.casefold().startswith(c.casefold()) else c+" "+original
                g["actores"].setdefault((p.get("codigo_presentacion","")+" "+comparable_name(p["nombre_presentacion"])).strip() if p.get("nombre_presentacion") else identity.casefold(), a)
    blocks = {}
    for g in docs.values():
        signature = tuple(sorted(g["actores"]))
        b = blocks.setdefault(signature, {"documentos": [], "actores": list(g["actores"].values())})
        b["documentos"].append(g["documento"])
    return list(blocks.values())

def celltext(cell, lines, center=False):
    cell.text = ""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for i, line in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        pf=p.paragraph_format
        pf.space_before=Pt(0); pf.space_after=Pt(0); pf.line_spacing=1
        pf.keep_with_next=False; pf.keep_together=False
        run=p.add_run(str(line)); run.font.name="Arial"; run.font.size=Pt(11)
        run.bold=False; run.italic=False

def matrix_plan(blocks):
    # Una fila física por actor; sin actor se reserva una única fila vacía.
    plan=[]; offset=0
    for block in blocks:
        actors=block["actores"] or [""]
        documents=block["documentos"]
        span=len(actors)
        plan.append({"inicio":offset,"fin":offset+span-1,"actores":actors,"documentos":documents})
        offset+=span
    return plan,offset

def border_cell(tc,edge,value):
    pr=tc.get_or_add_tcPr()
    borders=pr.find(qn("w:tcBorders"))
    if borders is None:
        borders=OxmlElement("w:tcBorders");pr.append(borders)
    el=borders.find(qn("w:"+edge))
    if el is None:
        el=OxmlElement("w:"+edge);borders.append(el)
    el.set(qn("w:val"),value)
    if value=="single":
        el.set(qn("w:sz"),"4");el.set(qn("w:color"),"auto")

def write_matrix(matrix,ins,outs):
    left,nl=matrix_plan(ins);right,nr=matrix_plan(outs)
    n=max(1,nl,nr)
    prototype=deepcopy(matrix.rows[1]._tr)
    for tr in list(matrix._tbl.tr_lst)[1:]:matrix._tbl.remove(tr)
    h=matrix.rows[0]._tr.get_or_add_trPr()
    if h.find(qn("w:tblHeader")) is None:h.append(OxmlElement("w:tblHeader"))
    for _ in range(n):
        matrix._tbl.append(deepcopy(prototype));row=matrix.rows[-1]
        pr=row._tr.get_or_add_trPr()
        for child in list(pr):
            if child.tag in (qn("w:trHeight"),qn("w:tblHeader"),qn("w:cantSplit")):pr.remove(child)
        pr.append(OxmlElement("w:cantSplit"))
        for cell in row.cells:
            celltext(cell,[])
            for edge in ("top","bottom"):border_cell(cell._tc,edge,"single")
    for blocks,count,actor_col,doc_col in ((left,nl,0,1),(right,nr,3,2)):
        for b in blocks:
            start,end=b["inicio"]+1,b["fin"]+1
            for row,actor in enumerate(b["actores"],start):
                celltext(matrix.cell(row,actor_col),[actor] if actor else [])
            dest=matrix.cell(start,doc_col)
            if end>start:dest=dest.merge(matrix.cell(end,doc_col))
            names=b["documentos"]
            celltext(dest,["- "+x for x in names] if len(names)>1 else names)
            for row in range(start,end+1):
                tc=matrix.rows[row]._tr.tc_lst[doc_col]
                border_cell(tc,"top","single" if row==start else "nil")
                border_cell(tc,"bottom","single" if row==end else "nil")
        if count<n:
            for col in (actor_col,doc_col):
                start=count+1
                dest=matrix.cell(start,col)
                if n>start:dest=dest.merge(matrix.cell(n,col))
                celltext(dest,[])
                for row in range(start,n+1):
                    tc=matrix.rows[row]._tr.tc_lst[col]
                    border_cell(tc,"top","single" if row==start else "nil")
                    border_cell(tc,"bottom","single" if row==n else "nil")
    return {"filas":n,"proveedores_celdas":sum(len(b["actores"] or []) for b in ins),"receptores_celdas":sum(len(b["actores"] or []) for b in outs),"bloques_entrada":len(ins),"bloques_producto":len(outs)}

def verify_matrix(matrix,ins,outs):
    # Leer XML físico, no row.cells (que devuelve el ancla de una combinación).
    left,nl=matrix_plan(ins);right,nr=matrix_plan(outs);n=max(1,nl,nr)
    rows=matrix._tbl.tr_lst
    if len(rows)!=n+1 or any(len(r.tc_lst)!=4 for r in rows):
        raise Blocked("Matriz: número de filas o columnas no conforme.")
    def content(tc):
        return ["".join(p.xpath(".//w:t/text()")) for p in tc.xpath("./w:p") if p.xpath(".//w:t")]
    def mergeval(tc):
        m=tc.tcPr.find(qn("w:vMerge"))
        return None if m is None else m.get(qn("w:val"),"continue")
    def border(tc,edge):
        el=tc.tcPr.find(qn("w:tcBorders"))
        e=None if el is None else el.find(qn("w:"+edge))
        return None if e is None else e.get(qn("w:val"))
    for blocks,count,ac,dc in ((left,nl,0,1),(right,nr,3,2)):
        for b in blocks:
            start,end=b["inicio"]+1,b["fin"]+1
            names=b["documentos"];expected=["- "+x for x in names] if len(names)>1 else names
            for i,actor in enumerate(b["actores"],start):
                actor_tc,doc_tc=rows[i].tc_lst[ac],rows[i].tc_lst[dc]
                if content(actor_tc)!=([actor] if actor else []) or mergeval(actor_tc) is not None or any(border(actor_tc,e)!="single" for e in ("top","bottom")):
                    raise Blocked("Matriz: proveedor/receptor sin celda individual.")
                if content(doc_tc)!=(expected if i==start else []):
                    raise Blocked("Matriz: documento duplicado o perdido.")
                expected_merge=None if start==end else ("restart" if i==start else "continue")
                if mergeval(doc_tc)!=expected_merge or border(doc_tc,"top")!=("single" if i==start else "nil") or border(doc_tc,"bottom")!=("single" if i==end else "nil"):
                    raise Blocked("Matriz: combinación vertical o borde no conforme.")
        for i in range(count+1,n+1):
            for col in (ac,dc):
                tc=rows[i].tc_lst[col]
                expected_merge=None if count+1==n else ("restart" if i==count+1 else "continue")
                if content(tc) or mergeval(tc)!=expected_merge:raise Blocked("Matriz: relleno de mitad independiente no conforme.")
                if border(tc,"top")!=("single" if i==count+1 else "nil") or border(tc,"bottom")!=("single" if i==n else "nil"):raise Blocked("Matriz: borde de relleno no conforme.")
    if matrix._tbl.xpath(".//w:tc/w:tbl"):raise Blocked("Matriz: tabla anidada.")

def strip_breaks(doc):
    # La plantilla contiene separadores de ejemplo: sustituir por saltos controlados.
    for p in list(doc.element.body):
        if p.tag == qn("w:p"):
            for br in p.xpath(".//w:br"):
                if br.get(qn("w:type")) == "page": br.getparent().remove(br)

def page_before(table):
    p=OxmlElement("w:p"); pp=OxmlElement("w:pPr"); b=OxmlElement("w:pageBreakBefore")
    pp.append(b); sp=OxmlElement("w:spacing"); sp.set(qn("w:before"),"0"); sp.set(qn("w:after"),"0"); pp.append(sp); p.append(pp)
    # párrafo mínimo para no consumir espacio del diagrama.
    rp=OxmlElement("w:rPr"); sz=OxmlElement("w:sz"); sz.set(qn("w:val"),"2"); rp.append(sz); pp.append(rp)
    table._tbl.addprevious(p)

def local(el): return el.tag.rsplit("}",1)[-1]
def descendants(el, tag): return [x for x in el.iter() if local(x)==tag]
def first(el, tag): return next(iter(descendants(el,tag)),None)
def direct(el,tag): return [x for x in el if local(x)==tag]
def num(el,k,default=0):
    try: v=float(el.get(k,default)); return v if math.isfinite(v) else default
    except (TypeError,ValueError): return default
def graphic(el,tag):
    # No tomar la geometría de un carril como si perteneciera al pool.
    wrapper=next(iter(direct(el,tag+"s")),None)
    return next(iter(wrapper),None) if wrapper is not None else None
def coords(g):
    return [(num(p,"XCoordinate"),num(p,"YCoordinate")) for p in direct(g,"Coordinates")]
def shape(el):
    g=graphic(el,"NodeGraphicsInfo")
    if g is None or not coords(g): return None
    x,y=coords(g)[0]; w,h=num(g,"Width",120),num(g,"Height",70)
    if w<=0 or h<=0: return None
    return g,(x,y,w,h)
def diagram(bpm, expected_hash, model_id):
    if sha(bpm)!=expected_hash: raise Blocked("SHA-256 del BPMN no coincide.")
    with zipfile.ZipFile(io.BytesIO(bpm)) as outer:
        ds=[n for n in outer.namelist() if n.lower().endswith(".diag")]
        if len(ds)!=1: raise Blocked("Contenedor Bizagi ambiguo.")
        with zipfile.ZipFile(io.BytesIO(outer.read(ds[0]))) as inner:
            names=[n for n in inner.namelist() if n.rsplit("/",1)[-1]=="Diagram.xml"]
            if len(names)!=1: raise Blocked("Diagram.xml ausente o ambiguo.")
            raw=inner.read(names[0])
    if len(raw)>25000000 or b"<!DOCTYPE" in raw.upper(): raise Blocked("XPDL no admitido.")
    root=ET.fromstring(raw)
    ids={e.get("Id") for e in root.iter() if e.get("Id")}
    if model_id not in ids and model_id!=root.get("Id"): raise Blocked("Identificador del modelo no coincide.")
    nodes=[]; edges=[]; warnings=[]
    shape_types={"Pool","Lane","Activity","DataObject","Artifact"}
    edge_types={"Transition","MessageFlow","Association"}
    pools={el.get("Id"):shape(el) for el in root.iter() if local(el)=="Pool"}
    for el in root.iter():
        typ=local(el)
        if typ in shape_types:
            if typ=="Pool" and el.get("BoundaryVisible")=="false": continue
            sh=shape(el)
            if sh:
                g,(x,y,w,h)=sh
                if typ=="Lane":
                    parent=pools.get(el.get("ParentPool"))
                    if parent:
                        _,(px,py,_,_)=parent
                        x+=px; y+=py
                nodes.append((el,typ,g,(x,y,w,h)))
        elif typ in edge_types:
            g=graphic(el,"ConnectorGraphicsInfo")
            if g is not None and len(coords(g))>=2: edges.append((el,typ,g,coords(g)))
            else: warnings.append({"id":el.get("Id"),"tipo":typ,"motivo":"Sin geometría de conector"})
    if not any(t=="Activity" for _,t,_,_ in nodes): raise Blocked("Modelo sin geometría de actividades.")
    bounds=[]
    for el,t,g,(x,y,w,h) in nodes:
        bounds.extend([(x,y),(x+w,y+h)])
        if t not in ("Lane","Pool") and g.get("TextX") is not None and g.get("TextY") is not None:
            tx,ty=num(g,"TextX"),num(g,"TextY"); bounds.extend([(tx,ty),(tx+num(g,"TextWidth",150),ty+num(g,"TextHeight",80))])
    for _,_,g,p in edges:
        bounds.extend(p)
        if g.get("TextX") is not None and g.get("TextY") is not None:
            tx,ty=num(g,"TextX"),num(g,"TextY"); bounds.extend([(tx,ty),(tx+num(g,"TextWidth",150),ty+num(g,"TextHeight",40))])
    left=min(x for x,y in bounds)-45; top=min(y for x,y in bounds)-45
    width=max(x for x,y in bounds)-left+45; height=max(y for x,y in bounds)-top+45
    if min(width,height)<=0 or max(width,height)>100000: raise Blocked("Dimensiones XPDL inválidas.")
    scale=min(2.0,6200/max(width,height)); iw=max(1,round(width*scale)); ih=max(1,round(height*scale))
    img=Image.new("RGB",(iw,ih),"white"); draw=ImageDraw.Draw(img)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left} {top} {width} {height}" width="{width}" height="{height}"><rect x="{left}" y="{top}" width="{width}" height="{height}" fill="white"/>']
    def pt(x,y):return ((x-left)*scale,(y-top)*scale)
    def box(x,y,w,h):return (*pt(x,y),*pt(x+w,y+h))
    def rect(x,y,w,h,fill,stroke="#78909c",radius=0):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        draw.rounded_rectangle(box(x,y,w,h),radius=max(0,round(radius*scale)),fill=fill,outline=stroke,width=max(1,round(1.5*scale)))
    def line(points,color="#607d8b",dashed=False,arrow=False):
        svg.append('<polyline points="'+" ".join(f"{x},{y}" for x,y in points)+f'" fill="none" stroke="{color}" stroke-width="1.8"'+(' stroke-dasharray="8 5"' if dashed else '')+'/>')
        # Dibujar segmentos discontinuos también en la imagen raster.
        for a,b in zip(points,points[1:]):
            if dashed:
                dx,dy=b[0]-a[0],b[1]-a[1]; leng=math.hypot(dx,dy)
                for k in range(0,int(leng),13):
                    if leng: draw.line([pt(a[0]+dx*k/leng,a[1]+dy*k/leng),pt(a[0]+dx*min(k+8,leng)/leng,a[1]+dy*min(k+8,leng)/leng)],fill=color,width=max(1,round(1.8*scale)))
            else: draw.line([pt(*a),pt(*b)],fill=color,width=max(1,round(1.8*scale)))
        if arrow and len(points)>1:
            a,b=points[-2:]; ang=math.atan2(b[1]-a[1],b[0]-a[0]); ar=[b,(b[0]-10*math.cos(ang-.45),b[1]-10*math.sin(ang-.45)),(b[0]-10*math.cos(ang+.45),b[1]-10*math.sin(ang+.45))]
            polygon(ar,color,color)
    def polygon(points,fill,stroke):
        svg.append('<polygon points="'+" ".join(f"{x},{y}" for x,y in points)+f'" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        draw.polygon([pt(*p) for p in points],fill=fill,outline=stroke)
    def text(name,x,y,w,h,size=13):
        name=clean(name)
        if not name:return
        chars=max(7,int(w/(size*.51))); lines=textwrap.wrap(name,width=chars,break_long_words=True,break_on_hyphens=False) or [name]
        # No truncar etiquetas. Dejar el SVG ampliable y preservar denominaciones.
        sy=y+max(size,(h-len(lines)*size*1.15)/2+size)
        font=ImageFont.load_default(size=max(8,round(size*scale)))
        for k,l in enumerate(lines):
            yy=sy+k*size*1.15
            svg.append(f'<text x="{x+w/2}" y="{yy}" font-family="Arial,sans-serif" font-size="{size}" text-anchor="middle" fill="#263238">{escape(l)}</text>')
            draw.text(pt(x+w/2,yy-size*.8),l,font=font,fill="#263238",anchor="mt")
    # Primero participantes y carriles, después conectores y nodos.
    for e,t,g,(x,y,w,h) in nodes:
        if t in ("Pool","Lane"):
            rect(x,y,w,h,"#f5f8fb" if t=="Pool" else "#fafdff","#8ca2b4")
            if t=="Pool" and not descendants(e,"Lane"):
                text(e.get("Name"),x+4,y+4,w-8,h-8,13)
            elif t=="Pool":
                text(e.get("Name"),x+4,y+4,w-8,32,14)
            else:
                text(e.get("Name"),x+5,y+4,min(150,w-10),max(30,min(h-8,160)),12)
    for e,t,g,p in edges: line(p,"#438b9b" if t=="MessageFlow" else "#657785",t!="Transition",t!="Association")
    for e,t,g,(x,y,w,h) in nodes:
        if t in ("Pool","Lane"):continue
        cx,cy=x+w/2,y+h/2; typ=""
        if t=="Activity":
            if first(e,"StartEvent") is not None: typ="start"
            elif first(e,"EndEvent") is not None: typ="end"
            elif first(e,"IntermediateEvent") is not None: typ="intermediate"
            elif first(e,"Route") is not None: typ="gateway"
        if typ in ("start","end","intermediate"):
            col={"start":"#31834a","end":"#ad3030","intermediate":"#3675a5"}[typ]
            svg.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{w/2}" ry="{h/2}" fill="white" stroke="{col}" stroke-width="3"/>')
            draw.ellipse(box(x,y,w,h),fill="white",outline=col,width=max(1,round(3*scale)))
        elif typ=="gateway":
            polygon([(cx,y),(x+w,cy),(cx,y+h),(x,cy)],"#fff2cf","#be963a")
        elif t=="DataObject":
            polygon([(x,y),(x+w*.75,y),(x+w,y+h*.25),(x+w,y+h),(x,y+h)],"#ffffff","#78909c")
        else: rect(x,y,w,h,"#eaf4fa","#6b94ad",6)
        name=e.get("Name")
        if g.get("TextX") is not None and g.get("TextY") is not None and num(g,"TextWidth")>0:
            text(name,num(g,"TextX"),num(g,"TextY"),num(g,"TextWidth"),num(g,"TextHeight",h),13)
        elif typ or t=="DataObject": text(name,x-45,y+h+3,w+90,55,12)
        else: text(name,x+4,y+3,w-8,h-6,13)
    for e,t,g,p in edges:
        if e.get("Name") and g.get("TextX") is not None and g.get("TextY") is not None:
            text(e.get("Name"),num(g,"TextX"),num(g,"TextY"),num(g,"TextWidth",150),num(g,"TextHeight",45),11)
    svg.append("</svg>")
    png=io.BytesIO();img.save(png,format="PNG",optimize=True)
    return png.getvalue(), "".join(svg).encode(), (width,height), warnings

def load_data(codigo, version, mode):
    import psycopg
    from psycopg.rows import dict_row
    url=os.environ.get("DATABASE_URL")
    if not url: raise Blocked("DATABASE_URL no configurada.")
    if version != RISK_VERSION: raise Blocked("La metodología V42 utiliza exclusivamente la fuente de riesgos V2_BPMN.")
    with psycopg.connect(url,connect_timeout=8,row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cur.execute(f"""SELECT z.*,x.fecha_extraccion,x.regla,x.riesgos_version,to_jsonb(f) AS fuente,b.contenido AS bpm,t.evidencia
                FROM {S}.v42_resumen z LEFT JOIN {S}.v42_extraccion x ON x.id=z.extraccion_activa
                LEFT JOIN {S}.v42_fuente_bpm f ON f.id=x.fuente_id LEFT JOIN {S}.v42_archivo_bpm b ON b.fuente_id=f.id AND b.sha256=f.sha256
                LEFT JOIN {S}.v42_trazabilidad t ON t.extraccion_id=x.id WHERE z.codigo_normalizado=%s""",(codigo,))
            z=cur.fetchone()
            if not z: raise Blocked("Proceso no registrado en el catálogo V42.")
            if z["extraccion_activa"] and z["riesgos_version"]!=version: raise Blocked("Versión de riesgos incompatible con la extracción.")
            def rows(sql,args):cur.execute(sql,args);return cur.fetchall()
            x=z["extraccion_activa"]; c=z["codigo"]
            objetivo=rows(f"SELECT * FROM {S}.v42_objetivo WHERE codigo=%s AND origen<>'MANUAL' ORDER BY id DESC LIMIT 1",(c,))
            o=objetivo[0] if objetivo else {}
            oei=rows(f"SELECT o.codigo,o.descripcion FROM {S}.v42_proceso_oei l JOIN {S}.v42_oei o ON o.codigo=l.oei_codigo WHERE l.codigo=%s ORDER BY o.codigo",(c,))
            entradas=rows(f"""SELECT a.nombre_original AS nombre,COALESCE((SELECT jsonb_agg(jsonb_build_object('nombre',p.nombre,'codigo',p.codigo_externo,'id_bpmn',p.bpmn_id,'evidencia',l.evidencia) ORDER BY p.id) FROM {S}.v42_entrada_proveedor l JOIN {S}.v42_participante p ON p.id=l.participante_id WHERE l.entrada_id=a.id),'[]') AS proveedores FROM {S}.v42_entrada a WHERE a.extraccion_id=%s ORDER BY a.orden""",(x,))
            productos=rows(f"""SELECT a.nombre_original AS nombre,COALESCE((SELECT jsonb_agg(jsonb_build_object('nombre',p.nombre,'codigo',p.codigo_externo,'id_bpmn',p.bpmn_id,'evidencia',l.evidencia) ORDER BY p.id) FROM {S}.v42_producto_receptor l JOIN {S}.v42_participante p ON p.id=l.participante_id WHERE l.producto_id=a.id),'[]') AS receptores FROM {S}.v42_producto a WHERE a.extraccion_id=%s ORDER BY a.orden""",(x,))
            registros=rows(f"SELECT * FROM {S}.v42_registro WHERE extraccion_id=%s ORDER BY orden",(x,))
            riesgos=rows(f"SELECT id,tipo,numero,enunciado,sujeto,estado FROM {S}.riesgo WHERE codigo=%s AND version=%s ORDER BY tipo,numero",(c,version))
            fuente_riesgos=rows(f"SELECT * FROM {S}.fuente_documental WHERE version=%s",(version,))
            obs=rows(f"SELECT tipo,detalle,estado FROM {S}.v42_observacion WHERE codigo=%s ORDER BY id",(c,))
            plant=rows(f"SELECT * FROM {S}.v42_plantilla_word WHERE clave='V42_INSTITUCIONAL'",())
            if not plant:raise Blocked("Plantilla institucional no disponible.")
            plantilla=plant[0]
            if sha(bytes(plantilla["contenido"]))!=plantilla["sha256"]:raise Blocked("Plantilla no íntegra.")
            revs=rows(f"SELECT {S}.v42_revision_detalle(id) AS ficha FROM {S}.v42_revision_actual WHERE codigo=%s AND version_riesgos=%s",(c,version))
            manual=revs[0]["ficha"] if revs else None
            d={"codigo":codigo,"nombre":z["nombre"],"dueno":OWNER,"nivel":z["nivel_id"],"tipo":"Misional","objetivo":o.get("revisado"),"objetivo_fuente":o,"oei":oei,"entradas":entradas,"productos":productos,"registros":registros,"riesgos":riesgos,"fuente_riesgos":fuente_riesgos[0] if fuente_riesgos else None,"fuente":z["fuente"],"extraccion_id":x,"regla":z["regla"],"fecha_extraccion":z["fecha_extraccion"],"evidencia":z["evidencia"],"observaciones":obs,"modo":mode,"estado_proceso":z["estado"],"cantidad_fuentes":z["fuentes"],"revision":None,"revision_disponible":manual["id"] if manual else None}
            if mode=="manual":
                if not manual: raise Blocked("No hay una revisión funcional guardada.")
                if str(manual["extraccion_base"])!=str(x):raise Blocked("La revisión funcional se basa en una extracción distinta; conciliar antes de generar.")
                def items(k):return [a for a in manual["elementos"] if a["clase"]==k]
                d.update(codigo=code(manual["codigo_visible"]),nombre=manual["nombre"],dueno=manual["dueno"],nivel=manual["nivel"],tipo=manual["tipo"],objetivo=manual["objetivo_revisado"],objetivo_fuente={"original":manual["objetivo_original"],"revisado":manual["objetivo_revisado"],"po_equivalente":manual["po_equivalente"],"archivo_fuente":manual["objetivo_fuente"],"fuente_url":manual["objetivo_url"]},oei=[{"codigo":a["codigo_ref"],"descripcion":a["nombre"]} for a in items("OEI")],entradas=[{"nombre":a["nombre"],"proveedores":a["participantes"]} for a in items("ENTRADA")],productos=[{"nombre":a["nombre"],"receptores":a["participantes"]} for a in items("PRODUCTO")],registros=[{"nombre_original":a["nombre"],"detalle":a["detalle"]} for a in items("REGISTRO")],riesgos=[r for r in manual["riesgos"] if r["estado"]!="DESCARTADO"],revision=manual["id"],revision_funcional=manual)
            catalog={}
            for item in rows(f"""SELECT z.codigo_normalizado,z.nombre,z.nombre_historico,f.archivo
                  FROM {S}.v42_resumen z LEFT JOIN {S}.v42_extraccion x ON x.id=z.extraccion_activa
                  LEFT JOIN {S}.v42_fuente_bpm f ON f.id=x.fuente_id""",()):
                k=item["codigo_normalizado"]
                catalog.setdefault(k,[]).extend(v for v in (item["archivo"],item["nombre"],item["nombre_historico"]) if v)
            # También están documentados participantes ajenos al universo de 40.
            for item in rows(f"SELECT DISTINCT codigo_externo,nombre FROM {S}.v42_participante WHERE codigo_externo IS NOT NULL",()):
                k=process_key(item["codigo_externo"])
                if k: catalog.setdefault(k,[]).append(item["nombre"])
            original_name=d["nombre"]
            d["nombre"]=complete_name(original_name,catalog.get(codigo,[]))
            d["nombre_original_presentacion"]=original_name
            resolve_actor_names(d,catalog)
            return d,bytes(z["bpm"]) if z["bpm"] is not None else None,bytes(plantilla["contenido"]),{k:v for k,v in plantilla.items() if k!="contenido"}


def pending_fields(d,bpm):
    # No modifica los datos recuperados; las marcas son sólo de presentación.
    p=[]
    def add(campo,detalle):p.append({"campo":campo,"detalle":detalle})
    if not d.get("extraccion_id") and not d.get("fuente"):
        try:has_sources=int(d.get("cantidad_fuentes") or 0)>0
        except (ValueError,TypeError):has_sources=False
        add("BPMN / identidad", "Conciliar la identidad o duplicidad de las fuentes existentes y activar la extracción correcta." if has_sources else "Incorporar el BPMN actualizado y extraer el proceso.")
        add("Diagrama del proceso","Incorporar el diagrama de la fuente activa.")
        if has_sources:add("Correspondencia de riesgos y objetivo","Los datos del catálogo histórico no acreditan la identidad de los modelos candidatos; confirmar su correspondencia antes de emitir.")
    elif bpm is None:add("Diagrama del proceso","Completar la copia íntegra del BPMN activo.")
    for k,title in (("nombre","Nombre"),("dueno","Dueño"),("nivel","Nivel"),("tipo","Tipo"),("objetivo","Objetivo del proceso")):
        if not clean(d.get(k)):add(title,"Completar el campo con información sustentada.")
    if d.get("modo")=="fuente":
        if not d.get("objetivo_fuente",{}).get("archivo_fuente"):add("Fuente del objetivo","Identificar o validar la ficha documental de referencia.")
        if d.get("objetivo_fuente",{}).get("observacion"):add("Objetivo / equivalencia",clean(d["objetivo_fuente"]["observacion"]))
    if not d.get("oei"):add("Objetivo estratégico (OEI)","Identificar el objetivo estratégico aplicable.")
    if not d.get("entradas"):add("Elementos de entrada y proveedores","Completar o confirmar que no aplica; no se identificaron entradas iniciales en los datos utilizados.")
    if not d.get("productos"):add("Productos y receptores","Completar productos y destinatarios sustentados.")
    for k,actor,label in (("entradas","proveedores","Proveedor"),("productos","receptores","Receptor")):
        for a in d.get(k,[]):
            if not any(clean(x.get("nombre")) for x in a.get(actor,[])):add(label, "Completar relación de: "+clean(a.get("nombre")))
    for typ,label in (("DESEMPENO","Riesgos de desempeño"),("INTEGRIDAD","Riesgos de integridad")):
        if not any(r["tipo"]==typ for r in d.get("riesgos",[])):add(label,"Completar o confirmar que no aplica; no hay riesgos documentados de esta tipología en los datos utilizados.")
    if not d.get("registros"):add("Registros","Completar o confirmar que no aplica; no hay registros internos identificados.")
    return p
def signature_table(sig):
    # Tabla de tres columnas: encabezados intactos, espacio libre de firma,
    # denominaciones en la fila inferior. No incorpora firmas electrónicas.
    if len(sig.rows)!=3 or len(sig.columns)!=3:raise Blocked("Tabla de firmas institucional no reconocida.")
    for c in sig.rows[1].cells:celltext(c,[],True)
    for i in (0,2):
        c=sig.cell(2,i);celltext(c,[SIGNATORY],True)
        for p in c.paragraphs:
            for r in p.runs:r.bold=True
    for idx,r in enumerate(sig.rows):
        for c in r.cells:
            for p in c.paragraphs:p.paragraph_format.keep_with_next=(idx<len(sig.rows)-1)
def pending_paragraphs(doc,sig,pending):
    if not pending:return
    from docx.text.paragraph import Paragraph
    def add(text,bold=False):
        node=OxmlElement("w:p");sig._tbl.addprevious(node);p=Paragraph(node,doc._body)
        p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(2);p.paragraph_format.keep_together=True;p.paragraph_format.keep_with_next=bold
        r=p.add_run(text);r.bold=bold;r.font.name="Arial";r.font.size=Pt(10)
    add("INFORMACIÓN PENDIENTE DE COMPLETAR O VALIDAR (BORRADOR)",True)
    for x in pending:add("• "+x["campo"]+": "+x["detalle"])
    add("Las marcas de pendiente no constituyen datos del proceso ni aprobación institucional.")
def matrix_for_draft(rows,key,label):
    blocks=groups(rows,key)
    if not blocks:return [{"documentos":[PENDING+" / confirmar si aplica"],"actores":[PENDING]}]
    return [{**b,"actores":b["actores"] or [PENDING+": "+label]} for b in blocks]

def generate(d,bpm,template,template_meta):
    if not clean(d.get("codigo")):raise Blocked("Código de proceso no disponible.")
    pending=pending_fields(d,bpm)
    source=d.get("fuente");png=svg=None;dimensions=None;warnings=[]
    if bpm is not None:
        if not source:raise Blocked("Copia BPMN sin identidad documental.")
        png,svg,dimensions,warnings=diagram(bpm,source["sha256"],source["modelo_id"])
    if d["modo"]=="fuente" and d.get("oei") and [clean(x["codigo"]+": "+x["descripcion"]).rstrip(".") for x in d["oei"]]!=[OEI]:
        pending.append({"campo":"OEI","detalle":"La vinculación registrada difiere de la regla V42; confirmar antes de emitir."})
    ins=matrix_for_draft(d["entradas"],"proveedores","proveedor");outs=matrix_for_draft(d["productos"],"receptores","receptor")
    input_names={norm(x["nombre"]) for x in d["entradas"]};output_names={norm(x["nombre"]) for x in d["productos"]}
    regs=[];seen=set()
    for a in d["registros"]:
        n=clean(a["nombre_original"]);k=norm(n)
        if not n or k in seen or k in input_names or k in output_names:
            pending.append({"campo":"Registros","detalle":"Revisar registro excluido por denominación vacía, duplicidad o coincidencia con entrada/producto: "+(n or "(sin nombre)")});continue
        if d["modo"]=="fuente" and not (a.get("objeto_id") and a.get("actividad_id") and a.get("evidencia")):
            pending.append({"campo":"Registros","detalle":"Acreditar generación interna de: "+n});continue
        seen.add(k);regs.append(n)
    doc=Document(io.BytesIO(template))
    if len(doc.tables)!=5 or not doc.sections[0].header.tables:raise Blocked("Estructura institucional no reconocida.")
    strip_breaks(doc)
    head=doc.sections[0].header.tables[0]
    celltext(head.cell(1,2),[d["codigo"]+" "+(clean(d.get("nombre")) or PENDING)]);celltext(head.cell(1,4),["02"],True)
    t=doc.tables[0]
    for i,j,val in [(0,1,d["dueno"]),(0,3,d["nivel"]),(1,1,d["objetivo"]),(1,3,d["tipo"]),(2,1,"\n".join(x["codigo"]+": "+x["descripcion"] for x in d["oei"]))]:
        celltext(t.cell(i,j),(clean(val) and str(val).splitlines()) or [PENDING],j==3)
    matrix_qa=write_matrix(doc.tables[1],ins,outs)
    dg=doc.tables[2];page_before(dg);cell=dg.cell(1,0);cell.text=""
    p=cell.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
    if png is not None:
        w,h=dimensions;scale=min(26.3/w,12.2/h)
        p.add_run().add_picture(io.BytesIO(png),width=Cm(w*scale),height=Cm(h*scale))
    else:celltext(cell,[PENDING+": diagrama BPMN activo verificado"],True)
    # El alto fijo de la plantilla se reduce para dejar margen al encabezado.
    dg.rows[1].height=Cm(12.7)
    from docx.enum.table import WD_ROW_HEIGHT_RULE
    dg.rows[1].height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST
    rt=doc.tables[3];page_before(rt);lines=[]
    for typ,title in [("DESEMPENO","Riesgos de desempeño:"),("INTEGRIDAD","Riesgos de integridad:")]:
        if lines:lines.append("")
        lines.append(title)
        selected=sorted([r for r in d["riesgos"] if r["tipo"]==typ],key=lambda r:r["numero"])
        for r in selected:lines.append(str(r["numero"])+". "+r["enunciado"])
        if not selected:lines.append(PENDING+" / confirmar si aplica.")
    celltext(rt.cell(0,1),lines)
    reg_lines=[str(i)+". "+n for i,n in enumerate(regs,1)] or [PENDING+" / confirmar si aplica."]
    celltext(rt.cell(1,1),reg_lines)
    # Permitir flujo de riesgos largos; conservar íntegra la tabla de firmas.
    for r in rt.rows:
        pr=r._tr.get_or_add_trPr()
        for v in list(pr):
            if v.tag==qn("w:cantSplit"):pr.remove(v)
    sig=doc.tables[4]
    signature_table(sig)
    pending_paragraphs(doc,sig,pending)
    # Evitar párrafo final alto que cree una página vacía.
    last=doc.paragraphs[-1]
    last.paragraph_format.space_before=Pt(0);last.paragraph_format.space_after=Pt(0);last.paragraph_format.line_spacing=Pt(1)
    for r in last.runs:r.font.size=Pt(1)
    if d["modo"]=="manual" or pending:
        p=doc.sections[0].footer.paragraphs[0];p.text="BORRADOR FUNCIONAL · "+(f"Revisión {d.get('revision')} · " if d["modo"]=="manual" else "")+f"{len(pending)} campos o controles pendientes · No aprobado"
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:r.font.name="Arial";r.font.size=Pt(9)
    out=io.BytesIO();doc.save(out);word=out.getvalue()
    # Verificación estructural independiente tras guardar.
    check=Document(io.BytesIO(word))
    if len(check.tables)!=5 or check.tables[3].cell(0,1).text.split("\n")!=lines:raise Blocked("Control de integridad Word no conforme.")
    if check.tables[3].cell(1,1).text.splitlines()!=reg_lines:raise Blocked("Control de registros no conforme.")
    if any(check.tables[4].cell(2,i).text!=SIGNATORY for i in (0,2)) or any(c.text for c in check.tables[4].rows[1].cells):raise Blocked("Control de firmas no conforme.")
    verify_matrix(check.tables[1],ins,outs)
    trace={**d,"plantilla":template_meta,"sha256_word":sha(word),"sha256_diagrama_png":sha(png) if png is not None else None,"sha256_diagrama_svg":sha(svg) if svg is not None else None,"pendientes":pending,"borrador":bool(pending or d["modo"]=="manual"),"version_institucional":"02","generador":"V42_DB_3","fecha_generacion":datetime.now(timezone.utc).isoformat(),"diagrama":"Reconstrucción auxiliar XPDL según coordenadas del BPMN, no exportación oficial Bizagi.","observaciones_diagrama":warnings,"qa":{"estructura_word":"CONFORME","matriz_bordes_y_combinaciones":"CONFORME_XML",**matrix_qa,"riesgos_literalidad":"CONFORME_CON_DATOS_DE_MODO","hash_bpm":"CONFORME" if png is not None else "PENDIENTE","firmas":"CONFORME","pendientes":len(pending),"entradas":len(input_names),"productos":len(output_names),"relaciones_entrada":sum(len(a["proveedores"]) for a in d["entradas"]),"relaciones_producto":sum(len(a["receptores"]) for a in d["productos"]),"registros":len(regs),"desempeno":sum(r["tipo"]=="DESEMPENO" for r in d["riesgos"]),"integridad":sum(r["tipo"]=="INTEGRIDAD" for r in d["riesgos"]),"revision_visual":"PENDIENTE","paginas":None,"validacion_funcional":"NO_IMPLICADA"}}
    return word,png,svg,trace

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            q=parse_qs(urlparse(self.path).query);codigo=code(q.get("codigo",[""])[0]);version=q.get("version",[RISK_VERSION])[0];mode=q.get("modo",["fuente"])[0];fmt=q.get("formato",["docx"])[0]
            if mode not in ("fuente","manual") or fmt not in ("docx","zip"):raise Blocked("Modo o formato inválido.")
            d,bpm,template,meta=load_data(codigo,version,mode)
            word,png,svg,trace=generate(d,bpm,template,meta);prefix=d["codigo"]
            stem=prefix+"_FICHA_V42"+("_BORRADOR" if trace["borrador"] else "")
            if fmt=="zip":
                o=io.BytesIO()
                with zipfile.ZipFile(o,"w",zipfile.ZIP_DEFLATED) as z:
                    z.writestr(stem+".docx",word)
                    if svg is not None:z.writestr(prefix+"_DIAGRAMA.svg",svg)
                    if png is not None:z.writestr(prefix+"_DIAGRAMA.png",png)
                    z.writestr(prefix+"_TRAZABILIDAD_V42.json",json.dumps(trace,ensure_ascii=False,indent=2,default=str))
                    z.writestr("PENDIENTES_V42.json",json.dumps(trace["pendientes"],ensure_ascii=False,indent=2))
                    z.writestr("QA_CONSOLIDADO_V42.json",json.dumps(trace["qa"],ensure_ascii=False,indent=2))
                    z.writestr("QA_CONSOLIDADO_V42.md","# Control V42\n\n"+ "\n".join("- "+str(k)+": "+str(v) for k,v in trace["qa"].items())+"\n\nNo implica aprobación institucional. Revisar visualmente antes de emitir.")
                data=o.getvalue();mime="application/zip";name=stem+".zip"
            else:data=word;mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document";name=stem+".docx"
            self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Disposition",f'attachment; filename="{name}"');self.send_header("Cache-Control","private, no-store");self.send_header("Content-Length",str(len(data)));self.send_header("X-Ficha-Pendientes",str(len(trace["pendientes"])));self.send_header("X-Ficha-Borrador","1" if trace["borrador"] else "0");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(data)
        except Blocked as e:self.error_json(409,str(e))
        except Exception as e:
            logging.error("Ficha V42: %s",type(e).__name__);self.error_json(500,"No fue posible generar la ficha. Revise la configuración y las fuentes.")
    def error_json(self,status,msg):
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","private, no-store");self.end_headers();self.wfile.write(json.dumps({"error":msg},ensure_ascii=False).encode())
