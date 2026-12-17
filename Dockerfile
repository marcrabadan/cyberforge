# syntax=docker/dockerfile:1
FROM python:3.12.16-alpine3.23
# Keep the distribution package database intact for SBOM and vulnerability scans.
RUN apk upgrade --no-cache && apk add --no-cache ca-certificates
# Vendor OpenSSL at or above its floor; SQLite removed (REL-01, D-14: the image uses PostgreSQL
# only). The script is bind-mounted, so it is not part of any image layer.
RUN --mount=type=bind,source=security/install_runtime_libs.sh,target=/tmp/install_runtime_libs.sh,ro \
    sh /tmp/install_runtime_libs.sh
WORKDIR /app
COPY requirements.txt requirements-constraints.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY cyberforge cyberforge
COPY website website
RUN addgroup -S -g 10001 app && adduser -S -D -u 10001 -G app app && mkdir -p /data && chown 10001:10001 /data
USER 10001
# No database default: CYBERFORGE_DATABASE_URL (PostgreSQL) is required at runtime.
ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["uvicorn","cyberforge.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","30"]
