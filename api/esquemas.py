"""Esquemas Pydantic para validar entradas y salidas de la API."""

from pydantic import BaseModel, Field, field_validator


class Consulta(BaseModel):
    pregunta: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Pregunta sobre políticas internas o recursos humanos.",
        examples=["¿Cuántos días de vacaciones tengo al año?"],
    )
    k: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Cantidad opcional de fragmentos a recuperar.",
    )

    session_id: str | None = Field(
        default=None,
        max_length=64,
        description="Identificador opcional de sesión para mantener memoria conversacional.",
    )

    @field_validator("pregunta")
    @classmethod
    def no_solo_espacios(cls, valor: str) -> str:
        limpio = valor.strip()
        if len(limpio) < 3:
            raise ValueError("La pregunta debe tener al menos 3 caracteres útiles.")
        return limpio


class Cita(BaseModel):
    numero: int
    fuente: str
    fragmento: str


class Metricas(BaseModel):
    tiempo_ms: dict[str, float]
    tiempo_total_ms: float
    tokens: dict[str, int] | None = None
    costo_estimado_usd: float | None = None
    k: int
    chunks_descartados: int
    version_prompt: str


class Respuesta(BaseModel):
    respuesta: str
    fuentes: list[str]
    citas: list[Cita]
    metricas: Metricas