-- Migración 004: revisiones funcionales, sin modificar fuentes originales.
BEGIN;
SET LOCAL search_path TO ejenp_riesgos_procesos, public;
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_revision_manual (
 id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
 codigo text NOT NULL,
 version_riesgos text NOT NULL,
 extraccion_base bigint,
 anterior_id bigint,
 codigo_visible text NOT NULL,
 nombre text NOT NULL,
 descripcion text,
 especialidad text NOT NULL,
 dueno text,
 nivel text,
 tipo text,
 objetivo_original text,
 objetivo_revisado text,
 po_equivalente text,
 objetivo_fuente text,
 objetivo_url text,
 objetivo_estado text,
 estado text NOT NULL,
 archivo_ficha text,
 url_ficha text,
 archivo_bpm text,
 url_bpm text,
 carpeta_bpm text,
 archivo_riesgos text,
 url_riesgos text,
 motivo text NOT NULL,
 actor text NOT NULL,
 fecha timestamp with time zone DEFAULT now() NOT NULL,
 CONSTRAINT v42_revision_manual_actor_not_null NOT NULL actor,
 CONSTRAINT v42_revision_manual_anterior_id_fkey FOREIGN KEY (anterior_id) REFERENCES ejenp_riesgos_procesos.v42_revision_manual(id),
 CONSTRAINT v42_revision_manual_codigo_fkey FOREIGN KEY (codigo) REFERENCES ejenp_riesgos_procesos.proceso(codigo),
 CONSTRAINT v42_revision_manual_codigo_not_null NOT NULL codigo,
 CONSTRAINT v42_revision_manual_codigo_visible_not_null NOT NULL codigo_visible,
 CONSTRAINT v42_revision_manual_especialidad_not_null NOT NULL especialidad,
 CONSTRAINT v42_revision_manual_estado_check CHECK ((estado = ANY (ARRAY['PENDIENTE_VALIDACION_FUNCIONAL'::text, 'OBSERVADO'::text, 'VALIDADO'::text, 'DESACTUALIZADO'::text, 'PENDIENTE_EXTRACCION'::text, 'EXTRAIDO'::text]))),
 CONSTRAINT v42_revision_manual_estado_not_null NOT NULL estado,
 CONSTRAINT v42_revision_manual_extraccion_base_codigo_fkey FOREIGN KEY (extraccion_base, codigo) REFERENCES ejenp_riesgos_procesos.v42_extraccion(id, codigo),
 CONSTRAINT v42_revision_manual_fecha_not_null NOT NULL fecha,
 CONSTRAINT v42_revision_manual_id_not_null NOT NULL id,
 CONSTRAINT v42_revision_manual_motivo_check CHECK ((length(TRIM(BOTH FROM motivo)) > 0)),
 CONSTRAINT v42_revision_manual_motivo_not_null NOT NULL motivo,
 CONSTRAINT v42_revision_manual_nivel_check CHECK (((nivel IS NULL) OR (nivel ~ '^[0-9]{2}$'::text))),
 CONSTRAINT v42_revision_manual_nombre_not_null NOT NULL nombre,
 CONSTRAINT v42_revision_manual_pkey PRIMARY KEY (id),
 CONSTRAINT v42_revision_manual_tipo_check CHECK (((tipo IS NULL) OR (tipo = ANY (ARRAY['Estratégico'::text, 'Misional'::text, 'De soporte'::text])))),
 CONSTRAINT v42_revision_manual_version_riesgos_fkey FOREIGN KEY (version_riesgos) REFERENCES ejenp_riesgos_procesos.fuente_documental(version),
 CONSTRAINT v42_revision_manual_version_riesgos_not_null NOT NULL version_riesgos
);
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_revision_elemento (
 id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
 revision_id bigint NOT NULL,
 clase text NOT NULL,
 orden integer NOT NULL,
 nombre text NOT NULL,
 codigo_ref text DEFAULT ''::text NOT NULL,
 detalle text DEFAULT ''::text NOT NULL,
 estado text DEFAULT ''::text NOT NULL,
 CONSTRAINT v42_revision_elemento_clase_check CHECK ((clase = ANY (ARRAY['ENTRADA'::text, 'PRODUCTO'::text, 'REGISTRO'::text, 'ROL'::text, 'OBSERVACION'::text, 'OEI'::text, 'EQUIVALENCIA'::text]))),
 CONSTRAINT v42_revision_elemento_clase_not_null NOT NULL clase,
 CONSTRAINT v42_revision_elemento_codigo_ref_not_null NOT NULL codigo_ref,
 CONSTRAINT v42_revision_elemento_detalle_not_null NOT NULL detalle,
 CONSTRAINT v42_revision_elemento_estado_not_null NOT NULL estado,
 CONSTRAINT v42_revision_elemento_id_not_null NOT NULL id,
 CONSTRAINT v42_revision_elemento_id_revision_id_key UNIQUE (id, revision_id),
 CONSTRAINT v42_revision_elemento_nombre_check CHECK ((length(TRIM(BOTH FROM nombre)) > 0)),
 CONSTRAINT v42_revision_elemento_nombre_not_null NOT NULL nombre,
 CONSTRAINT v42_revision_elemento_orden_check CHECK ((orden > 0)),
 CONSTRAINT v42_revision_elemento_orden_not_null NOT NULL orden,
 CONSTRAINT v42_revision_elemento_pkey PRIMARY KEY (id),
 CONSTRAINT v42_revision_elemento_revision_id_clase_orden_key UNIQUE (revision_id, clase, orden),
 CONSTRAINT v42_revision_elemento_revision_id_fkey FOREIGN KEY (revision_id) REFERENCES ejenp_riesgos_procesos.v42_revision_manual(id),
 CONSTRAINT v42_revision_elemento_revision_id_not_null NOT NULL revision_id
);
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_revision_participante (
 id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
 revision_id bigint NOT NULL,
 codigo_externo text DEFAULT ''::text NOT NULL,
 nombre text NOT NULL,
 tipo text DEFAULT ''::text NOT NULL,
 CONSTRAINT v42_revision_participante_codigo_externo_not_null NOT NULL codigo_externo,
 CONSTRAINT v42_revision_participante_id_not_null NOT NULL id,
 CONSTRAINT v42_revision_participante_id_revision_id_key UNIQUE (id, revision_id),
 CONSTRAINT v42_revision_participante_nombre_check CHECK ((length(TRIM(BOTH FROM nombre)) > 0)),
 CONSTRAINT v42_revision_participante_nombre_not_null NOT NULL nombre,
 CONSTRAINT v42_revision_participante_pkey PRIMARY KEY (id),
 CONSTRAINT v42_revision_participante_revision_id_codigo_externo_nombre_key UNIQUE (revision_id, codigo_externo, nombre, tipo),
 CONSTRAINT v42_revision_participante_revision_id_fkey FOREIGN KEY (revision_id) REFERENCES ejenp_riesgos_procesos.v42_revision_manual(id),
 CONSTRAINT v42_revision_participante_revision_id_not_null NOT NULL revision_id,
 CONSTRAINT v42_revision_participante_tipo_not_null NOT NULL tipo
);
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_revision_vinculo (
 revision_id bigint NOT NULL,
 elemento_id bigint NOT NULL,
 participante_id bigint NOT NULL,
 CONSTRAINT v42_revision_vinculo_elemento_id_not_null NOT NULL elemento_id,
 CONSTRAINT v42_revision_vinculo_elemento_id_revision_id_fkey FOREIGN KEY (elemento_id, revision_id) REFERENCES ejenp_riesgos_procesos.v42_revision_elemento(id, revision_id),
 CONSTRAINT v42_revision_vinculo_participante_id_not_null NOT NULL participante_id,
 CONSTRAINT v42_revision_vinculo_participante_id_revision_id_fkey FOREIGN KEY (participante_id, revision_id) REFERENCES ejenp_riesgos_procesos.v42_revision_participante(id, revision_id),
 CONSTRAINT v42_revision_vinculo_pkey PRIMARY KEY (elemento_id, participante_id),
 CONSTRAINT v42_revision_vinculo_revision_id_not_null NOT NULL revision_id
);
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_revision_riesgo (
 id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
 revision_id bigint NOT NULL,
 riesgo_origen_id bigint,
 tipo text NOT NULL,
 numero integer NOT NULL,
 enunciado text NOT NULL,
 sujeto text DEFAULT ''::text NOT NULL,
 estado text NOT NULL,
 CONSTRAINT v42_revision_riesgo_enunciado_check CHECK ((length(TRIM(BOTH FROM enunciado)) > 0)),
 CONSTRAINT v42_revision_riesgo_enunciado_not_null NOT NULL enunciado,
 CONSTRAINT v42_revision_riesgo_estado_check CHECK ((estado = ANY (ARRAY['PROPUESTO'::text, 'VALIDADO'::text, 'OBSERVADO'::text, 'DESCARTADO'::text]))),
 CONSTRAINT v42_revision_riesgo_estado_not_null NOT NULL estado,
 CONSTRAINT v42_revision_riesgo_id_not_null NOT NULL id,
 CONSTRAINT v42_revision_riesgo_numero_check CHECK ((numero > 0)),
 CONSTRAINT v42_revision_riesgo_numero_not_null NOT NULL numero,
 CONSTRAINT v42_revision_riesgo_pkey PRIMARY KEY (id),
 CONSTRAINT v42_revision_riesgo_revision_id_fkey FOREIGN KEY (revision_id) REFERENCES ejenp_riesgos_procesos.v42_revision_manual(id),
 CONSTRAINT v42_revision_riesgo_revision_id_not_null NOT NULL revision_id,
 CONSTRAINT v42_revision_riesgo_revision_id_tipo_numero_key UNIQUE (revision_id, tipo, numero),
 CONSTRAINT v42_revision_riesgo_riesgo_origen_id_fkey FOREIGN KEY (riesgo_origen_id) REFERENCES ejenp_riesgos_procesos.riesgo(id),
 CONSTRAINT v42_revision_riesgo_sujeto_not_null NOT NULL sujeto,
 CONSTRAINT v42_revision_riesgo_tipo_check CHECK ((tipo = ANY (ARRAY['DESEMPENO'::text, 'INTEGRIDAD'::text]))),
 CONSTRAINT v42_revision_riesgo_tipo_not_null NOT NULL tipo
);
CREATE INDEX IF NOT EXISTS v42_revision_manual_codigo_idx ON ejenp_riesgos_procesos.v42_revision_manual(codigo,version_riesgos,id DESC);
CREATE UNIQUE INDEX IF NOT EXISTS v42_revision_elemento_unico ON ejenp_riesgos_procesos.v42_revision_elemento(revision_id,clase,lower(trim(nombre))) WHERE clase IN ('ENTRADA','PRODUCTO','REGISTRO','ROL');
CREATE OR REPLACE VIEW ejenp_riesgos_procesos.v42_revision_actual AS SELECT DISTINCT ON(codigo,version_riesgos) * FROM ejenp_riesgos_procesos.v42_revision_manual ORDER BY codigo,version_riesgos,id DESC;
CREATE OR REPLACE FUNCTION ejenp_riesgos_procesos.v42_revision_detalle(p_id bigint)
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO 'pg_catalog', 'ejenp_riesgos_procesos'
AS $function$
 SELECT to_jsonb(r)||jsonb_build_object(
 'elementos',COALESCE((SELECT jsonb_agg(jsonb_build_object('clase',e.clase,'nombre',e.nombre,'codigo_ref',e.codigo_ref,'detalle',e.detalle,'estado',e.estado,'participantes',COALESCE((SELECT jsonb_agg(jsonb_build_object('codigo',p.codigo_externo,'nombre',p.nombre,'tipo',p.tipo) ORDER BY p.nombre,p.id) FROM v42_revision_vinculo l JOIN v42_revision_participante p ON p.id=l.participante_id WHERE l.elemento_id=e.id),'[]'::jsonb)) ORDER BY e.clase,e.orden) FROM v42_revision_elemento e WHERE e.revision_id=r.id),'[]'::jsonb),
 'riesgos',COALESCE((SELECT jsonb_agg(jsonb_build_object('riesgo_origen_id',a.riesgo_origen_id,'tipo',a.tipo,'numero',a.numero,'enunciado',a.enunciado,'sujeto',a.sujeto,'estado',a.estado) ORDER BY a.tipo,a.numero) FROM v42_revision_riesgo a WHERE a.revision_id=r.id),'[]'::jsonb)) FROM v42_revision_manual r WHERE r.id=p_id
 $function$
;
CREATE OR REPLACE FUNCTION ejenp_riesgos_procesos.v42_guardar_revision(p_codigo text, p_version text, p_esperada bigint, p_extraccion bigint, p_datos jsonb, p_actor text)
 RETURNS bigint
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'ejenp_riesgos_procesos'
AS $function$
 DECLARE anterior bigint; base bigint; rid bigint; eid bigint; pid bigint; e jsonb; a jsonb; v jsonb; n int:=0; d int:=0; i int:=0; old jsonb;
 BEGIN
 PERFORM pg_advisory_xact_lock(hashtext('v42_revision_manual'));
 SELECT extraccion_activa INTO base FROM v42_proceso_config WHERE codigo=p_codigo;
 IF NOT FOUND THEN RAISE EXCEPTION 'Proceso inexistente' USING ERRCODE='22023'; END IF;
 SELECT id INTO anterior FROM v42_revision_actual WHERE codigo=p_codigo AND version_riesgos=p_version;
 IF anterior IS DISTINCT FROM p_esperada OR base IS DISTINCT FROM p_extraccion THEN RAISE EXCEPTION 'La ficha cambió. Recargue antes de guardar.' USING ERRCODE='40001'; END IF;
 IF EXISTS(SELECT 1 FROM proceso p WHERE p.codigo<>p_codigo AND (p.codigo=p_datos->>'codigo_visible' OR p.codigo_normalizado=p_datos->>'codigo_visible')) OR EXISTS(SELECT 1 FROM v42_revision_actual x WHERE x.codigo<>p_codigo AND x.codigo_visible=p_datos->>'codigo_visible') THEN RAISE EXCEPTION 'Código visible ya utilizado' USING ERRCODE='23505'; END IF;
 IF jsonb_typeof(p_datos->'elementos') IS DISTINCT FROM 'array' OR jsonb_typeof(p_datos->'riesgos') IS DISTINCT FROM 'array' OR jsonb_array_length(p_datos->'elementos')>1000 OR jsonb_array_length(p_datos->'riesgos')>300 THEN RAISE EXCEPTION 'Colecciones inválidas' USING ERRCODE='22023'; END IF;
 old:=v42_revision_detalle(anterior);
 INSERT INTO v42_revision_manual(codigo,version_riesgos,extraccion_base,anterior_id,codigo_visible,nombre,descripcion,especialidad,dueno,nivel,tipo,objetivo_original,objetivo_revisado,po_equivalente,objetivo_fuente,objetivo_url,objetivo_estado,estado,archivo_ficha,url_ficha,archivo_bpm,url_bpm,carpeta_bpm,archivo_riesgos,url_riesgos,motivo,actor)
 VALUES(p_codigo,p_version,base,anterior,p_datos->>'codigo_visible',p_datos->>'nombre',p_datos->>'descripcion',p_datos->>'especialidad',p_datos->>'dueno',NULLIF(p_datos->>'nivel',''),NULLIF(p_datos->>'tipo',''),p_datos->>'objetivo_original',p_datos->>'objetivo_revisado',p_datos->>'po_equivalente',p_datos->>'objetivo_fuente',p_datos->>'objetivo_url',p_datos->>'objetivo_estado',p_datos->>'estado',p_datos->>'archivo_ficha',p_datos->>'url_ficha',p_datos->>'archivo_bpm',p_datos->>'url_bpm',p_datos->>'carpeta_bpm',p_datos->>'archivo_riesgos',p_datos->>'url_riesgos',p_datos->>'motivo',p_actor) RETURNING id INTO rid;
 FOR e IN SELECT value FROM jsonb_array_elements(p_datos->'elementos') LOOP
 n:=n+1;
 INSERT INTO v42_revision_elemento(revision_id,clase,orden,nombre,codigo_ref,detalle,estado) VALUES(rid,e->>'clase',n,e->>'nombre',COALESCE(e->>'codigo_ref',''),COALESCE(e->>'detalle',''),COALESCE(e->>'estado','')) RETURNING id INTO eid;
 IF e->>'clase' IN ('ENTRADA','PRODUCTO') THEN
 FOR a IN SELECT value FROM jsonb_array_elements(COALESCE(e->'participantes','[]'::jsonb)) LOOP
 INSERT INTO v42_revision_participante(revision_id,codigo_externo,nombre,tipo) VALUES(rid,COALESCE(a->>'codigo',''),a->>'nombre',COALESCE(a->>'tipo','')) ON CONFLICT(revision_id,codigo_externo,nombre,tipo) DO NOTHING;
 SELECT id INTO pid FROM v42_revision_participante WHERE revision_id=rid AND codigo_externo=COALESCE(a->>'codigo','') AND nombre=a->>'nombre' AND tipo=COALESCE(a->>'tipo','');
 INSERT INTO v42_revision_vinculo VALUES(rid,eid,pid) ON CONFLICT DO NOTHING;
 END LOOP; END IF; END LOOP;
 FOR v IN SELECT value FROM jsonb_array_elements(p_datos->'riesgos') LOOP
 IF NULLIF(v->>'riesgo_origen_id','') IS NOT NULL AND NOT EXISTS(SELECT 1 FROM riesgo WHERE id=(v->>'riesgo_origen_id')::bigint AND codigo=p_codigo AND version=p_version) THEN RAISE EXCEPTION 'Origen de riesgo incompatible' USING ERRCODE='22023'; END IF;
 IF v->>'tipo'='DESEMPENO' THEN d:=d+1; n:=d; ELSE i:=i+1; n:=i; END IF;
 INSERT INTO v42_revision_riesgo(revision_id,riesgo_origen_id,tipo,numero,enunciado,sujeto,estado) VALUES(rid,NULLIF(v->>'riesgo_origen_id','')::bigint,v->>'tipo',n,v->>'enunciado',COALESCE(v->>'sujeto',''),v->>'estado');
 END LOOP;
 INSERT INTO v42_historial(codigo,componente,accion,actor,anterior,nuevo,clave) VALUES(p_codigo,'FICHA_FUNCIONAL','REVISION_MANUAL',p_actor,COALESCE(old,jsonb_build_object('extraccion_base',base,'version_riesgos',p_version)),v42_revision_detalle(rid),'revision-manual:'||rid);
 RETURN rid; END $function$
;
INSERT INTO ejenp_riesgos_procesos.migracion_v42(version,descripcion) VALUES('004_EDICION_MANUAL','Revisiones funcionales relacionales inmutables, vínculos independientes, trazabilidad y concurrencia optimista') ON CONFLICT DO NOTHING;
COMMIT;
