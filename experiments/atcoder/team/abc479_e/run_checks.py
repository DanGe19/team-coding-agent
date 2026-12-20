import json, subprocess, sys, time, random
d = '/home/claude/at/team/abc479_e'
def run(script, inp):
    return subprocess.run(['python3', script], input=inp.encode(), capture_output=True, cwd=d).stdout.decode()
tests = json.load(open(d + '/tests.json'))
bad = 0
for t in tests:
    got = run('sol.py', t['input']).split()
    if got != t['output'].split():
        bad += 1
print('tests', len(tests), 'bad', bad)
agree = 0
for seed in range(1, 401):
    inp = subprocess.run(['python3', 'gen.py', str(seed), '12'], capture_output=True, cwd=d).stdout.decode()
    a = run('sol.py', inp).split(); b = run('brute.py', inp).split()
    if a == b: agree += 1
    else:
        print('MISMATCH seed', seed, inp); break
print('stress agree', agree)
