# ABC470_F - Googol Swaps: plan

Status: COMPLETE (samples 1 and 2 verified by hand; sample 3 to be checked by the tester).

## (1) Restatement
- String S of length N over lowercase letters. M distinct position pairs (A_i, B_i), A_i < B_i.
- One operation = choose one edge i and swap S[A_i] and S[B_i].
- Apply exactly T = 10^100 operations. Count distinct resulting strings mod 998244353.
- N, M <= 2e5.

## (2) Observations
- O1. Build the graph on positions with the M edges. Let its connected components be C (singletons are components with no edge). Every operation swaps two positions inside one component.
- O2. Let G = product of Sym(C) over all components: all permutations that keep each component's positions. Within a component with at least one edge, transpositions along edges generate Sym(C) (connected graph).
- O3. Monotonicity: a word of length t followed by the pair tau tau (same edge twice) is a word of length t+2 with the same product. So the set W_t of products of words of length exactly t is non-decreasing along each parity class. Because the group is finite, these sets stabilise after at most on the order of |Sym(C)| steps, which is far below 10^100. So for T = 10^100 we get every permutation of the correct parity.
- O4. Global parity: each transposition is odd, so a product of T transpositions has sign (-1)^T = +1 (T is even). Hence the reachable permutations are exactly R = { pi in G : sign(pi) = +1 }. The reason: the parity of the word count inside each component equals the sign of that component's part; these counts can be chosen freely (large) subject to the total being T, so any even pi in G is realisable.
- O5. Reachable strings = R * S (action on positions). Let O = G * S be the set of all arrangements obtained within components. Then |O| = product over components of multinomial(n_C; letter counts of C).
- O6. The stabiliser Stab_G(S) contains an odd permutation iff some component contains two positions with equal letters (their transposition is in G and fixes S).
  - If yes: R*S = O (every element of O is reached, since an odd stabiliser element can be used to fix parity).
  - If no: every stabiliser element is even; the stabiliser is trivial (all letters inside each component distinct), so |R*S| = |G|/2 = |O|/2.

## (3) Algorithm
1. Read N, M, S and the M edges. Union-find over positions 1..N.
2. For each component C: size n_C, and count of each letter inside C.
3. Let flag = true iff some component has a letter appearing at least twice.
4. If flag: answer = product over components of n_C! / product over letters of cnt! (mod p).
   Else: answer = (product over components of n_C!) * inverse(2) mod p. Since M >= 1 there is a component of size >= 2, so the integer product is even and this is consistent.
5. Precompute factorials and inverse factorials up to N. Complexity O((N + M) alpha(N) + 26 N).

## (4) Walk-through of sample 1 (N=5, S=miria, edges (1,3),(2,5),(4,5))
- Components: {1,3} with letters m (pos 1) and r (pos 3), distinct; {2,4,5} with letters i (pos 2), i (pos 4), a (pos 5). Letter i repeats. Position 1-based letters of S = miria are m,i,r,i,a.
- flag = true (letter i appears twice in {2,4,5}).
- Answer = (2!/(1!1!)) * (3!/(2!1!)) = 2 * 3 = 6. Expected 6. OK.

Sample 2 (N=6, S=yiwayi, edges form triangles {1,2,3} and {4,5,6}):
- Component {1,2,3} letters y, i, w (distinct); component {4,5,6} letters a, y, i (distinct). flag = false.
- Answer = (3! * 3!) / 2 = 18. Expected 18. OK.

## (5) Tricky cases
- Isolated positions: factor 1.
- Edge with equal letters ("aa" with one edge): flag = true, multinomial = 1, answer 1. Correct, since swapping equal letters changes nothing.
- Single edge with distinct letters (N=2, "ab"): flag = false, answer = 2!/2 = 1. Correct: T is even, so only the identity is reachable.
- Whole string of one letter: answer 1.
- Modular division by 2 via inverse of 2 mod 998244353.
- Multinomial uses inverse factorials of letter counts.
- Sample 3 (expected 346192062) is the main check for the parity argument and should be run by the tester.
