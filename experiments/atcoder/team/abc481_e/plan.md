# ABC481_E Most Brilliant Starry Sky — plan (status: COMPLETE)

## 1. Restatement
T test cases (sum N <= 2e5). Each case: N distinct stars P_i = (X_i, Y_i) != origin, no two stars collinear with the origin (so no two stars share a direction or are opposite). Draw one line through the origin avoiding all stars, pick one of the two open half-planes, maximize the number of stars in it. Print per case.

## 2. Key observation
Let c_i = number of stars j != i with cross(P_i, P_j) > 0 (star j is strictly counter-clockwise of star i, i.e. in the open half-plane to the left of the ray through P_i).
Rotate a line slightly clockwise/counterclockwise from the ray through P_i: the left half-plane of the rotated line contains exactly the stars j with cross(P_i, P_j) > 0 (star i itself falls on the right side). So the left side has c_i stars and the right side has N - c_i stars (includes star i).
Every admissible line can be rotated until it is just past some star's ray without changing the set of stars on each side, so the candidates are exactly these 2N half-planes.
Answer = max over i of max(c_i, N - c_i).

## 3. Algorithm
1. Sort the stars by polar angle exactly (no floating point; coordinates up to 1e9, cross products up to 2e18: Python ints are exact).
   Practical options in Python: (a) functools.cmp_to_key with a comparator: half-plane index first (upper: y>0 or (y==0 and x>0) → 0; else 1), then cross product sign. Cost O(N log N) comparisons (~3.5e6 for N=2e5, acceptable within 2 s? borderline; keep the comparator lean). (b) Better key: within each half, sort by a rational slope using Fraction, or by (gcd-normalized direction) keys is not enough for ordering; so use (a) or a key of float atan2 plus exact fix-up of adjacent pairs. Recommend (a) with a lean lambda, or sort by float angle and then fix adjacent inversions using exact cross product (pairs closer than 1e-9 rad need exact check).
2. Double the sorted array (cyclically). Two-pointer: for each index i in [0, N), find the furthest index r (in doubled array, r < i + N) such that all stars i+1..r satisfy cross(P_i, P_j) > 0 (strictly counter-clockwise within less than pi). Because no two stars are collinear with origin, the boundary is strict and the window is a contiguous arc. c_i = r - i. Pointer r is non-decreasing as i increases; move r while cross(P_i, P_{r+1 mod N}) > 0 and r+1 < i+N.
   Make sure r >= i before the loop (r = max(r, i)).
3. Answer for the test = max over i of max(c_i, N - c_i).
Complexity: O(N log N) per test for sort, O(N) two-pointer. Total O(sum N log N).
Edge: N = 1 → c_1 = 0, answer max(0, 1) = 1.

## 4. Sample walk-through
Case 2: stars (1,0), (2,1), (3,-2). Angles: (1,0) at 0; (2,1) at ~26.6 deg; (3,-2) at ~-33.7 deg (= 326.3 deg).
For star (1,0): cross((1,0),(2,1)) = 1 > 0; cross((1,0),(3,-2)) = -2 < 0 → c = 1; N - c = 2.
For star (2,1): cross((2,1),(1,0)) = -1 <0; cross((2,1),(3,-2)) = -4 - 3 = -7 <0 → c = 0; N-c = 3. So max = 3 ✓ (expected 3: all stars on one side, line x=0 with the right side containing all 3 — here the right side of the line through star (2,1) rotated gives all stars: ✓).
Case 1 (expected 3): the statement's line y=-x region holds 3 stars; the algorithm's candidate set covers it.

## 5. Tricky cases
- T up to 2e5 test cases with tiny N: avoid per-test heavy setup; read all input at once with sys.stdin.buffer.
- N = 1 or N = 2.
- Points in all four quadrants, points exactly on axes (angles 0, 90, 180, 270): the half-plane classification must treat y==0 and x==0 correctly.
- Coordinates up to 1e9: cross product up to 2e18, fine in Python; do not use float atan2 for the final decision.
- Answer 0 cannot be the max unless N = 0 (never), since max(c, N-c) >= ceil(N/2) >= 1.
- Two-pointer wrap-around: ensure the window never counts star i itself (limit r < i + N).
