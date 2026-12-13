# Asistente de RRHH y Políticas Internas

Asistente conversacional basado en **RAG (Retrieval-Augmented Generation)** con **LangChain**, **ChromaDB**, **Google Gemini**, **FastAPI** y una interfaz web ligera. Responde consultas sobre políticas internas de Recursos Humanos citando las fuentes del reglamento y registrando métricas de observabilidad.

## Estructura del proyecto

- `docs/corpus/`: Documentos internos de RRHH (`.txt`).
- `src/`: Lógica RAG, prompts, prevención de *prompt injection*, indexación en Chroma y observabilidad (`logs/registro_rag.jsonl`).
- `api/`: Servicio REST con FastAPI (`/salud`, `/consulta`, `/docs`).
- `interfaz/`: Interfaz web ligera conectada a la API.

## Instalación y ejecución local

1. **Crear y activar el entorno virtual:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configurar variables de entorno:**
   ```bash
   cp .env.example .env
   ```
   Edita `.env` y agrega tu `GEMINI_API_KEY`.

3. **Indexar el corpus en ChromaDB:**
   ```bash
   python -m src.rag_indexer
   ```
   Para probar la recuperación de fragmentos:
   ```bash
   python -m src.rag_indexer --buscar "vacaciones"
   ```

4. **Levantar la API (Terminal 1):**
   ```bash
   uvicorn api.main:app --reload --port 8000
   ```
   Documentación interactiva disponible en `http://127.0.0.1:8000/docs`.

5. **Levantar la interfaz web (Terminal 2):**
   ```bash
   uvicorn interfaz.main:app --reload --port 8080
   ```
   Abrir en el navegador: `http://127.0.0.1:8080`.