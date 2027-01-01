# EDUmind MiApp

[![EDUmind MiApp. El currículo ya está puesto. Tú pones la idea.](docs/capturas/portada.jpg)](https://miapp.edumind.es)

Eliges tu comunidad, tu área y tu curso, marcas los criterios y una IA redacta el borrador: una rúbrica, una situación de aprendizaje o unas preguntas.
Es gratis y puedes empezar sin crear una cuenta.

**[Abrir MiApp](https://miapp.edumind.es)** · [Tus datos](#dónde-están-los-datos) · [Escribir a Luis](mailto:contacto@edumind.es)

## Marca los criterios. No los copies

![Se elige Galicia, Primaria, Educación Física y 5.º, y se marcan dos criterios de evaluación](docs/capturas/elegir-el-curriculo.gif)

Los criterios y los saberes salen del currículo oficial, con su código. La IA trabaja con los que tú marcas.
En la imagen va acelerado.

## Así es por dentro

| | |
|---|---|
| [![Panel con nueve herramientas para docentes](docs/capturas/herramientas.png)](docs/capturas/herramientas.png)<br>**Nueve herramientas para docentes**<br>Hay otras para opositores y para centros. | [![Selector de currículo con los criterios de Educación Física de 5.º en Galicia](docs/capturas/curriculo-oficial.png)](docs/capturas/curriculo-oficial.png)<br>**El currículo de tu comunidad**<br>Primaria y Secundaria. Falta el País Vasco. |
| [![Situación de aprendizaje de Educación Física para seis sesiones](docs/capturas/situacion-de-aprendizaje.png)](docs/capturas/situacion-de-aprendizaje.png)<br>**Situaciones de aprendizaje**<br>Un borrador para corregir, no un documento final. | [![Rúbrica de una exposición oral con cuatro niveles de logro](docs/capturas/rubrica.png)](docs/capturas/rubrica.png)<br>**Rúbricas de cuatro niveles**<br>Cada criterio lleva su código y su peso. |
| [![Tres preguntas sobre el río Miño en el formato de Moodle](docs/capturas/preguntas-moodle.png)](docs/capturas/preguntas-moodle.png)<br>**Preguntas para Moodle**<br>Salen en formato GIFT, el que Moodle sabe importar. | [![Aviso de que el motor elegido procesa los textos fuera del dispositivo](docs/capturas/elegir-la-ia.png)](docs/capturas/elegir-la-ia.png)<br>**Tú eliges qué IA responde**<br>Si el texto va a salir de tu equipo, te avisa antes. |

Los datos de las capturas son inventados. Las respuestas son reales, sin retocar, de un modelo abierto llamado Gemma 4. Con otra IA el resultado cambia.

## Qué más hace

- **Descarga el resultado** en PDF, Word, HTML o texto.
- **Lleva la rúbrica a iDoceo o Additio** en un archivo CSV.
- **Prepara la planificación semanal** y guarda tus clases, con una cuenta gratuita.
- **Ayuda con los planes de refuerzo y de inclusión,** sin nombres del alumnado.

## Antes de usarlo en clase

**La IA se equivoca.** Lee el borrador entero y corrígelo antes de usarlo.

**Elige siempre el currículo.** Con el currículo marcado, la IA usó los códigos oficiales. Sin elegirlo puede inventárselos: si aparece alguno, la app te avisa de que no está contrastado. Aun con currículo, repasa los códigos antes de usarlos.

Empieza por algo pequeño: una rúbrica de una tarea que ya conozcas. Así verás enseguida qué acierta y qué no.

## Dónde están los datos

Depende de la IA que elijas:

- **«Tu dispositivo».** Es la opción de partida. Lo que escribes no sale de tu ordenador. La primera vez descarga el modelo de internet.
- **«EDUmind Cloud Lite».** El texto viaja al servidor de EDUmind, en la Unión Europea.
- **ChatGPT, Claude o Gemini.** Solo si pones tu propia clave. El texto va a esas empresas, en Estados Unidos.

El servidor de EDUmind anota qué herramienta se usa y la longitud del texto, pero no el texto. Si creas una cuenta, guarda también tus clases y planificaciones. No hay publicidad ni rastreadores.

El riesgo está en lo que se escribe. Un nombre, unas iniciales o un diagnóstico pueden identificar a un alumno. Describe el grupo, nunca a la persona. El detalle está en [Privacidad](https://miapp.edumind.es/privacidad).

## ¿Qué necesitas?

| Tu caso | Ve aquí |
|---|---|
| Quiero probarlo ahora | [Abre MiApp](https://miapp.edumind.es), entra en Panel y elige «Rúbricas» |
| Mi ordenador es antiguo | Cambia de IA: «Tu dispositivo» necesita un navegador reciente y un equipo capaz |
| Quiero guardar mis clases | Crea una cuenta gratuita |
| Algo falla o no se entiende | [Cuéntalo aquí](https://github.com/edumind-es/edumind-miapp/issues), sin datos del alumnado |

## ¿Puedo usarla en mi clase?

Sí. Es gratis y no tienes que pedir permiso. Úsala con tu alumnado y compártela con tu claustro y con quien quieras.

**¿Puedo adaptarla?** También. Si publicas tu versión, mantén la misma licencia libre y cita el original.

**¿Y el logo de EDUmind?** Déjalo tal cual. Puedes usar la app y compartirla gratis con su nombre y su logo, sin pedir permiso ni deber nada. Si la modificas y publicas tu versión, ponle [otro nombre y otro logo](TRADEMARKS.md), para que se sepa que es tuya. Si quieres vender algo con la marca EDUmind, escríbeme antes.

EDUmind MiApp es un proyecto personal, no un producto oficial de ninguna administración.

**EDUmind® · Luis Vilela Acuña**

<sub>[Software libre](LICENSE): AGPL-3.0 o posterior, o EUPL-1.2, a tu elección. EDUmind® es marca registrada; puedes compartir gratis la app original con su nombre y su logo.</sub>

<details>
<summary><b>Para quien programa</b></summary>

[Licencias](LICENSE) · [Autoría](AUTHORS) · [Avisos](NOTICE) · [Matrices curriculares](docs/matrices_curriculares.md) · [Proveedores de IA](backend/docs/AI_PROVIDERS.md) · [Migraciones](backend/docs/MIGRATIONS.md) · [Inicio de sesión único](backend/docs/SSO_VINCULACION.md) · [Evaluación de las respuestas](backend/evals/README.md)

FastAPI en el servidor, React con TypeScript en el navegador, PostgreSQL con Alembic para los datos y EDUmind Core con Ollama (Gemma 4 E4B) para la IA del servidor. En pruebas basta con SQLite.

### Arrancar en local

Servidor, con Python 3.11 o posterior:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=$(openssl rand -hex 32)
export RUNTIME_ENV=development DATABASE_URL=sqlite:///./local.db DB_AUTO_CREATE=true
uvicorn main:app --reload --port 8003
```

Web:

```bash
cd frontend
npm ci
npm run dev
```

### Pruebas

```bash
cd backend && PYTHONPATH=. pytest -q   # 265 pruebas; mismas variables de arriba
cd frontend && npm run lint
cd frontend && npm test                # 47 pruebas
cd frontend && npm run build
```

La integración continua (`.github/workflows/ci.yml`) pasa lo mismo en cada propuesta, comprueba las migraciones y busca secretos filtrados. No despliega nada.

### En producción

- Sesión por cookie `HttpOnly` y cabecera CSRF (`X-CSRF-Token`).
- `DEBUG=False`, `SECRET_KEY` de 32 caracteres o más y `SESSION_COOKIE_SECURE=True`.
- `SESSION_COOKIE_SAMESITE=lax`, o `none` si la web y el servidor están en dominios distintos, siempre con HTTPS.
- `APP_BASE_URL` y `BACKEND_CORS_ORIGINS` con la dirección de tu instalación.
- `AUTH_MODE=local` o `authentik`. Con Authentik hacen falta `AUTHENTIK_ISSUER_URL`, `AUTHENTIK_CLIENT_ID` y `AUTHENTIK_CLIENT_SECRET`.

Los guiones de despliegue de este repositorio llevan las rutas del servidor de EDUmind: adáptalos antes de usarlos en el tuyo.

### Roles

`docente`, `docente_aula`, `opositor`, `centro` y `admin` ajustan las herramientas que se muestran. Ninguno es de pago.

</details>
