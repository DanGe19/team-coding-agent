import sys


def check(inp_text, out_text):
    inp = inp_text.split()
    outp = out_text.split()
    t = int(inp[0])
    if len(outp) != t:
        return False
    p = 1
    for ci in range(t):
        n = int(inp[p]); dd = int(inp[p + 1]); p += 2
        dc = [0] * (n + 1)
        for i in range(1, n + 1):
            for j in range(i, n + 1, i):
                dc[j] += 1
        best = max(dc[y] for y in range(1, n + 1) if y % dd != 0)
        try:
            y = int(outp[ci])
        except ValueError:
            return False
        if not (1 <= y <= n and y % dd != 0 and dc[y] == best):
            return False
    return True


if __name__ == '__main__':
    with open(sys.argv[1]) as f:
        inp_text = f.read()
    with open(sys.argv[2]) as f:
        out_text = f.read()
    print('OK' if check(inp_text, out_text) else 'WRONG')
