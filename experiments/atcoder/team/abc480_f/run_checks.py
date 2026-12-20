import subprocess, json
d = '/home/claude/at/team/abc480_f'
def run(s, inp): return subprocess.run(['python3', s], input=inp.encode(), capture_output=True, cwd=d).stdout.decode().strip()
tests = json.load(open(d + '/tests.json'))
bad = 0
for t in tests:
    if run('sol.py', t['input']) != t['output'].strip():
        bad += 1; print('BAD', t['input'][:50])
print('tests', len(tests), 'bad', bad)
agree = 0
for seed in range(1, 301):
    inp = subprocess.run(['python3', 'gen.py', str(seed), '7'], capture_output=True, cwd=d).stdout.decode()
    if run('sol.py', inp) == run('brute.py', inp): agree += 1
    else: print('MISMATCH', seed, repr(inp)); break
print('stress agree', agree)
