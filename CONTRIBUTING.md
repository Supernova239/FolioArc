# Building and contributing

Use a Python 3.12 virtual environment. Install `requirements-dev.txt` and run `python -B -X utf8 -m unittest discover -s tests`. Regenerate the offline manual with `python -B -X utf8 tools/manual.py` after editing its source. Run `python -B -X utf8 tools/audit.py` before opening a pull request.

## Build the release artifacts

Use a Linux x86-64 build host with Python 3.12, Git, curl and Docker. The packager reads **committed HEAD** via Git. Commit changes in your development branch before testing a build. Run these commands from the repository root with a fresh output directory.

```bash
python tools/package.py dist
(cd dist && sha256sum -c SHA256SUMS.txt)
```

The packager fetches the standalone CPython archive and wheels using the two Linux locks in `tools/`. It targets glibc 2.31 and verifies every digest. Inspect licenses, provenance, versions and compatibility before updating a lock. Never add environments, downloaded binaries, local configuration or manuscripts to Git.

## Reproduce the Ubuntu matrix

The following commands run the same two checks as CI with one shared tarball. The first container uses an unprivileged account, no network and no system Python. The second installs the desktop test dependencies and exercises Tk, Chromium, client fixtures and LibreOffice. Only synthetic documents are used.

```bash
set -e
for version in 20.04 22.04 24.04; do
  docker pull "ubuntu:$version"
  mkdir -p "build/$version/screens"
  docker run --rm --network=none --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD/dist:/dist:ro" -v "$PWD/tests:/tests:ro" "ubuntu:$version" \
    bash /tests/ubuntu.sh offline "$version"
  docker run --rm --shm-size=1g -v "$PWD/dist:/dist:ro" -v "$PWD/tests:/tests:ro" \
    -v "$PWD/build/$version/screens:/work/build/screens" "ubuntu:$version" \
    bash /tests/ubuntu.sh review "$version"
done
```

Windows CI verifies the two supplied lockfiles through the cold installer and then exercises the bundled runtime in Edge. To reproduce, run `./tests/windows_offline.ps1 -Archive <path-to-zip> -Folder <new-test-directory>` in PowerShell 7 with SHA256SUMS.txt beside the ZIP. The test removes system Python from the process PATH, sets unusable proxies, rejects a damaged runtime, then verifies cold setup and reuse.

Inspect the screenshots in `build/`. The fixture processes simulate two streaming CLI clients. On Windows, install `requirements-dev.txt` and `playwright==1.56.0`. Use `FOLIOARC_TEST_BROWSER=msedge` and run `python -B tests/browser_flow.py <extracted-app-directory>` to verify shared review flows.

## Distribution

Publish the exact archives and `SHA256SUMS.txt` from a passing build of the tagged revision. Retain dependency licenses and notices. Keep samples synthetic. Submit reproducible steps and redacted diagnostics. Preserve author confirmation for edits to source material. Use the existing three themes and outline icons. Avoid app-wide filters on manuscript graphics.
