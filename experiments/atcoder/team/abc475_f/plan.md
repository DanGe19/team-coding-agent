# ABC475_F plan (status: PARTIAL)

## 1. Task
H x W grid (H*W <= 2e5) of '.' (white) and '#' (black). Operation (at most once): choose a rectangle and paint all its cells black. Count the distinct resulting grids, including the unchanged grid.

## 2. Reduction (verified reasoning)
- Let G be the original grid, Wh the set of white cells.
- The result of painting rectangle R is determined by the set S(R) = R ∩ Wh (the white cells it covers). Two rectangles give the same grid iff they cover the same white set.
- Answer = 1 (the unchanged grid, from "no operation") + number of distinct non-empty sets S(R).
- Canonical rectangle: for a rectangle R with at least one white, let B = bounding box of R ∩ Wh. Then B ∩ Wh = R ∩ Wh (same white set, since B ⊆ R and B contains all whites of R), and B is the smallest rectangle with that white set. Two different canonical boxes give different white sets, because each white set determines its own bounding box.
- So the answer = 1 + (number of rectangles B such that B contains at least one white, and each of B's four border lines (top row, bottom row, left column, right column of B) contains a white cell of B).
  - Check: B must be the bounding box of B ∩ Wh. This is exactly "each border line has a white inside B".

## 3. What is missing
- An efficient count of "tight" rectangles (every side touches a white cell inside it), within H*W <= 2e5.
- Inclusion-exclusion over the four sides (16 terms) needs counting rectangles avoiding certain borders' whites, which is not a simple product. This is the open part.
- Candidate approach: since H*W <= 2e5, min(H, W) <= 447. Fix the pair of rows (top, bottom) when H is the smaller dimension, which costs O(H^2 * W) = O(H * HW) up to about 9e7 in the worst case. Too slow in pure Python without vectorisation; numpy or a smarter column scan is needed. Not yet designed.
- Sample 1 expected output is 7; sample 2 (all black, one column) gives 1 since there are no whites; sample 3 gives 96. Any counting method must match all three.

## 4. Coder notes
- Use sys.stdin.buffer. Grid rows as strings.
- Brute force for small grids: enumerate all rectangles, compute the set of resulting grids as frozensets/bitmasks, count distinct. Use this as the reference to verify the formula in section 2 on sample 1 (expected 7).

## 5. Tricky cases
- No white cells: answer 1.
- A single row or column (sample 2 is 4x1 all black gives 1).
- All white grid.
