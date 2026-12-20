# ABC478_E - lt and le — plan (complete)

## 1. Restatement
- Find an integer sequence A_1..A_N, each in [1, N], satisfying Q constraints: t=0 means A_u ≤ A_v, t=1 means A_u < A_v.
- Output "Yes" and one valid sequence, or "No".
- N, Q ≤ 2e5. Limits: 2 s, 1024 MiB.

## 2. Key observations
1. Each constraint is a directed edge u → v with weight w = 0 (≤) or w = 1 (<), meaning A_v ≥ A_u + w.
2. A system of such constraints is feasible over the integers iff there is no cycle containing a strict edge (a cycle with total weight ≥ 1). Equivalently: after taking SCCs, no strict edge lies inside an SCC. (Inside an SCC, all ≤ constraints force equal values, so a strict edge there is contradictory, including self-loops u<u.)
3. Upper bound N: take the minimal assignment: val(v) = 1 + max over paths ending at v of (number of strict edges on the path). If max val ≤ N then the minimal assignment is valid and in range; if max val > N then no assignment in [1,N] exists, because every feasible assignment dominates the minimal one.

## 3. Algorithm
1. Build directed graph on N vertices with Q edges (u → v, weight w).
2. Compute SCCs with an iterative Tarjan (avoid recursion; N = 2e5). Tarjan emits SCCs in reverse topological order.
3. For each edge with w = 1 where comp[u] == comp[v]: output "No" (includes self-loop u = v with t=1).
4. Process SCCs in topological order (reverse of Tarjan's emission order). For each component C: lvl[C] = max(1, max over incoming inter-component edges (u→v) of lvl[comp[u]] + w). Initialize lvl = 1.
   - Practically: iterate the components in topological order; for each vertex v in a component, relax outgoing edges (u → x) with lvl[comp x] = max(lvl[comp x], lvl[comp u] + w) for comp x ≠ comp u. Equal-weight edges within SCC are free (weight 0) and do not change values.
   - Simpler implementation: value per vertex with val[v] = lvl[comp[v]] and propagate over the condensation DAG.
5. If any lvl > N: output "No". Otherwise output "Yes" and A_v = lvl[comp[v]] for v = 1..N.
6. Output format: line 1 "Yes" (or "No"), line 2 the N integers separated by spaces.

Complexity:
- Time: O(N + Q) for Tarjan, condensation and DP.
- Memory: O(N + Q).

## 4. Sample checks
- Sample 2 (N=1, constraint 1 < 1, t=1 self-loop): inside one SCC → "No" ✓.
- Sample 1 (N=7): constraints include 1 ≤ 4 and 4 ≤ 1 (from "0 4 1" and "0 4 3"? note "0 4 1" means A_4 ≤ A_1 and "0 4 3" means A_4 ≤ A_3; the cycle is between 1 and 4 via "0 1 4" (A_1 ≤ A_4) and "0 4 1" (A_4 ≤ A_1)). So 1 and 4 are in one SCC with equal values, consistent with the sample output (A_1 = A_4 = 1). Expected output is any valid sequence; the minimal construction gives values in 1..6 or so, which is in range → "Yes".
- Sample 3 (N=15): the expected answer is "Yes". Verify with the coder's own checker against all 20 constraints.

## 5. Tricky cases
- Self-loop with t=0 (u = v) is always fine (A_u ≤ A_u). Self-loop with t=1 → "No".
- Long chains of strict edges: the depth can reach N, so use iterative DP (topological order), not recursion.
- Output a valid sequence, not a specific one; the checker accepts any.
- Check at the end that every constraint holds on the produced A (cheap O(Q) self-check, recommended).
- Values must be in [1,N]: the minimal construction starts at 1 and the "No" check catches overflow.
