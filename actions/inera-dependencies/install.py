#!/usr/bin/env python3
"""Put the Inera packages an IG depends on into the local FHIR package cache.

Inera's IGs are not on packages.fhir.org yet, so SUSHI and the IG Publisher
cannot download an Inera dependency such as inera.fhir.inera-core by
themselves. For every dependency in sushi-config.yaml whose package id starts
with "inera.", this script tries, in order:

  1. the released version:  https://fhir.inera.se/ig/<name>/<version>/package.tgz
  2. the CI build:          https://inera-ab.github.io/<name>/package.tgz

where <name> is the third part of the package id, which is also the IG's
folder on fhir.inera.se and, by convention, its repository name. The CI build
is only used if it has the version asked for, or if the version asked for is
"current" or "dev".

The package is unpacked into ~/.fhir/packages/<id>#<version>. A dependency
that cannot be found is reported as a warning; SUSHI then fails on it as
before.
"""
import io
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request

WEB_ROOT = os.environ.get("INERA_WEB_ROOT", "https://fhir.inera.se/ig")
CI_BASE = os.environ.get("INERA_CI_BASE", "https://inera-ab.github.io")
CACHE = os.path.expanduser(os.environ.get("FHIR_PACKAGE_CACHE", "~/.fhir/packages"))


def dependencies(path):
    """Dependencies from sushi-config.yaml, in both the short and the long form."""
    deps, inside, current = {}, False, None
    for line in open(path, encoding="utf-8"):
        line = line.split(" #")[0].rstrip()
        if not line.strip():
            continue
        if re.match(r"^dependencies:\s*$", line):
            inside = True
            continue
        if inside and not line.startswith(" "):
            break
        if not inside:
            continue
        m = re.match(r"^  ([A-Za-z0-9._-]+):\s*(\S+)?\s*$", line)
        if m:
            current = m.group(1)
            if m.group(2):
                deps[current] = m.group(2).strip("'\"")
            continue
        m = re.match(r"^\s{4,}version:\s*(\S+)\s*$", line)
        if m and current:
            deps[current] = m.group(1).strip("'\"")
    return deps


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "inera-fhir-ig-workflows"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
        print(f"  {url}: {getattr(e, 'code', None) or getattr(e, 'reason', e)}")
        return None


def package_version(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        member = tar.extractfile("package/package.json")
        return json.load(member).get("version") if member else None


def install(pkg_id, version, data):
    target = os.path.join(CACHE, f"{pkg_id}#{version}")
    if os.path.isdir(target):
        import shutil
        shutil.rmtree(target)
    os.makedirs(target)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar.getmembers():
            name = os.path.normpath(member.name)
            if name.startswith("..") or os.path.isabs(name):
                raise ValueError(f"unsafe path in package: {member.name}")
        tar.extractall(target)
    return target


def main():
    config = sys.argv[1] if len(sys.argv) > 1 else "sushi-config.yaml"
    missing = []
    for pkg_id, version in dependencies(config).items():
        if not pkg_id.startswith("inera."):
            continue
        parts = pkg_id.split(".")
        if len(parts) < 3:
            missing.append(f"{pkg_id}: the package id has no third part to find it by")
            continue
        name = parts[2]
        print(f"{pkg_id}#{version}")
        data, source = None, None
        if version not in ("current", "dev"):
            data = download(f"{WEB_ROOT}/{name}/{version}/package.tgz")
            source = "release"
        if data is None:
            ci = download(f"{CI_BASE}/{name}/package.tgz")
            if ci is not None:
                ci_version = package_version(ci)
                if version in ("current", "dev") or ci_version == version:
                    data, source = ci, f"CI build ({ci_version})"
                else:
                    print(f"  CI build has version {ci_version}, not {version}")
        if data is None:
            missing.append(f"{pkg_id}#{version}: not found as a release or a CI build")
            continue
        print(f"  installed from {source} into {install(pkg_id, version, data)}")
    for m in missing:
        print(f"::warning::Inera dependency {m}")


if __name__ == "__main__":
    main()
