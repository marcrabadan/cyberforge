# Temporary runtime library backports (2026-11-27, OpenSSL retired 2026-12-02, SQLite removed 2026-12-03)

## 2026-12-03: SQLite removed from the production image; no backports remain

This section adds to the record below; the earlier sections are unchanged.

**Change (`6d67909`).** The image no longer ships SQLite, so CVE-2026-119586 has no package to match.
- `security/install_runtime_libs.sh` re-declares Python's apk virtual package `.python-rundeps`
  without `so:libsqlite3.so.0`. apk then purges `sqlite-libs` (CI log: `Purging sqlite-libs
  (3.53.4-r0)`), so the package database, SBOM and scanner see the same contents as the filesystem.
  The script also deletes `lib-dynload/_sqlite3*.so` and the stdlib `sqlite3` package, and fails the
  build if any SQLite package, file or importable module remains. The OpenSSL floor (≥ 3.5.10, no
  `-r100` package) is kept.
- `security/build_backports.sh` is deleted. No locally built package remains in the image.
- The image is PostgreSQL-only and refuses to start without `CYBERFORGE_DATABASE_URL`. Source installs
  keep SQLite for development and tests; `python -m cyberforge.migrate` runs from a source install.

**Gate.** Unchanged: `severity-cutoff: high`, `only-fixed: false`, `fail-build: true`. No ignore rule,
VEX or exception.

**Result.** CI run 47207728139 (pull request #9) and 47207717962 (push): every job succeeds. Image
`sha256:d574492516cf88af5b7b96861301ced54192f93d26976fbcd4a28eea5d32cba9` is the same ID in build,
runtime smoke, image evidence, scanner read and scan summary. Grype 0.122.1 (DB v6.1.10) reports 23
matches across 99 packages, none High or Critical. Details:
`docs/reviews/phase-3-remediation/VERIFICATION_EVIDENCE.md` §4a.

**Authority.** Implemented at the repository owner's request in the authoring session, and recorded
as the D-14 decision in `docs/reviews/PRODUCT_OWNER_DECISIONS.md` §3 on 2026-12-03 (owner acting as
security owner).

## 2026-12-02: OpenSSL backport retired; SQLite backport kept behind a version floor

**Trigger.** CI on `main` and PR #7 failed in both image builds (`test` › Build container, and `kubernetes-isolation` › `verify_controller.sh`). There were two problems:
1. **The runtime assertion could never pass (root cause).** `ssl.OPENSSL_VERSION_INFO` encodes OpenSSL 3.x as `(major, minor, 0, patch, status)`. For example, 3.5.9 → `(3, 5, 0, 9, 0)`, verified with Python on OpenSSL 3.5.9. So `OPENSSL_VERSION_INFO[:3] == (3,5,9)` is `(3,5,0)` for every 3.5.x release and always fails. The first fix attempt (`9ed391c`) kept the same tuple and failed the same way ("loaded OpenSSL 3.5.10 … < 3.5.10"). The checks now parse the version from `ssl.OPENSSL_VERSION`.
2. **The local backport downgraded OpenSSL.** The base image now resolves vendor `libcrypto3`/`libssl3` **3.5.10-r0**, and the build replaced it with the local 3.5.9-r100 packages.

**Evidence that the vendor package supersedes the backport** (checked 2026-12-02):
- `dl-cdn.alpinelinux.org/alpine/v3.23/main/x86_64/APKINDEX`: `libcrypto3`, `libssl3` and `openssl` at `3.5.10-r0`; `sqlite-libs` still at `3.53.4-r0`.
- `alpinelinux/aports` branch `3.23-stable`, `main/openssl/APKBUILD` (pkgver 3.5.10, pkgrel 0) `secfixes`: 3.5.10-r0 lists CVE-2026-84785, -84786, -107493, -107494, -120666, -121482 and -124709; 3.5.9-r1 lists CVE-2026-88822, -88823, -95691, -95692 and -107496. That covers every CVE patched by the local build, **plus CVE-2026-84785 and CVE-2026-120666, which the local 3.5.9-r100 build did not address**. Keeping the backport would have been a security regression.

**Changes.**
- `security/build_backports.sh` builds only `sqlite-libs-3.54.1-r100`. The OpenSSL recipe, patches and OpenSSL test-suite build are removed, which also shortens the image build.
- `security/install_runtime_libs.sh` (bind-mounted, not copied into the image) enforces **minimum** versions instead of exact pins:
  - vendor OpenSSL ≥ 3.5.10, and no `-r100` OpenSSL package may be present;
  - the local SQLite backport is installed only while vendor `sqlite-libs` < 3.54.1, so the backport retires itself automatically when Alpine ships ≥ 3.54.1;
  - every assertion carries a message naming the failing condition;
  - the loaded OpenSSL version is parsed from `ssl.OPENSSL_VERSION`, not the tuple.
- `scripts/verify_image.sh` additionally asserts that the loaded OpenSSL is ≥ 3.5.10.

**Verification status.** The install script's branches were exercised with a stubbed `apk` (vendor-sufficient, below-floor, local-backport-present, future-version cases), and its runtime check was syntax-checked on the host. **No image build was run locally** (no Docker daemon in the authoring environment). The CI image build, smoke test, SBOM and high/critical scan on the PR are the verification of record.

## 2026-12-03: Project Phase 3.1 independent verification of CVE-2026-119586 (REL-01)

This section adds evidence. It does not change the 2026-12-02 record below, the scanner threshold
(`severity-cutoff: high`, `only-fixed: false`) or the gate, and it grants no exception.

**Same-image evidence (main `7f136ed`, CI run 47181547288, job 144521896077).** Build, runtime smoke
test and SBOM pass; the high/critical image scan fails. All three ran against image ID
`sha256:f03ab8812ea029b7a6f309d6d36015879ae881666486df73e4027a6623cb2fe4` (reported by the build step;
the job builds the local tag `cyberforge:ci` once and the smoke test, SBOM and scan steps all use
that tag; the scanner's log line `completed image read digest=sha256:f03ab881…` confirms it read that image). Scanner: Grype v0.122.1, database v6.1.10 built
2026-12-03T06:27:31Z. Single blocking match, unchanged:
`CVE-2026-119586 sqlite-libs 3.54.1-r100 High {'versions': [], 'state': ''}` (no fixed version known
to the database). SBOM and scan artifacts are attached to that run; the authoring environment could
not download them (artifact host blocked), so their contents were read from the job log only.

**Where the vulnerable code lives.**
- The CVE concerns the CLI's `.recover` command, implemented by the recovery extension
  (`ext/recover/`, compiled into the shell) and the `sqlite_dbdata` virtual table.
- The r100 build log shows `libsqlite3.so` linked only from `sqlite3.o` (the amalgamation); `shell.c`
  is compiled only into the CLI, which the image build deletes and `verify_image.sh` asserts absent.
- Vendor binaries, Alpine edge (aports `f8081b25`), checked with a marker scan for `sqlite_dbdata`,
  `recover_methods`, `CREATE TABLE recovery.` and `lost_and_found`:

| Object | sha256 | Recovery markers |
|---|---|---|
| `sqlite-3.54.1-r0.apk` → `/usr/bin/sqlite3` (CLI) | `bb1791bfdc057be00a7e5904b32f4f7d607fde4d1c1c93f282da120a8b6e3949` | 4 of 4 present |
| `sqlite-libs-3.54.1-r0.apk` → `/usr/lib/libsqlite3.so.3.54.1` | `2a0a9f55c43f4f1d1f6021a951ca02653690264352e7a0ff4d80fbe85da3ecca` | none |
| Base image `python:3.12.16-alpine3.23` → `/usr/lib/libsqlite3.so.3.53.4` | `31cb64c44f413276f9df944b02ba8cc94f68c2c38531e76e61728c06876f5301` | none |

  APK files: `sqlite-libs-3.54.1-r0.apk` sha256 `5dfd76936e795efd988d6bad4949b8d20c410d6dc9dd256da884111f668f3915`,
  `sqlite-3.54.1-r0.apk` sha256 `e8f8146b20722ddf18abf6f03178282d3f0073c9b9052bc6651a4558077999ae`.
- New CI step (`scripts/image_evidence.sh`, workflow step "Record digest-bound image evidence") runs
  the same marker scan, `apk info`, the `_sqlite3` linkage and a CLI search **inside the exact image
  ID that is scanned**, and uploads the record as the `image-evidence` artifact. Its result on the
  Project Phase 3.1 pull request is recorded in
  `docs/reviews/phase-3-remediation/VERIFICATION_EVIDENCE.md`.

**Upstream fix and backport.** The Project Phase 3 review cites an upstream source check-in for the
CLI. No SQLite release or Alpine package containing it was found: Alpine 3.23 ships 3.53.4-r0 and
edge ships 3.54.1-r0, both in the affected range. sqlite.org could not be reached from the
authoring environment, so the check-in itself could not be inspected here. A source backport
into the library is **not justified**: the affected code is not compiled into the shipped library,
so a patch would change no shipped byte that matters, and the scanner matches by package version, so
the gate would stay red.

**Conclusion.** The evidence supports "vulnerable code not present in the shipped component" for
`libsqlite3`, but that is a security-owner disposition (D-14), not a remediation. REL-01 stays
**BLOCKED** on that decision or on an upstream fixed release. The image is not publishable.
Option 3 of the record below (no SQLite in the production image) remains available and needs no
exception.

## 2026-12-02: open blocking scan finding CVE-2026-119586 (decision D-14)

After the OpenSSL fix (`2a57df8`), CI run 46970213172 builds the image, passes the runtime smoke test and SBOM, and passes `kubernetes-isolation`. The `test` job then **fails at the high/critical image scan gate** with exactly one blocking match:

```
CVE-2026-119586 sqlite-libs 3.54.1-r100 High {'versions': [], 'state': ''}
```

**Facts (2026-12-02):**
- CVE-2026-119586 (published 2026-10-30, CVSS 3.1 7.8): the SQLite **command-line shell's** `.recover` command, through 3.54.1, emits dot-commands stored in schema values verbatim. Piping its output into `sqlite3` can execute `.shell`/`.system` lines. Sources: Debian security tracker and VulnCheck entries surfaced by search; sqlite.org and NVD were not reachable from the authoring environment (HTTP 403).
- No fixed upstream release was identified. Alpine edge/master ships `sqlite-libs 3.54.1-r0`; Alpine 3.23 ships 3.53.4-r0, which is also in the affected range and lacks the 3.54.0 library fixes.
- The image ships **only** the library package. The build asserts that no `sqlite3` executable exists (`install_runtime_libs.sh`, `verify_image.sh`). The scanner matches on the upstream package identity, not on the presence of the CLI.

**What was not done:** no ignore rule, VEX statement or severity change was added. The gate keeps failing until a human decides.

**Options for the security owner (D-14):**
1. **Scoped VEX "not_affected / vulnerable_code_not_present"** for exactly `CVE-2026-119586` × `sqlite-libs` × `3.54.1-r100`, with an expiry date, a link to this record, and the CLI-absence assertion as the enforced guard. Turns the gate green while keeping every other finding blocking. Requires named security approval.
2. **Wait for an upstream fix** (SQLite release plus Alpine package). The gate stays red, and image publication is blocked until then.
3. **Remove SQLite from the production image** (SQLite only in the developer profile). This is a product and runtime change (`store.py`, `api.py` import paths, `verify_image.sh`), outside an architecture PR. It aligns with TARGET_ARCHITECTURE §10 (SQLite is developer-only).

**Recommendation:** option 1 now (with a 30-day expiry and a re-check trigger), and option 3 scheduled in Increment 0. The decision belongs to the security owner, not the author of this change.

## Original record (2026-11-27)

Baseline Grype report: GitHub Actions run 46044213553, artifact 15220569904. Fourteen high package matches / nine distinct CVEs. No critical matches. Do not change the high/critical gate or treat an unverified build as a stable release.

The supported Alpine 3.23 repository contained OpenSSL 3.5.9-r1 and SQLite 3.53.4-r0 at review time. Upstream OpenSSL's advisory series identifies the five fixes for the future 3.5.10 release; the official 3.5.10 release artifact was not available at review time. Alpine's 3.22 stable recipe at f08157816b73e90320b4958932dccf76c6412bd1 already backports CVE-2026-107493 and CVE-2026-124709. This candidate builds that recipe against 3.23 (no foreign binary repositories), adding three immutable official 3.5 maintenance-branch commits:

| CVE | Upstream patch |
|---|---|
| CVE-2026-121482 | 468c287cf451a834b370b69ab321b8ffdfac23aa |
| CVE-2026-107494 | 734c6cd7444bdbf589bfec917e47598c1b21ddd3 |
| CVE-2026-84786 | 1ad851363d5b8588b0d40edcc045fd633e93f0c2 |

SQLite 3.54.1 is built from Alpine's pinned source recipe (107c339ab65d5c62d8ee0e8752f628dcacc4987a), using the stable 3.23 toolchain. Upstream lists CVE-2026-119373, CVE-2026-119374 and CVE-2026-119379 fixed in 3.54.0. CVE-2026-119586 concerns the sqlite3 CLI recovery output, not the core library; this image installs only sqlite-libs, verifies that no sqlite3 executable is available, and does not run CLI recovery commands. No scanner exclusion is configured for this advisory.

The local -r100 revision accurately distinguishes the rebuilt packages from vendor builds; upstream version strings are not falsified. Package sources and the existing Alpine checksums remain pinned, upstream commit diffs are verified by Git object IDs, and the normal abuild package-signing flow runs inside a disposable build stage. The runtime keeps its package database, imports only the signed runtime libraries, and does not include the compiler or private signing key. OpenSSL vendor tests, application tests and the image scan must succeed. CPE-only matching may continue to report already-backported fixes because upstream version is unchanged; retain the raw report and investigate, rather than suppressing it. Replace these temporary local backports with supported, vendor-patched packages as soon as available. Before stable release, independently verify patch application, actual loaded libraries, all scan results and runtime compatibility.

Sources:
- https://openssl-library.org/news/vulnerabilities-3.5/
- https://openssl-library.org/news/secadv/20261124.txt
- https://openssl-library.org/news/secadv/20261117.txt
- https://www.sqlite.org/cves.html
- https://github.com/alpinelinux/aports/blob/f08157816b73e90320b4958932dccf76c6412bd1/main/openssl/APKBUILD
- https://github.com/alpinelinux/aports/blob/107c339ab65d5c62d8ee0e8752f628dcacc4987a/main/sqlite/APKBUILD

CI run 46046899849 stopped in both image builds before compilation because abuild-keygen's install flag invoked missing doas. The disposable root builder now generates its key without that flag, directly installs only the public key, and runs its package-manager operations without a privilege wrapper. Signature checks, source checksums and the raw vulnerability gate remain enabled. This fixes the observed bootstrap error, not proof of successful compilation or scanner clearance.
