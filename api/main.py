"""Aplicación principal FastAPI para el Asistente de RRHH."""

from fastapi import FastAPI

from api import errores
from api.esquemas import Consulta, Respuesta
from src.config import CARPETA_VECTORSTORE, verificar_api_key
from src.rag_cadena import obtener_servicio_rag

app = FastAPI(
    title="Asistente de RRHH y Políticas Internas",
    description="API RAG con LangChain, Chroma y Gemini para consultas internas de RRHH.",
    version="1.0.0",
)

errores.registrar(app)


@app.get("/")
def raiz() -> dict:
    return {
        "servicio": "Asistente de RRHH y Políticas Internas",
        "documentacion": "/docs",
        "salud": "/salud",
    }


@app.get("/salud")
def salud() -> dict:
    try:
        verificar_api_key()
        api_key_ok = True
    except Exception:
        api_key_ok = False

    indice_listo = CARPETA_VECTORSTORE.exists() and any(CARPETA_VECTORSTORE.iterdir())
    return {
        "estado": "ok" if (api_key_ok and indice_listo) else "degradado",
        "api_key_configurada": api_key_ok,
        "indice_chroma_listo": indice_listo,
    }


@app.post("/consulta", response_model=Respuesta)
def consultar(datos: Consulta) -> dict:
    rag = obtener_servicio_rag()
    return rag.consultar(datos.pregunta, k=datos.k, session_id=datos.session_id)


@app.delete("/sesiones/{session_id}")
def limpiar_sesion(session_id: str) -> dict:
    obtener_servicio_rag().limpiar_sesion(session_id)
    return {"estado": "ok", "mensaje": "Historial de conversación reiniciado."}