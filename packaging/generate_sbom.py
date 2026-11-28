"""Create or compare the SPDX 2.3 inventory of this release's Python dependency graph."""

import argparse
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
from pathlib import Path
import re
import tomllib
from urllib.parse import quote

from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "packaging/sbom.spdx.json"
PACKAGE = "SPDXRef-3dmine-agent"
_EXACT = {
    ("pywin32", "311"): ("BSD-3-Clause", "win32/license.txt", "redistribution and use in source and binary forms"),
}
_LABELS = {"bsd 3-clause": "BSD-3-Clause", "bsd 3-clause license": "BSD-3-Clause",
           "mit license": "MIT", "apache software license": "Apache-2.0", "isc license (iscl)": "ISC"}


def _expression(value):
    if not value or "\n" in value or len(value) > 250:
        return None
    try:
        result = canonicalize_license_expression(value)
    except InvalidLicenseExpression:
        return None
    return None if "LicenseRef-" in result else result


def _licence_files(dist):
    preferred = {"license", "license.txt", "license.md", "copying", "copying.txt"}
    return sorted(file for file in (dist.files or ()) if file.name.casefold() in preferred and
                  any(part.endswith(".dist-info") for part in file.parts))


def _bsd(text):
    primary = " ".join(text.casefold().split())[:2500]
    if "redistribution and use in source and binary forms" in primary:
        if re.search(r"neither.{1,210}endorse or promote", primary):
            return "BSD-3-Clause"
        if "following conditions" in primary and "redistributions in binary form" in primary:
            return "BSD-2-Clause"
    return None


def resolve_license(dist, name, extracted):
    info = dist.metadata
    for field in ("License-Expression", "License"):
        value = info.get(field, "").strip()
        if expression := _expression(value) or _LABELS.get(value.casefold()):
            return expression, f"Installed METADATA {field}"
    classifiers = {_LABELS[label.rpartition(" :: ")[2].casefold()]
                   for label in info.get_all("Classifier", [])
                   if label.startswith("License :: ") and label.rpartition(" :: ")[2].casefold() in _LABELS}
    if len(classifiers) == 1 and (name, dist.version) != ("python-dateutil", "2.9.0.post0"):
        return next(iter(classifiers)), "Installed METADATA license classifier"
    if record := _EXACT.get((name, dist.version)):
        expression, file, signature = record
        contents = dist.locate_file(file).read_text(encoding="utf-8")
        if signature in " ".join(contents.casefold().split()):
            return expression, f"Installed {file}"
    for entry in _licence_files(dist):
        text = dist.locate_file(entry).read_text(encoding="utf-8", errors="strict")
        if name == "matplotlib" and "License agreement for matplotlib versions" in text:
            identifier = "LicenseRef-Matplotlib"
            extracted[identifier] = {"licenseId": identifier, "name": "Matplotlib project license",
                                     "extractedText": text}
            return identifier, f"Installed {entry.as_posix()}"
        if name == "python-dateutil" and "Dual License" in text and "Apache License" in text and _bsd(text):
            return f"{_bsd(text)} OR Apache-2.0", f"Installed {entry.as_posix()}"
        if expression := _bsd(text):
            return expression, f"Installed {entry.as_posix()}"
    if expression := _bsd(info.get("License", "")):
        return expression, "Installed METADATA license text"
    raise ValueError(f"unresolved license for {name}=={dist.version}")


def _package(identifier, name, version, license_id, evidence, *, location="NONE", purl=None):
    result = {"SPDXID": identifier, "name": name, "versionInfo": version, "downloadLocation": location,
              "filesAnalyzed": False, "licenseDeclared": license_id, "licenseConcluded": license_id,
              "licenseComments": evidence}
    if purl:
        result["externalRefs"] = [{"referenceCategory": "PACKAGE-MANAGER", "referenceType": "purl",
                                   "referenceLocator": purl}]
    return result


def build(created):
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    license_id = project["license"]["text"]
    if canonicalize_license_expression(license_id) != license_id:
        raise ValueError("project license is not a canonical SPDX expression")
    packages = [_package(PACKAGE, project["name"], project["version"], license_id, "Repository LICENSE")]
    extracted = {}
    relationships = {("SPDXRef-DOCUMENT", "DESCRIBES", PACKAGE)}
    for identifier, name in (("SPDXRef-NativeBridge", "Module_99_AgentBridge"),
                             ("SPDXRef-UiaProbe", "DmineUiaProbe")):
        packages.append(_package(identifier, name, project["version"], license_id, "Repository LICENSE; native source"))
        relationships.add((PACKAGE, "CONTAINS", identifier))
    pending = [(PACKAGE, Requirement(spec), "DEPENDS_ON") for spec in project["dependencies"]]
    pending += [(PACKAGE, Requirement(spec), "DEPENDS_ON") for group in project["optional-dependencies"].values()
                for spec in group]
    pending += [(PACKAGE, Requirement(spec), "DEPENDS_ON") for spec in pyproject["build-system"]["requires"]]
    seen, identities = set(), set()
    while pending:
        parent, requirement, relationship = pending.pop()
        name = canonicalize_name(requirement.name)
        identifier = "SPDXRef-Py-" + name
        dist = metadata.distribution(name)
        if not requirement.specifier.contains(dist.version, prereleases=True):
            raise ValueError(f"{dist.version} does not meet {requirement}")
        relationships.add((parent, relationship, identifier))
        if name not in identities:
            expression, evidence = resolve_license(dist, name, extracted)
            version = quote(dist.version, safe=".")
            packages.append(_package(identifier, name, dist.version, expression, evidence,
                                     location=f"https://pypi.org/project/{name}/{version}/",
                                     purl=f"pkg:pypi/{name}@{version}"))
            identities.add(name)
        key = name, frozenset(requirement.extras)
        if key in seen:
            continue
        seen.add(key)
        for raw in dist.requires or ():
            next_requirement = Requirement(raw)
            if not next_requirement.marker or any(next_requirement.marker.evaluate({"extra": extra})
                                                   for extra in ("", *requirement.extras)):
                pending.append((identifier, next_requirement, "DEPENDS_ON"))
    packages.sort(key=lambda package: package["SPDXID"])
    edges = [{"spdxElementId": source, "relationshipType": relation, "relatedSpdxElement": target}
             for source, relation, target in sorted(relationships)]
    identity = hashlib.sha256(json.dumps([packages, edges, extracted], sort_keys=True).encode()).hexdigest()
    return {"SPDXID": "SPDXRef-DOCUMENT", "spdxVersion": "SPDX-2.3", "dataLicense": "CC0-1.0",
            "name": f"3dmine-agent-{project['version']}-windows-python",
            "documentNamespace": f"https://spdx.org/spdxdocs/3dmine-agent-{identity}",
            "creationInfo": {"created": created, "creators": ["Tool: 3dmine-agent-generate-sbom"]},
            "comment": ("License inventory of the Windows/Python release dependency graph including build and test "
                        "extras. Vendor 3DMine, its licensed data, ODBC, the companion Py2.7 runtime, and "
                        "wheel-internal binary subcomponents are outside this source-distribution inventory."),
            "packages": packages, "relationships": edges,
            "hasExtractedLicensingInfos": [extracted[k] for k in sorted(extracted)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    existing = json.loads(DESTINATION.read_bytes()) if args.check else None
    created = (existing["creationInfo"]["created"] if existing else
               datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    document = build(created)
    encoded = (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if re.search(rb'"(?:NONE|NOASSERTION)"\s*[,\n]', encoded.replace(b'"downloadLocation": "NONE"', b"")):
        raise ValueError("unresolved package license")
    if args.check and existing != document:
        raise ValueError("SBOM differs from the resolved local release dependency graph")
    if not args.check:
        DESTINATION.write_bytes(encoded)
    print(json.dumps({"spdx": "2.3", "packages": len(document["packages"]),
                      "relationships": len(document["relationships"]), "unresolved_licenses": 0, "NOASSERTION": 0}))


if __name__ == "__main__":
    main()
