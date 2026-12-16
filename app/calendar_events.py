"""Optional local schedules and portable calendar copies; no external calendar APIs.

The feature owns a sidecar database and routes. Core monitoring does not depend on
its tables, and PAF_CALENDAR_ENABLED=0 disables its startup/storage/worker.
"""
import asyncio
from datetime import datetime, timedelta, timezone
import json
import logging
import sqlite3
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import Field, field_validator, model_validator

from .config import StrictModel
from .paths import private_file
from .presence import report

UTC = timezone.utc
log = logging.getLogger(__name__)


class EventInput(StrictModel):
    title: str = Field(min_length=1, max_length=100)
    group_id: str = Field(pattern=r'^[a-z0-9_-]{1,64}$')
    action: Literal['reminder', 'report'] = 'reminder'
    start_local: str = Field(max_length=16)
    timezone: str = Field(min_length=1, max_length=100)
    repeat: Literal['once', 'daily', 'weekly', 'monthly'] = 'once'
    note: str = Field(default='', max_length=1000)
    enabled: bool = True
    providers: list[Literal['discord', 'slack', 'telegram', 'twilio']] = Field(default_factory=list, max_length=4)

    @field_validator('title', 'note')
    @classmethod
    def clean_text(cls, value):
        if any(ord(c) < 32 and c not in '\n\t' for c in value):
            raise ValueError('Use ordinary text')
        if not value.strip() and value:
            raise ValueError('Text cannot contain only spaces')
        return value.strip()

    @model_validator(mode='after')
    def valid_date(self):
        try:
            local = datetime.strptime(self.start_local, '%Y-%m-%dT%H:%M')
            if not 1970 <= local.year <= 2100 or not self.title:
                raise ValueError()
            zone = ZoneInfo(self.timezone)
            if local_instant(local, zone) is None:
                raise ValueError()
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError('Choose a real local date/time and IANA time zone; skipped daylight-saving times are not valid starts') from None
        return self


class EventAction(StrictModel):
    action: Literal['pause', 'resume', 'cancel', 'after_next']


def local_instant(local, zone):
    # First occurrence on fall-back; skip nonexistent spring-forward wall times.
    value = local.replace(tzinfo=zone, fold=0).astimezone(UTC)
    return value if value.astimezone(zone).replace(tzinfo=None) == local else None


def occurrence(event, after, *, backwards=False):
    """Next > after or latest <= after, anchored to the original local start."""
    anchor = datetime.strptime(event['start_local'], '%Y-%m-%dT%H:%M')
    zone = ZoneInfo(event['timezone'])
    local = datetime.fromtimestamp(after, UTC).astimezone(zone).replace(tzinfo=None)
    repeat = event['repeat']
    if repeat == 'once':
        at = local_instant(anchor, zone).timestamp()
        return at if (at <= after if backwards else at > after) else None
    if repeat == 'monthly':
        estimate = (local.year-anchor.year)*12 + local.month-anchor.month
    else:
        estimate = (local.date()-anchor.date()).days // (7 if repeat == 'weekly' else 1)
    index = max(0, estimate + (1 if backwards else -1))
    # Calendar gaps need only a few iterations; cap defensively for corrupt state.
    for _ in range(400):
        if index < 0:
            return None
        try:
            if repeat == 'monthly':
                year, month0 = divmod(anchor.year*12 + anchor.month-1 + index, 12)
                candidate = anchor.replace(year=year, month=month0+1)
            else:
                candidate = anchor + timedelta(days=index*(7 if repeat == 'weekly' else 1))
            at = local_instant(candidate, zone)
        except (ValueError, OverflowError):
            at = None  # E.g. monthly on the 31st: skip months without that day.
        if at is not None and (at.timestamp() <= after if backwards else at.timestamp() > after):
            return at.timestamp()
        index += -1 if backwards else 1
    return None


class CalendarEvents:
    def __init__(self, monitor, path=None, notifier=None):
        self.monitor = monitor
        self.notifier = notifier
        self.path = private_file(path or monitor.store.path.with_suffix('.calendar.sqlite3'), create=True)
        for suffix in ('-wal', '-shm', '-journal'):
            sidecar = self.path.with_name(self.path.name+suffix)
            if sidecar.exists() or sidecar.is_symlink():
                private_file(sidecar)
        self.db = sqlite3.connect(self.path)
        try:
            self.db.row_factory = sqlite3.Row
            self.db.execute('PRAGMA journal_mode=WAL')
            self.db.execute('PRAGMA secure_delete=ON')
            self.db.executescript('''
                CREATE TABLE IF NOT EXISTS calendar_tasks(
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
                    group_id TEXT NOT NULL, action TEXT NOT NULL, start_local TEXT NOT NULL,
                    timezone TEXT NOT NULL, repeat TEXT NOT NULL, note TEXT NOT NULL,
                    enabled INTEGER NOT NULL, stop_after_next INTEGER NOT NULL DEFAULT 0,
                    deleted INTEGER NOT NULL DEFAULT 0, next_run REAL, created_at REAL NOT NULL,
                    updated_at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS calendar_due ON calendar_tasks(enabled,deleted,next_run);
                CREATE TABLE IF NOT EXISTS calendar_runs(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, owner TEXT NOT NULL,
                    title TEXT NOT NULL, group_name TEXT NOT NULL, scheduled_for REAL NOT NULL,
                    ran_at REAL NOT NULL, state TEXT NOT NULL, message TEXT NOT NULL, report TEXT,
                    UNIQUE(task_id,scheduled_for));
                CREATE INDEX IF NOT EXISTS calendar_run_time ON calendar_runs(owner,ran_at);
            ''')
            # Explicit, additive upgrade for the earlier local calendar prototype.
            for table, additions in {
                'calendar_tasks': {'providers': "TEXT NOT NULL DEFAULT '[]'"},
                'calendar_runs': {'delivery_targets': "TEXT NOT NULL DEFAULT '{}'",
                                  'delivery_message': "TEXT NOT NULL DEFAULT ''",
                                  'dispatched': 'INTEGER NOT NULL DEFAULT 1'}
            }.items():
                existing = {r['name'] for r in self.db.execute(f'PRAGMA table_info({table})')}
                for column, definition in additions.items():
                    if column not in existing:
                        self.db.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
            self.db.commit()
        except Exception:
            self.db.close()
            raise
        self.last_error = None

    def groups(self):
        settings = self.monitor.settings
        return {p.id:p for p in settings.peers if p.owner == settings.local_user and p.transport == 'local'}

    def task(self, task_id):
        row = self.db.execute('SELECT * FROM calendar_tasks WHERE id=? AND owner=? AND deleted=0',
                              (task_id,self.monitor.settings.local_user)).fetchone()
        if row is None:
            raise HTTPException(404, 'Scheduled task not found')
        value = dict(row)
        value['providers'] = json.loads(value['providers'])
        return value

    def data(self):
        owner = self.monitor.settings.local_user
        groups = self.groups()
        tasks = [dict(r) for r in self.db.execute('SELECT * FROM calendar_tasks WHERE owner=? AND deleted=0 ORDER BY created_at DESC', (owner,))]
        for task in tasks:
            task['providers'] = json.loads(task['providers'])
            task['group_name'] = groups[task['group_id']].name if task['group_id'] in groups else 'Group no longer available'
        history = []
        for row in self.db.execute('SELECT * FROM calendar_runs WHERE owner=? AND ran_at>=? ORDER BY ran_at DESC,id DESC LIMIT 100', (owner,self.monitor.clock()-60*86400)):
            value = dict(row)
            value['report'] = json.loads(value['report']) if value['report'] else None
            targets = json.loads(value.pop('delivery_targets'))
            targets.pop('_group', None)
            value.pop('delivery_message')
            dispatched = value.pop('dispatched')
            value['deliveries'] = []
            for provider in targets:
                delivery = self.monitor.store.db.execute(
                    'SELECT state,detail FROM deliveries WHERE provider=? AND event_key=?',
                    (provider,self.delivery_key(value['task_id'],value['scheduled_for']))).fetchone() if self.notifier else None
                value['deliveries'].append(dict(provider=provider, **dict(delivery)) if delivery else
                    dict(provider=provider,state='unavailable' if dispatched else 'pending',detail='Delivery history unavailable' if dispatched else 'Waiting for queue handoff'))
            history.append(value)
        return {'enabled':True, 'tasks':tasks, 'groups':[{'id':p.id,'name':p.name} for p in groups.values()],
                'history':history, 'error':self.last_error, 'destinations':self.notifier.public() if self.notifier else []}

    def save(self, payload, task_id=None):
        if payload.group_id not in self.groups():
            raise HTTPException(403, 'Choose one of your local groups')
        if len(set(payload.providers)) != len(payload.providers):
            raise HTTPException(422, 'Choose each notification destination once')
        configured = self.notifier.destinations() if self.notifier else {}
        for provider in payload.providers:
            d = configured.get(provider)
            if not d or not d.enabled or (d.groups and payload.group_id not in d.groups):
                raise HTTPException(422, 'Save and enable each chosen notification provider for this group in notification settings first')
        now = self.monitor.clock()
        original = self.task(task_id) if task_id else None
        value = payload.model_dump()
        first = local_instant(datetime.strptime(payload.start_local,'%Y-%m-%dT%H:%M'),ZoneInfo(payload.timezone)).timestamp()
        # An explicitly saved past start catches up once; no backlog flood.
        due = first if first >= now else occurrence(value,now,backwards=True)
        if due is None:
            due = occurrence(value,now)
        task_id = task_id or uuid4().hex
        with self.db:
            self.db.execute('''INSERT OR REPLACE INTO calendar_tasks
                (id,owner,title,group_id,action,start_local,timezone,repeat,note,enabled,stop_after_next,deleted,next_run,created_at,updated_at,providers)
                VALUES(?,?,?,?,?,?,?,?,?,?,0,0,?,?,?,?)''',
                (task_id,self.monitor.settings.local_user,payload.title,payload.group_id,payload.action,
                 payload.start_local,payload.timezone,payload.repeat,payload.note,int(payload.enabled),due,
                 original['created_at'] if original else now,now,json.dumps(payload.providers)))
        return self.task(task_id)

    def action(self, task_id, action):
        task = self.task(task_id)
        enabled, deleted, stop, due = task['enabled'],0,task['stop_after_next'],task['next_run']
        if action == 'cancel':
            enabled,deleted = 0,1
        elif action == 'pause':
            enabled = 0
        elif action == 'resume':
            due = occurrence(task,self.monitor.clock())
            enabled,stop = int(due is not None),0
        elif action == 'after_next':
            if due is None:
                raise HTTPException(422, 'This task has no remaining occurrence')
            enabled,stop = 1,1
        with self.db:
            self.db.execute('UPDATE calendar_tasks SET enabled=?,deleted=?,stop_after_next=?,next_run=?,updated_at=? WHERE id=?',
                            (enabled,deleted,stop,due,self.monitor.clock(),task_id))

    def rename_owner(self, old, new):
        if old == new:
            return
        with self.db:
            for table in ('calendar_tasks','calendar_runs'):
                self.db.execute(f'UPDATE {table} SET owner=? WHERE owner=?',(new,old))

    @staticmethod
    def delivery_key(task_id, due):
        return f'calendar:{task_id}:{int(due)}'

    def dispatch(self):
        if not self.notifier:
            return
        # Sidecar outbox commits before core queue insertion. After a crash the
        # stable event key deduplicates a repeated handoff; no direct HTTP here.
        rows = self.db.execute('SELECT * FROM calendar_runs WHERE dispatched=0 ORDER BY id LIMIT 16').fetchall()
        for row in rows:
            targets = json.loads(row['delivery_targets'])
            # Group ID is saved in the outbox, independent of later task edits.
            group_id = targets.pop('_group', None)
            owned = row['owner'] == self.monitor.settings.local_user and group_id in self.groups()
            with self.monitor.store.db:
                for provider, revision in targets.items():
                    self.notifier.enqueue_scheduled(provider,self.delivery_key(row['task_id'],row['scheduled_for']),
                        row['delivery_message'],group_id,revision,owned,created=row['ran_at'])
            with self.db:
                self.db.execute('UPDATE calendar_runs SET dispatched=1 WHERE id=?',(row['id'],))

    @staticmethod
    def notification_message(task, group, due, result):
        cutoff = datetime.fromtimestamp(due,UTC).strftime('%Y-%m-%d %H:%M UTC')
        # Bound user-controlled labels/notes so Discord's 2,000 character limit
        # cannot turn a valid schedule into an oversized provider request.
        heading = f"Ping_A_Friend · {task['title'][:100]} · {group.name[:100]} · scheduled {cutoff}. "
        if result is None:
            return heading + (task['note'] or 'Your scheduled reminder is ready.')
        seconds, delays = result['seconds'],result['delays']
        return (heading + f"Month-to-date {result['month']} (UTC), through that scheduled time: "
                f"available {result['available_days']:.2f} days; fully reachable {seconds['green']/3600:.2f}h; "
                f"partial {seconds['yellow']/3600:.2f}h; unreachable {seconds['red']/3600:.2f}h; "
                f"unknown {seconds['unknown']/3600:.2f}h; device incidents {result['device_incidents']}; "
                f"delayed checks {delays['count']}; worst delay " +
                (f"{delays['worst_ms']:.2f} ms." if delays['worst_ms'] is not None else 'none recorded.') +
                ' Recorded observations only; delays count as reachable. Device details stay in the dashboard.')

    async def tick(self, wait=False):
        # Avoid running report queries during TCP timing or bypassing batch locks.
        if not wait and self.monitor.lock.locked():
            return
        async with self.monitor.lock:
            self.dispatch()
            now = self.monitor.clock()
            rows = self.db.execute('SELECT * FROM calendar_tasks WHERE enabled=1 AND deleted=0 AND next_run<=? ORDER BY next_run LIMIT 4',(now,)).fetchall()
            groups = self.groups()
            for row in rows:
                task = dict(row)
                # Latest missed occurrence only, preserving original local recurrence.
                due = occurrence(task,now,backwards=True)
                if due is None or due < task['next_run']:
                    continue
                group = groups.get(task['group_id']) if task['owner'] == self.monitor.settings.local_user else None
                result = None
                if group is None:
                    state,message = 'skipped','Group is no longer owned/available. Task paused; edit to choose another group.'
                elif task['action'] == 'report':
                    try:
                        month = datetime.fromtimestamp(due,UTC).strftime('%Y-%m')
                        result = report(self.monitor.store,group.id,month,due)
                        state,message = 'completed',f'Month-to-date report saved for {month} (UTC), through its scheduled time. Uses recorded observations only.'
                    except (sqlite3.Error,ValueError):
                        state,message = 'failed','Report could not be generated. Review the local task and try a later occurrence.'
                else:
                    state,message = 'completed',task['note'] or 'Your scheduled local reminder is ready.'
                providers = json.loads(task['providers']) if state == 'completed' else []
                targets = {p:self.notifier.schedule_revision(p) if self.notifier else None for p in providers}
                if targets:
                    targets['_group'] = task['group_id']
                delivery_message = self.notification_message(task,group,due,result) if providers else ''
                next_run = occurrence(task,now)
                deleted = bool(task['stop_after_next'] and state == 'completed')
                with self.db:
                    self.db.execute('''INSERT OR IGNORE INTO calendar_runs
                       (task_id,owner,title,group_name,scheduled_for,ran_at,state,message,report,delivery_targets,delivery_message,dispatched) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                       (task['id'],task['owner'],task['title'],group.name if group else 'Unavailable group',due,now,state,message,
                        json.dumps(result) if result else None,json.dumps(targets),delivery_message,int(not targets)))
                    self.db.execute('UPDATE calendar_tasks SET next_run=?,enabled=?,deleted=?,updated_at=? WHERE id=?',
                                    (next_run,int(group is not None and state == 'completed' and next_run is not None and not deleted),int(deleted),now,task['id']))
            with self.db:
                self.db.execute('DELETE FROM calendar_runs WHERE ran_at<?',(now-60*86400,))
            self.dispatch()
            self.last_error = None

    async def loop(self):
        while True:
            try:
                await self.tick(wait=True)
            except Exception:
                log.error('Local calendar tasks could not run; monitoring continues')
                self.last_error = 'Schedules could not run. Review local storage and this section.'
            await asyncio.sleep(5)

    def close(self):
        self.db.close()

    def calendar_copy(self, task_id):
        task = self.task(task_id)
        if not task['enabled'] or task['next_run'] is None:
            raise HTTPException(422, 'Only an active task with an upcoming run can be exported')
        now = self.monitor.clock()
        if task['stop_after_next'] and task['next_run'] < now:
            raise HTTPException(422, 'The final run is already due. Wait for its local result before exporting.')
        start = max(now-0.001, task['next_run']-0.001)
        until = now+366*86400
        times = []
        at = occurrence(task,start)
        while at is not None and at <= until and len(times) < 400:
            times.append(at)
            if task['stop_after_next']:
                break
            at = occurrence(task,at)
        if not times:
            raise HTTPException(422, 'No upcoming occurrences in the next year')
        # Individual UTC events preserve each occurrence's DST conversion without
        # timezone-provider APIs or requiring a calendar library in the runtime.
        text = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Ping_A_Friend//Local schedules//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH']
        stamp = lambda t: datetime.fromtimestamp(t,UTC).strftime('%Y%m%dT%H%M%SZ')
        for at in times:
            text += ['BEGIN:VEVENT',f"UID:{task['id']}-{int(at)}@ping-a-friend.invalid",f'DTSTAMP:{stamp(now)}',
                     f'DTSTART:{stamp(at)}',f'DTEND:{stamp(at+300)}','CLASS:PRIVATE','TRANSP:TRANSPARENT',
                     'SUMMARY:'+ics_text(task['title']),
                     'DESCRIPTION:'+ics_text('Ping_A_Friend local '+task['action']+'. '+task['note']+
                     '\nThis is a calendar copy. Manage the task inside Ping_A_Friend. Calendar edits/deletions do not change the app schedule.'),
                     'BEGIN:VALARM','ACTION:DISPLAY','TRIGGER:PT0S','DESCRIPTION:Ping_A_Friend reminder','END:VALARM','END:VEVENT']
        text += ['END:VCALENDAR']
        return b'\r\n'.join(fold_line(line) for line in text)+b'\r\n'


def ics_text(value):
    return value.replace('\\','\\\\').replace('\r\n','\n').replace('\r','\n').replace('\n','\\n').replace(';','\\;').replace(',','\\,')


def fold_line(line):
    # Fold UTF-8 at 75 octets without splitting a code point (RFC 5545).
    result, chunk = [],b''
    for char in line:
        encoded = char.encode('utf-8')
        if len(chunk)+len(encoded) > 75:
            result.append(chunk); chunk=b' '
        chunk += encoded
    result.append(chunk)
    return b'\r\n'.join(result)


router = APIRouter(prefix='/api/calendar', tags=['Local schedules'])


def feature(request):
    service = getattr(request.app.state,'calendar_events',None)
    if service is None:
        raise HTTPException(503, 'Local schedules are disabled or unavailable; monitoring is independent')
    return service


@router.get('')
async def list_events(request: Request):
    return feature(request).data()


@router.post('')
async def create_event(payload: EventInput, request: Request):
    return feature(request).save(payload)


@router.put('/{task_id}')
async def edit_event(task_id: str, payload: EventInput, request: Request):
    return feature(request).save(payload,task_id)


@router.post('/{task_id}/action')
async def change_event(task_id: str, payload: EventAction, request: Request):
    feature(request).action(task_id,payload.action)
    return {'saved':True}


@router.get('/{task_id}/reminders.ics')
async def download_calendar(task_id: str, request: Request):
    return Response(feature(request).calendar_copy(task_id), media_type='text/calendar; charset=utf-8',
                    headers={'Content-Disposition':'attachment; filename="Ping_A_Friend-reminders.ics"'})
