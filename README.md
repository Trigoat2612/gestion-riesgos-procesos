# Gestión de riesgos y procesos

Aplicación web de consulta institucional del EJE No Penal. Dashboard ejecutivo, catálogo filtrable, detalle de procesos, relaciones de entrada y salida, riesgos por tipología, registros y trazabilidad a las fuentes.

## Arquitectura

- Interfaz HTML/CSS/JavaScript modular, responsive y accesible, con tema claro/oscuro.
- API Node.js con consultas parametrizadas a PostgreSQL/Neon; agregados en servidor y detalle por demanda.
- Datos en el esquema `ejenp_riesgos_procesos`; nunca se versionan datos institucionales ni credenciales en Git.
- Lectura de procesos, versiones, riesgos, roles, productos y fichas.
- Acceso directo al tablero sin autenticación propia. Si los datos no deben ser públicos, restringir el acceso al despliegue mediante protección de plataforma o red institucional, incluyendo las rutas API. Las credenciales de PostgreSQL permanecen exclusivamente en el servidor.

## Configuración

Requiere Node.js 22+, una base Neon con el esquema y las vistas existentes, y un usuario dedicado con permisos de lectura (ver `db/readonly.sql`). Copiar `.env.example` a `.env` y configurar `DATABASE_URL` con el usuario lector y SSL. No subir el archivo .env.

```bash
npm install
npm start
npm test
```

Abrir http://localhost:3000 para acceder directamente al tablero. Para despliegue en Vercel, importar este repositorio, configurar `DATABASE_URL` como variable de entorno protegida y desplegar. No usar NEXT_PUBLIC_ ni VITE_ para secretos. Usar HTTPS en ambientes compartidos. El repositorio no contiene credenciales ni realiza escrituras en la base.

## Modelo y alcance documental

La carga inicial se realizó en Neon a partir del consolidado de riesgos V2_BPMN y las fichas de producto y proceso V13.1 de Google Drive. Las asociaciones completas y los inventarios de entradas/salidas pendientes de vinculación se muestran separadamente. La denominación del proceso se muestra como descripción disponible; no se afirma que exista una descripción adicional cuando la fuente no la contiene. Los objetivos propuestos conservan esa etiqueta. Los riesgos se consultan según versión y estado, sin atribuirles una aprobación institucional. La cantidad de riesgos no implica severidad, probabilidad ni impacto.

`db/001_ficha_proceso.sql` documenta la ampliación del esquema ya aplicada. No incluye datos de la institución. Las fichas y sus enlaces se consultan desde Neon. Las versiones de riesgo y de ficha son independientes.

## API

- GET /api/dashboard?version=...: versiones disponibles y resumen agregado.
- GET /api/proceso?codigo=...&version=...: ficha, riesgos, roles y productos.
- Ambas rutas son de solo lectura y no exigen token. Sin protección externa, cualquier visitante del despliegue puede consultar los datos.

## Verificación

`npm run check` verifica sintaxis; `npm test` valida filtros, totales, agrupaciones, CSV, validación de parámetros y comportamiento HTTP. La conexión real requiere las variables privadas de Neon. No se publica información institucional mediante GitHub Pages.

## Edición funcional V42

El botón **Editar ficha** permite modificar la información general, objetivos, OEI, proveedores/entradas, productos/receptores, roles, riesgos, registros, referencias, equivalencias y observaciones. Guarda una revisión completa normalizada, con motivo, auditoría y control de concurrencia. Las extracciones automáticas y riesgos V2 permanecen intactos. El código visible es una denominación funcional; la PK histórica no se cambia ni se reasignan automáticamente riesgos o equivalencias. Los riesgos retirados se conservan en sus versiones anteriores; los descartados no cuentan en los KPI manuales. El acceso de consulta sigue sin token. Para habilitar escritura configure `DATABASE_WRITE_URL` en el servidor; use un rol separado con privilegios limitados (ver `db/004_permisos_editor.sql`). El aplicativo no solicita contraseña. La comprobación del origen previene solicitudes cruzadas del navegador, no autentica al usuario. Si el despliegue es público, las operaciones de edición quedan accesibles a cualquier visitante; restringir el acceso mediante protección externa de Vercel o identidad institucional. El actor EDITOR_WEB no identifica nominalmente a una persona. Las referencias editables son funcionales, no cambian el ID/hash de una fuente original. Las observaciones técnicas siguen consultables.

## Generación documental V42

En cada proceso con extracción activa: **Generar ficha Word**, **Descargar Word + trazabilidad** y (si existe revisión guardada) **Generar borrador con mis cambios**. Se usa la plantilla institucional almacenada en Neon, versión 02; fuentes V2_BPMN literales para el modo fuente, revisión manual para el borrador expresamente identificado. El diagrama auxiliar se reconstruye a partir de las coordenadas XPDL de la copia BPMN exacta, verificada por SHA-256. No es una exportación oficial Bizagi. Los archivos se entregan sin modificar fuentes; el ZIP contiene Word, SVG/PNG, trazabilidad y QA estructural. El QA visual queda pendiente de revisión por documento. Los procesos sin extracción activa, objetivo u otros datos pueden generar un borrador preliminar con marcas de pendiente y lista de campos por completar o confirmar; no se usa un modelo candidato sin conciliar. Se bloquean fuentes corruptas, identificadores inválidos o revisiones manuales incompatibles. La función Python `api/ficha.py` usa `DATABASE_URL` y `requirements.txt`; en Vercel usa el runtime Python. El servidor local Node por sí solo no sirve esa ruta Python. Ejecutar `python -m unittest discover -s tests -p 'test_*.py'` para pruebas del adaptador. Migración `db/005_generacion_word.sql`; conceder SELECT sobre sus dos nuevas tablas y trazabilidad al rol de lectura. Las copias exactas de BPMN y la plantilla permanecen en Neon, no GitHub.

### Regla de presentación de proveedores y receptores (V42)
En la generación de Word, aplicar inicial mayúscula y resto minúscula a cada palabra del nombre de proveedor y receptor. Mantener artículos, preposiciones y conjunciones en minúscula (el, la, los, las, de, del, al, y, o, en, entre otros). Conservar los códigos de proceso y las siglas reconocidas. No alterar los elementos de entrada, productos, riesgos, registros, trazabilidad original ni datos persistidos. La agrupación continúa basada en el conjunto completo de actores de origen, no en el texto formateado.

### Denominaciones completas de procesos
El encabezado y las columnas de proveedores/receptores utilizan denominaciones completas. Se consultan por código las denominaciones originales, históricas y archivos BPMN de Neon, además de los participantes documentados. La coincidencia textual tras expandir abreviaturas documentadas permite recuperar nombres completos sin cambiar el alcance. Si un código se reutilizó con otra finalidad, se conserva el nombre observado, expandido sin reasignar la identidad. El JSON registra el nombre original y el resultado de presentación; no se modifica el BPMN ni los datos persistidos. Se mantiene la capitalización institucional de proveedores y receptores.

### Matriz institucional V42_DB_2
Tabla única de cuatro columnas. Cada proveedor/receptor ocupa una celda física individual con bordes superior e inferior; la celda del documento se combina verticalmente exclusivamente en su propia mitad. Los conjuntos completos e idénticos pueden compartir una celda de documentos sin repetir denominaciones. Las mitades se planifican independientemente y el sobrante se combina vacío. El XML se verifica después de guardar para comprobar celdas, bordes, combinaciones, contenido, ausencia de duplicados y ausencia de tablas anidadas. La revisión visual sigue siendo un control separado. El catálogo muestra procesos con o sin riesgos y el número de fuentes/versiones BPMN; las fuentes no activadas se consultan en Versiones sin atribuirles vigencia.

## Generación masiva y sincronización incremental

En el tablero, **Generar fichas masivas** permite seleccionar procesos, usar revisiones manuales vigentes o fuente V42, y descargar un ZIP construido en el navegador con un reporte de errores por proceso. Cada petición genera una ficha individual para evitar superar los límites de duración/tamaño de una respuesta masiva. **Actualizar base de datos** lista la carpeta oficial en Google Drive, compara ID, nombre, fecha y tamaño; descarga los candidatos, verifica bytes y hash, ejecuta el extractor basado en el paquete V40 fijado por SHA-256 y aplica el importador V42 existente. Códigos nuevos se incorporan al catálogo; objetivos y riesgos sin fuente quedan pendientes, no se inventan. Versiones nuevas de un código existente permanecen como candidatas si hay una activa. No se elimina ninguna fuente ni revisión manual.

### Configuración de sincronización (servidor)
1. Crear una cuenta de servicio Google Cloud con Drive API habilitada. Compartir con ella en lectura la carpeta oficial de BPMN y el archivo original V40 de la carpeta del proyecto; no compartir públicamente. Configurar `DRIVE_SERVICE_ACCOUNT_JSON` como variable protegida de Vercel con su JSON de credenciales.
2. Configurar `DATABASE_IMPORT_URL` con un rol dedicado autorizado para la función importadora y las tablas afectadas (ver `db/006_permisos_importador.sql`). No exponer las credenciales en el frontend. El botón no pide contraseña; proteger el despliegue externamente si se requiere limitar quién puede sincronizar. Mantener `DATABASE_URL` para lectura.
3. Redeploy. Consultar cambios y luego importar. Si faltan credenciales se informa el bloqueo. El conector Drive de ChatGPT no se hereda en Vercel. El Node local no sirve rutas Python; ejecutar en Vercel o un runtime Python compatible.

El paquete V40 se verifica por hash antes de cargarlo. Las dos dependencias históricas de lectura Excel se adaptan a openpyxl con el mismo cambio aplicado al motor V42 reproducible; no se modifica el archivo original en Drive.

### Generación flexible V42_DB_3
Elaborado por y Aprobado por: **Secretario Técnico del Equipo Institucional de Implementación de la Nueva Ley Procesal del Trabajo**, en negrita y centrado en la fila inferior; fila de firmas vacía; Revisado por conserva el texto institucional. Los Word incompletos se distinguen con sufijo BORRADOR, pie y lista de pendientes antes de firmas; los ZIP incorporan PENDIENTES_V42.json. No se modifican datos en Neon ni se inventan relaciones. Las fichas sin extracción activa usan sólo los datos de catálogo y no incorporan diagramas candidatos; los conflictos se advierten. El selector masivo habilita todo el catálogo y reporta los borradores y la cantidad de pendientes. Los campos sin registros/riesgos/entradas se deben completar o confirmar que no aplican.
