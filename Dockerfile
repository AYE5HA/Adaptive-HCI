FROM python:3.11-slim

WORKDIR /prototype
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY evaluation ./evaluation
COPY docs ./docs
COPY README.md ./README.md

RUN addgroup --system app && adduser --system --ingroup app app \
    && mkdir -p /data \
    && chown -R app:app /prototype /data

ENV LLM_PROVIDER=mock DATABASE_PATH=/data/adaptive_hci.sqlite3
VOLUME ["/data"]
EXPOSE 8000

USER app
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
