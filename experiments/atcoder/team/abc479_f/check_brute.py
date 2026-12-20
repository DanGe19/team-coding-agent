import subprocess
d = '/home/claude/at/team/abc479_f'
bad = 0
for seed in range(1, 301):
    inp = subprocess.run(['python3', 'gen.py', str(seed), '4'], capture_output=True, cwd=d).stdout.decode()
    a = subprocess.run(['python3', 'sol.py'], input=inp.encode(), capture_output=True, cwd=d).stdout.decode().split()
    b = subprocess.run(['python3', 'brute.py'], input=inp.encode(), capture_output=True, cwd=d).stdout.decode().split()
    if a != b:
        bad += 1
        if bad <= 3: print('MISMATCH seed', seed, repr(inp), a, b)
print('bad', bad)
