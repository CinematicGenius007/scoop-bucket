# scoop-bucket

[Scoop](https://scoop.sh) bucket for apps by CinematicGenius007.

## Install an app

In PowerShell on Windows:

```powershell
scoop install git
scoop bucket add cinematicgenius https://github.com/CinematicGenius007/scoop-bucket
scoop install cinematicgenius/<app>
```

Update with `scoop update` then `scoop update <app>`.

The builds are not code-signed. Windows 11 with Smart App Control turned on blocks unsigned programs, and SmartScreen may warn on first run.

## Add a project (once)

1. The project repository must be **public** (users download its release files without logging in).
2. Copy [`templates/release.yml`](templates/release.yml) to `.github/workflows/windows-release.yml` in the project and edit `name`, `build` and `files`. Skip this if the project already publishes a Windows `.zip` or `.exe` with `x64`/`x86_64`/`amd64` in its name.
3. Release: `git tag v0.1.0 && git push origin v0.1.0`.
4. In this repository, create the manifest and push it:

   ```sh
   python3 bin/add-app.py CinematicGenius007/<repo>   # --name, --bin, --shortcut if needed
   git add bucket && git commit -m "<app>: add" && git push
   ```

## Release a new version

Tag and push in the project. Nothing else. The [Excavator](.github/workflows/excavator.yml) workflow runs every 4 hours, finds the new release and updates the version, URL and hash. To update now:

```sh
gh workflow run excavator.yml -R CinematicGenius007/scoop-bucket
```

No project needs a token or secret for this bucket.

## GoReleaser projects

A project may instead push its own manifest with GoReleaser's `scoops:` block (needs a `SCOOP_BUCKET_TOKEN` secret in that project). Use one method per app: either GoReleaser writes the manifest, or it has `checkver`/`autoupdate` and Excavator does. Do not do both.

## Layout

| Path | Purpose |
| --- | --- |
| `bucket/` | One JSON manifest per app |
| `bin/add-app.py` | Creates a manifest from a GitHub release |
| `templates/release.yml` | File to copy into a project |
| `.github/workflows/windows-release.yml` | Shared build-and-release workflow the projects call |
| `.github/workflows/excavator.yml` | Automatic version updates |
| `.github/workflows/ci.yml` | Scoop's manifest and file-style tests |

GitHub disables scheduled workflows in a public repository after 60 days without activity. Re-enable Excavator in the Actions tab if that happens.
