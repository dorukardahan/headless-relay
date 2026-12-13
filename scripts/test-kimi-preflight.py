#!/usr/bin/env python3
"""Exercise both documented Kimi alias checks offline, never a real client or config."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
DOCS = ('SKILL.md', 'references/cli-reference.md')
# Only execute the reviewed pipeline. Allow its old variable name solely to reproduce
# the zsh failure; reject it even on machines without zsh after running the matrix.
SAFE = r'''(
  set -o pipefail &&
  kimi_aliases=$(kimi provider list --json 2>/dev/null | python3 -I -c 'import json,sys; print(json.dumps(list(json.load(sys.stdin)["models"].keys())))' 2>/dev/null) &&
  printf '%s\n' "$kimi_aliases"
)'''
SECRET = 'synthetic-provider-canary'
KEYS = ['kimi-code/k3.1-pro', 'kimi-code/k3.1-pro-highspeed']
CONFIG = {'providers': {'test': {'api_key': SECRET}}, 'models': {k: {'provider': 'test'} for k in KEYS}}
CASES = {
    'ok': (json.dumps(CONFIG), 0),
    'exit-3': (json.dumps(CONFIG), 3),
    'bad-json': ('{' + SECRET, 0),
    'models-list': (json.dumps(dict(CONFIG, models=KEYS)), 0),
    'no-models': (json.dumps({'providers': CONFIG['providers']}), 0),
    'missing-cli': ('', 0),
}


def extract(doc):
    text = (ROOT / doc).read_bytes().decode('utf-8')
    blocks = [b for b in re.findall(r'^```bash\n(.*?)\n```$', text, re.M | re.S)
              if 'kimi provider list --json' in b]
    if len(blocks) != 1:
        sys.exit(f'FAIL: {doc}: expected one Kimi alias check')
    return blocks[0]


def run_cases(shell, command, snippets, work):
    # The private PATH has only our fake CLI and Python, including for missing-cli.
    env = {'PATH': str(work), 'HOME': str(work), 'ZDOTDIR': str(work), 'LC_ALL': 'C'}
    def run(args):
        return subprocess.run(command + args, cwd=work, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=10)

    pipefail = run(['-c', 'set -o pipefail']).returncode == 0
    if not pipefail and shell != 'sh':
        sys.exit(f'FAIL: {shell}: pipefail unavailable')
    if not pipefail:
        print('SKIPPED: sh lacks pipefail; testing fail-closed behavior only')
    fake, marker, script = work / 'kimi', work / 'called', work / 'check.sh'
    failed = False
    for name, (payload, status) in CASES.items():
        case_failed = False
        if name == 'missing-cli':
            fake.unlink()
        else:
            fake.write_text('#!/bin/sh\n[ "$*" = "provider list --json" ] || exit 2\n'
                            ': > called\nprintf "%s" "$PAYLOAD"\nexit "$STATUS"\n')
            fake.chmod(0o700)
        env.update(PAYLOAD=payload, STATUS=str(status))
        for doc, snippet in zip(DOCS, snippets):
            script.write_text(snippet + '\n', encoding='utf-8')
            for mode, args in [('script', [str(script)]), ('-c', ['-c', snippet])]:
                if marker.exists():
                    marker.unlink()
                r = run(args)
                success = pipefail and name == 'ok'
                expected = (json.dumps(KEYS) + '\n').encode() if success else b''
                if (SECRET.encode() in r.stdout + r.stderr or r.stdout != expected
                        or (r.returncode == 0) != success
                        or marker.exists() != (pipefail and name != 'missing-cli')):
                    print(f'FAIL: {doc} {shell} {mode} {name} rc={r.returncode} (output withheld)')
                    case_failed = True
        failed |= case_failed
        if not case_failed:
            print(f'{shell} {name}: {"PASS" if pipefail else "fail-closed only"} (both docs, script and -c)')
    return failed


def main():
    snippets = [extract(doc) for doc in DOCS]
    if snippets[0] != snippets[1]:
        sys.exit('FAIL: Kimi alias checks differ between documents')
    if snippets[0] not in (SAFE, SAFE.replace('kimi_aliases', 'aliases')):
        sys.exit('FAIL: unsafe Kimi alias filter; refusing to execute')
    failed = False
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        (work / 'python3').symlink_to(sys.executable)
        for shell in ('bash', 'zsh', 'sh'):
            path = shutil.which(shell)
            if not path:
                print(f'SKIPPED: {shell} not found on PATH')
                continue
            failed |= run_cases(shell, [path], snippets, work)
    if snippets[0] != SAFE:
        sys.exit('FAIL: aliases is a special parameter in zsh')
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
