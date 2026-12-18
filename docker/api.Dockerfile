FROM python:3.15.3-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 TME_DATA_DIR=/data TME_DB=/data/tme.db
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY config config
COPY docs docs
COPY sdk sdk
COPY reports reports
RUN pip install --no-cache-dir -e backend --no-deps \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin tme \
 && mkdir -p /data && chown -R tme:tme /data /app/reports
COPY docker/api-entrypoint.sh /entrypoint.sh
USER tme
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=120s --retries=12 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/readyz')"
ENTRYPOINT ["/entrypoint.sh"]
