"""Offline SBOM and installed-software parsing into per-asset components.

Accepts CycloneDX JSON and SPDX JSON as produced by tools such as syft, trivy or `docker sbom`.
Package URLs (purls) are mapped to OSV ecosystems; OS packages use the source package and the
distribution release, which is how OSV indexes Debian, Ubuntu and Alpine advisories. syft names the
source package in the purl `upstream` qualifier; trivy records it in component properties (CycloneDX)
or `sourceInfo` (SPDX). Nothing is executed and nothing leaves the instance here."""
import json
import re
from urllib.parse import unquote
from . import core

MAX_COMPONENTS = 5000
MAX_NAME, MAX_VERSION = 200, 100
LANGUAGE = {"PyPI": "python", "npm": "javascript", "NuGet": "dotnet", "Maven": "java", "Go": "go", "crates.io": "rust",
            "RubyGems": "ruby", "Packagist": "php"}
TYPE = {"pypi": "PyPI", "npm": "npm", "nuget": "NuGet", "maven": "Maven", "golang": "Go", "cargo": "crates.io", "gem": "RubyGems", "composer": "Packagist"}
# Why entries were left out, as shown to the user.
SKIPPED = {"no_purl": "no package URL",
           "unsupported": "a package type CyberForge does not check yet (such as rpm or generic)",
           "incomplete": "no version or an unrecognised distribution",
           "too_long": "a name or version that is too long"}
# An image reference with a tag or digest and no URL scheme: registry.example/app:1.2 or app@sha256:...
IMAGE_REF = re.compile(r"(?!.*://)[a-z0-9][a-z0-9._-]*(?::[0-9]+)?(?:/[a-z0-9][a-z0-9._-]*)*(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}|@sha256:[0-9a-f]{64})")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")

def parse_purl(purl):
    """pkg:type/namespace/name@version?qualifiers#subpath -> (type, namespace, name, version, qualifiers)."""
    if not isinstance(purl, str):
        return None
    m = re.fullmatch(r"pkg:([A-Za-z.+-]+)/([^?#]+?)(?:@([^?#]+))?(?:\?([^#]*))?(?:#.*)?", purl)
    if not m:
        return None
    kind, path, version, query = m.group(1).lower(), m.group(2), m.group(3), m.group(4) or ""
    parts = [unquote(x) for x in path.split("/") if x]
    qualifiers = dict((unquote(k), unquote(v)) for k, _, v in (q.partition("=") for q in query.split("&") if q))
    return kind, "/".join(parts[:-1]), parts[-1] if parts else "", unquote(version or ""), qualifiers

def distro_ecosystem(kind, namespace, qualifiers):
    distro = qualifiers.get("distro", "").lower()
    if kind == "deb":
        m = re.fullmatch(r"(debian|ubuntu)-(\d+(?:\.\d+)?)(?:\.\d+)*", distro)
        family = m.group(1) if m else namespace.lower()
        if family == "debian" and m:
            return "Debian:" + m.group(2).split(".")[0]
        if family == "ubuntu" and m and re.fullmatch(r"\d\d\.\d\d", m.group(2)):
            year, month = m.group(2).split(".")
            return "Ubuntu:" + m.group(2) + (":LTS" if month == "04" and int(year) % 2 == 0 else "")
        return {"debian": "Debian", "ubuntu": "Ubuntu"}.get(family)
    if kind == "apk":
        # syft writes distro=alpine-3.20.3, trivy distro=3.20.3
        m = re.fullmatch(r"(?:alpine-)?(\d+)\.(\d+)(?:\.\d+)*", distro) if namespace.lower() == "alpine" or distro.startswith("alpine-") else None
        return "Alpine:v" + m.group(1) + "." + m.group(2) if m else ("Alpine" if namespace.lower() == "alpine" else None)
    return None

def _component(purl, public, source=None):
    """(component, None) or (None, reason). `source` is (name, version) of the source package when the SBOM records it."""
    parsed = parse_purl(purl)
    if not parsed:
        return None, "no_purl" if not isinstance(purl, str) or not purl else "unsupported"
    kind, namespace, name, version, qualifiers = parsed
    if kind in ("deb", "apk"):
        ecosystem = distro_ecosystem(kind, namespace, qualifiers)
        epoch = qualifiers.get("epoch", "")
        if version and epoch not in ("", "0") and ":" not in version:
            version = epoch + ":" + version
        upstream, _, upstream_version = qualifiers.get("upstream", "").partition("@")
        if upstream:
            name, version = upstream, upstream_version or version
        elif source and source[0]:
            name, version = source[0], source[1] or version
        if not ecosystem or not name or not version:
            return None, "incomplete"
    else:
        ecosystem = TYPE.get(kind)
        if not ecosystem:
            return None, "unsupported"
        if not name or not version or version == "(devel)":
            return None, "incomplete"
        if kind == "npm" and namespace:
            name = namespace + "/" + name
        elif kind == "maven" and namespace:
            name = namespace + ":" + name
        elif kind in ("golang", "composer") and namespace:
            name = namespace + "/" + name
    if len(name) > MAX_NAME or len(version) > MAX_VERSION:
        return None, "too_long"
    return {"ecosystem": ecosystem, "name": name, "version": version, "public": public}, None

def component_from_purl(purl, public):
    return _component(purl, public)[0]

def _text(value):
    return value if isinstance(value, str) else ""

def _image(name, version):
    """Image reference from a name and an optional tag; a digest version is not a tag."""
    name, version = _text(name), _text(version)
    if version and not DIGEST.fullmatch(version) and ":" not in name.rsplit("/", 1)[-1] and "@" not in name:
        return name + ":" + version
    return name

def _properties(c):
    return {p["name"]: _text(p.get("value")) for p in c.get("properties") or [] if isinstance(p, dict) and isinstance(p.get("name"), str)}

def _trivy_source(props):
    name = props.get("aquasecurity:trivy:SrcName", "")
    if not name:
        return None
    version = props.get("aquasecurity:trivy:SrcVersion", "")
    if version and props.get("aquasecurity:trivy:SrcRelease"):
        version += "-" + props["aquasecurity:trivy:SrcRelease"]
    if version and props.get("aquasecurity:trivy:SrcEpoch", "0") not in ("", "0"):
        version = props["aquasecurity:trivy:SrcEpoch"] + ":" + version
    return name, version

def _cyclonedx(doc):
    entries, meta, subject, no_purl = [], {}, set(), 0
    metadata = doc.get("metadata") or {}
    component = metadata.get("component") or {} if isinstance(metadata, dict) else {}
    if not isinstance(component, dict):
        component = {}
    if component.get("type") == "container":
        props = _properties(component)
        meta["container_image"] = _image(component.get("name"), component.get("version"))
        for candidate in (props.get("aquasecurity:trivy:RepoDigest", ""), _text(component.get("version")), unquote(_text(component.get("purl")))):
            digest = DIGEST.search(candidate)
            if digest:
                meta["image_digest"] = digest.group(0)
                break
    else:
        # A scoped package's registry name can differ from its display name.
        subject.add(_text(component.get("name")).casefold())
        own = component_from_purl(component.get("purl"), False)
        if own:
            subject.add(own["name"].casefold())
        group = _text(component.get("group"))
        if group:
            for separator in ("/", ":"):
                subject.add((group + separator + _text(component.get("name"))).casefold())
    stack = list(doc.get("components") or [])
    while stack:
        c = stack.pop()
        if not isinstance(c, dict):
            continue
        stack.extend(x for x in c.get("components") or [] if isinstance(x, dict))
        if c.get("type") == "operating-system" and c.get("name"):
            meta.setdefault("base_os", (_text(c["name"]) + " " + _text(c.get("version"))).strip())
        if c.get("purl"):
            entries.append((c["purl"], _trivy_source(_properties(c))))
        elif c.get("type") in ("library", "framework", "application"):
            no_purl += 1
    return entries, meta, subject, no_purl

def _spdx(doc):
    entries, meta, subject, no_purl = [], {}, set(), 0
    described = set(x for x in doc.get("documentDescribes") or [] if isinstance(x, str))
    for r in doc.get("relationships") or []:
        if isinstance(r, dict) and r.get("spdxElementId") == "SPDXRef-DOCUMENT" and r.get("relationshipType") == "DESCRIBES":
            described.add(r.get("relatedSpdxElement"))
    for p in doc.get("packages") or []:
        if not isinstance(p, dict):
            continue
        purls = [ref.get("referenceLocator") for ref in p.get("externalRefs") or [] if isinstance(ref, dict) and ref.get("referenceType") == "purl" and ref.get("referenceLocator")]
        purpose = p.get("primaryPackagePurpose")
        if purpose == "CONTAINER":
            meta.setdefault("container_image", _image(p.get("name"), p.get("versionInfo")))
            for candidate in [_text(p.get("versionInfo"))] + [unquote(_text(x)) for x in purls]:
                digest = DIGEST.search(candidate)
                if digest:
                    meta.setdefault("image_digest", digest.group(0))
                    break
            continue
        if purpose == "OPERATING-SYSTEM" and p.get("name"):
            meta.setdefault("base_os", (_text(p["name"]) + " " + _text(p.get("versionInfo"))).strip())
            continue
        if p.get("SPDXID") in described:
            subject.add(_text(p.get("name")).casefold())
            for purl in purls:
                own = component_from_purl(purl, False)
                if own:
                    subject.add(own["name"].casefold())
        if not purls:
            if purpose in (None, "LIBRARY", "APPLICATION", "FRAMEWORK"):
                no_purl += 1
            continue
        # trivy: "built package from: openssl 3.0.11-1~deb12u2"
        m = re.fullmatch(r"built package from: (\S+) (\S+)", _text(p.get("sourceInfo")))
        source = (m.group(1), m.group(2)) if m else None
        for purl in purls:
            entries.append((purl, source))
            d = parse_purl(purl)
            if d and d[4].get("distro") and "base_os" not in meta:
                family, _, release = d[4]["distro"].partition("-")
                meta["base_os"] = (family + " " + release).strip() if release else (d[1] + " " + family).strip()
    name = _text(doc.get("name"))
    if "container_image" not in meta and IMAGE_REF.fullmatch(name):
        meta["container_image"] = name
    return entries, meta, subject, no_purl

def _privacy(components, public, private, subject):
    """Mark components public only when asked, and never the SBOM's own subject or names matching a private prefix."""
    prefixes = [p.strip().casefold() for p in private if p and p.strip()]
    kept = 0
    for c in components:
        name = c["name"].casefold()
        if public and c["public"] and (name in subject or any(name.startswith(p) for p in prefixes)):
            c["public"] = False
            kept += 1
    return kept

def _summary(fmt, components, skipped, meta, private_kept, errors=None):
    counts = {}
    for c in components:
        counts[c["ecosystem"]] = counts.get(c["ecosystem"], 0) + 1
    languages = {LANGUAGE[e]: n for e, n in counts.items() if e in LANGUAGE}
    if languages:
        meta["language"] = max(sorted(languages), key=languages.get)
    out = {"format": fmt, "components": components, "by_ecosystem": dict(sorted(counts.items())), "skipped": sum(skipped.values()),
           "skipped_reasons": {SKIPPED[k]: n for k, n in skipped.items() if n}, "metadata": meta,
           "public": sum(1 for c in components if c["public"]), "private_kept": private_kept}
    if errors is not None:
        out["errors"] = errors
    return out

def parse(text, public=False, private=()):
    """Return components (without asset_id), metadata hints and counts from a CycloneDX or SPDX JSON SBOM."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise ValueError("The SBOM is not valid JSON") from None
    if not isinstance(doc, dict):
        raise ValueError("Unsupported SBOM document")
    try:
        if doc.get("bomFormat") == "CycloneDX":
            fmt, (entries, meta, subject, no_purl) = "CycloneDX " + str(doc.get("specVersion", ""))[:10], _cyclonedx(doc)
        elif str(doc.get("spdxVersion", "")).startswith("SPDX-"):
            fmt, (entries, meta, subject, no_purl) = str(doc["spdxVersion"])[:20], _spdx(doc)
        else:
            raise ValueError("Unsupported SBOM: expected CycloneDX JSON or SPDX JSON")
    except (TypeError, AttributeError, KeyError):
        raise ValueError("The SBOM structure is not valid CycloneDX or SPDX JSON") from None
    components, seen, skipped = [], set(), {"no_purl": no_purl, "unsupported": 0, "incomplete": 0, "too_long": 0}
    for purl, source in entries:
        c, reason = _component(purl, public, source)
        if not c:
            skipped[reason] += 1
            continue
        key = (c["ecosystem"], c["name"], c["version"])
        if key in seen:
            continue
        seen.add(key)
        components.append(c)
    if len(components) > MAX_COMPONENTS:
        raise ValueError("The SBOM lists more than " + str(MAX_COMPONENTS) + " packages")
    kept = _privacy(components, public, private, subject)
    return _summary(fmt, components, skipped, {k: v for k, v in meta.items() if v}, kept)

def installed(text, public=False, private=()):
    """Installed software list as CSV: name, version, optional ecosystem (default Application) and public."""
    rows, errors = core.parse_csv(text, ["name", "version"])
    from .intelligence import valid_ecosystem
    components, seen = [], set()
    for i, row in rows:
        ecosystem = row.get("ecosystem") or "Application"
        name, version = row["name"], row["version"]
        flag = row.get("public", "")
        if not name or not version or len(name) > MAX_NAME or len(version) > MAX_VERSION or not valid_ecosystem(ecosystem) or flag.lower() not in ("", "true", "false"):
            errors.append({"row": i, "error": "Name and version are required; ecosystem must be supported; public is true or false"})
            continue
        key = (ecosystem, name, version)
        if key in seen:
            continue
        seen.add(key)
        components.append({"ecosystem": ecosystem, "name": name, "version": version, "public": public if flag == "" else flag.lower() == "true"})
    if len(components) > MAX_COMPONENTS:
        raise ValueError("More than " + str(MAX_COMPONENTS) + " entries")
    kept = _privacy(components, True, private, set())
    return _summary("Installed software CSV", components, {}, {}, kept, errors)
