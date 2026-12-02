#!/bin/sh
# Temporary, source-based Alpine 3.23 backports. No cross-release binary packages.
# All upstream sources and recipe/patch revisions are pinned.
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
mkdir -p /out/packages /out/keys /work/main/openssl /work/main/sqlite /work/patches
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
# The Alpine 3.22 recipe already backports the 107493 and 124709 fixes.
# Build it from source against the 3.23 builder, not the 3.22 package repository.
openssl_recipe=f08157816b73e90320b4958932dccf76c6412bd1
sqlite_recipe=107c339ab65d5c62d8ee0e8752f628dcacc4987a
for name in APKBUILD auxv.patch CVE-2026-88822.patch CVE-2026-88823.patch CVE-2026-95691.patch CVE-2026-95692.patch CVE-2026-107496.patch CVE-2026-107493.patch CVE-2026-124709.patch; do
  fetch "https://raw.githubusercontent.com/alpinelinux/aports/$openssl_recipe/main/openssl/$name" "/work/main/openssl/$name"
done
fetch "https://raw.githubusercontent.com/alpinelinux/aports/$sqlite_recipe/main/sqlite/APKBUILD" /work/main/sqlite/APKBUILD
# Fetch immutable upstream commits and extract their actual parent diffs.
# The SHA pins the tree and its parent. Never apply a floating branch patch.
git init -q /work/patches
git -C /work/patches remote add origin https://github.com/openssl/openssl.git
while read -r cve sha; do
  git -C /work/patches fetch --quiet --no-tags --depth=2 origin "$sha"
  test "$(git -C /work/patches rev-parse FETCH_HEAD)" = "$sha"
  git -C /work/patches diff --binary "$sha^" "$sha" > "/work/main/openssl/$cve.patch"
  test -s "/work/main/openssl/$cve.patch"
done <<'PATCHES'
CVE-2026-121482 468c287cf451a834b370b69ab321b8ffdfac23aa
CVE-2026-107494 734c6cd7444bdbf589bfec917e47598c1b21ddd3
CVE-2026-84786 1ad851363d5b8588b0d40edcc045fd633e93f0c2
PATCHES
python - <<'PY'
from pathlib import Path
import hashlib
root=Path("/work/main/openssl")
p=root/"APKBUILD"
s=p.read_text()
assert "pkgver=3.5.9\n" in s and "pkgrel=2\n" in s
assert "CVE-2026-107493.patch" in s and "CVE-2026-124709.patch" in s
# Distinct local package revision, not a fictional upstream release version.
s=s.replace("pkgrel=2\n","pkgrel=100\n",1)
names=["CVE-2026-121482.patch","CVE-2026-107494.patch","CVE-2026-84786.patch"]
marker="\tCVE-2026-124709.patch\n\t\""
assert marker in s
s=s.replace(marker,"\tCVE-2026-124709.patch\n"+"\n".join("\t"+n for n in names)+"\n\t\"",1)
# Keep all original release/archive and vendor-patch checksums.
end=s.rfind('\n"')
assert end>s.index('sha512sums="')
s=s[:end]+"\n"+"\n".join(hashlib.sha512((root/n).read_bytes()).hexdigest()+"  "+n for n in names)+s[end:]
s=s.replace("\tmake test\n","\tmake test HARNESS_JOBS=4\n")
p.write_text(s)
q=Path("/work/main/sqlite/APKBUILD")
s=q.read_text()
assert "pkgver=3.54.1\n" in s and "pkgrel=0\n" in s
q.write_text(s.replace("pkgrel=0\n","pkgrel=100\n",1))
PY
# abuild verifies pinned upstream tarball and patch checksums. Its normal check
# phase runs the vendor OpenSSL test suite (parallelized); SQLite's vendor
# amalgamation recipe lacks its test suite, so runtime tests cover the upgrade.
(cd /work/main/openssl && abuild -F -r)
(cd /work/main/sqlite && abuild -F -r)
# Copy only required signed library APKs. Do not copy the CLI, build tools or key.
mkdir -p /out/runtime
arch=$(apk --print-arch)
for name in libcrypto3-3.5.9-r100 libssl3-3.5.9-r100 sqlite-libs-3.54.1-r100; do
  cp "/out/packages/main/$arch/$name.apk" /out/runtime/
done
(cd /out/runtime && sha256sum ./*.apk > SHA256SUMS)
