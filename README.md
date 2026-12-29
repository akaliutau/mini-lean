# MiniLean

MiniLeans is a minified and repackaged Lean 4 runtime for proofs designed for **Linux x86-64 with glibc**.
You can execute your Lean code just by adding `import Std` to
`lean --stdin`. The installed tree needs no elan, Lake, Python or network access.

| Build | Installed | Download |
| --- | ---: | ---: |
| [Official Lean 4.37.1](https://github.com/leanprover/lean4/releases/tag/v4.37.1) | 3,485 MB | 661 MB (.tar.zst) |
| mini-lean v4.37.1-mini.1 | 637 MB | 203 MB (.tar.gz) |

The package contains the official Lean executable, shared libraries, all of `Init`
and the dependencies of the imports in [Std.lean](Std.lean). The replacement
`Std` entry module supports logic, integer and rational arithmetic, lists,
hash maps, hash sets and date notation. It works with `omega`, `grind`, `simp`,
`decide` and `#print axioms`. It omits the rest of Std, Mathlib, Lake, the
language server libraries, native compilation tools and external solvers.

## Build and try it locally

Run on Linux x86-64 with Python 3.11+, curl, zstd, GNU tar, gzip and binutils.
Allow about 6 GB of temporary space for the full download, extraction and packaging.
The Python scripts use only the standard library.

```bash
python3 pack.py
out=dist/v4.37.1-mini.1
(cd "$out" && sha256sum -c SHA256SUMS)
runtime=$(mktemp -d)
tar -xzf "$out"/lean-*.tar.gz -C "$runtime"
"$runtime/bin/lean" --stdin -j1 -T400000 -DwarningAsError=true < tests/smoke.lean
```

The script requires a new output directory. To rebuild offline from an existing
trusted **full** installation, use
`python3 pack.py --source /path/to/lean-4.37.1-linux --output dist/offline`.
This checks the version and commit. Only a fresh download verifies the official
archive digest.

To exercise the [Dockerfile](Dockerfile) against the local package, use the
release directory as the build context. Docker needs the Debian base image.

```bash
out=dist/v4.37.1-mini.1
docker build -f Dockerfile --network=none --build-arg SOURCE=local \
  --build-arg MINI_LEAN_SHA256="$(cut -d' ' -f1 "$out/SHA256SUMS")" \
  -t mini-lean:test "$out"
docker run --rm -i --network=none --read-only --user 1000:1000 \
  mini-lean:test < tests/smoke.lean
```

## Publish a derivative on GitHub

### Name conventions

The tag `v4.37.1-mini.1` means packaging revision 1 of official Lean `v4.37.1`.
[lean.json](lean.json) pins the upstream version, Git commit, Linux archive
SHA-256 and packaging revision. The build rejects a mismatched release tag.

After committing the project files on `main`, push the commit and its derivative tag.

```bash
git push origin main
git tag v4.37.1-mini.1
git push origin v4.37.1-mini.1
```

The [release workflow](.github/workflows/release.yml) downloads the official
archive, verifies it before extraction, builds the subset, runs the Docker test
and publishes the tarball and `SHA256SUMS` to a GitHub Release. The generated
notes link to Lean's release, commit and archive. The same provenance travels
inside the installation in `mini-lean.json`. Running the workflow manually
performs a dry run. Pushes to `main` alone never publish.

For a new upstream release, run `python3 pin.py latest` or specify a stable version
such as `python3 pin.py 4.37.1`. To revise the package on the same Lean release,
use `python3 pin.py 4.37.1 --revision 2`. Review the changes, build locally and
commit the new lock with any packaging changes. Push the new tag printed by the
script. Keep previously published tags and assets unchanged.

## Use a release in another Docker build

See the reference example in [Dockerfile](Dockerfile), to be copied into target project and merge the final
base image as needed. Only the download stage contacts GitHub. The final stage
verifies the compressed file against the pinned hash and extracts it directly
into `/opt/lean`. It sets `PATH` and `SCHRON_LEAN=/opt/lean/bin/lean`.
The compressed archive and download tools stay out of the final image.

After publication, copy the hash from the release's `SHA256SUMS` into your build
configuration as `MINI_LEAN_SHA256`. Pin it alongside the tag. Packaging tool
versions can affect the hash.

```bash
docker build --platform linux/amd64 \
  --build-arg MINI_LEAN_TAG=v4.37.1-mini.1 \
  --build-arg MINI_LEAN_SHA256="${MINI_LEAN_SHA256:?Set the published digest}" \
  --secret id=github_token,env=GH_TOKEN \
  -t my-app .
```

For a public repository, omit the `--secret` line. For a fork, set
`--build-arg MINI_LEAN_REPO=owner/repo`. The public URL has a format

```text
https://github.com/akaliutau/mini-lean/releases/download/v4.37.1-mini.1/lean-4.37.1-mini.1-linux-amd64.tar.gz
```

This is an unofficial distribution. The archive retains upstream `LICENSE`
and `LICENSES`, a change notice and the [MIT license](LICENSE) for mini-lean.
