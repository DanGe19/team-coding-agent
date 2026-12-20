import sys

sys.setrecursionlimit(100000)


def find(n, k):
    """Exhaustive DFS over self-avoiding walks from (0,0). Returns a move string or None."""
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
            # the target corner must be the last cell reached
            if nr == n - 1 and nc == n - 1 and len(path) + 1 != total - 1:
                continue
            vis[nr][nc] = True
            path.append(ch)
            if dfs(nr, nc, nrights):
                return True
            path.pop()
            vis[nr][nc] = False
        return False

    if dfs(0, 0, 0):
        return ''.join(path)
    return None


def main():
    d = sys.stdin.read().split()
    t = int(d[0])
    p = 1
    out = []
    for _ in range(t):
        n = int(d[p]); k = int(d[p + 1]); p += 2
        s = find(n, k)
        if s is None:
            out.append("No")
        else:
            out.append("Yes")
            out.append(s)
    print("\n".join(out))


main()
