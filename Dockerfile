FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /srv/site

# dependencies first, so changing the content does not reinstall them
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY settings.example.toml ./
COPY app app
COPY public_html public_html
COPY blog blog

RUN useradd --system --uid 1000 site \
    && mkdir .cache \
    && chown site .cache
USER site

# the settings come from the example file, overridden by environment
# variables (e.g. SCRAPER_TOKEN), see compose.yaml
ENV PATH="/srv/site/.venv/bin:$PATH" \
    SETTINGS_FILE=/srv/site/settings.example.toml \
    PYTHONUNBUFFERED=1

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]

# nginx terminates TLS in front of the app; the port is published only on the
# VPS loopback (compose.yaml), so the X-Forwarded-* headers can be trusted
CMD ["uvicorn", "--factory", "app.main:create_app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", \
     "--no-server-header"]
