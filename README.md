# Asistente de RRHH y Políticas Internas

Asistente conversacional basado en **RAG (Retrieval-Augmented Generation)** con **LangChain**, **ChromaDB**, **Google Gemini**, **FastAPI** y una interfaz web con memoria de sesión. Responde consultas sobre políticas internas de Recursos Humanos citando el reglamento, bloqueando intentos de *prompt injection* y registrando métricas de observabilidad.

## Estructura del proyecto

- `docs/corpus/`: Documentos internos de RRHH (`.txt`).
- `docs/arquitectura_y_decisiones.md`: Diagramas de arquitectura y flujo + justificaciones técnicas.
- `src/`: Indexación incremental en ChromaDB, cadena RAG/LCEL con memoria, prompts, prevención de *prompt injection* y observabilidad (`logs/registro_rag.jsonl`).
- `api/`: Servicio REST con FastAPI (`/salud`, `/consulta`, `/sesiones/{id}`, `/docs`) y manejo unificado de errores JSON.
- `interfaz/`: Interfaz web ligera con historial de conversación conectada a la API.
- `tests/`: Pruebas automáticas con `pytest` usando modelos y datos simulados.

## Documentación técnica y diagramas

Consulta los diagramas de arquitectura, flujo de consulta y justificaciones técnicas en:
- [Arquitectura y Decisiones Técnicas](docs/arquitectura_y_decisiones.md)

## Ejecución con Docker Compose (recomendado)

1. **Configurar variables de entorno:**
   ```bash
   cp .env.example .env
   ```
   Edita `.env` y coloca tu `GEMINI_API_KEY`. *(El archivo `.env` está en `.gitignore` y nunca entra en la imagen Docker).*

2. **Construir y levantar la API y la interfaz:**
   ```bash
   docker compose up -d --build
   ```
   El contenedor `api` indexa automáticamente el corpus en el volumen `chroma_data` (sin duplicar si ya existe) y expone el servicio en el puerto `8000`.

3. **Verificar que todo está activo:**
   ```bash
   docker compose ps
   ```
   - Interfaz web: `http://127.0.0.1:8080`
   - Documentación API (Swagger): `http://127.0.0.1:8000/docs`
   - Estado de salud: `http://127.0.0.1:8000/salud`

4. **Consultar el registro de observabilidad (JSONL):**
   ```bash
   docker compose exec api cat /app/logs/registro_rag.jsonl
   ```

## Ejecución local (sin Docker)

1. **Crear entorno virtual e instalar dependencias:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configurar `.env` e indexar el corpus:**
   ```bash
   cp .env.example .env
   python -m src.rag_indexer
   python -m src.rag_indexer --buscar "vacaciones"
   ```

3. **Levantar API e interfaz en dos terminales:**
   ```bash
   uvicorn api.main:app --reload --port 8000
   uvicorn interfaz.main:app --reload --port 8080
   ```

## Pruebas automáticas

Las pruebas validan prompts, prevención de inyección, indexación sin duplicados, memoria y endpoints de la API **sin llamar al LLM real**:

```bash
python -m pytest -v
```

## Video demostrativo

- [Enlace al video demostrativo (máx. 5 min)](PENDIENTE_ENLACE_VIDEO)