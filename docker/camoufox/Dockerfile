FROM python:3.14-slim-trixie

ARG CAMOUFOX_VERSION=0.5.9
ARG CAMOUFOX_BROWSER=158.0.1-beta.41
ENV XDG_CACHE_HOME=/opt/camoufox-cache \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-liberation \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir "camoufox==${CAMOUFOX_VERSION}" "aiohttp==3.13.5" \
    && playwright install-deps firefox \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home renderer

RUN --mount=type=secret,id=github_token,required=false \
    GITHUB_TOKEN="$(cat /run/secrets/github_token 2>/dev/null || true)" \
    camoufox fetch "official/stable/${CAMOUFOX_BROWSER}" \
    && chown -R renderer:renderer "$XDG_CACHE_HOME" \
    && chmod -R a+rX /usr/local/lib/python3.14/site-packages/fpgen/data

WORKDIR /opt/renderer
COPY server.py socks_proxy.py test_socks_proxy.py ./
USER renderer
RUN python -B -m unittest test_socks_proxy
EXPOSE 8191
CMD ["python", "server.py"]
