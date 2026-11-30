# BetterAudio Release System

Public installer distribution and online catalog for BetterAudio Hub. No plugin source code, private keys or credentials belong here.

## Quick start (Windows / GitHub Desktop)

1. Extract the ZIP. Keep the `BetterAudio-Releases` folder and its hidden `.github` directory.
2. In GitHub Desktop, choose File > Add Local Repository, select the folder, and use the offered create-repository option if it is not already a repository. Alternatively initialize Git in the folder (`git init -b main`). Ensure the branch is `main` and the files are at the repository root, not in an additional nested folder.
3. Place your actual installers in the correct product/version/platform folders. The included folders are only examples; rename the version folders or create new ones to match the real installer version. Example: `installers/BETTEREQ/2.0.0/windows/BETTEREQ_Setup.exe`. Use one installer per platform/version; Windows `.exe`, macOS `.pkg` or `.dmg`. Use file names without spaces. Do not upload VST3 binaries, source ZIPs or signing keys here.
4. Commit, then Publish repository as **public** (uncheck Keep this code private), using the name `BetterAudio-Releases`. Push future changes to `main`.
5. On github.com open Actions > Publish BetterAudio installers. The workflow runs automatically on changes to installer folders; you can also use Run workflow on `main`. Enable Actions if GitHub prompts you. The workflow requires permission to write repository contents and create releases. If organization policy or branch protection prevents it, adjust the policy specifically for this trusted workflow or publish catalog changes manually.
6. After a successful green run, check Releases and `catalog.json` on `main`. The Hub will use `https://raw.githubusercontent.com/OWNER/BetterAudio-Releases/main/catalog.json` (replace OWNER with your GitHub account or organization).
7. Fetch origin / Pull origin in GitHub Desktop before staging your next update: the workflow commits the updated catalog itself.

## Publish an update

Create a new version folder, for example `installers/BETTEREQ/2.1.0/windows/`. Add the new installer, commit and push. The previous release is retained. The catalog independently selects the highest numeric X.Y.Z version for each product/platform/channel. The Hub is a separate application and is not included in this repository.

By default releases are public First Access prereleases. Optionally add `release.json` next to the platform folders containing `{"channel":"stable"}` to publish a stable release instead; add `NOTES.md` there for release notes. Do not replace previously published binaries with the same version; increment the version. A separate macOS release may be added later without changing the Windows release. The example folder versions are not assertions about your real builds.

## Large installers / clean repository option

GitHub rejects individual Git files larger than 100 MiB. For large installers (or to avoid storing installers in Git history), do not commit them. On GitHub, create a Release with a new tag exactly like `BETTEREQ-v2.1.0-windows` or `BETTEREQ-v2.1.0-macos`, attach exactly one valid installer, choose prerelease for First Access or leave it unchecked for stable, and publish. The workflow refreshes the catalog when a release is published. If needed, use Actions > Run workflow; do not stage a conflicting installer. GitHub Release assets must be under 2 GiB each. For large-scale distribution consider dedicated storage/CDN. To reclaim local disk space, old staging copies may be removed in a later commit; their GitHub releases remain published.

## Catalog contract

`catalog.json` uses schemaVersion 1. Each product has a `platforms` object, keyed by `windows`/`macos`. Each platform has `first-access` and/or `stable` entries containing `version`, `tag`, `fileName`, `downloadUrl`, `sha256`, `sizeBytes`, `publishedAt`, `releaseNotes`, and `releaseUrl`. No platform entry means no published installer. The Hub should use strict semantic numeric version comparisons, never downgrade automatically, use HTTPS and trusted repository URLs, verify SHA-256 and size before execution, and require explicit consent. Stable and First Access are independent channels; the Hub must choose an appropriate channel and not silently downgrade. An empty catalog is normal before the first publish.

## Security and limits

This is public hosting, not private access control. Anyone with the link may download the installers. SHA-256 checks integrity but cannot authenticate a compromised catalog. Before a production automatic updater, implement signed catalogs, trusted public keys, Windows Authenticode and macOS signing/notarization. Do not put credentials in the Hub or in this repository. Protect the publishing account with 2FA and limit write access. Never execute arbitrary installer URLs from untrusted catalogs.

Local validation: Python 3.11+ (`python scripts/publish.py --check`), or run `CHECK_INSTALLERS_WINDOWS.bat` if Python is installed. No network calls are made in validation mode. The check validates names, layout, sizes and hashes, not the functionality or authenticity of the installer itself. If a failed run leaves a draft release, inspect it and remove the incomplete draft before retrying; do not delete published releases casually. If a catalog push conflicts, rerun the workflow after the other changes are merged.
