# ABC476_E - Min-Max Swap — plan (complete)

## 1. Restatement
- Permutation P of 1..N (2 ≤ N ≤ 2e5), M operations (1 ≤ M ≤ 2e5).
- Operation i: on the window of positions [L_i, R_i] (L_i < R_i, so the window has ≥ 2 positions), find the minimum value and the maximum value; swap their positions.
- Output the final P, space-separated.
- Limits: 2 s, 1024 MiB.

## 2. Key observations
- Only two things per operation are needed: the position of the window minimum value and the position of the window maximum value. Their positions are pos[vmin] and pos[vmax] after the query.
- Because L_i < R_i, the min and max are at different positions, so the swap is always between two distinct positions.
- The window values change only at the two swapped positions, so a point-update / range-(min,max) structure over positions is enough. Simulating the window directly is O(N·M) = 4e10 and too slow.

## 3. Algorithm
Keep:
- `arr[pos]` = value at position pos (the permutation).
- A segment tree over positions 1..N with two node arrays: `mn[node]` (minimum value in the node's range) and `mx[node]` (maximum value).

For each operation (L, R):
1. Range query on [L, R] returning both the min value `a` and the max value `b`. Use one bottom-up iterative loop that updates both `a` and `b` together (one traversal, not two).
2. `p = pos[a]`, `q = pos[b]` (pos is the inverse permutation; equal to the position where value a/b sits). Note that p and q are the positions returned by the query.
3. Swap: `arr[p], arr[q] = b, a`. Update `pos[a] = q`, `pos[b] = p`.
4. Point-update the segment tree at positions p and q (set leaf to new value, recompute ancestors with min/max).

Initial build: O(N) bottom-up.
Output: `arr[1..N]`.

Complexity:
- Time: O((N + M) log N). Per operation: one range query (about 2·log N node visits) and two point updates (log N each). About 2e5 × ~70 elementary steps ≈ 1.4e7 in CPython, which is near the 2 s limit.
- Memory: O(N) for the tree and arrays.

Python notes (the coder must read this):
- Read input with `sys.stdin.buffer.read().split()`; do not use `input()` in the loop.
- Use a power-of-two size tree with flat Python lists `mn`, `mx`, and inline the loops; avoid function calls and tuple allocation in the hot loop.
- The query can keep `a` as a running min and `b` as a running max in the same loop over `l`/`r` boundary nodes.
- If the time is too high, the constant factor is the only lever; the algorithm does not need to change.

## 4. Sample 1 walk-through (N=5, M=3, P = 3 1 4 2 5)
- Op1 [1,3]: values 3,1,4. min 1 at pos 2, max 4 at pos 3. Swap → 3 4 1 2 5. Matches the statement.
- Op2 [1,5]: values 3,4,1,2,5. min 1 at pos 3, max 5 at pos 5. Swap → 3 4 5 2 1. Matches.
- Op3 [1,4]: values 3,4,5,2. min 2 at pos 4, max 5 at pos 3. Swap → 3 4 2 5 1. Matches expected `3 4 2 5 1`.

## 5. Tricky cases
- Minimum size: N = 2, M = 1, window [1,2] always.
- Min and max adjacent or at the window ends (L or R): handled naturally by the range query.
- Repeated windows: each operation reads the current state, so the tree must be updated after every swap (not only at the end).
- Values are 1..N; the pos array must be updated for both swapped values, otherwise later queries break.
- Output: one line, values separated by single spaces; no trailing space.
