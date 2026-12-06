# Vuurwerkwinkel: alleen de Python-standaardbibliotheek, geen extra pakketten.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VUURWERK_DATA=/data \
    VUURWERK_HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin vuurwerk \
    && mkdir /data && chown vuurwerk:vuurwerk /data

COPY server.py startdata.json ./
COPY site ./site

USER vuurwerk
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/winkel', timeout=4)" || exit 1

CMD ["python", "server.py", "--geen-browser"]
