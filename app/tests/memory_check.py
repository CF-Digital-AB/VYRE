"""Minne i tomt fönster, egna sidor, en sida och efter CF-AUTH-PASS. python memory_check.py VYRE.exe arbetsmapp"""
import sys
from drive import *
exe, base = sys.argv[1:3]; f = os.path.join(base, 'minne-%d' % (time.time() % 1e6)); os.makedirs(f); port, _ = server(lambda p: None if 'ico' in p else '<title>Ett</title><h1>Ett</h1>'); mb = lambda: usage(v.process.pid)
v = Vyre(exe, f); time.sleep(2); print('tomt fönster', mb()); v.do('setup'); time.sleep(1); print('inställningar', mb()); v.do('past'); time.sleep(1); print('historik', mb()); v.do('close'); v.go(f'http://127.0.0.1:{port}/ett'); until(lambda: v.title().startswith('Ett')); time.sleep(6); print('en sida', mb())
v.hit('tillagg'); until(v.box); time.sleep(3); v.hit('tillagg'); time.sleep(4); print('en sida efter att CF-AUTH-PASS använts', mb()); v.do('new'); v.do('only'); time.sleep(1); v.do('free'); time.sleep(8); print('bara egna sidor, valvet hålls öppet', mb(), v.tabs() if hasattr(v, 'tabs') else ''); v.close()
