FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY api/ api/
COPY docs/corpus/ docs/corpus/

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/chroma_db /app/logs \
    && chown -R app:app /app

USER app

EXPOSE 8000

CMD ["sh", "-c", "python -m src.rag_indexer && uvicorn api.main:app --host 0.0.0.0 --port 8000"]