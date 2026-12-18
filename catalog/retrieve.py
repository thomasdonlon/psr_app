"""Retrieve checksum-pinned artifacts from PAD source manifests with resume reporting."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from urllib.parse import urlsplit

from database.timing_inventory import write_inventory


def artifact_plan(manifest, directory):
    """Validate the whole batch before downloading or creating directories."""
    artifacts = []
    urls, destinations = {}, {}
    for release in manifest["releases"]:
        if "archive" in release:
            name = release["archive"]
            if Path(name).name != name:
                raise ValueError("archive must be a filename")
            files = [(name, release["archive_sha256"], release["artifact_url"], Path(name))]
        else:
            pins = release.get("files_sha256", {})
            links = release.get("files_urls")
            if links is None:
                filename = Path(urlsplit(release["artifact_url"]).path).name
                if len(pins) != 1 or filename not in pins:
                    raise ValueError("individual-file retrieval requires files_urls or one checksum matching the source URL filename")
                links = {filename: release["artifact_url"]}
            if not pins or set(links) != set(pins):
                raise ValueError("files_urls must match files_sha256 exactly")
            files = [(name, pins[name], url, Path(release["root"]) / name)
                     for name, url in links.items()]
        for name, expected, url, relative in files:
            if relative.is_absolute() or ".." in relative.parts or not relative.name:
                raise ValueError("artifact path must stay within the artifact directory")
            destination = directory / relative
            if not destination.resolve().is_relative_to(directory.resolve()):
                raise ValueError("artifact path resolves outside the artifact directory")
            if urlsplit(url).scheme not in {"http", "https"} or not urlsplit(url).netloc:
                raise ValueError("artifact URL must use HTTP or HTTPS")
            if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
                raise ValueError("artifact checksum must be a lowercase SHA-256 digest")
            identity = (url, destination.resolve(), expected)
            if urls.get(url) == identity and destinations.get(destination.resolve()) == identity:
                # One archive can supply several separately patterned timing releases.
                continue
            if url in urls or destination.resolve() in destinations:
                raise ValueError("conflicting artifact URL or destination in manifest")
            urls[url] = identity
            destinations[destination.resolve()] = identity
            artifacts.append((release, name, expected, url, destination))
    return artifacts


def retrieve(manifest_path, directory, report_path):
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    digest = sha256(raw).hexdigest()
    artifacts = artifact_plan(manifest, directory)
    destinations = {item[4].resolve() for item in artifacts}
    if (report_path.resolve() in destinations or report_path.resolve() == manifest_path.resolve()
            or manifest_path.resolve() in destinations):
        raise ValueError("retrieval report, manifest and artifacts must have separate paths")
    state = {"manifest_sha256": digest, "artifacts": {}}
    if report_path.exists():
        state = json.loads(report_path.read_bytes())
        if state["manifest_sha256"] != digest:
            raise ValueError("retrieval report belongs to another manifest")
    directory.mkdir(parents=True, exist_ok=True)
    for release, name, expected, key, destination in artifacts:
        destination.parent.mkdir(parents=True, exist_ok=True)
        result = {
            "publication": release["publication"], "url": key, "filename": name,
            "publications": sorted({row["publication"] for row in manifest["releases"]
                                    if row["artifact_url"] == key or key in row.get("files_urls", {}).values()}),
            "expected_sha256": expected,
            "artifact_path": destination.relative_to(directory).as_posix(),
            "attempted_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        try:
            if destination.exists():
                actual = sha256(destination.read_bytes()).hexdigest()
                if actual != expected:
                    raise ValueError("existing local artifact differs from the pinned checksum")
                result.update(status="available", sha256=actual)
            else:
                with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
                    temporary = Path(handle.name)
                    try:
                        checksum = sha256()
                        with urlopen(key, timeout=30) as response:
                            result["resolved_url"] = response.url
                            while chunk := response.read(1024 * 1024):
                                handle.write(chunk)
                                checksum.update(chunk)
                        actual = checksum.hexdigest()
                        if actual != expected:
                            raise ValueError("download differs from the pinned checksum")
                        handle.flush()
                        temporary.replace(destination)
                    finally:
                        temporary.unlink(missing_ok=True)
                result.update(status="available", sha256=actual)
        except (OSError, ValueError) as error:
            result.update(status="retrieval_failed", error=str(error))
        state["artifacts"][key] = result
        write_inventory(report_path, state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        state = retrieve(args.manifest, args.artifacts, args.report)
        if any(row["status"] != "available" for row in state["artifacts"].values()):
            parser.exit(1, "artifact retrieval is incomplete; inspect the retrieval report and rerun to retry\n")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
