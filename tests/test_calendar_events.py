from datetime import datetime, timezone
from pathlib import Path
import sqlite3

import pytest

from app.calendar_events import CalendarEvents, EventInput, occurrence
from app.main import create_app
from app.monitor import Monitor
from app.store import Store
from app.transport import Result
from conftest import api_client

UTC=timezone.utc

def ts(value):
    return datetime.fromisoformat(value).replace(tzinfo=UTC).timestamp()


def payload(**changes):
    return EventInput(title='Review devices',group_id='home',start_local='2026-11-15T09:00',timezone='UTC',**changes)


def service(settings,tmp_path,now):
    store=Store(tmp_path/'core.sqlite3')
    monitor=Monitor(settings,store,clock=lambda:now[0])
    return CalendarEvents(monitor),store


@pytest.mark.parametrize('start,zone,repeat,after,expected',[
    ('2026-01-31T09:00','UTC','monthly','2026-01-31T09:00','2026-03-31T09:00'),
    ('2026-03-07T02:30','America/New_York','daily','2026-03-07T07:30','2026-03-09T06:30'),
    ('2026-10-31T01:30','America/New_York','daily','2026-10-31T05:30','2026-11-01T05:30'),
    ('2026-10-31T01:30','America/New_York','daily','2026-11-01T05:30','2026-11-02T06:30'),
    ('2026-11-01T09:00','UTC','weekly','2026-11-02T00:00','2026-11-08T09:00'),
])
def test_recurrence_uses_local_calendar_handles_dst_and_missing_days(start,zone,repeat,after,expected):
    event=dict(start_local=start,timezone=zone,repeat=repeat)
    assert occurrence(event,ts(after))==ts(expected)


@pytest.mark.parametrize('change',[
    {'timezone':'../not-a-zone'},{'timezone':'Not/AZone'},
    {'start_local':'2026-03-08T02:30','timezone':'America/New_York'},
    {'start_local':'2026-02-30T09:00'},{'title':'   '},{'title':'bad\x00title'},
])
def test_invalid_task_values_rejected(change):
    value=dict(title='Review devices',group_id='home',start_local='2026-11-15T09:00',timezone='UTC')
    value.update(change)
    with pytest.raises(ValueError):EventInput(**value)


@pytest.mark.anyio
async def test_missed_runs_catch_up_once_restart_deduplicates_and_pause_skips(settings,tmp_path):
    now=[ts('2026-11-01T08:00')];cal,store=service(settings,tmp_path,now)
    task=cal.save(payload(repeat='daily'))
    now[0]=ts('2026-11-19T12:00')
    async with cal.monitor.lock:
        await cal.tick()
    assert not cal.data()['history']
    await cal.tick();await cal.tick()
    history=cal.data()['history']
    assert len(history)==1 and history[0]['scheduled_for']==ts('2026-11-19T09:00')
    assert cal.task(task['id'])['next_run']==ts('2026-11-20T09:00')
    cal.close();cal=CalendarEvents(cal.monitor)
    await cal.tick();assert len(cal.data()['history'])==1
    cal.action(task['id'],'pause');now[0]=ts('2026-11-23T12:00');await cal.tick()
    assert len(cal.data()['history'])==1
    cal.action(task['id'],'resume')
    assert cal.task(task['id'])['next_run']==ts('2026-11-24T09:00')
    cal.close();store.close()


@pytest.mark.anyio
async def test_report_is_saved_locally_at_due_time_and_cancellation_keeps_results(settings,tmp_path):
    now=[ts('2026-11-15T08:00')];cal,store=service(settings,tmp_path,now)
    p=settings.peers[0];t=p.targets[0]
    store.record(p,t,Result('delayed',1043.33),ts('2026-11-15T08:30'),90,60)
    task=cal.save(payload(action='report',repeat='monthly'))
    cal.action(task['id'],'after_next')
    now[0]=ts('2026-11-15T10:00');await cal.tick()
    data=cal.data()
    assert data['tasks']==[] and len(data['history'])==1
    result=data['history'][0]['report']
    assert result['month']=='2026-11' and result['delays']['count']==1
    assert result['period_seconds']==14*86400+9*3600
    assert not store.db.execute("SELECT 1 FROM sqlite_master WHERE name='calendar_tasks'").fetchone()
    assert not store.db.execute('SELECT 1 FROM notifications').fetchone()
    later=cal.save(payload())
    cal.action(later['id'],'cancel');now[0]=ts('2026-11-16T10:00');await cal.tick()
    assert len(cal.data()['history'])==1
    cal.close();store.close()


def test_ics_has_dst_correct_times_escaped_text_alarm_and_no_automatic_secrets(settings,tmp_path):
    now=[ts('2026-10-30T12:00')];cal,store=service(settings,tmp_path,now)
    event=EventInput(title='Calendar é; label',note='hello\nEND:VEVENT\nBEGIN:evil,yes',group_id='home',start_local='2026-10-31T09:00',timezone='America/New_York',repeat='daily')
    task=cal.save(event);raw=cal.calendar_copy(task['id']);text=raw.decode()
    assert all(len(line)<=75 for line in raw.split(b'\r\n'))
    assert 'DTSTART:20261031T130000Z' in text
    assert 'DTSTART:20261101T140000Z' in text
    assert 'BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:PT0S' in text
    assert 'SUMMARY:Calendar é\\; label' in text
    assert '\r\nBEGIN:evil' not in text
    assert settings.peers[0].targets[0].host not in text
    # Calendar files are static copies; app data remains unchanged by export.
    assert cal.task(task['id'])['enabled']==1
    assert text.count('BEGIN:VEVENT')<=400
    cal.close();store.close()


@pytest.mark.anyio
async def test_calendar_api_requires_owner_and_inherits_request_boundaries(settings,tmp_path):
    app=create_app(settings,tmp_path/'core.db',background=False,lan_mode=True,access_key_path=tmp_path/'owner.key')
    async with api_client(app) as client:
        app.state.monitor.clock=lambda:ts('2026-11-15T08:00')
        assert (await client.get('/api/calendar')).status_code==401
        assert (await client.post('/api/calendar',json=payload().model_dump())).status_code==401
        await client.post('/api/login',json={'key':app.state.access.key})
        assert (await client.post('/api/calendar',json=payload().model_dump(),headers={'Origin':'https://untrusted.example'})).status_code==403
        task=(await client.post('/api/calendar',json=payload().model_dump())).json()
        assert (await client.get('/api/calendar/'+task['id']+'/reminders.ics')).status_code==200
        value=payload().model_dump();value['group_id']='hidden'
        assert (await client.post('/api/calendar',json=value)).status_code==403
        app.state.monitor.settings.local_user='different'
        assert (await client.get('/api/calendar')).json()['tasks']==[]
        assert (await client.get('/api/calendar/'+task['id']+'/reminders.ics')).status_code==404
        assert (await client.post('/api/calendar/'+task['id']+'/action',json={'action':'cancel'})).status_code==404


@pytest.mark.anyio
async def test_feature_can_be_disabled_or_unavailable_without_breaking_core(settings,tmp_path,monkeypatch):
    monkeypatch.setenv('PAF_CALENDAR_ENABLED','0')
    app=create_app(settings,tmp_path/'disabled.db',background=False)
    async with api_client(app) as client:
        assert (await client.get('/api/status')).status_code==200
        assert (await client.get('/api/calendar')).status_code==503
        assert not (tmp_path/'disabled.calendar.sqlite3').exists()
    monkeypatch.setenv('PAF_CALENDAR_ENABLED','1')
    (tmp_path/'broken.calendar.sqlite3').write_text('not a database')
    app=create_app(settings,tmp_path/'broken.db',background=False)
    async with api_client(app) as client:
        assert (await client.get('/api/status')).status_code==200
        assert (await client.get('/api/calendar')).status_code==503


@pytest.mark.anyio
async def test_group_removed_task_pauses_and_display_name_change_preserves_ownership(settings,tmp_path):
    app=create_app(settings,tmp_path/'core.db',background=False,settings_path=tmp_path/'config.json')
    async with api_client(app) as client:
        task=(await client.post('/api/calendar',json=payload().model_dump())).json()
        response=await client.post('/api/setup',json={'local_user':'renamed','network_name':'Home','batch_size':2,'devices':[
            {'id':'one','name':'One','host':'router.local','method':'icmp','port':443,'delayed_ms':100},
            {'id':'two','name':'Two','host':'nas.local','method':'icmp','port':443,'delayed_ms':100}]})
        assert response.status_code==200,response.text
        assert (await client.get('/api/calendar')).json()['tasks'][0]['owner']=='renamed'
        app.state.monitor.clock=lambda:ts('2026-11-15T10:00')
        app.state.monitor.settings.peers[0].owner='other'
        await app.state.calendar_events.tick()
        result=(await client.get('/api/calendar')).json()
        assert result['history'][0]['state']=='skipped'
        assert not result['tasks'][0]['enabled']


@pytest.mark.anyio
async def test_finish_then_remove_waits_for_success_not_a_failed_report(settings,tmp_path,monkeypatch):
    now=[ts('2026-11-15T08:00')];cal,store=service(settings,tmp_path,now)
    task=cal.save(payload(action='report',repeat='monthly'))
    cal.action(task['id'],'after_next')
    def broken(*args):raise ValueError('test failure')
    monkeypatch.setattr('app.calendar_events.report',broken)
    now[0]=ts('2026-11-15T10:00');await cal.tick()
    data=cal.data()
    assert data['history'][0]['state']=='failed'
    assert len(data['tasks'])==1 and not data['tasks'][0]['enabled']
    cal.close();store.close()


@pytest.mark.anyio
async def test_missing_optional_module_does_not_stop_monitoring(settings,tmp_path,monkeypatch):
    import builtins
    original=builtins.__import__
    def without_calendar(name,*args,**kwargs):
        if name=='calendar_events':raise ImportError('optional test module unavailable')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',without_calendar)
    app=create_app(settings,tmp_path/'no-module.db',background=False)
    async with api_client(app) as client:
        assert (await client.get('/api/status')).status_code==200
        assert (await client.get('/api/calendar')).status_code==503
        assert app.state.calendar_events is None


async def notification_service(settings,tmp_path,now,providers=('discord',)):
    from app.notify import Notifier, DestinationInput
    cal,store=service(settings,tmp_path,now)
    sent=[]
    notifier=Notifier(store,sender=lambda d,m:sent.append((d.provider,m)),clock=lambda:now[0])
    cal.notifier=notifier
    for provider in providers:
        secret='https://discord.com/api/webhooks/123/token' if provider=='discord' else 'https://hooks.slack.com/services/T/B/token'
        await notifier.configure(DestinationInput(provider=provider,enabled=True,secret=secret))
    return cal,store,notifier,sent


@pytest.mark.anyio
async def test_past_report_sends_cutoff_snapshot_to_chosen_providers_once(settings,tmp_path):
    now=[ts('2026-11-17T10:00')]
    cal,store,notifier,sent=await notification_service(settings,tmp_path,now,('discord','slack'))
    peer=settings.peers[0];target=peer.targets[0]
    store.record(peer,target,Result('delayed',1043.33),ts('2026-11-14T08:30'),90,60)
    store.record(peer,target,Result('delayed',2000),ts('2026-11-16T08:30'),90,60)
    task=cal.save(payload(action='report',providers=['discord','slack']))
    await cal.tick()
    result=cal.data()['history'][0]
    assert result['report']['delays']['count']==1
    assert {d['state'] for d in result['deliveries']}=={'pending'}
    assert 'delivery_targets' not in result and 'delivery_message' not in result
    await notifier.deliver_once()
    assert {p for p,m in sent}=={'discord','slack'}
    for provider,message in sent:
        assert '2026-11-15 09:00 UTC' in message and 'delayed checks 1' in message
        assert 'unknown' in message and target.host not in message
        assert len(message)<2000
    assert {d['state'] for d in cal.data()['history'][0]['deliveries']}=={'accepted'}
    # Re-saving a finished occurrence and a crash after queue insertion cannot duplicate it.
    cal.save(payload(action='report',providers=['discord','slack']),task['id'])
    cal.db.execute('UPDATE calendar_runs SET dispatched=0');cal.db.commit()
    await cal.tick();await notifier.deliver_once()
    assert len(sent)==2
    cal.close();store.close()


@pytest.mark.anyio
async def test_schedule_rejects_unconfigured_disabled_or_wrong_group_provider(settings,tmp_path):
    from fastapi import HTTPException
    from app.notify import DestinationInput
    now=[ts('2026-11-15T08:00')]
    cal,store,notifier,sent=await notification_service(settings,tmp_path,now)
    with pytest.raises(HTTPException):cal.save(payload(providers=['slack']))
    with pytest.raises(HTTPException):cal.save(payload(providers=['discord','discord']))
    await notifier.configure(DestinationInput(provider='discord',enabled=True,groups=['other']))
    with pytest.raises(HTTPException):cal.save(payload(providers=['discord']))
    await notifier.configure(DestinationInput(provider='discord',enabled=False))
    with pytest.raises(HTTPException):cal.save(payload(providers=['discord']))
    cal.save(payload())
    now[0]=ts('2026-11-15T10:00');await cal.tick();await notifier.deliver_once()
    assert sent==[] and cal.data()['history'][0]['deliveries']==[]
    cal.close();store.close()


@pytest.mark.anyio
async def test_outbox_survives_restart_without_redirecting_changed_destination(settings,tmp_path,monkeypatch):
    from app.notify import DestinationInput
    now=[ts('2026-11-15T08:00')]
    cal,store,notifier,sent=await notification_service(settings,tmp_path,now)
    cal.save(payload(providers=['discord'],note='Check devices'))
    now[0]=ts('2026-11-15T10:00')
    original=cal.dispatch
    monkeypatch.setattr(cal,'dispatch',lambda:None)
    await cal.tick()
    assert cal.data()['history'][0]['deliveries'][0]['state']=='pending'
    await notifier.configure(DestinationInput(provider='discord',enabled=True,secret='https://discord.com/api/webhooks/456/newtoken'))
    cal.close();cal=CalendarEvents(cal.monitor,notifier=notifier)
    await cal.tick();await notifier.deliver_once()
    assert not sent
    assert cal.data()['history'][0]['deliveries'][0]['state']=='skipped'
    cal.close();store.close()


@pytest.mark.anyio
async def test_disabled_at_due_skips_and_notification_retry_is_visible(settings,tmp_path):
    from app.notify import DestinationInput, DeliveryError
    now=[ts('2026-11-15T08:00')]
    cal,store,notifier,sent=await notification_service(settings,tmp_path,now)
    cal.save(payload(providers=['discord']))
    await notifier.configure(DestinationInput(provider='discord',enabled=False))
    now[0]=ts('2026-11-15T10:00');await cal.tick();await notifier.deliver_once()
    assert not sent and cal.data()['history'][0]['deliveries'][0]['state']=='skipped'
    await notifier.configure(DestinationInput(provider='discord',enabled=True))
    task=cal.save(payload(providers=['discord']))
    await cal.tick()
    def retry(d,m):raise DeliveryError('Provider returned HTTP 429',retry=True)
    notifier.sender=retry
    await notifier.deliver_once()
    row=store.db.execute("SELECT * FROM deliveries WHERE event_key=?",(cal.delivery_key(task['id'],ts('2026-11-15T09:00')),)).fetchone()
    assert row['attempts']==1 and row['state']=='pending'
    now[0]+=61;notifier.sender=lambda d,m:sent.append((d.provider,m))
    await notifier.deliver_once()
    assert len(sent)==1
    assert cal.data()['history'][0]['deliveries'][0]['state']=='accepted'
    cal.close();store.close()


@pytest.mark.anyio
async def test_upgrade_earlier_calendar_sidecar_preserves_local_tasks_and_history(settings,tmp_path):
    now=[ts('2026-11-15T10:00')];cal,store=service(settings,tmp_path,now)
    cal.save(payload());await cal.tick()
    cal.db.execute('ALTER TABLE calendar_tasks DROP COLUMN providers')
    for column in ('delivery_targets','delivery_message','dispatched'):
        cal.db.execute(f'ALTER TABLE calendar_runs DROP COLUMN {column}')
    cal.db.commit();cal.close()
    cal=CalendarEvents(cal.monitor)
    assert cal.data()['tasks'][0]['providers']==[]
    assert cal.data()['history'][0]['deliveries']==[]
    assert cal.data()['history'][0]['state']=='completed'
    cal.close();store.close()


@pytest.mark.anyio
async def test_api_schedule_uses_application_notifier_and_recurs(settings,tmp_path):
    from app.notify import DestinationInput
    app=create_app(settings,tmp_path/'core.db',background=False)
    async with api_client(app) as client:
        now=[ts('2026-11-15T08:00')]
        app.state.monitor.clock=lambda:now[0]
        app.state.notifier.clock=lambda:now[0]
        messages=[]
        app.state.notifier.sender=lambda d,m:messages.append(m)
        await app.state.notifier.configure(DestinationInput(provider='discord',enabled=True,secret='https://discord.com/api/webhooks/123/token'))
        value=payload(providers=['discord'],repeat='daily',note='Check the camera').model_dump()
        response=await client.post('/api/calendar',json=value)
        assert response.status_code==200
        await app.state.calendar_events.tick()
        assert not (await client.get('/api/calendar')).json()['history']
        now[0]=ts('2026-11-15T09:00')
        await app.state.calendar_events.tick();await app.state.notifier.deliver_once()
        assert len(messages)==1 and 'Check the camera' in messages[0]
        task_id=response.json()['id']
        assert app.state.calendar_events.task(task_id)['next_run']==ts('2026-11-16T09:00')
        now[0]=ts('2026-11-16T09:00')
        await app.state.calendar_events.tick();await app.state.notifier.deliver_once()
        result=(await client.get('/api/calendar')).json()
        assert len(messages)==2 and len(result['history'])==2
        assert all(r['deliveries'][0]['state']=='accepted' for r in result['history'])
        assert 'https://discord.com/api/webhooks' not in str(result)


@pytest.mark.anyio
async def test_interrupted_schedule_handoff_preserves_original_expiry(settings,tmp_path,monkeypatch):
    now=[ts('2026-11-15T08:00')]
    cal,store,notifier,sent=await notification_service(settings,tmp_path,now)
    cal.save(payload(providers=['discord']))
    original=cal.dispatch
    monkeypatch.setattr(cal,'dispatch',lambda:None)
    now[0]=ts('2026-11-15T09:00');await cal.tick()
    # A crash before handing off must not give an old notification a fresh lifetime.
    now[0]=ts('2026-11-15T10:00')
    monkeypatch.setattr(cal,'dispatch',original)
    await cal.tick();await notifier.deliver_once()
    assert not sent
    assert cal.data()['history'][0]['deliveries'][0]['state']=='expired'
    cal.close();store.close()
