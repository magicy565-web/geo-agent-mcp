FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GEO_SKILLS_DIR=/app/skills \
    GEO_WEB_DIR=/app/web
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY skills ./skills
COPY web ./web

RUN pip install --no-cache-dir '.[geo-audit]'
EXPOSE 8000

CMD ["uvicorn", "geo_agent.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
