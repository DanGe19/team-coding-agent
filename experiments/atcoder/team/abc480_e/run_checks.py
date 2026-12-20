import subprocess, random, json
d = '/home/claude/at/team/abc480_e'
def run(s, inp): return subprocess.run(['python3', s], input=inp.encode(), capture_output=True, cwd=d).stdout.decode().strip()
tests = json.load(open(d + '/tests.json'))
bad = sum(1 for t in tests if run('sol.py', t['input']) != t['output'].strip())
print('tests', len(tests), 'bad', bad)
rng = random.Random(11)
Ns = list(range(1, 121)) + [rng.randint(1, 3000) for _ in range(60)]
agree = 0
for N in Ns:
    if run('sol.py', f"{N}\n") == run('brute.py', f"{N}\n"): agree += 1
    else: print('MISMATCH', N); break
print('stress agree', agree, 'of', len(Ns))
