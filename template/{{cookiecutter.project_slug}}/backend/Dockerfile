# {{ cookiecutter.project_name }} - Backend Dockerfile
# Multi-stage build for production

# ============================================
# Stage 1: Builder
# ============================================
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install dependencies (vendor/ holds a locally built lich-core wheel during pre-PyPI development / e2e;
# it is empty in normal projects and pip simply falls through to PyPI)
COPY requirements.txt .
COPY vendor/ ./vendor/
ENV PIP_FIND_LINKS=/app/vendor
# Install a vendored lich-core wheel BY PATH first (pre-PyPI / e2e): requirements.txt then sees the exact
# pinned version already installed and never asks PyPI for it (dependency-confusion safe).
RUN if ls vendor/*.whl >/dev/null 2>&1; then pip install --no-cache-dir vendor/*.whl; fi
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ============================================
# Stage 2: Runtime
# ============================================
FROM python:3.12-slim as runtime

# Security: Create non-root user
RUN groupadd -r appgroup && useradd -r -g appgroup appuser

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=appuser:appgroup . .

# Security: Switch to non-root user
USER appuser

# Environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    API_HOST=0.0.0.0 \
    API_PORT=8000

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health', timeout=5).status==200 else 1)" || exit 1

# Run application
CMD ["python", "main.py"]
