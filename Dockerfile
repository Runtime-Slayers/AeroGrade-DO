# Non-root OCI container with SHA-256 hash-pinned Python dependencies
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --gid 10001 aerograde && \
    useradd --uid 10001 --gid aerograde --shell /bin/false --create-home aerograde

WORKDIR /app

COPY requirements/base.txt /app/requirements/base.txt
RUN pip install --require-hashes -r /app/requirements/base.txt

COPY pyproject.toml README.md LICENSE MANIFEST.in CITATION.cff codemeta.json /app/
COPY aerograde_do /app/aerograde_do
COPY configs /app/configs

RUN pip install --no-deps --no-build-isolation . && \
    chown -R aerograde:aerograde /app

USER aerograde

ENTRYPOINT ["aerograde-do"]
CMD ["info"]
