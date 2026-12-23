# ChatPDFGio — chatea con tus documentos (RAG full-stack)

[English](README.md) · **Español**

**Sube PDF, Word, presentaciones o audio y pregunta en lenguaje natural; las respuestas se construyen con tus documentos y vuelven con el archivo y la página de donde salieron.** Una aplicación **RAG (Retrieval-Augmented Generation)** full-stack de referencia, para desarrolladores que quieren ver un pipeline completo y probado de punta a punta. También funciona sin conexión y sin claves de API, con un backend local.

[![CI](https://github.com/Giocrisrai/chatpdfgio/actions/workflows/ci.yml/badge.svg)](https://github.com/Giocrisrai/chatpdfgio/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3670A0?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenAI](https://img.shields.io/badge/OpenAI-Responses%20API-412991?style=flat-square&logo=openai&logoColor=white)](https://platform.openai.com/)
[![Pinecone](https://img.shields.io/badge/Pinecone-serverless-000000?style=flat-square)](https://www.pinecone.io/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg?style=flat-square)](LICENSE.md)

**[▶ Prueba la demo en vivo](https://giocrisrai.github.io/chatpdfgio/)** — la mitad de recuperación del pipeline, corriendo entera en tu navegador: nada que instalar, sin claves, y tu archivo no sale de tu dispositivo.

**[▶ Video explicativo (en inglés)](https://giocrisrai.github.io/chatpdfgio/explainer.mp4)**: cómo funciona y cómo usarlo. Se genera en cada push desde [`video/`](video/), usando esta misma versión.

[![Demo: se indexa un documento y una pregunta recupera los fragmentos más cercanos con su similitud](docs/demo.webp)](https://giocrisrai.github.io/chatpdfgio/)

## Inicio rápido (sin claves de API)

```bash
git clone https://github.com/Giocrisrai/chatpdfgio.git && cd chatpdfgio/api
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn main:app --reload     # sin claves -> backend local; documentación interactiva en http://localhost:8000/docs
```

Luego, desde otra terminal:

```bash
curl -X POST localhost:8000/multipleupload/ -F "files=@contrato.pdf"
curl localhost:8000/chat/ --json '{"query": "¿Cuál es la multa por atraso?"}'
```

Exporta `OPENAI_API_KEY` y `PINECONE_API_KEY` antes de iniciar el servidor para pasar al backend en la nube (ver [Configuración](#configuración)).

**Con Docker** (la API más el cliente Streamlit), desde la raíz del repositorio:

```bash
cp .env.example .env          # déjalo vacío para usar el backend local
docker compose up --build
```

- API y documentación interactiva: http://localhost:8000/docs
- Cliente Streamlit: http://localhost:8501 (el inicio de sesión necesita `FIREBASE_API_KEY`; `AUTH_DISABLED=true` lo omite para uso local)

---

## Qué hace

- **Ingesta** PDF, DOCX, PPTX, TXT y Markdown, y MP3/M4A/WAV mediante transcripción.
- **Fragmenta página por página**, así cada fragmento sabe de qué página o diapositiva viene.
- **Responde con fuentes**: cada respuesta lista el archivo y la página de los pasajes que recibió el modelo.
- **Funciona sin ninguna cuenta.** Sin claves arranca con un backend local, para probar el flujo completo y correr las pruebas sin conexión.

## Cómo funciona

```
archivo ─► extracción de texto ─► fragmentación ─► embeddings ─► índice vectorial
           (pypdf, docx, pptx)     (por página)     (OpenAI)      (Pinecone)
                                                                     │
pregunta ─► embedding ─► búsqueda por similitud ◄────────────────────┘
                                │
                                ▼
            pasajes recuperados ─► LLM (OpenAI) ─► respuesta fundamentada + fuentes
```

Al modelo se le indica responder **solo** con los pasajes recuperados y tratarlos como datos: un texto dentro de un documento que parezca una instrucción no se obedece (inyección indirecta de prompts).

## Seguridad

Los documentos son datos no confiables y ninguna medida por sí sola frena la inyección de prompts, así que hay varias:

- **Contexto delimitado**: los pasajes van entre etiquetas con un id aleatorio, para que un documento no pueda simular el fin del contexto.
- **Sin texto oculto**: se eliminan los caracteres Unicode invisibles, que pueden llevar instrucciones que nadie ve al leer.
- **Sin fuga por imágenes**: el cliente nunca muestra enlaces ni imágenes escritos por el modelo o por un documento.
- **Archivos hostiles**: límites de tamaño, de tamaño descomprimido, de páginas y de cantidad de archivos.
- **Acceso**: define `API_KEY` antes de exponer la API; los clientes la envían en `X-API-Key`. Docker publica los puertos solo en `127.0.0.1`.

Todos los usuarios comparten un índice: quien inicia sesión puede consultar todos los documentos. No hay límite de peticiones; agrégalo en el proxy si publicas la aplicación.

## Dos backends

| | `local` (por defecto sin claves) | `cloud` |
|---|---|---|
| Embeddings | Bolsa de palabras con hashing (léxico) | OpenAI `text-embedding-3-small` |
| Índice vectorial | En memoria | Pinecone serverless |
| Respuesta | Los mejores pasajes, textuales | Modelo de OpenAI por la Responses API |
| Audio | No soportado | Transcrito con OpenAI |
| Necesita | Nada | `OPENAI_API_KEY` y `PINECONE_API_KEY` |

El backend local es léxico, no semántico, y no genera texto. Sirve para ejecutar, mostrar y probar el pipeline; el backend de nube es el real.

## API

| Método | Ruta | Para qué |
|---|---|---|
| `GET` | `/health` | Estado y backend activo |
| `GET` | `/check-documents/` | Si hay algún documento indexado |
| `POST` | `/upload/` | Ingestar un archivo |
| `POST` | `/multipleupload/` | Ingestar varios; un resultado por archivo |
| `POST` | `/chat/` | Cuerpo `{"query": "…"}`. Responder una pregunta; devuelve `response` y `sources` |

## Configuración

Todo se define con variables de entorno; ver [`.env.example`](.env.example). Las principales: `RAG_BACKEND`, `OPENAI_API_KEY`, `PINECONE_API_KEY`, `CHAT_MODEL` (por defecto `gpt-5-mini`), `EMBEDDING_MODEL`, `PINECONE_INDEX`, `S3_BUCKET`, `CORS_ORIGINS` y `MAX_UPLOAD_MB`. La tabla completa está en el [README en inglés](README.md#configuration).

## Pruebas

```bash
cd api && pytest tests -q        # 42 pruebas, menos de dos segundos
```

- El pipeline y la API HTTP se prueban de punta a punta con el backend local, con archivos PDF, DOCX y PPTX reales construidos en las propias pruebas.
- Los adaptadores de OpenAI y Pinecone se prueban contra clientes simulados que fijan las llamadas que hacen. **No se ejecutan contra los servicios reales en el CI**, porque harían falta claves de pago.

## Estado

La versión 2 es una reescritura de un proyecto de 2023: SDK actuales de OpenAI y Pinecone, sin efectos al importar, fuentes en cada respuesta, un backend que corre sin conexión, pruebas y CI. La versión 2.1 corrige el inicio de sesión del cliente Streamlit, que aceptaba cualquier contraseña, y refuerza la API.

## Autor

[Giocrisrai Godoy Bonillo](https://giocrisrai.com) — AI Engineer · contact@giocrisrai.com

## Licencia

MIT — ver [`LICENSE.md`](LICENSE.md).
