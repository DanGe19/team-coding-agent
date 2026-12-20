# ABC470_G - ΣШX (sum of mex over all subarrays): plan

Status: COMPLETE (algorithm and sample 1 checked by hand). Performance is the main risk in Python; see section 5.

## (1) Restatement
- Array A of length N (N <= 3e5), values in [0, N].
- Output sum over all 1 <= l <= r <= N of mex(A_l..A_r).
- The answer can exceed 2^53, so use exact Python ints.

## (2) Observations
- O1. For fixed r, mex(l, r) is non-increasing in l (a shorter range has a smaller mex). So the positions l = 1..r split into maximal blocks of equal mex, and blocks are ordered by l with mex decreasing to the right.
- O2. Sweep r = 1..N. Let S_r = sum over l <= r of mex(l, r) = sum over blocks of (value * length). The answer is the sum of S_r over r.
- O3. Formula for last occurrences: let last[v] = last position <= r with A = v (0 if none). Then mex(l, r) = min{ v : last[v] < l }.
- O4. Transition from r-1 to r with a = A_r:
  (i) Before adding a, the new position l = r has an empty range, mex 0. So it extends block 0 (or creates it). Block 0 is always the rightmost block.
  (ii) Set last[a] = r.
  (iii) Only the block with value a (if it exists), say range [x, y], changes. For those l, values below a are still present, and a is now present, so the new mex is min{ v > a : last[v] < l }.
- O5. Splitting the block [x, y] (value a): cur = y. While cur >= x: v = min{ v > a : last[v] < cur }; create a block of value v covering [max(x, last[v] + 1), cur]; set cur = last[v]. Correctness: for every l in that range, v is the smallest value above a with last < l.
- O6. Finding v needs "first index > a whose last is < cur": a segment tree over values 0..N+1 storing last[] with min, descended from position a+1.
- O7. Amortised count of new blocks. Let Phi = number of blocks. Step r removes block a (-1), adds t_r blocks, and merges at most one new block into its left neighbour (only the left neighbour can have the same value: blocks to the right have mex < a, and new values are > a and <= left neighbour's value). Block 0 creation adds at most 1 per step. So Sum t_r <= Phi_end + 2N + O(1) = O(N). Total work O(N log N).

## (3) Algorithm
1. Keep a dict value -> [lo, hi] for current blocks, plus S (current sum of value * length), and a min segment tree over values 0..N+1 with last[] (initially 0).
2. For r = 1..N:
   a. Extend block 0 to hi = r (or create [r, r]). S += 0.
   b. a = A_r. Update last[a] = r in the segment tree.
   c. If a has a block [x, y]: remove it (S -= a*(y-x+1)), then split as in O5, adding each new block (S += v*len). If the new block's value already exists as a block, it must be the left neighbour: extend that block instead of duplicating.
   d. ans += S.
3. Output ans.

## (4) Walk-through of sample 1 (A = 1 2 0, expected 5)
- r=1: block0=[1,1]. a=1: no block for 1. S=0.
- r=2: block0=[1,2]. a=2: no block. S=0.
- r=3: block0=[1,3]. a=0: last[0]=3. Split [1,3]:
  cur=3: smallest v>0 with last[v]<3 is v=1 (last[1]=1). Block 1 = [max(1,2), 3] = [2,3]. cur = 1.
  cur=1: smallest v>0 with last[v]<1 is v=3 (last 0). Block 3 = [1,1]. cur = 0, stop.
  S = 1*2 + 3*1 = 5.
- Total = 0 + 0 + 5 = 5. Matches.
Check against definitions: mex(2..3) = mex{2,0} = 1, mex(3..3) = mex{0} = 1, mex(1..3) = 3. Sum 5. OK.

## (5) Tricky cases and performance
- N = 1: A = [0] gives mex 1; A = [1] gives mex 0.
- Values equal to N: last[N] is needed; values N+1 never appear, so there is always a missing value up to N+1 (segment tree size N+2 is enough).
- Long runs of equal values, all zeros, and a permutation of 0..N-1 should be tested.
- Performance: about 3N block creations, each a segment-tree descent of about 19 levels. In pure Python this may take several seconds against a 2 s limit. The coder must write an iterative bottom-up segment tree (power-of-two size, descend with index arithmetic), fast input via sys.stdin.buffer, and measure at N = 3e5. If it is too slow, the tester should report the timing before optimisation is attempted.
- The correctness argument (O1-O5) is standard; the complexity bound (O7) is proven above.
