FROM mcr.microsoft.com/playwright/python:v1.53.0-jammy

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY unified_webapp/requirements.txt /app/unified_webapp/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /app/unified_webapp/requirements.txt

COPY unified_webapp /app/unified_webapp

WORKDIR /app/unified_webapp

ENV PORT=8080
EXPOSE 8080

CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-8080} --workers ${GUNICORN_WORKERS:-2} --threads ${GUNICORN_THREADS:-4} --timeout ${GUNICORN_TIMEOUT:-120} app:app"]
