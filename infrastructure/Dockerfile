# PixelBench: API + web app + benchmark runner in one image.
# Build:  docker compose build      Run: docker compose up
FROM node:22-bookworm-slim AS web
WORKDIR /src/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright TORCH_HOME=/opt/torch \
    PIXELBENCH_DATA_DIR=/data
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-liberation fonts-dejavu-core fontconfig \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY pixelbench ./pixelbench
# CPU-only torch for LPIPS; Chromium version is pinned by the installed Playwright version.
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu \
 && pip install -e ".[lpips,anthropic]" \
 && python -m playwright install --with-deps chromium \
 && python -c "import lpips; lpips.LPIPS(net='alex', verbose=False)" \
 && chmod -R a+rX /opt/ms-playwright /opt/torch
COPY benchmarks ./benchmarks
# Re-render the public references inside this pinned environment (fonts/browser).
RUN pixelbench generate --core
COPY --from=web /src/apps/web/dist ./apps/web/dist
RUN useradd -m -u 10001 pixelbench && mkdir -p /data && chown pixelbench /data
USER pixelbench
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["pixelbench", "serve", "--host", "0.0.0.0", "--port", "8000"]
