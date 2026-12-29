"""Package the pinned official Lean toolchain for Linux x86-64."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
PIN = json.loads((ROOT / "lean.json").read_text())
VERSION = PIN["version"]
TAG = f"v{VERSION}-mini.{PIN['revision']}"
UPSTREAM = "https://github.com/leanprover/lean4"
RELEASE = f"{UPSTREAM}/releases/tag/v{VERSION}"
URL = f"{UPSTREAM}/releases/download/v{VERSION}/lean-{VERSION}-linux.tar.zst"
ASSET = f"lean-{TAG[1:]}-linux-amd64.tar.gz"
LIB = Path("lib/lean")
MAX_BYTES = 800_000_000


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(work):
    archive = work / "lean.tar.zst"
    subprocess.run(["curl", "-fsSL", "--retry", "3", URL, "-o", archive], check=True)
    if sha256(archive) != PIN["sha256"]:
        raise ValueError(f"Upstream SHA-256 mismatch for {URL}")
    subprocess.run(["tar", "--zstd", "-xf", archive, "-C", work], check=True)
    return work / f"lean-{VERSION}-linux"


def lean(root, *args, cwd=ROOT, source=None):
    # Never inherit LEAN_PATH, an elan toolchain or the builder's shared libraries.
    env = {"PATH": f"{root / 'bin'}:{os.defpath}", "LANG": "C.UTF-8"}
    return subprocess.run(
        [root / "bin/lean", *args],
        cwd=cwd,
        env=env,
        input=source,
        text=True,
        stdout=subprocess.PIPE,
        timeout=120,
        check=True,
    ).stdout.strip()


def assemble(full, runtime, work):
    if lean(full, "-V") != VERSION or lean(full, "--githash") != PIN["commit"]:
        raise ValueError(f"Expected Lean {VERSION} at {PIN['commit']}")

    # Compile only the import list. Ask Lean to resolve its transitive dependencies.
    entry = work / "Std.olean"
    lean(full, "-j1", "-o", entry, "Std.lean")
    paths = lean(full, "-j1", "--run", "Modules.lean", entry)
    modules = {Path(p).resolve().relative_to(full / LIB) for p in paths.splitlines()}
    if Path("Init.olean") not in modules or Path(entry.name) in modules:
        raise ValueError("Unexpected Init or Std dependency in the new entry module")

    def copy(src, target):
        path = runtime / target
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)
        path.chmod(0o755 if target == "bin/lean" else 0o644)

    for path in ("bin/lean", "LICENSE", "LICENSES", "lib/lean/libInit_shared.so"):
        copy(full / path, path)
    for path in (full / LIB).glob("libleanshared*.so"):
        copy(path, LIB / path.name)
    # Strip only the staged copy, never the source toolchain.
    subprocess.run(["strip", "--strip-unneeded", runtime / LIB / "libleanshared.so"], check=True)

    # Non-module inputs (ordinary "import Std") read all three olean parts.
    modules.add(Path(entry.name))
    for module in sorted(modules):
        src = entry if module == Path(entry.name) else full / LIB / module
        for suffix in ("", ".server", ".private"):
            copy(f"{src}{suffix}", LIB / f"{module}{suffix}")

    copy(ROOT / "LICENSE", "LICENSE.mini-lean")
    copy(ROOT / "Std.lean", "Std.lean")
    metadata = {
        "tag": TAG,
        "platform": "linux-amd64",
        "modules": len(modules),
        "upstream": {
            "release": RELEASE,
            "version": VERSION,
            "commit": PIN["commit"],
            "archive": URL,
            "sha256": PIN["sha256"],
        },
    }
    (runtime / "mini-lean.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (runtime / "NOTICE").write_text(
        f"mini-lean {TAG} is an unofficial subset of Lean {VERSION}.\n{RELEASE}\n"
        "The Std entry module was replaced by the included import list in Std.lean.\n"
        "Development tools and unused modules were omitted. Nonessential symbols\n"
        "were stripped from libleanshared.so. See LICENSE and LICENSES for upstream\n"
        "terms and LICENSE.mini-lean for the packaging and replacement import list.\n"
    )


def compress(runtime, archive):
    with archive.open("xb") as out:
        subprocess.run(
            [
                "tar",
                "--sort=name",
                "--format=gnu",
                "--mtime=@0",
                "--owner=0",
                "--group=0",
                "--numeric-owner",
                "--mode=u+rwX,go+rX,go-w",
                "--use-compress-program=gzip -n -6",
                "-cf",
                "-",
                ".",
            ],
            cwd=runtime,
            stdout=out,
            env={"PATH": os.defpath, "LC_ALL": "C"},
            check=True,
        )


def smoke(archive, work):
    installed = work / "relocated"
    installed.mkdir()
    subprocess.run(["tar", "-xzf", archive, "-C", installed], check=True)
    empty = work / "empty"
    empty.mkdir()
    proof = (ROOT / "tests/smoke.lean").read_text()
    output = lean(
        installed, "--stdin", "-j1", "-T400000", "-DwarningAsError=true", cwd=empty, source=proof
    )
    if "'result' depends on axioms:" not in output or "sorry" in output:
        raise ValueError(f"Missing or invalid axiom report\n{output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--source", type=Path, help="Trusted local toolchain for an offline build")
    mode.add_argument("--tag", help="Require this Git tag and a verified upstream download")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "dist" / TAG,
        help="New destination directory (default dist/<tag>)",
    )
    args = parser.parse_args()
    if args.tag is not None and args.tag != TAG:
        parser.error(f"lean.json requires tag {TAG}")
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        parser.error("Build on Linux x86-64")
    dest = args.output.absolute()
    if dest.exists() or dest.is_symlink():
        parser.error(f"{dest} already exists. Choose a new --output directory")
    if args.source and dest.resolve().is_relative_to(args.source.resolve()):
        parser.error("Keep output outside the source toolchain")
    os.umask(0o022)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp, TemporaryDirectory(dir=dest.parent) as stage:
        work = Path(temp).resolve()
        full = args.source.resolve(strict=True) if args.source else download(work)
        runtime = work / "runtime"
        assemble(full, runtime, work)
        size = sum(p.stat().st_size for p in runtime.rglob("*") if p.is_file())
        if size > MAX_BYTES:
            raise ValueError(f"Installed size {size} exceeds {MAX_BYTES} bytes")
        out = Path(stage) / "release"
        out.mkdir()
        archive = out / ASSET
        compress(runtime, archive)
        smoke(archive, work)
        digest = sha256(archive)
        (out / "SHA256SUMS").write_text(f"{digest}  {ASSET}\n")
        (out / "RELEASE.md").write_text(
            f"Unofficial Linux x86-64 subset of [Lean {VERSION}]({RELEASE}) "
            f"at [`{PIN['commit'][:12]}`]({UPSTREAM}/commit/{PIN['commit']}).\n\n"
            "Includes Init and selected Std imports for proof checking. "
            f"Installed size is {size / 1e6:.1f} MB. "
            f"Download size is {archive.stat().st_size / 1e6:.1f} MB.\n\n"
            f"- [Official archive]({URL}) SHA-256 `{PIN['sha256']}`\n"
            f"- `{ASSET}` SHA-256 `{digest}`\n"
        )
        out.rename(dest)
    print(dest)
    print((dest / "RELEASE.md").read_text())


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        if error.stdout:
            print(error.stdout)
        raise
