# ABC474_F plan (status: COMPLETE)

## 1. Task
Array A of length N (N <= 2e5, 1 <= A_i <= 1e9). Operation: choose i, add 1 to A_j for every positive divisor j of i. Make all elements equal with the minimum number of operations, or print -1.

## 2. Reduction
Let c_i >= 0 be the number of times index i is chosen, and T the final common value. Then for each j: sum over multiples i of j of c_i = T - A_j =: b_j. Each b_j must be >= 0, so T >= max A.

Möbius inversion (sums over multiples): c_j = sum over m with j*m <= N of mu(m) * b_{j*m}.
Substituting b: c_j = M(N/j) * T - S_j, where
- M(x) = sum_{m<=x} mu(m) (Mertens function),
- S_j = sum_{m <= N/j} mu(m) * A_{j*m}.

Total operations = sum_j c_j = T - A_1 (because the total coefficient of each b_i is sum_{m|i} mu(m) = [i=1]). So we minimise T.

## 3. Feasibility
Need, for every j: c_j >= 0 and T >= max A, with c_j = M_j * T - S_j where M_j = M(floor(N/j)).
- If M_j > 0: T >= ceil(S_j / M_j).
- If M_j < 0: T <= floor(S_j / M_j) with the sign handled exactly, i.e. M_j*T >= S_j gives T <= S_j / M_j rounded down in the correct direction (use -S_j/(-M_j) and exact floor division).
- If M_j = 0: need S_j <= 0, otherwise impossible.
Let L = max(max A, all lower bounds), U = min of all upper bounds. If L <= U (and no M_j = 0 violation): answer = L - A_1. Else answer = -1.

## 4. Algorithm and complexity
- Compute mu(1..N) by a linear sieve. Compute M(x) by prefix sums.
- For each j from 1 to N, compute S_j = sum over m of mu(m)*A[j*m]. Total work is sum N/j = O(N log N), about 2.4e6 multiply-adds for N = 2e5. In Python, do this with a loop over j and slicing (A[j-1::j] with mu aligned), or with numpy if available.
- Sanity: values can reach about 2e5 * 1e9 = 2e14 per S_j in the worst case, so Python ints are fine; avoid float division.

## 5. Sample walk-throughs
Sample 1: N=3, A = 4,7,4. mu(1)=1, mu(2)=-1, mu(3)=-1. M(3) = -1, M(1)=1.
- j=1: M=-1, S = 4 - 7 - 4 = -7. Condition -T >= -7, so T <= 7.
- j=2: M(1)=1, S = A_2 = 7. T >= 7.
- j=3: M(1)=1, S = A_3 = 4. T >= 4.
- T >= max A = 7. So T = 7, answer = 7 - 4 = 3. Matches.
Sample 3: N=2, A = 5,2. j=1: M(2) = 0, S_1 = A_1 - A_2 = 3 > 0, infeasible. Output -1. Matches.
Sample 2 (N=5, A = 1 3 4 5 6): expected 5, so T = 6. Check by the same rules when coding.

## 6. Tricky cases
- M_j = 0 cases (must check S_j <= 0 directly).
- Negative M_j: get the bound direction right.
- N = 2, N = 1 (N=1: only j=1, M(1)=1, S = A_1, so T = A_1 and answer 0).
- Ceil division with negative numerator: use -((-a)//b) for ceil with b > 0.
