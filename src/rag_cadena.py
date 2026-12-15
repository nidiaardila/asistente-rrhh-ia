from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnablePassthrough

from src import config
from src.llm import obtener_modelo_chat
from src.metricas import guardar_jsonl, medir, resumir_uso
from src.prevencion_prompt_inyection import filtrar_documentos, validar_pregunta
from src.prompts import PROMPT_RAG, SIN_INFORMACION, VERSION_PROMPT_RAG
from src.rag_indexer import cargar_vectorstore
from src.utilidades import extraer_texto, formatear_contexto, fuentes_unicas

MAX_MENSAJES_HISTORIAL = 6  # Guarda los últimos 3 turnos (pregunta + respuesta)


class ServicioRAG:
    def __init__(
        self,
        vector_store: Any,
        modelo: Any,
        k: int = config.K_POR_DEFECTO,
        tipo_busqueda: str = config.TIPO_BUSQUEDA,
        registrar: bool = True,
    ) -> None:
        self.vector_store = vector_store
        self.modelo = modelo
        self.k = k
        self.tipo_busqueda = tipo_busqueda
        self.registrar = registrar
        self.historiales: dict[str, list[Any]] = {}

    def limpiar_sesion(self, session_id: str) -> None:
        self.historiales.pop(session_id, None)

    def consultar(self, pregunta: str, k: int | None = None, session_id: str | None = None) -> dict:
        tiempos: dict[str, float] = {}
        k_efectivo = k or self.k

        with medir(tiempos, "seguridad"):
            validar_pregunta(pregunta)

        historial = list(self.historiales.get(session_id, [])) if session_id else []
        preguntas_previas = [m.content for m in historial if isinstance(m, HumanMessage)]
        consulta_busqueda = f"{preguntas_previas[-1]} {pregunta}" if preguntas_previas else pregunta

        with medir(tiempos, "busqueda"):
            retriever = self.vector_store.as_retriever(
                search_type=self.tipo_busqueda,
                search_kwargs={"k": k_efectivo},
            )
            documentos = retriever.invoke(consulta_busqueda)

        with medir(tiempos, "armado_prompt"):
            documentos, descartados = filtrar_documentos(documentos)
            contexto, citas = formatear_contexto(documentos)
            mensajes = PROMPT_RAG.invoke(
                {"contexto": contexto, "pregunta": pregunta, "historial": historial}
            )

        mensaje_ia = None
        with medir(tiempos, "generacion"):
            if documentos:
                mensaje_ia = self.modelo.invoke(mensajes)

        respuesta = extraer_texto(mensaje_ia.content) if mensaje_ia else SIN_INFORMACION
        tokens, costo = resumir_uso(getattr(mensaje_ia, "usage_metadata", None))

        if session_id:
            nuevo_historial = historial + [
                HumanMessage(content=pregunta),
                AIMessage(content=respuesta),
            ]
            self.historiales[session_id] = nuevo_historial[-MAX_MENSAJES_HISTORIAL:]

        resultado = {
            "respuesta": respuesta,
            "fuentes": fuentes_unicas(citas),
            "citas": citas,
            "metricas": {
                "tiempo_ms": {etapa: round(seg * 1000, 2) for etapa, seg in tiempos.items()},
                "tiempo_total_ms": round(sum(tiempos.values()) * 1000, 2),
                "tokens": tokens,
                "costo_estimado_usd": costo,
                "k": k_efectivo,
                "chunks_descartados": len(descartados),
                "version_prompt": VERSION_PROMPT_RAG,
            },
        }

        if self.registrar:
            self._guardar_registro(pregunta, resultado)
        return resultado

    @staticmethod
    def _guardar_registro(pregunta: str, resultado: dict) -> None:
        registro = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "pregunta": pregunta,
            "respuesta": resultado["respuesta"],
            "fuentes": resultado["fuentes"],
            **resultado["metricas"],
        }
        try:
            guardar_jsonl(registro, "registro_rag.jsonl")
        except OSError as error:
            print(f"No se pudo guardar el registro RAG: {error}")


def construir_cadena_lcel(retriever: Runnable, modelo: Any) -> Runnable:
    """Cadena LCEL con operador | (pipe) que combina retriever, prompt y modelo."""
    solo_contexto = RunnableLambda(lambda docs: formatear_contexto(docs)[0])
    return (
        {"contexto": retriever | solo_contexto, "pregunta": RunnablePassthrough()}
        | PROMPT_RAG
        | modelo
        | RunnableLambda(lambda msg: extraer_texto(getattr(msg, "content", msg)))
        | StrOutputParser()
    )


@lru_cache(maxsize=1)
def obtener_servicio_rag() -> ServicioRAG:
    return ServicioRAG(vector_store=cargar_vectorstore(), modelo=obtener_modelo_chat())