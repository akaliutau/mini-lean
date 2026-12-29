"""Prepare lean.json from an official stable Lean release on GitHub."""

import argparse
import json
import re
import subprocess
from pathlib import Path

API = "https://api.github.com/repos/leanprover/lean4"


def get(path):
    return json.loads(subprocess.check_output(["curl", "-fsSL", "--retry", "3", API + path]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="Upstream version, e.g. 4.37.1, or latest")
    parser.add_argument("--revision", type=int, default=1, help="mini-lean revision for this Lean")
    args = parser.parse_args()
    if args.revision < 1:
        parser.error("revision must be positive")
    if args.version != "latest" and not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        parser.error("expected a stable Lean version or latest")
    target = "latest" if args.version == "latest" else f"tags/v{args.version}"
    release = get(f"/releases/{target}")
    tag = release["tag_name"]
    if (
        release["draft"]
        or release["prerelease"]
        or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)
    ):
        parser.error(f"{tag} is not a stable release")
    version = tag[1:]
    if args.version not in (version, "latest"):
        parser.error(f"unexpected tag {tag}")
    name = f"lean-{version}-linux.tar.zst"
    asset = next((a for a in release["assets"] if a["name"] == name), None)
    if not asset or not re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
        parser.error(f"missing {name} or its official SHA-256 digest")
    # target_commitish may be a moving branch. Resolve the release tag itself.
    lock = {
        "version": version,
        "revision": args.revision,
        "commit": get(f"/commits/{tag}")["sha"],
        "sha256": asset["digest"].removeprefix("sha256:"),
    }
    Path(__file__).with_name("lean.json").write_text(json.dumps(lock, indent=2) + "\n")
    print(f"{release['html_url']} -> {tag}-mini.{args.revision}")


if __name__ == "__main__":
    main()
