# SPDX-License-Identifier: GPL-3.0-or-later
# Bauen aus dem Ordner web: docker build -f server/Dockerfile .
FROM node:24-slim AS seiten
WORKDIR /seiten
COPY seiten/package.json seiten/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY seiten .
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# Eigener Benutzer ohne Rechte; ein neues Volume uebernimmt den Besitzer von /ablage
RUN useradd --uid 10001 --no-create-home akufora && mkdir /ablage && chown akufora /ablage
WORKDIR /app
COPY server/pyproject.toml .
COPY server/src src
RUN pip install .
COPY --from=seiten /seiten/dist /seiten
ENV AKUFORA_WEB_SEITEN=/seiten
USER akufora
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/zustand', timeout=4)"
# Ein Prozess: Bremse und Uebertragungssperre stehen im Speicher. Erreichbar ist er nur ueber Caddy,
# daher darf jeder Absender im Netz die Adresse des Besuchers angeben.
CMD ["uvicorn", "--factory", "akufora_web.app:aus_der_umgebung", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
