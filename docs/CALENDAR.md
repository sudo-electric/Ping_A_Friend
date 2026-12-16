# Scheduled reports and reminders

Source version 0.3.0, reviewed December 16, 2026. The operator reported successful
live notification testing over more than a month. Calendar schedules are owned by
the app; no calendar OAuth/API, account credentials, subscription feed or external
calendar writes are implemented. Optional .ics downloads are manual reminder copies.

## Try it

Restart the source app and refresh its dashboard. Expand **Scheduled reports & reminders**, then **Add or edit a task**. Choose a saved local group, a title, a
reminder or saved month-to-date report, first date/time, IANA time zone, and repeat
(once, daily, weekly, monthly). Select saved/enabled notification providers or
leave all unchecked for local results only. Providers must permit the chosen group.
For a quick test create a **new** report task with a recent past date: the next
scheduler pass records its historical snapshot and queues the selected messages. No network probe is forced.
A downloaded calendar file is available on an active task with upcoming occurrences.

The app owns the schedule. Calendar exports contain individual UTC events for the
next 366 days, at most 400 entries, with stable occurrence UIDs and display alarms.
Each date is converted independently from the chosen local zone so daylight-saving
offsets are correct. Monthly nonexistent dates and spring-forward nonexistent
wall times are skipped; repeated fall-back times use their first occurrence.
The host needs an IANA time-zone database for the selected zone.

Import the .ics file into your own calendar app. No sign-in/API configuration is
needed in Ping_A_Friend. Titles/notes and dates are included in plaintext; no device
addresses, group names, owner keys or provider credentials are automatically added.
The user may still choose to type sensitive details in free text. Calendar clients
control import/deduplication/alarm behavior, which needs testing in the user's
chosen client. These are individual reminder copies, not a connected recurring
series: imports do not refresh, edits/deletions outside the app are not detected,
and reimporting may create duplicates. Re-export later for another year's copies.

## Local execution

- The optional worker checks every five seconds, handles at most four due tasks
  per pass, and waits while device probes hold the monitor lock.
- After downtime, each active task catches up with the latest missed occurrence
  once, skips the earlier backlog and continues its original local recurrence.
- Reminder results stay in the local calendar history. Report results save a
  snapshot for the UTC month containing the scheduled occurrence, through that
  occurrence's time. Saved coverage is not a new live device check.
- Reports/reminders can send through explicitly selected saved/enabled Discord,
  Slack, Telegram or Twilio destinations. Existing monthly provider notifications
  continue independently; their monthly opt-in does not control these schedules.
- The default new task is a report. Existing tasks remain local-only until edited
  to select destinations. A completed occurrence is never replayed by editing it;
  create a new task or choose a new due time for a fresh test.
- Past dates run now but reports stop at the scheduled cutoff, not today's time.
  Missing observations are shown as unknown rather than invented history.
- Each result shows per-provider queue/delivery status. Accepted means provider
  acceptance, not verified receipt. The normal bounded retries, 15-minute queued
  alert expiry, uncertain delivery handling and SMS daily attempt caps apply.
- A durable sidecar outbox hands off each occurrence to the core queue using a
  stable deduplication key. Restart recovery cannot redirect an undispatched
  message to changed credentials: it is skipped. Disabled/removed/non-owned or
  group-disallowed destinations at execution/handoff are skipped too. Settings
  changes cancel already pending provider deliveries as before. Cancelling a task
  stops future occurrences; it does not recall a result already queued/accepted.
- Report messages include title, group name, cutoff, aggregate reachability,
  unknown coverage, incident count and delayed-check count/worst latency. No device
  addresses or credentials are automatically included; per-device details stay local.
  Reminder messages include the user-entered note. User text can contain private
  details, so review it before selecting an external destination.
- Pause stops execution; resume skips paused occurrences. Edit saves the chosen
  start/recurrence and preserves results. A given task/occurrence is recorded once;
  use a new due time for an intentionally repeated one-time task.
- **Remove task…** lets the user keep it by closing the menu, finish the next
  occurrence then remove, or cancel pending/future work immediately. These are
  app choices, not reactions to external calendar deletion. Failed/skipped final
  runs pause for review rather than removing the task. Completed history remains.
- Removed/non-owned groups cause their tasks to pause with a skipped result.
  Changing the local display name through Settings preserves task ownership.

Run history/report snapshots retain 60 days; the UI previews the latest 100. Task
rows are soft-cancelled so history remains intelligible. No scheduled expiry
removes task definitions. The app must be running for local execution; the imported
calendar may still remind independently while the host is off.

## Separate module, storage and switch

Feature code: `app/calendar_events.py`. Its own UI files are
`app/static/calendar.js`, `calendar.html`, and `calendar.css`. The main application
only wires startup/shutdown, routes and local-owner renaming; index.html provides
the category mount/assets. Core monitoring and incident code do not use calendar tables. The notifier
provides a small idempotent queue adapter without depending on calendar storage. No new package dependency is required.

The feature uses `ping_a_friend.calendar.sqlite3` beside the core database (or the
same core filename stem plus `.calendar.sqlite3` for a custom DB). It owns two
tables, `calendar_tasks` and `calendar_runs`; the core database remains its existing
13-table layout and marker 1. Calendar storage uses the existing private-file
permissions/symlink checks and WAL. Notes and report snapshots are not encrypted
as a whole. Back up this sidecar separately if you want to preserve the prototype.
It is **not included in current .paf installation transfers**. After transferring
core data, review local tasks/groups; the two databases are independent.

To disable the feature without changing files, launch with environment variable
`PAF_CALENDAR_ENABLED=0` (POSIX example: `PAF_CALENDAR_ENABLED=0 sh start.sh`).
No calendar storage/worker is initialized; core monitoring continues. An unavailable
calendar database also leaves the main app running. The optional import is guarded, so a missing calendar module also leaves core
monitoring running. When retiring it permanently, remove its small startup/router/
index hooks and UI assets too. Disabling does not delete private calendar data.

A separate Linux test build is written under `dist/calendar-prototype/`, preserving
the existing stable artifact. The compiled-server smoke test remains under its
previous declined-test boundary; packaging does not prove compiled execution.

## Calendar database inventory

`calendar_tasks`: `id`, `owner`, `title`, `group_id`, `action`, `start_local`,
`timezone`, `repeat`, `note`, `enabled`, `stop_after_next`, `deleted`, `next_run`,
`created_at`, `updated_at`, `providers` (JSON provider names).

`calendar_runs`: `id`, `task_id`, `owner`, `title`, `group_name`, `scheduled_for`,
`ran_at`, `state`, `message`, `report`, `delivery_targets`, `delivery_message`,
`dispatched`. The outbox target JSON contains provider destination revision digests
and the group ID, never provider credentials. Internal outbox fields are not returned
by the calendar API; history returns public delivery state/detail instead. The report column stores a JSON snapshot;
`(task_id,scheduled_for)` is unique. There is no SQL foreign key into the core DB. Startup explicitly adds the four
new columns to the earlier prototype sidecar, preserving tasks/results and defaulting
old tasks to local-only and old results to already dispatched.

Routes, protected by the main owner/Host/origin boundary:
`GET/POST /api/calendar`, `PUT /api/calendar/{id}`,
`POST /api/calendar/{id}/action`, and `GET /api/calendar/{id}/reminders.ics`.
Only owned local groups may receive new/edited tasks. Each task/history row is
filtered by the configured local owner. The static UI template contains no private
instance data. No token is embedded in calendar exports.

## Verification

The November 4 initial prototype passed 125 Python tests and 15 JavaScript cases.
The November 5 provider update passed 130 Python tests with one real-socket test
excluded in the sandbox, plus all three JavaScript test files (including the new
schedule form test). A temporary test-only adapter executes fake sender/sync calls
inline because sandbox thread wakeups stall; production threading was not changed.
Outside-sandbox execution was declined; no live notification was sent.
Isolated browser checks verified saving/repeating/completion, report display,
calendar download and finish-next removal controls, without console errors or
horizontal overflow at the browser's default narrow size. ICS content, DST and
folding have automated coverage; a real external calendar import is for user testing.
The separate package passed its privacy/integrity checks; its compiled server has
not been run. The user authorized publication after the December 16 review.

## November 5 scheduling update

The separate `dist/calendar-prototype/` ZIP was rebuilt with scheduled provider
delivery and passed privacy/integrity checks. The stable artifact is unchanged.
Test the updated source with `sh start.sh`, or the separate prototype package;
restart its process and refresh the browser.
No commit/push, live provider send, or compiled runtime execution was performed by
the agent for this update. See VALIDATION.md for the current verification limits.

## December 16 publication review

The notification queue preserves the original run time when recovering an
interrupted sidecar handoff, so a stale message cannot acquire a new 15-minute
expiry window. Existing queue deduplication, provider revision checks, retry bounds,
SMS caps and uncertain-delivery semantics remain. Calendar authentication tests
use a fixed test clock rather than depending on a future real-world date.

See VALIDATION.md for current checks and distribution limits. The optional module
and separate storage remain removable; no real installation data is a release input.
