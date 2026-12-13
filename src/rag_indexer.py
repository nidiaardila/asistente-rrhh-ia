"""Indexa el corpus de RRHH en Chroma sin duplicar y permite buscar chunks."""
import argparse
import hashlib
import os

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config

CARPETA_CORPUS = str(config.CARPETA_CORPUS)
CARPETA_DB = str(config.CARPETA_VECTORSTORE)
MODELO_EMBEDDINGS = config.MODELO_EMBEDDINGS
CHUNK_SIZE = config.CHUNK_SIZE
CHUNK_OVERLAP = config.CHUNK_OVERLAP


class VectorStoreVacio(Exception):
    """Se lanza cuando Chroma no ha sido indexado o está vacío."""


def cargar_documentos(carpeta=CARPETA_CORPUS):
    documentos = []
    for nombre in sorted(os.listdir(carpeta)):
        if not nombre.endswith(".txt"):
            continue
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, "r", encoding="utf-8") as f:
            contenido = f.read()
        documentos.append(Document(page_content=contenido, metadata={"fuente": nombre}))
        print(f"Cargado: {nombre} ({len(contenido)} caracteres)")
    return documentos


def verificar_integridad(chunks, corpus_original):
    vacios = [i for i, c in enumerate(chunks) if not c.page_content.strip()]
    if vacios:
        raise ValueError(f"Se detectaron chunks vacíos en los índices: {vacios}")
    total_chars_chunks = sum(len(c.page_content) for c in chunks)
    total_chars_corpus = sum(len(d) for d in corpus_original)
    print(f"Integridad | Chunks: {len(chunks)} | Caracteres (corpus/chunks): {total_chars_corpus} / {total_chars_chunks}")


def generar_ids(chunk):
    fuente = chunk.metadata.get("fuente", "desconocida")
    texto = f"{fuente}|{chunk.page_content}".encode("utf-8")
    huella = hashlib.sha256(texto).hexdigest()[:16]
    return f"{fuente}_{huella}"


def indexar_corpus(corpus, persist_directory=CARPETA_DB, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks = splitter.split_documents(corpus)
    verificar_integridad(chunks, [d.page_content for d in corpus])

    chunks_por_id = {generar_ids(chunk): chunk for chunk in chunks}
    config.verificar_api_key()
    embeddings = GoogleGenerativeAIEmbeddings(model=MODELO_EMBEDDINGS)
    vector_store = Chroma(persist_directory=persist_directory, embedding_function=embeddings)

    ids_guardados = set(vector_store.get()["ids"])
    ids_nuevos = [id_ for id_ in chunks_por_id if id_ not in ids_guardados]
    sin_cambios = len(chunks_por_id) - len(ids_nuevos)
    print(f"Chunks nuevos: {len(ids_nuevos)} | Sin cambios: {sin_cambios}")

    if ids_nuevos:
        vector_store.add_documents(
            documents=[chunks_por_id[id_] for id_ in ids_nuevos],
            ids=ids_nuevos,
        )
    else:
        print("No hay chunks nuevos: no se gastaron tokens")

    print(f"Chunks indexados en Chroma: {vector_store._collection.count()}")
    return vector_store


def cargar_vectorstore(persist_directory=CARPETA_DB):
    if not os.path.exists(persist_directory):
        raise VectorStoreVacio("No existe la base vectorial. Ejecuta: python -m src.rag_indexer")
    config.verificar_api_key()
    embeddings = GoogleGenerativeAIEmbeddings(model=MODELO_EMBEDDINGS)
    vector_store = Chroma(persist_directory=persist_directory, embedding_function=embeddings)
    if vector_store._collection.count() == 0:
        raise VectorStoreVacio("La base vectorial está vacía. Ejecuta: python -m src.rag_indexer")
    return vector_store


def buscar_prueba(vector_store, consulta: str, k: int = config.K_POR_DEFECTO):
    docs = vector_store.similarity_search(consulta, k=k)
    print(f"\n-- BÚSQUEDA DE PRUEBA: '{consulta}' (k={k}) --")
    for i, doc in enumerate(docs, start=1):
        fuente = (doc.metadata or {}).get("fuente", "desconocida")
        resumen = " ".join(doc.page_content.split())[:140]
        print(f"[{i}] ({fuente}) {resumen}...")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Indexa el corpus de RRHH en Chroma")
    parser.add_argument("--buscar", type=str, help="Realiza una búsqueda de prueba en Chroma")
    opciones = parser.parse_args()

    if opciones.buscar:
        vs = cargar_vectorstore(CARPETA_DB)
        buscar_prueba(vs, opciones.buscar)
    else:
        documentos = cargar_documentos(CARPETA_CORPUS)
        indexar_corpus(documentos, persist_directory=CARPETA_DB)