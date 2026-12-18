FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 TME_DATA_DIR=/data TME_DB=/data/tme.db
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY config config
COPY docs docs
COPY sdk sdk
COPY reports reports
RUN pip install --no-cache-dir -e backend --no-deps && mkdir -p /data
COPY docker/api-entrypoint.sh /entrypoint.sh
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=60 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/v1/health')"
ENTRYPOINT ["/entrypoint.sh"]
