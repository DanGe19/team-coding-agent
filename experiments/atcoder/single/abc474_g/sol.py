import sys


def family_moves(N, K):
    """Return a move string (length N*N-1) with exactly K 'R' moves, or None.
    Construction: a row-pairs (row-snake over rows 1..2a), then bottom block of
    height h=N-2a: left c columns column-snaked (c even), right columns row-snaked.
    Covers only some K values (see report)."""
    m = (N - 1) // 2
    for a in range(0, m + 1):
        h = N - 2 * a
        for c in range(0, N, 2):
            w = N - c
            if w < 1:
                continue
            R = a * (N - 1) + c + (h + 1) * (w - 1) // 2
            if R != K:
                continue
            moves = []
            # top part: rows 1..2a, row-snake starting rightwards
            for r in range(a * 2):
                if r % 2 == 0:
                    moves.extend('R' * (N - 1))
                else:
                    moves.extend('L' * (N - 1))
                if r < 2 * a - 1:
                    moves.append('D')
            if a > 0:
                moves.append('D')  # from row 2a (ends at col 1) to row 2a+1
            # bottom part, top row index t = 2a+1 (height h)
            if c > 0:
                for col in range(c):
                    if col % 2 == 0:
                        moves.extend('D' * (h - 1))
                    else:
                        moves.extend('U' * (h - 1))
                    if col < c - 1:
                        moves.append('R')
                # now at column c (1-indexed), top if c even
                moves.append('R')  # to column c+1
            # right block of width w, height h, row-snake starting at top-left
            for rr in range(h):
                if rr % 2 == 0:
                    moves.extend('R' * (w - 1))
                else:
                    moves.extend('L' * (w - 1))
                if rr < h - 1:
                    moves.append('D')
            return ''.join(moves)
    return None


def check(N, K, s):
    r, cc = 1, 1
    seen = {(1, 1)}
    rights = 0
    for ch in s:
        if ch == 'R':
            cc += 1; rights += 1
        elif ch == 'L':
            cc -= 1
        elif ch == 'D':
            r += 1
        else:
            r -= 1
        if not (1 <= r <= N and 1 <= cc <= N) or (r, cc) in seen:
            return False
        seen.add((r, cc))
    return len(seen) == N * N and (r, cc) == (N, N) and rights == K


def solve_case(N, K):
    if N % 2 == 0:
        return None
    if K % 2 == 1 or K < N - 1 or K > (N * N - 1) // 2:
        return None
    return family_moves(N, K)


def main():
    data = sys.stdin.read().split()
    T = int(data[0])
    out = []
    pos = 1
    for _ in range(T):
        N = int(data[pos]); K = int(data[pos + 1]); pos += 2
        s = solve_case(N, K)
        if s is None:
            out.append("No")
        else:
            out.append("Yes")
            out.append(s)
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
