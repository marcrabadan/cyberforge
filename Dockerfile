FROM python:3.12.16-alpine3.23
# Keep the distribution package database intact for SBOM and vulnerability scans.
RUN apk upgrade --no-cache && apk add --no-cache ca-certificates
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY cyberforge cyberforge
RUN addgroup -S -g 10001 app && adduser -S -D -u 10001 -G app app && mkdir -p /data && chown 10001:10001 /data
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 CYBERFORGE_DB=/data/cyberforge.db
EXPOSE 8000
CMD ["uvicorn","cyberforge.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","30"]
