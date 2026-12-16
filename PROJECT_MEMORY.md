# Ping_A_Friend project memory

Current-state reference reviewed December 16, 2026 against source 0.3.0. Earlier
November prototype notes below are historical; December publication authorization
supersedes their local-only/no-push instruction. This replaces the earlier cumulative delivery notes so
superseded plans do not read as current features. Git history retains prior notes.

## Purpose and scope

Ping_A_Friend is a local network tester/dashboard. Each installation owns its
configuration, monitoring data and detailed history. Customer-supplied LAN/VPN/DNS
routes provide connectivity. The app does not configure networking or discover
remote homes. Group names organize tests; they do not create tunnels or select a
network interface. A private address from another network may refer to a different
local device unless a correct route already exists.

The repository is intentionally public, confirmed by the user October 27. This
does not authorize exposing the running dashboard to the public internet. Keep
personal settings, device addresses/history, keys, provider credentials, migration
exports and local environments out of Git. Share checked dist artifacts for a
single-file test build. Preserve live operator settings/data during development.

## Working features

- FastAPI, SQLite, responsive HTML/CSS/JavaScript, native launchers and Compose.
  Source version is 0.3.0, including optional scheduled reports/reminders. One process/worker
  owns monitoring for a profile.
- Launch-first setup with deferral, then Settings. Users do not edit JSON for normal
  setup. Arbitrary-length groups/device lists, one or more devices per group,
  distinct enabled hosts within each group, optional external TCP paths.
- Strict sequential batches of 2–5 checks (default 2); groups run in order and share
  the limit. The default 15-second interval is a pause after a completed cycle.
  Hardware, disk and cycle duration are practical limits rather than infinite capacity.
- ICMP round-trip or TCP connection time, per-device thresholds, manual rechecks,
  a 90-second default sustained-failure confirmation, incident recovery and local
  owner notifications. Busy rechecks return 409; keep this protection.
- Endpoint changes get new IDs; rename/reorder preserves IDs. Removed definitions
  stop checks but retain history until normal cleanup.
- Device availability: green all reachable (including delayed); yellow some failed;
  red none reachable; unknown missing/stale/unavailable. Latency and external paths
  remain separate. A group diagnostic can warn while availability stays green.
- Every delayed enabled-device check records ID/name, time, method/port, latency
  and the threshold used then. External/disabled targets are excluded. Counts are
  slow observations rather than outage episodes/duration; no pre-upgrade backfill.
- UTC monthly reports: sampled availability, partial/unreachable/unknown time,
  confirmed per-device incidents, delayed-check counts/mean/worst and latest-50 log
  preview. Decimal available days are (green+yellow seconds)/86,400.
- Optional outbound Discord/Slack incoming webhooks, Telegram sendMessage, and
  Twilio SMS. All disabled by default. Tests can use unsaved draft credentials;
  they send a real test without saving/enabling. Actual implementation tests use
  fake senders. The user reported successful live Discord and Slack tests.
- Persistent delivery queue, event deduplication, five-minute state/group/provider
  cooldown, bounded retries, uncertain delivery handling, provider/group choices,
  opt-in recovery/monthly summaries and Twilio default 20 API attempts per UTC day.
  Acceptance is not verified recipient receipt. No new immediate alert for delays.
- Monthly messages use the host clock and previous UTC month once per owned local
  group/provider, when enabled and coverage exists. No external calendar service;
  no automatic backlog beyond the previous month. Reports do not clear histories.

## Owner access and privacy

Normal native/Compose launch enables authenticated LAN access. The persistent
owner key loads automatically. Host-browser bootstrap is loopback-only, one-use,
60 seconds; signed browser cookies last 30 days across restarts. Keys/LAN pairing
links are hidden on ordinary startup, explicitly revealed in owner Settings or
--show-access-key. Resetting the owner key revokes every paired session. All paired
browsers have full configured-operator access, not individual friend accounts.
The user confirmed a Kali machine can pair and view the original host dashboard.

Pairing controls work before monitoring setup. Settings can reveal this host's
link or accept another host's complete /login#key link. The latter navigates the
browser to the original host; no data is copied or synchronized. Host-only mode
remains available. Host validation, same-origin JSON mutations, throttling,
HttpOnly/SameSite cookies, CSP/no-store/no-referrer/no-sniff and forwarded-header
distrust remain. Default HTTP is unencrypted; TLS launch options exist.

Device IP literals start hidden on reload/page restore/backend restart. Reveal is
explicit and temporary, never persisted; hostnames and friendly names remain
readable. External public-path cards are exempt. Settings values remain intact.
Masking is display-only: authenticated APIs/configuration contain real addresses.
No reverse DNS is performed. The tab favicon is an SVG PaP/ascending arrow; main
branding/layout is unchanged.

UI preference: midnight navy background #0b1220, surfaces #121a2b/#172133, text
#e7edf7, muted #9fb0c9, ice blue #7cc7ff and mint #9cffc7. Cards use soft lighting,
amber delays/degradation, red failure and violet unknown/unavailable. Preserve the
existing arrangement; status labels accompany colors. No editor recommendations
are needed in user documentation.

## Database, retention and migration

[docs/SCHEMA.md](docs/SCHEMA.md) is the current table/column reference. The database
has 13 application tables. JSON holds groups/devices/local identity; keys are
separate files. The legacy schema_version marker remains 1 despite compatible
additive tables. Startup creates missing tables/indexes; there is no ordered
schema-upgrade runner or unknown-future-version guard. A specific plaintext-provider
conversion to Fernet is implemented. Do not claim a complete migration framework.

Raw samples default to 30 days (configurable 1–365). Local notifications/deliveries
last 60 days. Availability/device/status/delay events last about 400 days. Active
incidents stay open; resolved incidents survive while retained notifications
reference them. Latest alert-state and delay logging-start markers persist.
Cleanup runs on startup/while running, not while stopped. Notification panels use
local-calendar months, default previews of two local messages/one delivery, and
six-entry scrolling expanded boxes. Month/preview clicks toggle/expand and polling
preserves selection/scroll. There is no fixed notification/delivery display cap.
All active plus the latest 50 resolved incidents are returned separately.

Encrypted .paf export/restore is a separate device-move feature. Current inner
payload is 2; legacy payload 1 is accepted, while the envelope label remains v1.
The owner downloads an encrypted file, retains the original pairing key, stops the
source, and confirms restore on a fresh destination. File plus key unlocks settings,
retained history and provider credentials. Installation keys do not transfer;
destination keys stay its own, providers start disabled and queued/interrupted
sends are cancelled. No remote fetch/stop/erase or ongoing synchronization exists.
Limits: 16 MiB serialized plaintext export; 32 MiB archive input; 500,000 rows per
imported table. Wrong keys, incompatible shapes and configured destinations fail.
Future incompatible schema changes require tested upgrades before release; users
should not manually edit SQL or files for a supported upgrade.

## Security and distribution

Provider settings encrypt with a separate local key; missing/wrong keys fail closed.
POSIX private directories/files use 0700/0600 and key/database symlinks are rejected.
This is not whole-database encryption or protection from a compromised OS account.
Source retains config.json/data paths; frozen Linux defaults to the XDG app-data
profile; Compose persists /data. --data-dir and PAF_* overrides exist.

Release staging allowlists app code/static assets/generic disabled defaults and
license notices. It excludes real settings, data, keys, notes, tests and environments,
then scans decompressed members for private host markers. The Linux x86_64 test
binary is unsigned and built on glibc 2.39. Browser and system ping are needed for
those UI/ICMP features. Only compatible Linux systems are targeted by that binary.

The compiled-server live test was declined earlier. Do not repeat/circumvent that
refusal without fresh authorization or claim end-to-end validation of the final
executable. Source tests and package checks are separate evidence.

GitHub protections were enabled October 27 and settings rechecked November 4:
Dependabot alerts/security-update PRs, weekly pip/Docker updates, secret scanning
and push protection, private vulnerability reporting, CodeQL default setup, and
rules against default-branch force pushes/deletion. Ordinary pushes remain allowed.
Initial CodeQL findings were individually reviewed/dismissed as intentional local
path inputs and fixed-file VM test execution; scanning was not disabled. See
[docs/REPOSITORY_SECURITY.md](docs/REPOSITORY_SECURITY.md) for dated evidence.
Commit/push completed work to the existing public repository after verification;
never include private state. Keep the user's useful README setup reference intact
while correcting stale statements. Do not perform live provider sends without
explicit user authorization.

## Future friend connectivity — discussion only

Latest discussion (October 30): two independently owned instances, each with a
Discord bot, exchange authorized summaries/rechecks/heartbeats through Discord.
The user requested a preview before integration. No bot/Gateway/command processing,
invitation acceptance, friend identities/grants/revocation, heartbeat exchange,
remote rechecks or independent watcher is implemented. Existing Discord support
is outbound webhook delivery. Never treat a webhook as a watchdog or bot receiver.

Proposed relationships need explicit owner acceptance, scoped credentials, selected
shared groups, expiry/replay/deduplication, revocation and honest last-seen status.
Sharing must stay non-transitive. Device addresses/details stay local unless
explicitly shared. The owner pairing key must never be used as a friend token.
Chosen Available/Busy/Do Not Disturb states are also proposals, separate from
measured health. Missing heartbeats do not prove the remote LAN is offline.

Twingate is separately installed/configured customer infrastructure, not an embedded
agent. Earlier Cloudflare relay, Telegram commands, n8n and ntfy ideas remain
unimplemented options. A phone's cellular link does not restore the host's uplink.
Discord as transport would itself be the relay; a watching peer must remain online.

## Validation reference

The published-baseline full source run (November 4) passed 106 Python tests and 15 JavaScript
cases after updating the development pytest pin to patched 9.0.3 for
GHSA-6w46-j5rx-g56g. A fresh runtime/development/build requirements audit found no
known vulnerabilities or skipped dependencies on this platform. The 0.2.2 build audit checked 702 members with no private-marker findings;
ZIP integrity/assets/checksum matched. The initial November 4 documentation review used:
read-only local schema comparison, fresh temporary schema initialization, Markdown
links/inventory/claim checks and existing archive verification. No live database
migration, host restart, network reconfiguration or provider send is authorized
by this documentation cleanup. See [docs/VALIDATION.md](docs/VALIDATION.md).


## November 4 security follow-up

The user requested security/safety checks during the documentation refresh. Fixed
the real development-only pytest advisory by pinning 9.0.3, verified its advisory
range, reran 106 Python/15 JavaScript cases, and audited runtime/development/build
requirements successfully. Rechecked existing GitHub controls and open CodeQL/secret
alerts (zero); preserve real dependency alerts until manifest processing resolves
them rather than dismissing affected pins. No runtime dependency, live database,
credential, provider send, host network or compiled-server execution was changed.

GitHub marked the pytest alert fixed, but its separate pip graph updater failed to
fetch the custom requirements.lock include. Renamed the identical pinned runtime
set to requirements-runtime.txt and updated all launch/build/Docker/development
references. Keep this filename so dependency scanning can fetch includes.


## November local calendar prototype — historical authorization

The user explicitly authorized a simple local implementation, with the app owning
schedules and optional calendar reminder copies. No calendar API/account integration
is requested. They explicitly said not to push anything. This overrides the earlier
default commit/push instruction for this work; leave changes uncommitted/local.
Version 0.3.0.dev1 adds a separate calendar_events.py module and calendar.js/html/css
category, using a separate private sidecar DB and PAF_CALENDAR_ENABLED=0 switch.
Core DB remains 13 tables/marker1; the sidecar owns calendar_tasks/calendar_runs.
Tasks: local reminders or saved UTC month-to-date report snapshots, once/daily/
weekly/monthly in an IANA zone, bounded worker outside probe timing, latest-missed
catch-up once and per-occurrence dedup. November 5: scheduled reports/reminders
can queue to explicitly selected enabled providers through the existing notifier.
.ics exports individual UTC reminder copies for the next year (max400); calendar
edits/deletions are not detected and do not change app tasks. The app offers keep,
finish-next-then-remove, or cancel, preserving completed history. Failed final tasks
pause rather than being removed. Run history lasts60days/latest100 preview.
The sidecar is deliberately excluded from existing .paf transfer payloads; document
this limitation rather than silently implying complete schedule migration. Ignore
.ics files, which can include free-text notes. No key rotation changes were made.
Separate build output: dist/calendar-prototype/, preserving the existing build.
No live host restart, real device probes, provider sends or external calendar
imports were performed by the agent; browser preview uses disposable sample data.
See docs/CALENDAR.md for behavior, storage, removal hooks and limitations.

Local calendar verification: 125 Python/15 JavaScript checks passed, including
19 calendar cases. Isolated source-browser preview verified save/completion/report/
ICS download and finish-next choices without console warnings/errors or horizontal
overflow; it was stopped and sample downloads cleaned up. Prototype build audit
checked706members with no private findings; ZIP/checksum/assets/module/version
verified. Existing stable artifact stayed unchanged. No compiled-server runtime
execution and no commits/pushes were performed.

## November 5 local scheduling correction

The user clarified that scheduling should deliver month-to-date results through
their existing notification preferences, rather than requiring calendar imports.
Implemented explicit per-task provider choices (default none), report default in
UI, optional .ics export, per-result public delivery states. Past dates catch up
now with report cutoff at the selected occurrence. Existing tasks/results remain
local-only on additive sidecar upgrade. A durable sidecar outbox plus core queue
event key prevents duplicate handoff on restart and records destination revisions
to skip credential changes during recovery. Provider enablement/group scope, normal
retries/uncertain handling, 15-minute queue expiry and SMS limits remain in force.
Completed occurrences are not replayed by editing; create a new task/time to test.
130 Python tests passed in the sandbox (real TCP test deselected; temporary test
adapter executes fake senders/sync handlers inline because thread wakeups stall).
Three JS test files passed. Outside-sandbox test execution was declined; no live
provider sends or host restart were performed. Work remains uncommitted/unpushed.

The November 5 separate Linux prototype rebuild passed the 706-member privacy
audit (16 private-marker checks, zero findings) and ZIP/binary checksum validation. It
remains unsigned, glibc 2.39 x86_64, and was not executed. Stable build unchanged.

## December 16 publication review — current authorization

The user reports over a month of successful live notification tests and requests
a sanity/PR/privacy review followed by a GitHub push. The prior no-push instruction
is superseded. Source 0.3.0 is prepared on a review branch, with no private state
or local build artifacts. Keep the source privacy scanner tools/audit_repository.py;
it checks publication inputs, staged blobs, reachable history and commit identities
without printing matched values. It complements existing release allowlists/audits.

Reviewed six Dependabot PRs: incorporate #1–#5 as one compatible tested set
(pytest9.2.0, anyio4.16.0, pydantic2.14.2 + matching core2.50.2,
opentelemetry-api1.45.2). The OpenTelemetry patch addresses the three open GitHub
dependency records for the same traceparent parsing issue. Python3.15 Docker PR#6
remains unadopted pending dedicated interpreter/container compatibility testing.
The live runtime environment is not modified; review tests/builds use /tmp isolation.

Fixed historical test-clock drift and preserved original creation time during
calendar outbox recovery so old messages expire. Added read-only GitHub Actions CI
with pinned action commits, full Python/JS tests, generic publication scan and
dependency audit; Dependabot now proposes action updates too. No host restart,
real device probe, live provider send or compiled-server execution is authorized
by this review. See docs/VALIDATION.md for dated checks and limitations.

## Original baseline and PR #7 integration

The user authorized merging PR#7 into main and explicitly asked to preserve the
original as a starting point. The permanent annotated tag `baseline-v0.2.2` points
to pre-calendar commit `f0df087b18895efd5a543c8a0f6bc8039ab966e5`. Never move/delete
that tag or overwrite the archived source. Keep normal development on main or new
branches and retain merge history; optional calendar code/storage remain separate.
The tag is historical source, not a promise that its old dependencies are current.
PR#7 passed the full134-test GitHub suite, JS tests, privacy/dependency checks and
CodeQL before integration; final checks must also run on the actual merged SHA.
