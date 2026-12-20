import sys

sys.setrecursionlimit(100000)


def find(n, k):
    total = n * n
    vis = [[False] * n for _ in range(n)]
    vis[0][0] = True
    path = []

    def dfs(r, c, rights):
        if len(path) == total - 1:
            return rights == k and r == n - 1 and c == n - 1
        for dr, dc, ch in ((0, 1, 'R'), (0, -1, 'L'), (1, 0, 'D'), (-1, 0, 'U')):
            nr, nc = r + dr, c + dc
            if not (0 <= nr < n and 0 <= nc < n) or vis[nr][nc]:
                continue
            nrights = rights + (1 if ch == 'R' else 0)
            if nrights > k:
                continue
            if nr == n - 1 and nc == n - 1 and len(path) + 1 != total - 1:
                continue
            vis[nr][nc] = True
            path.append(ch)
            if dfs(nr, nc, nrights):
                return True
            path.pop()
            vis[nr][nc] = False
        return False

    return dfs(0, 0, 0)


def valid(n, k, s):
    if len(s) != n * n - 1:
        return False
    vis = [[False] * n for _ in range(n)]
    vis[0][0] = True
    r = c = 0
    rights = 0
    for ch in s:
        if ch == 'R':
            dr, dc = 0, 1
            rights += 1
        elif ch == 'L':
            dr, dc = 0, -1
        elif ch == 'D':
            dr, dc = 1, 0
        elif ch == 'U':
            dr, dc = -1, 0
        else:
            return False
        nr, nc = r + dr, c + dc
        if not (0 <= nr < n and 0 <= nc < n) or vis[nr][nc]:
            return False
        vis[nr][nc] = True
        r, c = nr, nc
    return r == n - 1 and c == n - 1 and rights == k


def check(inp_text, out_text):
    inp = inp_text.split()
    outp = out_text.split()
    t = int(inp[0])
    p = 1
    cases = []
    for _ in range(t):
        cases.append((int(inp[p]), int(inp[p + 1])))
        p += 2
    q = 0
    for n, k in cases:
        if q >= len(outp):
            return False
        tok = outp[q]
        q += 1
        if tok == 'No':
            if find(n, k):
                return False
        elif tok == 'Yes':
            if q >= len(outp):
                return False
            s = outp[q]
            q += 1
            if not valid(n, k, s):
                return False
        else:
            return False
    return q == len(outp)


if __name__ == '__main__':
    with open(sys.argv[1]) as f:
        inp_text = f.read()
    with open(sys.argv[2]) as f:
        out_text = f.read()
    print('OK' if check(inp_text, out_text) else 'WRONG')
