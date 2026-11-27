# Gestión de riesgos y procesos

Aplicación web de consulta institucional del EJE No Penal. Dashboard ejecutivo, catálogo filtrable, detalle de procesos, relaciones de entrada y salida, riesgos por tipología, registros y trazabilidad a las fuentes.

## Arquitectura

- Interfaz HTML/CSS/JavaScript modular, responsive y accesible, con tema claro/oscuro.
- API Node.js con consultas parametrizadas a PostgreSQL/Neon; agregados en servidor y detalle por demanda.
- Datos en el esquema `ejenp_riesgos_procesos`; nunca se versionan datos institucionales ni credenciales en Git.
- Lectura de procesos, versiones, riesgos, roles, productos y fichas.
- Autorización mediante token de servidor obligatorio, sin credenciales en el código cliente. Para uso institucional multiusuario, sustituir por SSO/RBAC antes de ampliar el acceso.

## Configuración

Requiere Node.js 22+, una base Neon con el esquema y las vistas existentes, y un usuario dedicado con permisos de lectura (ver `db/readonly.sql`). Copiar `.env.example` a `.env` y configurar `DATABASE_URL` con el usuario lector y SSL, y `APP_ACCESS_TOKEN` con una credencial aleatoria de 32 caracteres o más. No subir el archivo .env.

```bash
npm install
npm start
npm test
```

Abrir http://localhost:3000 e ingresar el token. Para despliegue en Vercel, importar este repositorio, configurar las dos variables de entorno protegidas y desplegar. No usar NEXT_PUBLIC_ ni VITE_ para secretos. Usar HTTPS en ambientes compartidos. El repositorio no contiene credenciales ni realiza escrituras en la base.

## Modelo y alcance documental

La carga inicial se realizó en Neon a partir del consolidado de riesgos V2_BPMN y las fichas de producto y proceso V13.1 de Google Drive. Las asociaciones completas y los inventarios de entradas/salidas pendientes de vinculación se muestran separadamente. La denominación del proceso se muestra como descripción disponible; no se afirma que exista una descripción adicional cuando la fuente no la contiene. Los objetivos propuestos conservan esa etiqueta. Los riesgos se consultan según versión y estado, sin atribuirles una aprobación institucional. La cantidad de riesgos no implica severidad, probabilidad ni impacto.

`db/001_ficha_proceso.sql` documenta la ampliación del esquema ya aplicada. No incluye datos de la institución. Las fichas y sus enlaces se consultan desde Neon. Las versiones de riesgo y de ficha son independientes.

## API

- GET /api/dashboard?version=...: versiones disponibles y resumen agregado.
- GET /api/proceso?codigo=...&version=...: ficha, riesgos, roles y productos.
- Ambas rutas exigen Authorization: Bearer <token>. Sin configuración, se bloquea el acceso.

## Verificación

`npm run check` verifica sintaxis; `npm test` valida filtros, totales, agrupaciones, CSV y autorización. La conexión real requiere las variables privadas de Neon. No se publica información institucional mediante GitHub Pages.
