# Single-file Linux test build

Reviewed December 16, 2026 against application 0.3.0.

The release ZIP contains one executable, `Ping_A_Friend-linux-x86_64`. Share that
ZIP or executable, rather than the working project folder. The executable bundles
Python, runtime dependencies, dashboard assets, safe disabled defaults, and
third-party license notices. It contains no installation keys, saved provider
credentials, personal configuration, database/history, development notes, or tests.

## Run it

Extract the ZIP, then run:

```sh
chmod +x Ping_A_Friend-linux-x86_64
./Ping_A_Friend-linux-x86_64
```

It opens the dashboard in your normal browser. Ordinary setup happens there.
No Python installation, virtual environment, repository clone, or text editing is
needed. A browser and system `ping` command are needed for the corresponding UI
and ICMP checks. TCP checks do not require the `ping` executable. The application
does not install system packages or request root privileges. Do not run it as root.

Close the terminal with Ctrl+C to stop monitoring. Closing the browser alone does
not stop the application. If your source instance already uses port 8000, stop it
first or use `./Ping_A_Friend-linux-x86_64 --port 8001` for the isolated test profile.

This is a Linux x86_64/glibc build, built on glibc 2.39. Similar or newer compatible
Linux systems are the target; older glibc systems, Alpine/musl, ARM, Windows, and
macOS are not covered by this file. PyInstaller does not cross-compile one binary
for every OS. This is an unsigned local test build, not a signed installer.

**Verification limit:** archive contents and host/privacy markers were checked,
and the source test suite passed. An earlier candidate's `--help` ran successfully.
Launching the compiled server for live smoke checks was declined earlier; the
final rebuilt executable has not had end-to-end runtime verification.
`tools/smoke_release.py` documents an isolated loopback test for a later approved run.

## Where private state goes

By default the executable stores data under:

```text
${XDG_DATA_HOME:-~/.local/share}/Ping_A_Friend/
```

Its private directory uses mode 0700 and settings/database/key files use mode 0600
on POSIX. The executable ignores a neighboring `config.json`; it starts with safe
unconfigured defaults when its own profile has no settings. Moving or emailing
just the executable does not include the installation's private state.

Use `--data-dir /path/to/private-profile` to choose a separate test profile without
editing files. Source installs retain their existing `config.json` and `data/`
paths, and existing environment path overrides remain available. Source data is
not automatically imported into the executable's new profile.

Provider credentials are encrypted with a separate `ping_a_friend.secrets.key`
next to the database. Do not delete or share that key. Backups need the matching
key to restore credentials, but a person with both key and database can decrypt
them. Device addresses/history are protected by filesystem permissions, not full
SQLite encryption. See SECURITY_REVIEW.md for the threat boundary.

## Owner access

Default LAN access remains authenticated. The host browser pairs automatically
using a one-use, loopback-only token valid for 60 seconds. The permanent owner key
is not printed or passed to the browser helper. In Settings, expand **Pair another
browser** and explicitly reveal the private pairing details when needed.

For headless use, `--no-browser --show-access-key` deliberately prints the owner
key and LAN pairing links. Keep that output off streams and out of shared logs.
`--access-log` opts into request/client-address logging for troubleshooting.
`--local-only` retains host-only access. Trusted TLS certificate/key arguments
remain supported; default LAN HTTP is still unencrypted.

## Rebuild

In a separate build environment with `requirements-build.txt` installed:

```sh
python tools/build_release.py
```

The builder uses a clean temporary staging tree containing only allowlisted app
source, static assets, disabled generic defaults, and notices. Unknown/static
private files and symlinked release inputs fail the build. It does not copy the
project wholesale. It checks decompressed archive members against local private
markers before publishing a candidate to `dist/`.

Outputs include the single executable, a ZIP containing only that executable,
a SHA-256 checksum, and a privacy audit report. Checksums detect corruption; they
do not substitute for publisher signing. Email attachment size/type restrictions
vary, so a provider may still require a download link for the ZIP.

## Connect another computer or move the installation

Both choices are in Settings before monitoring setup:

- **Connect to an existing host:** paste that host’s complete pairing link. The
  browser opens the original dashboard; data and checks stay on the original host.
  No second installation is necessary just to open a pairing link in a browser.
- **Move an installation to this computer:** on the original host, download its
  encrypted `.paf` transfer file and retain that host’s pairing key. Stop the
  original host, then open this section on a fresh destination installation,
  select the file, enter the original key, and confirm restoration.

A key alone cannot locate or copy another computer’s data. This is an explicit
file transfer, not discovery or ongoing synchronization. The file contains device
settings, retained measurements/incident/report history, delivery history, and
provider credentials, encrypted with a key derived from the exporting host’s
pairing key using PBKDF2-SHA256 (600,000 iterations and a random salt) and Fernet.
Keep both private. Anyone with the file and its matching key can unlock its data;
resetting the original pairing key does not re-encrypt earlier downloaded files.
Save the original key before resetting it if older files must remain recoverable.

Restoration is allowed only on an unconfigured destination without existing
monitoring history or provider settings. Disabled first-run placeholder samples
are allowed. The new host keeps its own owner and credential-encryption keys;
provider credentials are re-encrypted locally, all providers start disabled, and
pending/interrupted delivery attempts are cancelled rather than replayed. Review
Settings before enabling notifications. History gaps remain unobserved time, and
pending failure confirmation restarts rather than counting the transfer interval.
The original computer is not remotely stopped, erased, or changed by export.

The importer accepts at most 32 MiB per encrypted archive and 500,000 rows per
table. The exporter additionally rejects serialized plaintext payloads over 16 MiB
before encryption; larger histories return an error instead of a partial export.
Export requires LAN mode so there is a pairing key. Imported
addresses must be reachable from the new host’s existing network/VPN routes.
Download and unlock locally or use HTTPS: ordinary LAN HTTP does not protect an
entered transfer key on the network. Use a fresh data profile if the destination
already contains data you want to preserve.

Existing executables must be replaced with the new build to obtain these controls.
A browser refresh cannot update an older bundled application.

Version 0.2.2 transfer files also include the 400-day delayed-response log and its
logging start marker. The transfer payload is version 2; version 1 exports from
0.2.1 remain accepted, with no invented earlier delay records. Older receiving
builds must be updated before they can read a version 2 export.

Moving installations and upgrading SQLite structure are separate operations.
[SCHEMA.md](SCHEMA.md) explains the legacy database marker and compatible startup
table creation; the file transfer is not a general schema migration framework.


## Scheduled reports and reminders (0.3.0)

Source version 0.3.0 includes the optional calendar module.
[CALENDAR.md](CALENDAR.md) documents app-owned schedules, reminder/report results,
optional .ics copies (no calendar APIs/synchronization), and the private calendar
SQLite sidecar. Core tables and database marker are unchanged. Tasks/results are
not yet included in .paf transfers. Explicitly selected scheduled reports/reminders
use the existing provider queue. The December 16 publication review supersedes the
earlier local-only instruction; private installation state remains excluded.

## Source 0.3.0 review build

The December 16 build is written under `dist/review-0.3.0/`, separately from older
artifacts. It uses the updated dependency set and the same allowlisted staging and
decompressed private-marker audit. Builds, checksums and audit JSON remain ignored
by Git; a source push does not upload a binary or any installation profile. The
Linux executable targets x86_64/glibc2.39 and remains unsigned; packaging checks do
not replace the previously declined compiled-server runtime test.
