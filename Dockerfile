FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8900 \
    HOST=0.0.0.0

WORKDIR /app

# Install runtime system dependencies (git and tar required for SDLC and release bundling)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    tar \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application assets and codebase
COPY app/ ./app/
COPY static/ ./static/
COPY data/ ./data/

# Ensure workspace and release storage mountpoints exist
RUN mkdir -p /app/workspaces /app/releases /app/data

EXPOSE 8900

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8900/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8900"]
