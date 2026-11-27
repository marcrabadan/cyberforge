# syntax=docker/dockerfile:1
FROM python:3.12.16-alpine3.23 AS security-build
RUN apk upgrade --no-cache && apk add --no-cache alpine-sdk curl perl linux-headers readline-dev
COPY security/build_backports.sh /tmp/build_backports.sh
RUN sh /tmp/build_backports.sh

FROM python:3.12.16-alpine3.23
# Keep the distribution package database intact for SBOM and vulnerability scans.
RUN apk upgrade --no-cache && apk add --no-cache ca-certificates
# Install locally built signed packages without introducing an untrusted repository.
# BuildKit mounts keep the APK archives and transient public key out of image layers.
RUN --mount=type=bind,from=security-build,source=/out/runtime,target=/tmp/backports,ro \
    --mount=type=bind,from=security-build,source=/out/keys,target=/tmp/backport-keys,ro \
    set -eux; \
    (cd /tmp/backports && sha256sum -c SHA256SUMS); \
    cp /tmp/backport-keys/*.rsa.pub /etc/apk/keys/; \
    apk add --no-cache /tmp/backports/libcrypto3-3.5.9-r100.apk /tmp/backports/libssl3-3.5.9-r100.apk /tmp/backports/sqlite-libs-3.54.1-r100.apk; \
    for key in /tmp/backport-keys/*.rsa.pub; do rm "/etc/apk/keys/${key##*/}"; done; \
    for pkg in libcrypto3-3.5.9-r100 libssl3-3.5.9-r100 sqlite-libs-3.54.1-r100; do apk info -v | grep -Fx "$pkg"; done; \
    python -c 'import ssl,sqlite3,shutil; assert ssl.OPENSSL_VERSION_INFO[:3]==(3,5,9); assert sqlite3.sqlite_version_info>=(3,54,1); assert shutil.which("sqlite3") is None; print(ssl.OPENSSL_VERSION,sqlite3.sqlite_version)'
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY cyberforge cyberforge
RUN addgroup -S -g 10001 app && adduser -S -D -u 10001 -G app app && mkdir -p /data && chown 10001:10001 /data
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 CYBERFORGE_DB=/data/cyberforge.db
EXPOSE 8000
CMD ["uvicorn","cyberforge.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","30"]
