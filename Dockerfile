# syntax=docker/dockerfile:1
FROM python:3.12.16-alpine3.23 AS security-build
RUN apk upgrade --no-cache && apk add --no-cache alpine-sdk curl readline-dev
COPY security/build_backports.sh /tmp/build_backports.sh
RUN sh /tmp/build_backports.sh

FROM python:3.12.16-alpine3.23
# Keep the distribution package database intact for SBOM and vulnerability scans.
RUN apk upgrade --no-cache && apk add --no-cache ca-certificates
# Prefer vendor packages; install the locally built signed sqlite-libs backport only while the
# vendor version is below the floor. BuildKit mounts keep the APK, key and script out of image layers.
RUN --mount=type=bind,from=security-build,source=/out/runtime,target=/tmp/backports,ro \
    --mount=type=bind,from=security-build,source=/out/keys,target=/tmp/backport-keys,ro \
    --mount=type=bind,source=security/install_runtime_libs.sh,target=/tmp/install_runtime_libs.sh,ro \
    sh /tmp/install_runtime_libs.sh
WORKDIR /app
COPY requirements.txt requirements-constraints.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY cyberforge cyberforge
RUN addgroup -S -g 10001 app && adduser -S -D -u 10001 -G app app && mkdir -p /data && chown 10001:10001 /data
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 CYBERFORGE_DB=/data/cyberforge.db
EXPOSE 8000
CMD ["uvicorn","cyberforge.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","30"]
