"""Pruebas de corpus, indexación sin duplicados (R6) y ServicioRAG simulado."""

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage

from src.prompts import SIN_INFORMACION
from src.rag_cadena import ServicioRAG
from src.rag_indexer import cargar_documentos, indexar_corpus


class EmbeddingsSimulados(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.1, 0.2, 0.3, 0.4]


class RetrieverSimulado:
    def __init__(self, docs):
        self.docs = docs

    def invoke(self, _pregunta: str):
        return self.docs


class VectorStoreSimulado:
    def __init__(self, docs):
        self.docs = docs

    def as_retriever(self, **_kwargs):
        return RetrieverSimulado(self.docs)


class ModeloSimulado:
    def invoke(self, _mensajes):
        return AIMessage(
            content="Tienes derecho a 15 días hábiles de vacaciones [1].",
            usage_metadata={"input_tokens": 50, "output_tokens": 12, "total_tokens": 62},
        )


def test_corpus_tiene_al_menos_tres_documentos():
    docs = cargar_documentos()
    assert len(docs) >= 3


def test_indexar_corpus_no_duplica(tmp_path, monkeypatch):
    monkeypatch.setattr("src.rag_indexer.config.verificar_api_key", lambda: "clave-falsa")
    monkeypatch.setattr(
        "src.rag_indexer.GoogleGenerativeAIEmbeddings",
        lambda **_kwargs: EmbeddingsSimulados(),
    )

    corpus = [
        Document(page_content="Artículo 1: Vacaciones de 15 días hábiles.", metadata={"fuente": "doc1.txt"}),
        Document(page_content="Artículo 2: Permiso de 5 días por matrimonio.", metadata={"fuente": "doc2.txt"}),
    ]

    db_dir = str(tmp_path / "chroma_test")
    vs1 = indexar_corpus(corpus, persist_directory=db_dir, chunk_size=200, chunk_overlap=20)
    conteo_1 = vs1._collection.count()

    vs2 = indexar_corpus(corpus, persist_directory=db_dir, chunk_size=200, chunk_overlap=20)
    conteo_2 = vs2._collection.count()

    assert conteo_1 == 2
    assert conteo_2 == conteo_1


def test_servicio_rag_responde_con_citas_simuladas():
    docs = [Document(page_content="15 días hábiles de vacaciones.", metadata={"fuente": "vacaciones.txt"})]
    servicio = ServicioRAG(vector_store=VectorStoreSimulado(docs), modelo=ModeloSimulado(), registrar=False)

    resultado = servicio.consultar("¿Cuántos días de vacaciones tengo?")
    assert "15 días hábiles" in resultado["respuesta"]
    assert resultado["fuentes"] == ["vacaciones.txt"]
    assert resultado["metricas"]["tokens"]["total"] == 62


def test_servicio_rag_sin_documentos_devuelve_sin_informacion():
    servicio = ServicioRAG(vector_store=VectorStoreSimulado([]), modelo=ModeloSimulado(), registrar=False)
    resultado = servicio.consultar("¿Venden café en la oficina?")
    assert resultado["respuesta"] == SIN_INFORMACION
    assert resultado["fuentes"] == []

def test_servicio_rag_recuerda_historial_por_sesion():
    docs = [Document(page_content="15 días hábiles de vacaciones.", metadata={"fuente": "vacaciones.txt"})]
    servicio = ServicioRAG(vector_store=VectorStoreSimulado(docs), modelo=ModeloSimulado(), registrar=False)

    servicio.consultar("¿Cuántos días de vacaciones tengo?", session_id="s1")
    servicio.consultar("¿Y con cuánta anticipación las pido?", session_id="s1")

    assert len(servicio.historiales["s1"]) == 4
    servicio.limpiar_sesion("s1")
    assert "s1" not in servicio.historiales