# Validation evidence

Reviewed December 16, 2026 against source 0.3.0. Dates below distinguish actual
checks from older delivery results; documentation review does not repeat or extend
runtime verification automatically.

## Historical published source baseline

The published-baseline source test run, November 4, passed **106 Python tests** and
**15 JavaScript cases** using patched pytest 9.0.3. That historical source revision was
0.2.2; only the development test-runner pin changed in that follow-up. Coverage includes:

- ICMP parsing/permissions/timeouts and real localhost TCP success/refusal.
- Strict batch barriers for sizes 2–5, shared limits across groups, long lists,
  progress/freshness, busy rechecks, setup validation and identity/endpoint isolation.
- Failure confirmation/recovery/deduplication, restart/gap handling, owner filtering,
  authentication, cookie expiry/key reset, Host/origin checks and private-file rules.
- Availability intervals, unknown gaps, UTC month boundaries, long-term retention,
  notification queues/retries/uncertainty and provider payloads with fake senders.
- Draft-before-save tests, throttling/SMS limits, encrypted credential persistence,
  legacy plaintext conversion and missing/wrong-key rejection.
- Address masking, external-path exceptions, compact/expanded monthly history,
  rollover/scroll model, delayed-readings privacy and counts.
- Encrypted transfer round-trip, legacy payload compatibility, fresh-destination
  protection, wrong-key/tamper/incompatible-data rejection and no replay of sends.
- Delay logs retaining original names/thresholds, surviving raw pruning/restart,
  UTC/future filtering, full totals versus latest-50 preview, and older databases
  gaining tables without inventing earlier delay records.

Source compilation, JavaScript syntax and Git whitespace checks passed for the
0.2.2 source revision. The November 4 follow-up reran the full Python/JavaScript
suites after the pytest update. No live provider credentials are needed by the tests.

## Build evidence

The 0.2.2 Linux x86_64/glibc 2.39 build was packaged October 27. Its privacy audit
inspected **702 decompressed members** with no private-marker findings. ZIP
membership/integrity, dashboard asset equality and executable checksum were checked.
The binary is unsigned. A prior candidate's CLI help ran; the final compiled
server was not launched by the agent because that runtime test was declined.
Do not treat package checks as an end-to-end runtime result.

## Documentation/database review — November 4

- Read-only inspection of the local SQLite table/column metadata and marker `1`
  matched a fresh temporary database initialized from the current source.
- No live history/configuration/credentials were copied into documentation and no
  live upgrade, host restart or provider send was performed.
- The schema inventory, document links, version/feature/retention claims, private
  marker exclusions and existing ZIP integrity were checked.
- GitHub security settings were read back; they are documented separately in
  [REPOSITORY_SECURITY.md](REPOSITORY_SECURITY.md).

The initial documentation review was read-only. A subsequent security follow-up
on November 4 updated the development pytest pin from 8.3.5 to 9.0.3 for
[GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g), reran all
106 Python/15 JavaScript cases, and audited runtime/development/build requirements
with pip-audit: no known vulnerabilities or skipped dependencies were reported on
this platform. No penetration test or live notification/month-end send is implied.

## Earlier tests and user observations

Earlier delivery results are historical evidence, not a new test of 0.2.2. Prior
restricted-environment socket/threadpool failures were resolved for the later
authorized full runs; they are not current failing-test claims.

- October 10: the initial Docker build/startup, container loopback ICMP, persistent
  volume and desktop/mobile dashboard were exercised. The then-current Compose
  binding was loopback-only. Current Compose defaults to authenticated LAN access;
  those initial Docker checks do not validate the current container revision.
- October 17: isolated source-server LAN authentication/automatic pairing, batch
  setup and desktop/390px views were tested using temporary data. No customer
  firewall/router/Twingate changes were made.
- October 26: temporary browser previews verified monthly scrolling/compact
  notification history. Those screenshots do not validate every later UI change.
- The user reported successful real Discord/Slack test messages and confirmed that
  a Kali machine paired and displayed the original host's dashboard. This does
  not prove data migration, independent instances or out-of-home Twingate access.
- October 27: 40 direct camera TCP connection attempts outside the app all succeeded;
  three reproduced about one-second delays seen by the app. This supported a
  delay outside app timing logic, without identifying its device/network cause.

## Still unverified or unimplemented

Native Windows/macOS launching/ping output, rebuilt current Docker behavior,
customer-specific VPN/Docker Desktop routes, final compiled-server execution,
production SMS/Telegram delivery and complete real-device migration are not
claimed verified. Discord/Slack user tests do not establish delivery/read receipts.
Monthly scheduling has automated tests, not a claimed observed month-end send.

Friend identities/invitations/scoped access, full Discord bots, remote heartbeats,
remote rechecks and independent outage watching are unimplemented, rather than
untested capabilities. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Repeatable source checks

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
node --test tests/privacy.test.cjs tests/history.test.cjs
```

Run checks in a development environment. Tests use temporary stores and controlled
values; the real-socket case may need permission to bind localhost. Compiled runtime
checks require separate authorization under the existing recorded boundary.

The dependency-refresh follow-up renamed the exact pinned runtime requirements file
to `requirements-runtime.txt` so Dependabot can fetch its includes. Launchers, Docker
and build license collection were updated consistently; package versions are unchanged.


## Scheduled reports and reminders (0.3.0)

Source version 0.3.0 includes the optional calendar module.
[CALENDAR.md](CALENDAR.md) documents app-owned schedules, reminder/report results,
optional .ics copies (no calendar APIs/synchronization), and the private calendar
SQLite sidecar. Core tables and database marker are unchanged. Tasks/results are
not yet included in .paf transfers. Explicitly selected scheduled reports/reminders
use the existing provider queue. The December 16 publication review supersedes the
earlier local-only instruction; private installation state remains excluded.

### Local calendar prototype verification — November 4

The initial November 4 unpushed 0.3.0.dev1 working copy passed **125 Python tests and 15
JavaScript cases**, with 19 new calendar cases. Coverage includes owner/origin
checks, hidden-owner isolation, saved report snapshots, missed-run/restart dedup,
pause/resume/cancellation, unsuccessful final-run preservation, monthly gaps/DST,
ICS escaping/folding/alarms, and core operation with disabled/missing/broken calendar
storage/module. The core database remains unchanged; schedules use a sidecar.

An isolated localhost source preview used disposable sample data and fake probes.
Browser checks verified saving a repeating task, local completion, report expansion,
calendar-file download and finish-next removal choice. There were no captured
console warnings/errors or horizontal overflow in the default narrow viewport.
The sample download and temporary preview were cleaned up. No actual calendar
account/import or real device/provider send was tested.

The separate dist/calendar-prototype build passed a 706-member private-marker
audit, module/version/static-asset presence, ZIP integrity and checksum checks.
The existing stable artifact stayed unchanged. No compiled server was executed.
No commit or push was made for this prototype.

### Scheduled provider delivery — November 5

130 Python tests passed with the real TCP socket test deselected. The sandbox
blocks the thread/socket wakeup path, and approval to run outside it was declined.
A temporary test-only plugin ran fake notification senders and synchronous ASGI
handlers inline; production threading is unchanged. This verifies scheduling,
queue handoff/retry behavior and HTTP authorization with fake providers, not real
network/provider delivery. All three JavaScript test files passed, including form
submission/destination availability/status escaping. No new full-browser preview
was run for this revision. Tests cover old-sidecar additive upgrade, historical
cutoff, multi-provider queueing, restart deduplication, changed/disabled/group-scoped
destinations, recurring reminders, and visible retry/acceptance. No live sends,
compiled-server execution, commits or pushes were performed.

The November 5 separate Linux prototype rebuild passed the 706-member privacy
audit (16 private-marker checks, zero findings) and ZIP/binary checksum validation. It
remains unsigned, glibc 2.39 x86_64, and was not executed. Stable build unchanged.

## December 16 sanity, privacy and PR review

The operator reports over a month of successful live scheduled notifications. The
agent did not send a live message or restart the running installation during review.

- A disposable review environment resolves the compatible updates proposed by
  Dependabot #1–#5: pytest9.2.0, anyio4.16.0, pydantic2.14.2 with core2.50.2,
  and opentelemetry-api1.45.2. The live app environment is unchanged.
- 133 Python tests passed inside the sandbox using a temporary test-only inline
  adapter for fake senders/sync handlers; one real-TCP socket case was excluded.
  All three JavaScript test files passed. Production threading is unchanged. The
  checked-in CI workflow runs the full unmodified suite, including the TCP case.
- Fixed test-clock drift and original expiry preservation after interrupted calendar
  outbox handoff, with regression coverage. No general schema migration is claimed.
- Current dependency audit covered all 53 installed review/test/build/audit packages
  with zero known vulnerabilities and zero skipped dependencies.
- Local publication scan checks source + nonignored candidates, exact staged blobs,
  reachable history and commit identities. Known installation markers include
  keys/provider credentials, host paths/names, device addresses and network labels;
  matched values never appear in scan output. Common token/key patterns and private
  file exclusions are checked too. This is a best-effort review, not a proof that
  arbitrary prose contains no personal information.
- GitHub returned zero open secret/code scanning alerts. Three open dependency
  records concern the same OpenTelemetry issue fixed by1.45.2; their default-branch
  state cannot clear until the reviewed update lands on main. Docker PR#6 remains
  separate pending Python3.15/container testing.

A review-branch push/PR is authorized after these checks. Compiled-server runtime
testing remains outside this review; no release/tag or binary upload is implied.

The final source/staged publication scan checked79 files with30 generic/local
marker checks and124 existing reachable historical blobs, with zero findings.
The clean build-only environment produced a706-member Linux package with zero
private-marker findings; ZIP integrity and binary SHA256 matched, and test/audit
modules were absent. The binary was not executed or uploaded.

### GitHub PR verification

PR#7 CI ran the full unmodified Python suite successfully:134 tests, including the
real TCP socket case omitted locally. All JavaScript tests, publication checks and
dependency audit passed. Initial CodeQL review flagged the new JS test harness's
VM-based loading of a fixed local file and a lowercase-only negative assertion.
The harness now loads a statically named module with restored fake globals and
checks escaped output without a filtering regexp. No CodeQL rule was disabled and
no alert was dismissed to hide these findings. Application code/build inputs did
not change for this test-harness follow-up.
