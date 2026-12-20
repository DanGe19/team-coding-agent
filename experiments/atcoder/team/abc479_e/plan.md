# ABC479_E Cut and Add — plan (status: COMPLETE)

## 1. Restatement
Tree with N vertices (N odd, 3 <= N <= 2e5-1). Edges 1..N-1 processed in order. For edge i, removing it splits the tree into two parts of sizes s and N-s; since N is odd exactly one part is larger (size > N/2). Every vertex in the larger part gets +i. Output x_1..x_N after all edges.

## 2. Key observation
Root the tree at vertex 1. For edge i whose child endpoint is c (so the subtree of c has size sz[c]):
- If sz[c] > N/2: the larger part is subtree(c). Add i to every vertex in subtree(c).
- Otherwise (sz[c] < N/2): the larger part is the complement of subtree(c). Add i to every vertex outside subtree(c).
Write "add i to complement" as "add i to everything" (global constant G) minus "add i to subtree(c)".
So: G = sum of i over small-side edges; for big-side edges add +i on the subtree range; for small-side edges add -i on the subtree range. Each edge contributes one subtree range update.

## 3. Algorithm
1. Read N and edges. Build adjacency (arrays / CSR for speed).
2. Iterative DFS/BFS from vertex 1 to get parent, order, tin (Euler entry index) and subtree sizes sz (process reverse BFS order to accumulate sz). No recursion (depth up to 2e5).
3. For each edge i (A_i, B_i): let c = the endpoint whose parent is the other one (c = child). If sz[c]*2 > N: delta = +i on [tin[c], tin[c]+sz[c]); else G += i and delta = -i on that same range.
4. Difference array D of length N+1: D[tin[c]] += delta, D[tin[c]+sz[c]] -= delta.
5. Prefix-sum D over tin order gives per-position value; x_v = G + prefix[tin[v]].
6. Output x_1..x_N space separated.
Time O(N) (one traversal, one pass over edges, one prefix sum). Memory O(N). Python: fine; the only cost is input parsing (use sys.stdin.buffer.read().split()) and an iterative traversal.
Values: x_v <= sum of all i < 2e5*2e5/2 = 2e10, fits in Python int trivially.

## 4. Sample 1 walk-through (N=5; edges 1:(2,4), 2:(1,5), 3:(1,4), 4:(1,3)); root 1
Tree: 1-5, 1-4, 1-3, 4-2. Subtree sizes: sz[4]=2 ({4,2}), sz[2]=1, sz[3]=1, sz[5]=1.
- Edge 1 (2,4): child 2, sz=1 < 2.5 -> small side: G+=1, subtract 1 on subtree(2)={2}.
- Edge 2 (1,5): child 5, sz=1 -> small: G+=2, subtract 2 on {5}.
- Edge 3 (1,4): child 4, sz=2 < 2.5 -> small: G+=3, subtract 3 on subtree(4)={4,2}.
- Edge 4 (1,3): child 3, sz=1 -> small: G+=4, subtract 4 on {3}.
G = 1+2+3+4 = 10. Per-vertex: x1 = 10 (no subtraction). x2 = 10-1-3 = 6. x3 = 10-4 = 6. x4 = 10-3 = 7. x5 = 10-2 = 8.
Result 10 6 6 7 8 matches expected. (Check against the statement's own step-by-step: edge 1 gives +1 to {1,3,4,5}, consistent with subtracting from {2} and adding to G.)

## 5. Tricky cases
- N=3 (minimum): sizes 1 vs 2; the "> N/2" test must use integers: compare 2*sz[c] > N, never floats.
- Edge given with A_i < B_i but the child may be A or B: determine child via parent array, not by index order.
- Path graphs (depth 2e5): no recursion.
- Edges whose subtree is exactly the larger side and whose complement is also near half: since N odd, 2*sz != N always, so no tie.
- Output: single line, spaces, no trailing issues.
- Large N: values up to ~2e10; use int, no overflow concern in Python.
