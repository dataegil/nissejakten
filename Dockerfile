FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 1000 --user-group --no-create-home --shell /usr/sbin/nologin nisse \
    && mkdir -p /data && chown nisse:nisse /data

COPY app ./app
COPY static ./static
# Eksempelkalenderen kopieres inn første gang hvis det ikke finnes noen kalendere
COPY eksempel /app/eksempel
COPY docker-entrypoint.sh /docker-entrypoint.sh

ARG VERSION=dev
ENV NISSEJAKTEN_VERSION=$VERSION

# Kjører som vanlig bruker (uid 1000). Datamappa må eies av uid 1000 (install.sh fikser det).
USER nisse
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:8000", "--access-logfile", "-", "--worker-tmp-dir", "/tmp", "app.main:create_app()"]
