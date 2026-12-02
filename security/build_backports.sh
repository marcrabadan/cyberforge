#!/bin/sh
# Temporary, source-based Alpine 3.23 backport of sqlite-libs. No cross-release binary packages.
# OpenSSL is no longer backported: Alpine 3.23 ships vendor openssl 3.5.10-r0, whose secfixes
# include every CVE the former local 3.5.9-r100 build patched (see docs/security-backports.md).
# All upstream sources and recipe revisions are pinned.
set -eu
umask 022
export PACKAGER="CyberForge local security backports <backports@cyberforge.invalid>"
# abuild runs as root only inside this disposable build stage. Its default
# privilege helper is intended for unprivileged host builds.
test "$(id -u)" -eq 0
export SUDO_APK=apk
export REPODEST=/out/packages
export JOBS=4
export MAKEFLAGS="-j4"
mkdir -p /out/packages /out/keys /work/main/sqlite
# A build-local key signs the APKs. Only its public half enters the final stage.
abuild-keygen -a -n
# No privilege escalation is needed to install a public key as build-stage root.
# Keep verification enabled for both the build repository and final APK install.
set -- "$HOME"/.abuild/*.rsa.pub
test "$#" -eq 1
test -s "$1"
install -m 0644 "$1" "/etc/apk/keys/${1##*/}"
install -m 0644 "$1" "/out/keys/${1##*/}"
test -s "$HOME/.abuild/abuild.conf"
echo "PASS: build-local signing key initialized"
fetch() {
  curl --fail --silent --show-error --location --proto '=https' --retry 3 "$1" -o "$2"
}
sqlite_recipe=107c339ab65d5c62d8ee0e8752f628dcacc4987a
fetch "https://raw.githubusercontent.com/alpinelinux/aports/$sqlite_recipe/main/sqlite/APKBUILD" /work/main/sqlite/APKBUILD
python - <<'PY'
from pathlib import Path
q=Path("/work/main/sqlite/APKBUILD")
s=q.read_text()
assert "pkgver=3.54.1\n" in s and "pkgrel=0\n" in s
# Distinct local package revision, not a fictional upstream release version.
q.write_text(s.replace("pkgrel=0\n","pkgrel=100\n",1))
PY
# abuild verifies pinned upstream tarball checksums. SQLite's vendor amalgamation
# recipe lacks its test suite, so runtime and image tests cover the upgrade.
(cd /work/main/sqlite && abuild -F -r)
# Copy only the required signed library APK. Do not copy the CLI, build tools or key.
mkdir -p /out/runtime
arch=$(apk --print-arch)
cp "/out/packages/main/$arch/sqlite-libs-3.54.1-r100.apk" /out/runtime/
(cd /out/runtime && sha256sum ./*.apk > SHA256SUMS)
