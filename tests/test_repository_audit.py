from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from audit_repository import SIGNATURES, inspect, prohibited


def test_publication_audit_redacts_known_private_values():
    private=b'synthetic-operator-private-value'
    findings=inspect('README.md',b'example\n'+private,[(re.compile(re.escape(private)),'known private marker')])
    assert findings==[{'file':'README.md','line':2,'category':'known private marker'}]
    assert private.decode() not in str(findings)


def test_publication_audit_detects_credentials_and_private_files():
    markers=[(re.compile(pattern),name) for name,pattern in SIGNATURES]
    token=b'gh'+b'p_'+b'A'*36
    assert inspect('notes.md',token,markers)[0]['category']=='GitHub token'
    for name in ('data/access.key','profile.calendar.sqlite3-wal','.env.production','exports/report.ics','backup/config.personal.json','dist/app'):
        assert prohibited(name)
    for name in ('config.example.json','app/calendar_events.py','docs/SCHEMA.md','requirements-runtime.txt'):
        assert not prohibited(name)
    assert inspect('test.py',b'https://discord.com/api/webhooks/123/token',markers)==[]
