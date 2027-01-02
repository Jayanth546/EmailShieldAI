# ============================================================
# STAGE 1: BUILDER
# ============================================================

FROM python:3.14-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    VIRTUAL_ENV=/opt/venv

ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

WORKDIR /app

# Install build dependencies required by Pillow and Python packages.
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        build-essential \
        git \
        libjpeg-dev \
        zlib1g-dev && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create an isolated Python environment.
RUN python -m venv "${VIRTUAL_ENV}"

# Install Python dependencies.
COPY requirements.txt .

RUN python -m pip install --no-cache-dir --upgrade \
        pip \
        "setuptools>=83.0.0" && \
    python -m pip install --no-cache-dir -r requirements.txt && \
    python -m pip install --no-cache-dir --upgrade \
        "msgpack>=1.2.1" \
        "setuptools>=83.0.0" && \
    python -c "import pathlib, pip; (pathlib.Path(pip.__file__).parent / '_vendor' / 'bom.cdx.json').unlink(missing_ok=True)"

# ============================================================
# STAGE 2: PRODUCTION RUNTIME
# ============================================================

FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv

ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

WORKDIR /app

# Install runtime libraries only.
# Build tools and development headers stay in the builder stage.
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        libjpeg62-turbo \
        zlib1g \
        libstdc++6 \
        libgomp1 \
        libfreetype6 \
        libpng16-16 && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create a non-root application user.
RUN useradd \
    --create-home \
    --shell /usr/sbin/nologin \
    appuser

# Copy the installed Python environment from the builder.
COPY --from=builder /opt/venv /opt/venv

# Copy application source with correct ownership.
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser ml ./ml

# Create application data directories.
RUN mkdir -p /app/data /app/reports && \
    chown -R appuser:appuser /app

# Run application without root privileges.
USER appuser

EXPOSE 8000

# Application health check.
HEALTHCHECK --interval=30s \
    --timeout=5s \
    --start-period=10s \
    --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

# Start FastAPI.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
