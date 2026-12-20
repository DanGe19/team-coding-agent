import json, subprocess
d = '/home/claude/at/team/abc479_g'
def run(script, inp):
    return subprocess.run(['python3', script], input=inp.encode(), capture_output=True, cwd=d).stdout.decode().split()
tests = json.load(open(d + '/tests.json'))
bad = 0
for t in tests:
    if run('sol.py', t['input']) != t['output'].split():
        bad += 1; print('BAD test', t['input'][:60])
print('tests', len(tests), 'bad', bad)
agree = 0
for seed in range(1, 301):
    inp = subprocess.run(['python3', 'gen.py', str(seed), '5'], capture_output=True, cwd=d).stdout.decode()
    a = run('sol.py', inp); b = run('brute.py', inp)
    if a == b: agree += 1
    else:
        print('MISMATCH', seed, repr(inp), a, b); break
print('stress agree', agree)
