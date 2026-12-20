import json, subprocess
d = '/home/claude/at/team/abc479_f'
tests = json.load(open(d + '/tests.json'))
bad = 0
for t in tests:
    got = subprocess.run(['python3', 'sol.py'], input=t['input'].encode(), capture_output=True, cwd=d).stdout.decode().split()
    if got != t['output'].split():
        bad += 1; print('BAD', t['input'][:80], got, t['output'])
print('tests', len(tests), 'bad', bad)
