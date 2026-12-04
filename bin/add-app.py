#!/usr/bin/env python3
"""Create bucket/<name>.json from the latest GitHub release of a project.

    python3 bin/add-app.py owner/repo [--name NAME] [--bin tool.exe] [--shortcut "My App"]

Run it once per app. The Excavator workflow keeps the manifest up to date afterwards.
"""
import argparse
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import zipfile

BUCKET = pathlib.Path(__file__).resolve().parent.parent / "bucket"
ARCHES = {"64bit": r"x86_64|x64|amd64|win64", "arm64": r"arm64|aarch64"}


def fetch(url):
    # curl uses the system certificates; python.org builds on macOS often have none.
    result = subprocess.run(["curl", "-fsSL", "-A", "scoop-add-app", url], capture_output=True)
    if result.returncode:
        sys.exit(f"{url}: {result.stderr.decode().strip()} (private repo, no release yet, or rate limit)")
    return result.stdout


def pick_assets(assets):
    """Return {scoop_arch: asset} for the Windows downloads of a release."""
    picked = {}
    for asset in assets:
        name = asset["name"].lower()
        if not name.endswith((".zip", ".exe")) or not re.search(r"(?<!dar)win|\.exe$", name):
            continue
        for arch, pattern in ARCHES.items():
            if re.search(pattern, name):
                if arch in picked:
                    other = picked[arch]["name"].lower()
                    if ("msvc" in name) != ("msvc" in other):  # prefer the MSVC build
                        if "msvc" in name:
                            picked[arch] = asset
                        continue
                    sys.exit(f"Two {arch} assets: {picked[arch]['name']} and {asset['name']}")
                picked[arch] = asset
    return picked


def common_folder(data):
    """Name of the single top-level folder in a zip, or None."""
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    tops = {n.split("/")[0] for n in names}
    return tops.pop() if len(tops) == 1 and all("/" in n for n in names) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("repo", help="owner/repo")
    parser.add_argument("--name", help="app name users type (default: repo name)")
    parser.add_argument("--bin", help="executable to put on PATH (default: <name>.exe)")
    parser.add_argument("--shortcut", help="Start menu name, for GUI apps (no PATH entry)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing manifest")
    args = parser.parse_args()

    name = (args.name or args.repo.split("/")[1]).lower()
    exe = args.bin or f"{name}.exe"
    target = BUCKET / f"{name}.json"
    if target.exists() and not args.force:
        sys.exit(f"{target} exists; use --force to replace it")

    api = f"https://api.github.com/repos/{args.repo}"
    repo = json.loads(fetch(api))
    release = json.loads(fetch(f"{api}/releases/latest"))
    tag = release["tag_name"]
    version = tag.removeprefix("v")
    assets = pick_assets(release["assets"])
    if not assets:
        sys.exit(f"No x64/arm64 Windows .zip or .exe in {tag}: {[a['name'] for a in release['assets']]}")

    def templated(text):
        return text.replace(version, "$version")

    architecture, autoupdate = {}, {}
    for arch, asset in assets.items():
        url = asset["browser_download_url"]
        data = fetch(url)
        entry = {"url": url, "hash": hashlib.sha256(data).hexdigest()}
        update = {"url": templated(url)}
        if url.lower().endswith(".exe"):
            entry["url"] += f"#/{exe}"
            update["url"] += f"#/{exe}"
        else:
            folder = common_folder(data)
            if folder:
                entry["extract_dir"] = folder
                update["extract_dir"] = templated(folder)
            inside = zipfile.ZipFile(io.BytesIO(data)).namelist()
            path = f"{folder}/{exe}" if folder else exe
            if path not in inside:
                sys.exit(f"{path} not in {asset['name']}; pass --bin. Contents: {inside[:20]}")
        architecture[arch] = entry
        autoupdate[arch] = update

    license_id = (repo.get("license") or {}).get("spdx_id")
    manifest = {
        "version": version,
        "description": repo.get("description") or name,
        "homepage": repo.get("homepage") or repo["html_url"],
        "license": license_id if license_id and license_id != "NOASSERTION" else "Unknown",
        "architecture": architecture,
    }
    if args.shortcut:
        manifest["shortcuts"] = [[exe, args.shortcut]]
    else:
        manifest["bin"] = exe
    manifest["checkver"] = {"github": repo["html_url"]}
    manifest["autoupdate"] = {"architecture": autoupdate}

    BUCKET.mkdir(exist_ok=True)
    target.write_bytes((json.dumps(manifest, indent=4) + "\n").replace("\n", "\r\n").encode())
    print(f"Wrote {target.relative_to(BUCKET.parent)} ({version}, {', '.join(architecture)})")


if __name__ == "__main__":
    main()
