"""Check Git publication inputs without printing matched private values.

Run from the project root. Default scans tracked + nonignored untracked files;
--staged reads the exact Git index. --history additionally checks reachable blobs
and commit identities. Local marker comparisons supplement common secret patterns;
this is a publication check, not a guarantee that arbitrary user text is anonymous.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

from audit_release import private_markers

SIGNATURES = (
    ('private key material', rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----'),
    ('GitHub token', rb'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b'),
    ('Slack token', rb'\bxox[baprs]-[A-Za-z0-9-]{25,}\b'),
    ('Slack webhook', rb'https://hooks\.slack\.com/services/[A-Za-z0-9]{8,}/[A-Za-z0-9]{8,}/[A-Za-z0-9]{20,}'),
    ('Discord webhook', rb'https://(?:discord(?:app)?\.com)/api/webhooks/[0-9]{15,}/[A-Za-z0-9_-]{40,}'),
    ('Telegram bot token', rb'\b[0-9]{8,}:[A-Za-z0-9_-]{30,}\b'),
    ('AWS access key', rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    ('personal home path', rb'/(?:home|Users)/(?!user(?:/|\b)|example(?:/|\b)|runner(?:/|\b))[^/\s\x00"\x27]+/'),
)


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root)


def publication_markers(root, local=True):
    markers = private_markers(root) if local else []
    config = Path(root)/'config.json'
    if local and config.is_file():
        value = json.loads(config.read_text())
        for peer in value.get('peers', []):
            names = [peer.get('name'), peer.get('owner')]
            names += [t.get('name') for t in peer.get('targets', []) if t.get('kind') == 'device']
            for name in names:
                if isinstance(name, str) and len(name) >= 5 and name.lower() not in {
                    'owner','local','router','outside','default','device','network'}:
                    markers.append((re.compile(rb'(?<![A-Za-z0-9_])'+re.escape(name.encode())+rb'(?![A-Za-z0-9_])', re.I),
                                    'private network/device label'))
    return markers + [(re.compile(pattern), category) for category, pattern in SIGNATURES]


def prohibited(name):
    path = PurePosixPath(name)
    private_dirs = {'data','dist','build','release','.venv','.build-venv','.aws','.codex','.agents','__pycache__'}
    if any(p in private_dirs for p in path.parts):
        return True
    leaf = path.name.lower()
    return (leaf.startswith('.env') or (leaf.startswith('config') and leaf.endswith('.json') and leaf != 'config.example.json')
            or leaf.endswith(('.key','.pem','.crt','.der','.p12','.pfx','.paf','.ics','.log','.db','.sqlite','.pyc'))
            or '.sqlite3' in leaf or '.db-' in leaf or '.sqlite-' in leaf)


def inspect(name, payload, markers):
    result = []
    if prohibited(name):
        result.append({'file': name, 'category': 'private/generated file'})
    for pattern, category in markers:
        for match in pattern.finditer(payload):
            result.append({'file': name, 'line': payload[:match.start()].count(b'\n')+1, 'category': category})
    return result


def audit(root, staged=False, history=False, local=True):
    root = Path(root)
    markers = publication_markers(root, local)
    findings, count = [], 0
    if staged:
        records = git(root, 'ls-files', '--stage', '-z').split(b'\0')
        for record in filter(None, records):
            meta, raw_name = record.split(b'\t', 1)
            mode, sha, stage = meta.split()
            name = raw_name.decode()
            if mode not in {b'100644',b'100755'} or stage != b'0':
                findings.append({'file': name, 'category': 'symlink/submodule/unmerged publication input'})
                continue
            findings += inspect(name, git(root, 'cat-file', 'blob', sha.decode()), markers)
            count += 1
    else:
        records = git(root, 'ls-files', '--cached', '--others', '--exclude-standard', '-z').split(b'\0')
        for name in sorted({n.decode() for n in records if n}):
            path = root/name
            if path.is_symlink():
                findings.append({'file': name, 'category': 'symlink publication input'})
            elif path.is_file():
                findings += inspect(name, path.read_bytes(), markers)
                count += 1
    history_count = 0
    if history:
        for row in git(root, 'rev-list', '--objects', '--all').splitlines():
            fields = row.split(b' ', 1)
            if len(fields) != 2:
                continue
            sha, raw_name = fields
            if git(root, 'cat-file', '-t', sha.decode()).strip() != b'blob':
                continue
            name = raw_name.decode()
            matches = inspect(name, git(root, 'cat-file', 'blob', sha.decode()), markers)
            findings += [dict(m,file='history:'+m['file']) for m in matches]
            history_count += 1
        identities = git(root, 'log', '--all', '--format=%an <%ae>%n%cn <%ce>')
        findings += inspect('commit identities', identities, markers)
    # Never include the matched bytes, snippets, database rows, or credentials.
    unique = list({(r['file'],r.get('line'),r['category']):r for r in findings}.values())
    return {'passed':not unique, 'files_checked':count, 'history_blobs_checked':history_count,
            'marker_checks':len(markers), 'staged':staged, 'findings':unique}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true')
    parser.add_argument('--history', action='store_true')
    parser.add_argument('--no-local-markers', action='store_true', help='CI: generic signatures only; no private installation needed')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    result = audit(root,args.staged,args.history,not args.no_local_markers)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
