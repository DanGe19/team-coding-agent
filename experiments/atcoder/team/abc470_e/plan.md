# ABC470_E - Concentration: plan

Status: COMPLETE (recurrence hand-checked on sample 1; samples 2 and 3 still to be checked by the tester).

## (1) Restatement
- 2N cards, each A_i written on exactly two cards (A_i distinct, sorted). Cards are a uniformly random arrangement.
- Each iteration: reveal card i, then card j (j != i, both from the table). Equal values: remove both, score += value. Different: life -= 1.
- Stop when life = 0 or no cards remain. Maximise expected final score. N, L <= 200, A_i <= 1e5.
- Output a real number, tolerance 1e-5.

## (2) Observations
- O1. A pair whose two cards are both revealed can be removed at any time at no life cost (one iteration, both cards known). Remove it immediately; it changes nothing about the hidden cards.
- O2. If a newly revealed value v equals the value of a "single" (one card of that value already revealed, partner hidden), pick that known card as j. This is a free, certain match and dominates every alternative.
- O3. Otherwise every choice of j among the hidden cards is equally likely, and revealing a known card as j only wastes a life. So the optimal policy never depends on the values A_k, only on the counts of states. Hence, by symmetry, every pair k has the same probability q of being matched, and
  E[score] = (sum of A_k) * q, where q = E[number of matched pairs] / N.
- O4. State: p = number of values with both cards still hidden, s = number of values with exactly one card revealed (its partner hidden), L = life left. Unknown (hidden) cards U = 2p + s. Note p + s <= N always.

## (3) Algorithm
Let f(p, s, L) = expected number of matched pairs from this state. f = 0 if L = 0 or p = s = 0. For U >= 1 and L >= 1, with terms of zero probability dropped (so no division by 0):

f(p,s,L) = (s/U) * (1 + f(p, s-1, L))
  + (2p/U) * [ (1/(U-1)) * (1 + f(p-1, s, L))
  + ((U-2)/(U-1)) * ( (s/(U-2)) * (1[L>=2] + f(p-1, s, L-1))
  + ((2p-2)/(U-2)) * f(p-2, s+2, L-1) ) ]

Explanation of the terms:
- First term: i is the hidden partner of a known single, so the match is free.
- Second term: i is a hidden card with a new value v. Its partner is j with probability 1/(U-1) -> match.
- Otherwise j is a different card, and life drops by 1:
  - j is the partner of one of the s singles (prob s/(U-2)): the known pair w is now fully revealed and is cleared next iteration. That clearing is a match, but only if life is still positive, i.e. L-1 >= 1 (hence 1[L>=2]). New state (p-1, s, L-1).
  - j is hidden (prob (2p-2)/(U-2)): i and j both become singles. New state (p-2, s+2, L-1).

Answer = (sum of A) * f(N, 0, L) / N.

Computation order: p ascending, then s ascending. Every dependency is (p, s-1), (p-1, *) or (p-2, *) at L or L-1, so it is already computed. Vectorise over L with numpy (or loop over L as the outer loop). The table has about N^2/2 (p,s) pairs times L <= 200, about 4e6 values, O(1) each.

## (4) Walk-through of sample 1 (N=3, L=2, sum A = 6, expected 3.8666666667)
Values needed (all states reached from (3,0,2)):
- f(1,0,2) = 1 (U=2, the only move matches).
- f(0,1,1) = 1; f(0,2,1) = 2.
- f(2,0,2) = (1/3)(1+1) + (2/3)*f(0,2,1) = 2/3 + 4/3 = 2.
- f(1,1,1) = (1/3)(1 + f(1,0,1)) + (2/3)*(1/2)(1 + f(0,1,1)) = 2/3 + 2/3 = 4/3, using f(1,0,1)=1. The mismatch branch at L=1 contributes 0 because the game ends.
- f(1,2,1) = (1/2)(1 + 4/3) + (1/2)*[ (1/3)(1 + f(0,2,1)) ] = 7/6 + 1/2 = 5/3.
- f(3,0,2) = (1/5)(1 + f(2,0,2)) + (4/5) * f(1,2,1) = 3/5 + 4/3 = 29/15.
Answer = 6 * (29/15) / 3 = 58/15 = 3.8666... matches.

## (5) Tricky cases
- N = 1: f(1,0,L) = 1, answer = A_1. Check that this works with U-1 = 1.
- L larger than N: the recurrence just ends when p = s = 0; nothing special.
- Indices: s+2 for the (p-2) state; p+s stays <= N, so allocate (N+1) x (N+1) x (L+1).
- L=1: any mismatch ends the game; the 1[L>=2] indicator must be applied.
- Guards: U=1 (only s term); U=2 (mismatch weight is 0).
- Floats are fine (tolerance 1e-5). Print with at least 10 decimals.
- The symmetry argument (O3) is what makes the answer proportional to sum of A. The tester should confirm this against sample 2 (17.8560846561) and sample 3 (770.7122293087).
