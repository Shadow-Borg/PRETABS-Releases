"""Validate public release metadata and write the website's download manifest."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


INSTALLER = re.compile(r"PRETABS-Essential-Licensed-\d+(?:\.\d+){1,3}-Setup\.exe", re.ASCII)
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", re.ASCII)
DIGEST = re.compile(r"sha256:[0-9a-f]{64}", re.ASCII)


def manifest(releases, repository):
    """Return exactly the latest published release's single licensed installer."""
    if not isinstance(repository, str) or not REPOSITORY.fullmatch(repository):
        raise ValueError("Invalid public repository")
    if not isinstance(releases, list):
        raise ValueError("Release metadata must be an array")
    # gh api --paginate --slurp wraps each response page in another array.
    if releases and all(isinstance(page, list) for page in releases):
        releases = [release for page in releases for release in page]

    published = []
    for release in releases:
        if not isinstance(release, dict) or type(release.get("draft")) is not bool:
            raise ValueError("Invalid release schema")
        if release["draft"]:
            continue
        if type(release.get("prerelease")) is not bool:
            raise ValueError("Invalid prerelease flag")
        date = release.get("published_at")
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag or any(ord(char) < 32 for char in tag):
            raise ValueError("Invalid release tag")
        if not isinstance(date, str) or not date.endswith("Z"):
            raise ValueError("Invalid publication timestamp")
        try:
            timestamp = datetime.fromisoformat(date[:-1] + "+00:00")
        except ValueError as exc:
            raise ValueError("Invalid publication timestamp") from exc
        published.append((timestamp, tag, release))
    if not published:
        raise ValueError("No published release")
    release = max(published, key=lambda item: (item[0], item[1]))[2]
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Missing release assets")
    installers = [asset for asset in assets if isinstance(asset, dict)
                  and isinstance(asset.get("name"), str)
                  and INSTALLER.fullmatch(asset["name"])]
    if len(installers) != 1:
        raise ValueError("Latest release must contain exactly one licensed installer")
    asset = installers[0]
    if (asset.get("state") != "uploaded" or type(asset.get("size")) is not int
            or asset["size"] <= 0):
        raise ValueError("Installer upload is incomplete")
    digest = asset.get("digest")
    if digest is not None and (not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
        raise ValueError("Invalid installer digest")
    url = asset.get("browser_download_url")
    if not isinstance(url, str) or any(char.isspace() for char in url):
        raise ValueError("Invalid installer URL")
    parsed = urlsplit(url)
    prefix = f"/{repository}/releases/download/"
    if (parsed.scheme != "https" or parsed.netloc != "github.com"
            or parsed.query or parsed.fragment or not parsed.path.startswith(prefix)):
        raise ValueError("Installer URL must belong to the expected public repository")
    parts = parsed.path[len(prefix):].split("/")
    if (len(parts) != 2 or unquote(parts[0]) != release["tag_name"]
            or unquote(parts[1]) != asset["name"]):
        raise ValueError("Installer URL does not match its release and filename")
    return [{
        "tag_name": release["tag_name"],
        "published_at": release["published_at"],
        "prerelease": release["prerelease"],
        "draft": False,
        "assets": [{key: asset.get(key) for key in
                    ("name", "size", "state", "browser_download_url", "digest")}],
    }]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--output", type=Path, default=Path("latest-download.json"))
    args = parser.parse_args()
    try:
        result = manifest(json.loads(args.input.read_text(encoding="utf-8-sig")), args.repository)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Manifest not updated: {exc}\n")
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Validated {result[0]['tag_name']} -> {args.output}")


if __name__ == "__main__":
    main()
