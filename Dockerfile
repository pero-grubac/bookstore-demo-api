# Keep the Python version in step with PYTHON_VERSION in the CI workflows.
FROM python:3.12.16-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /code

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY docker/start.sh ./docker/start.sh

RUN useradd --create-home appuser
USER appuser

# Render sets PORT; locally the API listens on 8000.
EXPOSE 8000

# API and Celery worker in one container (see docker/start.sh). Migrations
# never run here in production: they have their own workflow.
CMD ["bash", "docker/start.sh", "all"]
