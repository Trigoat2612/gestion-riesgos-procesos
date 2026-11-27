BEGIN;
CREATE OR REPLACE FUNCTION ejenp_riesgos_procesos.v42_importar_modelo(d jsonb,m jsonb,e bigint,regla_version text,matriz_hash text,risk_version text) RETURNS bigint
LANGUAGE plpgsql SET search_path TO ejenp_riesgos_procesos,pg_catalog AS $$
DECLARE c text; fid bigint; eid bigint; g jsonb; par jsonb; p_id bigint; doc_id bigint; ord int; k text; obs jsonb; obkey text; st text; current_id bigint; bloqueado boolean;
BEGIN
 SELECT codigo INTO STRICT c FROM proceso WHERE codigo_normalizado=d->>'codigo';
 IF (d->>'bytes')::bigint<>(m->>'size')::bigint OR d->>'archivo'<>m->>'title' THEN RAISE EXCEPTION 'Metadatos no coinciden con modelo %',c; END IF;
 bloqueado:=m->>'bloqueo' IS NOT NULL;
 st:=CASE WHEN jsonb_array_length(COALESCE(d->'observaciones','[]'))>0 OR bloqueado THEN 'OBSERVADO' ELSE 'PENDIENTE_VALIDACION_FUNCIONAL' END;
 INSERT INTO v42_fuente_bpm(codigo,codigo_original,archivo,drive_id,url,carpeta_url,modificado,tamano,sha256,modelo_id,nombre_original,estado)
 VALUES(c,split_part(d->>'nombre_original',' ',1),d->>'archivo',m->>'id',m->>'url',m->>'carpeta_url',(m->>'modified_time')::timestamptz,(d->>'bytes')::bigint,d->>'sha256',d->>'modelo_id',d->>'nombre_original',CASE WHEN bloqueado THEN 'OBSERVADA' ELSE 'CANDIDATA' END)
 ON CONFLICT(drive_id,sha256) DO NOTHING RETURNING id INTO fid;
 IF fid IS NULL THEN SELECT id INTO STRICT fid FROM v42_fuente_bpm WHERE drive_id=m->>'id' AND sha256=d->>'sha256'; END IF;
 INSERT INTO v42_extraccion(fuente_id,codigo,nombre_normalizado,regla,matriz_sha256,riesgos_version,estado) VALUES(fid,c,d->>'nombre',regla_version,matriz_hash,risk_version,st)
 ON CONFLICT(fuente_id,regla,matriz_sha256,riesgos_version) DO NOTHING RETURNING id INTO eid;
 IF eid IS NULL THEN SELECT id INTO STRICT eid FROM v42_extraccion WHERE fuente_id=fid AND regla=regla_version AND matriz_sha256=matriz_hash AND riesgos_version=risk_version; INSERT INTO v42_ejecucion_modelo VALUES(e,eid) ON CONFLICT DO NOTHING; RETURN eid; END IF;
 INSERT INTO v42_ejecucion_modelo VALUES(e,eid) ON CONFLICT DO NOTHING;
 ord:=0;
 FOR g IN SELECT value FROM jsonb_array_elements(d->'entradas') LOOP
  ord:=ord+1;
  INSERT INTO v42_entrada(extraccion_id,nombre_original,nombre_normalizado,orden) VALUES(eid,g->>'documento',v42_normalizar_nombre(g->>'documento'),ord) RETURNING id INTO doc_id;
  FOR par IN SELECT value FROM jsonb_array_elements(g->'pares') LOOP
   k:=COALESCE(NULLIF(par->>'participante_id',''),v42_normalizar_nombre(par->>'proveedor'));
   INSERT INTO v42_participante(extraccion_id,clave,codigo_externo,nombre,tipo,bpmn_id) VALUES(eid,k,COALESCE(par->>'participante_codigo',substring(par->>'proveedor' from '^PO[.][0-9.]+')),par->>'proveedor',COALESCE(par->>'participante_tipo','EXCEPCION_FUNCIONAL'),par->>'participante_id') ON CONFLICT(extraccion_id,clave) DO NOTHING;
   SELECT id INTO STRICT p_id FROM v42_participante WHERE extraccion_id=eid AND clave=k;
   INSERT INTO v42_entrada_proveedor VALUES(eid,doc_id,p_id,jsonb_build_array(par)) ON CONFLICT(entrada_id,participante_id) DO UPDATE SET evidencia=v42_entrada_proveedor.evidencia||EXCLUDED.evidencia;
  END LOOP;
 END LOOP;
 ord:=0;
 FOR g IN SELECT value FROM jsonb_array_elements(d->'productos') LOOP
  ord:=ord+1;
  INSERT INTO v42_producto(extraccion_id,nombre_original,nombre_normalizado,orden) VALUES(eid,g->>'documento',v42_normalizar_nombre(g->>'documento'),ord) RETURNING id INTO doc_id;
  FOR par IN SELECT value FROM jsonb_array_elements(g->'pares') LOOP
   IF par->>'flujo_id' IS NULL OR par->>'participante_id' IS NULL THEN CONTINUE; END IF;
   k:=par->>'participante_id';
   INSERT INTO v42_participante(extraccion_id,clave,codigo_externo,nombre,tipo,bpmn_id) VALUES(eid,k,COALESCE(par->>'participante_codigo',substring(par->>'receptor' from '^PO[.][0-9.]+')),par->>'receptor',par->>'participante_tipo',par->>'participante_id') ON CONFLICT(extraccion_id,clave) DO NOTHING;
   SELECT id INTO STRICT p_id FROM v42_participante WHERE extraccion_id=eid AND clave=k;
   INSERT INTO v42_producto_receptor VALUES(eid,doc_id,p_id,jsonb_build_array(par)) ON CONFLICT(producto_id,participante_id) DO UPDATE SET evidencia=v42_producto_receptor.evidencia||EXCLUDED.evidencia;
  END LOOP;
 END LOOP;
 ord:=0;
 FOR g IN SELECT value FROM jsonb_array_elements(d->'registros') LOOP
  ord:=ord+1;
  INSERT INTO v42_registro(extraccion_id,nombre_original,nombre_normalizado,objeto_id,actividad_id,actividad,asociacion_id,evidencia,orden) VALUES(eid,g->>'nombre',v42_normalizar_nombre(g->>'nombre'),g->>'objeto_id',g->>'actividad_id',g->>'actividad',g->>'asociacion_id',g,ord);
 END LOOP;
 INSERT INTO v42_rol SELECT eid,x->>'id',x->>'nombre' FROM jsonb_array_elements(d->'roles') x WHERE x->>'id' IS NOT NULL ON CONFLICT DO NOTHING;
 INSERT INTO v42_trazabilidad VALUES(eid,d);
 FOR obs IN SELECT value FROM jsonb_array_elements(d->'observaciones') LOOP
  obkey:=md5(eid::text||obs::text);
  INSERT INTO v42_observacion(codigo,extraccion_id,tipo,detalle,clave) VALUES(c,eid,obs->>'tipo',obs->'detalle',obkey) ON CONFLICT DO NOTHING;
 END LOOP;
 SELECT extraccion_activa INTO current_id FROM v42_proceso_config WHERE codigo=c;
 IF bloqueado THEN
  INSERT INTO v42_observacion(codigo,extraccion_id,tipo,detalle,clave) VALUES(c,eid,m->>'bloqueo',jsonb_build_object('nombre_anterior',(SELECT nombre FROM proceso WHERE codigo=c),'nombre_nuevo',d->>'nombre','archivo',d->>'archivo'),md5(eid::text||(m->>'bloqueo'))) ON CONFLICT DO NOTHING;
  UPDATE v42_proceso_config SET estado='OBSERVADO',actualizado_en=now() WHERE codigo=c AND NOT manual AND extraccion_activa IS NULL;
 ELSIF current_id IS NULL THEN
  UPDATE v42_proceso_config SET extraccion_activa=eid,estado=st,actualizado_en=now() WHERE codigo=c AND NOT manual AND extraccion_activa IS NULL;
  IF FOUND THEN UPDATE v42_fuente_bpm SET estado='VIGENTE' WHERE id=fid; END IF;
 ELSE
  INSERT INTO v42_observacion(codigo,extraccion_id,tipo,detalle,clave) VALUES(c,eid,'NUEVA_VERSION_PENDIENTE_CONCILIACION',jsonb_build_object('version_activa',current_id,'version_candidata',eid),md5('nueva:'||eid::text)) ON CONFLICT DO NOTHING;
  UPDATE v42_proceso_config SET estado='DESACTUALIZADO',actualizado_en=now() WHERE codigo=c AND NOT manual;
 END IF;
 INSERT INTO v42_historial(codigo,componente,accion,actor,nuevo,clave) VALUES(c,'BPMN','IMPORTAR_VERSION','EXTRACTOR_V42',jsonb_build_object('extraccion_id',eid,'sha256',d->>'sha256','estado',st),md5('BPMN:'||eid::text)) ON CONFLICT DO NOTHING;
 RETURN eid;
END $$;
INSERT INTO ejenp_riesgos_procesos.migracion_v42(version,descripcion) VALUES ('003_importador_v42','Importador idempotente con separación de versiones y controles de identidad') ON CONFLICT DO NOTHING;
COMMIT;
