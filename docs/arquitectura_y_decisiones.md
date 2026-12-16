# Arquitectura, Flujo y Decisiones Técnicas

## 1. Diagrama de arquitectura

```mermaid
flowchart LR
    U["Colaborador (Navegador)"] -->|HTTP :8080| UI["Interfaz Web (FastAPI + HTML/JS)"]
    UI -->|POST /consulta :8000| API["API REST (FastAPI + Pydantic)"]
    API --> SEC["Seguridad 3 Capas (prevencion_prompt_inyection.py)"]
    API --> RAG["ServicioRAG / Cadena LCEL + Memoria (rag_cadena.py)"]
    RAG -->|Búsqueda k=4| DB[("ChromaDB (Volumen chroma_data)")]
    RAG -->|Prompt + Historial + Contexto| LLM["Google Gemini (gemini-3.5-flash-lite)"]
    RAG -->|Métricas JSONL| LOGS[("Logs (Volumen logs_data)")]
```

---

## 2. Diagrama de flujo de una consulta

```mermaid
flowchart TD
    A["1. Usuario envía pregunta + session_id en POST /consulta"] --> B{"2. Validación Pydantic (esquemas.py)"}
    B -->|Vacía o < 3 chars| E422["Error 422 JSON unificado"]
    B -->|Válida| C{"3. Capa 1: Detección de patrones (validar_pregunta)"}
    C -->|Patrón sospechoso| E400["Error 400: intento_inyeccion"]
    C -->|Limpia| M["4. Recupera historial de sesión (máx. 6 mensajes)"]
    M --> D["5. Búsqueda en ChromaDB (k=4, similarity)"]
    D --> F["6. Capa 2: Filtrado de chunks (filtrar_documentos)"]
    F --> G{"¿Hay chunks seguros?"}
    G -->|No| H["Respuesta fija SIN_INFORMACION"]
    G -->|Sí| I["7. Capa 3: Prompt con roles separados, historial y &lt;contexto&gt;"]
    I --> J["8. Llamada a Gemini (ChatGoogleGenerativeAI)"]
    J --> K["9. Actualiza memoria y guarda métricas en registro_rag.jsonl"]
    K --> L["10. Respuesta JSON con citas y métricas"]
```

---

## 3. Justificación de decisiones técnicas (R3 y R9)

### Técnicas de LangChain elegidas (R3: RAG + Cadena LCEL)
- **RAG (`src/rag_indexer.py` y `src/rag_cadena.py`):** Las políticas internas de RRHH cambian con frecuencia y contienen plazos exactos (días de vacaciones, permisos, topes de seguro). Usar RAG evita que el modelo invente reglas y permite citar el archivo fuente exacto.
- **Cadena LCEL (`construir_cadena_lcel`):** Se usa el operador `|` (*pipe*) de LangChain para encadenar `retriever -> formateo de contexto -> PROMPT_RAG -> modelo -> StrOutputParser`, manteniendo el flujo declarativo, modular y fácil de probar.
- **Memoria conversacional por sesión:** `ServicioRAG` conserva los últimos 6 mensajes (3 turnos) por `session_id` usando `MessagesPlaceholder` en `PROMPT_RAG`, permitiendo preguntas de seguimiento naturales sin repetir el tema.
- **Por qué no se usó un agente:** Todas las consultas siguen un flujo predecible sobre el reglamento interno; agregar un agente con herramientas añadiría latencia y costo innecesarios.

### Modelo de chat y embeddings
- **`MODELO_CHAT = gemini-3.5-flash-lite`:** Elegido por su baja latencia y bajo costo por millón de tokens (`$0.30` entrada / `$2.50` salida), ideal para respuestas rápidas de soporte interno.
- **`MODELO_EMBEDDINGS = models/gemini-embedding-001`:** Genera vectores semánticos compatibles con las consultas en español de RRHH.

### Parámetros de fragmentación y recuperación
- **`chunk_size = 600` y `chunk_overlap = 80`:** Los artículos de políticas de RRHH son cortos (entre 250 y 550 caracteres). Un tamaño de `600` mantiene cada artículo completo en un solo chunk, y el solapamiento de `80` caracteres evita cortar reglas justo en el límite.
- **`k = 4` y `tipo_busqueda = "similarity"`:** Recuperar los 4 fragmentos más similares entrega suficiente contexto sin saturar el prompt ni encarecer el consumo de tokens.
- **Indexación incremental por huella SHA-256:** Cada chunk se identifica por `fuente + hash`, de modo que re-ejecutar `python -m src.rag_indexer` no duplica documentos ni gasta tokens en embeddings si el corpus no cambió.

### Seguridad y observabilidad
- **Prevención de *prompt injection* en 3 capas:**
  1. Validación previa de la pregunta con expresiones regulares (`validar_pregunta`).
  2. Filtrado de chunks recuperados antes de armar el prompt (`filtrar_documentos`).
  3. Separación estricta de roles (`system` vs `human`) y delimitación explícita del contexto con etiquetas `<contexto>...</contexto>`.
- **Observabilidad (`src/metricas.py`):** Cada consulta guarda en `logs/registro_rag.jsonl` su marca temporal, pregunta, fuentes, latencia por etapa (`seguridad`, `busqueda`, `armado_prompt`, `generacion`), tokens consumidos y costo estimado en USD.