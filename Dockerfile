FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp \
    PORT=8900 \
    HOST=0.0.0.0

WORKDIR /app

# Install runtime dependencies for Git/release workflows and Linux sandboxed
# agent/test execution. util-linux provides prlimit.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    tar \
    bubblewrap \
    util-linux \
    openssl \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application assets and codebase
COPY app/ ./app/
COPY static/ ./static/

# Ensure workspace and release storage mountpoints exist
RUN mkdir -p /app/workspaces /app/releases /app/data

# The service handles project-controlled files and test workloads. Keep the
# default image identity unprivileged; Compose may override it to match bind
# mount ownership on the host.
RUN groupadd --gid 10001 aisdo \
    && useradd --uid 10001 --gid 10001 --home-dir /app --no-create-home --shell /usr/sbin/nologin aisdo \
    && chown -R 10001:10001 /app/data /app/workspaces /app/releases
USER 10001:10001

EXPOSE 8900

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8900/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8900"]
