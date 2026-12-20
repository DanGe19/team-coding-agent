# ABC474_G plan (status: PARTIAL)

## 1. Task
T test cases (T <= 5e3, N in [2, 1e3], sum of N^2 <= 1e6). Grid N x N. Start (1,1), end (N,N). Make exactly N^2 - 1 moves (L, R, U, D), visiting every cell exactly once (a Hamiltonian path). Exactly K of the moves are R. Output "Yes" and the move string, or "No".

## 2. Proven necessary conditions
Checkerboard colouring: (r+c) mod 2. Each move flips colour, so a path visiting all N^2 cells alternates colours.
- If N is even: cells (1,1) and (N,N) have the same colour, and the grid has equal numbers of each colour (N^2/2 each). A Hamiltonian path on N^2 (even) cells must start and end on opposite colours. Contradiction, so the answer is No for every K. This matches sample 2 (N=2, K=1 gives No).
- If N is odd: the colour argument gives no contradiction. Let counts be R = K, L, U, D. Net displacement is (N-1, N-1), so R - L = N-1 and D - U = N-1. Total moves: R + L + U + D = N^2 - 1.
  - L = K - (N-1), so K >= N-1 is necessary.
  - Substituting D = U + N - 1 and L into the total gives U = (N^2 - 1)/2 - K, which is an integer for odd N. So U >= 0 requires K <= (N^2 - 1)/2.
  - Necessary condition for N odd: N - 1 <= K <= (N^2 - 1)/2.
  - Checks: N=3, K=4 gives U = 4 - 4 = 0, L = 2, D = 2, matching the sample path RRDLLDRR (R=4, L=2, D=2, U=0). N=5, K=10 gives range 4..12, consistent with sample 3.
  - These are necessary, not yet shown sufficient. The construction (section 3) must cover every K in this range, or the true range may be narrower. Check the endpoints by brute force for N=3 and N=5.

## 3. What is missing
- The sufficient construction: a Hamiltonian path in the N x N grid from (1,1) to (N,N) with exactly K horizontal-right moves, for N odd and K in the valid range. Not yet designed.
- Confirm the exact arithmetic for L, U, D above (see the note in section 2), and confirm whether sample 3 (N=5, K=10) and any K at both ends of the range are feasible.
- Suggested approach to explore: snake (boustrophedon) patterns on rows/columns, with detours to add or remove R moves. A row-by-row snake gives a fixed count; local swaps (a 2x2 detour) change the R count by 2. This is the likely route to a construction covering every K in range.

## 4. Coder notes
- Output size: up to sum N^2 = 1e6 characters, so build each string in a list and join.
- Write a brute-force DFS checker for N = 3, 5 to confirm the feasibility rule before trusting the construction.

## 5. Tricky cases
- N = 2 (always No).
- K = 0 and K = N^2 - 1 (boundary of the range).
- Odd or even K relative to N.
