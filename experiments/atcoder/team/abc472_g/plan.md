# ABC472_G - Cascading Grid: plan

Status: PARTIAL. Only the basic structural facts below are established. There is no algorithm yet. Missing piece is stated in section 5.

## (1) Restatement
- H x W grid (H, W <= 30) with cells '+', '-', '#'.
- Operation: choose a non-'#' cell c. Every cell reachable from c by moves LEFT, RIGHT, or DOWN through non-'#' cells (c included) becomes '#'.
- Maximise (number of '+') - (number of '-') after any sequence of operations (zero operations allowed).
- Sample 1 check: row 1 "+-+", row 2 "--+". Choosing (2,1) turns row 2 into '#', leaving +,-,+ in row 1: 2 - 1 = 1. Expected 1.

## (2) Facts established
- F1. Moves go left, right, or down only. So an operation at a cell in row r can only change cells in rows r and below. Rows above r are never affected by it.
- F2. Each operation removes a set R that is closed under "left/right/down through non-'#' cells" from its seed, at the moment it is applied. A cell that is '#' at that moment blocks.
- F3. The set of cells that are finally non-'#' is the set of cells never reached by any operation. The objective depends only on which '+' and '-' cells survive.
- F4. Operations are not commutative: a flood can be blocked by an earlier operation in a lower row (which created '#' cells below it), and a higher flood can then remove less.
- F5. Since H, W <= 30 (up to 900 cells), state-based search over all subsets is not feasible; a structural characterisation is needed.

## (3) Hypotheses to test (unproven)
- H1. Processing operations from the bottom row upward (seeds in rows with larger index first) might produce the same final set as any other order that uses the same seeds. If true, the problem reduces to choosing a set of seeds with a simple effect.
- H2. The final removed set depends only on the set of seeds and their order by row, so a DP over rows (profile of which cells in the current row are '#') might be possible. A row of width 30 has 2^30 profiles, so a DP must use segments/intervals, not bitmasks.
- These need checking with a brute force before a DP is designed.

## (4) What the tester/coder should do next
- Write a brute-force solver for tiny grids (e.g., up to 3x4) by BFS over grid states, to get ground truth for samples and random small cases.
- Use it to test H1 and H2 on random small grids before committing to a DP.
- Sample 2 check: 3x3 grid "+--", "-#-", "#+#", expected 1. Choosing (1,1) floods (1,1),(1,2),(1,3),(2,1),(2,3) and leaves only (3,2) as '+', so the value is 1. Sample 3 expected 5 (tester).

## (5) Missing piece
- A characterisation of which final configurations are achievable, and an efficient way to optimise over them. Without it no algorithm is stated. Plan status remains PARTIAL.
