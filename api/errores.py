"""Manejadores de error unificados en formato JSON para la API."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import ConfiguracionError
from src.prevencion_prompt_inyection import IntentoDeInyeccionError
from src.rag_indexer import VectorStoreVacio


def _respuesta_error(estado: int, codigo: str, mensaje: str, detalle: str | None = None) -> JSONResponse:
    cuerpo = {"codigo": codigo, "mensaje": mensaje}
    if detalle:
        cuerpo["detalle"] = detalle
    return JSONResponse(status_code=estado, content=cuerpo)


def registrar(app: FastAPI) -> None:
    @app.exception_handler(IntentoDeInyeccionError)
    async def manejar_inyeccion(_: Request, exc: IntentoDeInyeccionError) -> JSONResponse:
        return _respuesta_error(400, "intento_inyeccion", str(exc))

    @app.exception_handler(RequestValidationError)
    async def manejar_validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        errores = exc.errors()
        primer_msg = errores[0].get("msg", "Entrada inválida") if errores else "Entrada inválida"
        return _respuesta_error(422, "validacion_fallida", "La petición no cumple el formato esperado.", primer_msg)

    @app.exception_handler(VectorStoreVacio)
    async def manejar_vector_vacio(_: Request, exc: VectorStoreVacio) -> JSONResponse:
        return _respuesta_error(503, "indice_no_disponible", str(exc))

    @app.exception_handler(ConfiguracionError)
    async def manejar_config(_: Request, exc: ConfiguracionError) -> JSONResponse:
        return _respuesta_error(503, "configuracion_incompleta", str(exc))

    @app.exception_handler(StarletteHTTPException)
    async def manejar_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        codigos = {404: "no_encontrado", 405: "metodo_no_permitido"}
        codigo = codigos.get(exc.status_code, "error_http")
        return _respuesta_error(exc.status_code, codigo, str(exc.detail))

    @app.exception_handler(Exception)
    async def manejar_inesperado(_: Request, __: Exception) -> JSONResponse:
        return _respuesta_error(500, "error_interno", "Ocurrió un error inesperado procesando la consulta.")