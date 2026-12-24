# Release and history audit

`tools/audit_release.py` produces a sanitized inventory of the current tracked
tree, every blob and commit reachable from local branches/tags/notes/remotes,
commit identities and messages, source archives, wheels, native bundles, web
output, source maps, Python packages, and bundled native libraries.

Matched values are never written to reports or standard output. Findings carry
only category, scope, safe locator, line when applicable, object prefix, and a
one-way fingerprint. Exceptions live in `audit/release-audit.toml` with a stable
ID and rationale; broad credential exceptions are intentionally absent.

## Exact-candidate command

Build the native artifact first, then query the Python Packaging Advisory
Database from the isolated pinned audit environment:

```bash
./scripts/omega package --require-clean --output dist/native-local

python3 -m venv dist/audit-local/audit-venv
dist/audit-local/audit-venv/bin/python -m pip install \
  --requirement requirements/bootstrap.txt
dist/audit-local/audit-venv/bin/python -m pip install \
  --requirement requirements/audit-tool.txt
dist/audit-local/audit-venv/bin/python tools/audit_release.py \
  --check-dependencies dist/audit-local/pip-audit.json

./scripts/omega web
./scripts/omega audit-release \
  --require-clean \
  --build-distributions \
  --vulnerability-report dist/audit-local/pip-audit.json \
  --artifact native=dist/native-local/omega-omarchy-0.5.0-linux-x86_64.tar.gz \
  --artifact web=dist/web
```

CI runs the same query after verifying the clean artifact. The gate checks the
entire pin inventory and retains the original pip-audit JSON, including matches.
Incomplete results and applicable advisories fail the build. The separate
history inventory runs in report-only mode so the release reviewer can inspect
historical references.

### Pillow 13.0.0 · review due January 31, 2027

The [Pillow advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
affects optional ImageMath operators. The game uses no such operations.
PyInstaller excludes both modules and package verification rejects the native
operator library. Browser packs contain no Pillow installation.

For this one package, version and CVE, the gate reports the match for review
while the exclusions and source checks hold and the advisory database lists
no available fix. The gate fails again on January 31, 2027, or earlier if a
fix is listed or the checks fail. The upstream advisory names 13.1.0. Upgrade
as soon as a patched release is available, check regenerated artwork and
remove this temporary classification. Development environments still include
the stock Pillow installation. The audit tools receive no exception.

Dependency Review applies the same source and expiry checks to the specific
12.3.0 to 13.0.0 upgrade in `pyproject.toml`. The GitHub comparison must show
exactly one added dependency with this advisory and no published fix. A
second affected manifest, another version or a different advisory remains
subject to the normal review policy.

Outputs under ignored `dist/audit-local/` are:

- `release-audit.json` — complete sanitized machine record;
- `release-audit.md` — human review surface;
- `sbom.spdx.json` — SPDX 2.3 Python package inventory; and
- `pip-audit.json` — advisory query result.

## Manual and external boundary

The local scanner cannot prove the state of hidden/deleted remote refs, issues,
discussions, organization audit logs, credential providers, legal permissions,
or all platform-native libraries. Before cutover, export and scan GitHub Actions
logs and release objects, review remote repository settings, run an appropriate
native-library vulnerability scanner, and have a second person inspect the
configuration, allowlist, sampled blobs/binaries, and exact-candidate report.

Record the sanitized findings, exceptions, and second-reviewer sign-off in the
cutover evidence index. Do not reproduce matched secrets in that record.
