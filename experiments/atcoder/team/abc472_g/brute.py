import sys


def main():
    d = sys.stdin.read().split()
    H = int(d[0])
    W = int(d[1])
    grid0 = tuple(d[2 + i] for i in range(H))

    def value(st):
        v = 0
        for row in st:
            for c in row:
                if c == '+':
                    v += 1
                elif c == '-':
                    v -= 1
        return v

    best = None
    visited = {grid0}
    stack = [grid0]
    while stack:
        st = stack.pop()
        val = value(st)
        if best is None or val > best:
            best = val
        grid = [list(r) for r in st]
        for i in range(H):
            for j in range(W):
                if grid[i][j] == '#':
                    continue
                # cells reachable by moving left, right or down through non-# cells
                reach = {(i, j)}
                q = [(i, j)]
                while q:
                    x, y = q.pop()
                    for dx, dy in ((0, -1), (0, 1), (1, 0)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < H and 0 <= ny < W and (nx, ny) not in reach and grid[nx][ny] != '#':
                            reach.add((nx, ny))
                            q.append((nx, ny))
                ng = [r[:] for r in grid]
                for x, y in reach:
                    ng[x][y] = '#'
                key = tuple(''.join(r) for r in ng)
                if key not in visited:
                    visited.add(key)
                    stack.append(key)
    print(best)


main()
