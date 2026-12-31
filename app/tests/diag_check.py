import subprocess, sys
from drive import *
exe, base = sys.argv[1:3]
print('whoami', subprocess.run('whoami /groups', capture_output=True, text=True, shell=True).stdout[-900:])
port, seen = server(lambda p: '<title>Ett</title>hej'); v = Vyre(exe, os.path.join(base, 'd'), f'http://127.0.0.1:{port}/ett', port=9477); time.sleep(12)
print('titel', v.title(), 'sett', seen, 'sidor', pages(9477))
r = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process -Filter \"name='msedgewebview2.exe'\" | select -First 2 -Expand CommandLine; (Get-ItemProperty 'HKLM:\\SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}').pv"], capture_output=True, text=True); print(r.stdout[-2500:], r.stderr[-500:]); v.close(); sys.exit(1)
