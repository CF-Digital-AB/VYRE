"""Runs window suites one after another and repeats their lines as GitHub annotations."""
import os, subprocess, sys, tempfile
exe, bad = os.path.abspath(sys.argv[1]), 0
for suite in sys.argv[2:]:
    name, *part = suite.split(':'); base = tempfile.mkdtemp(prefix='vyre-'); [os.makedirs(os.path.join(base, d)) for d in ('shots', 'tillagg')]
    try: r = subprocess.run([sys.executable, '-X', 'utf8', f'app/tests/{name}_check.py', exe, base, *part], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=280); code, text = r.returncode, r.stdout + r.stderr[-1500:]
    except subprocess.TimeoutExpired as e: code, text = 99, (e.stdout or b'').decode('utf-8', 'replace') + '\nTIMEOUT'
    print(f'=== {suite}: {code}\n{text}', flush=True); bad += code != 0
    lines = text.splitlines(); fel = [x for x in lines if not x.startswith('ok')]
    t = ('\n'.join(fel[-40:]) + f"\n{sum(x.startswith('ok') for x in lines)} ok-rader")[-3900:].replace('%', '%25').replace('\r', '').replace('\n', '%0A')
    print(f"::{'error' if code else 'notice'} title={suite.replace(':', ' ')} slut {code}::{t}", flush=True)
sys.exit(bad > 0)
