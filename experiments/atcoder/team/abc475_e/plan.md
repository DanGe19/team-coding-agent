# ABC475_E plan (status: PARTIAL)

## 1. Task
N participants, M passing slots (1 <= M <= N <= 3e4), K questions (K <= 200), each answer o/x. Q <= 5e4 queries "i j": flip participant i's answer to question j, then say whether participant i passes.

## 2. Process (deterministic, given current answers)
Keep a set U of undetermined participants and a count q of qualifiers. For k = 1..K:
- Let C_k = participants whose answer to question k equals T_k.
- If q + |U ∩ C_k| <= M: all of U ∩ C_k become qualifiers (q += that count, remove them from U).
- Else: all of U \ C_k become non-qualifiers (U := U ∩ C_k).
After all K steps, everyone left in U becomes a non-qualifier.
A participant passes iff it became a qualifier.

## 3. Brute force (correct, slow)
Per query, simulate the K steps with bitsets:
- Store each C_k as a Python int bitmask over participants (bit i set if participant i answered k correctly). A flip for (i, j) toggles one bit in C_j.
- Each step: c = (U & C_k).bit_count(); if q + c <= M: q += c; U &= ~C_k; else U &= C_k.
- Read bit i of the qualifier set Q_set at the end (track qualifier mask too).
Cost: about K big-int operations per query on 3e4-bit ints, roughly 200 * ~5 ops. With Q = 5e4 this is about 5e4 * 200 * 5 = 5e7 big-int ops, which is too slow in Python (order of minutes). So brute force is only a reference for checking.

## 4. What is missing
- A faster way to decide, for one participant i, whether it passes, without re-simulating all K steps per query. The key open question: how the threshold branches interact over k, and whether the process can be summarised by a per-question quantity that changes only locally after one flip (for example, only steps where the flipped participant matters).
- Possible route to test: the process only ever shrinks U, and the "else" branch collapses U to C_k ∩ U. So the state after a reject step depends only on the last reject step. Investigate whether the state can be stored as a sequence of checkpoints and updated per flip.
- An idea to verify: since a flip changes only one participant, perhaps only the steps from the first question j onward can change, so recomputing from step j, with the state at step j-1 cached, reduces work. This needs the cached states to be maintained under flips (they change when earlier steps change), so it is not yet a full solution.

## 5. Sample 1 check (for the brute force)
N=5, M=3, K=3, T = oxo. Answers: S1=oxo, S2=oxo, S3=oxx, S4=xxo, S5=xox.
- Question 1 (T_1 = o): correct set {1,2,3}. q=0, count 3 <= M=3, so all three qualify. Then q=3, U={4,5}.
- Question 2 (T_2 = x): among U={4,5}, S4 has x (correct), S5 has o (wrong). Count 1, q+1 = 4 > 3, so the else branch: U-incorrect (5) become non-qualifiers, U={4}.
- Question 3 (T_3 = o): among U={4}, S4 has o? S4 = xxo, so answer 3 is o, correct, count 1, q+1 = 4 > 3, so the else branch keeps U={4}.
- Remaining U becomes non-qualifiers.
- Result before queries: qualifiers {1,2,3}. Query 1 (5 1): S5 Q1 flips x to o; the outcome must be Yes for participant 5. The coder should re-run the brute force on each query, and check all three expected lines (Yes, Yes, No).
- Brute-force simulation must reproduce the three expected lines of sample 1, which the coder should check first.

## 6. Tricky cases
- M = N: everyone can pass if answers allow.
- A participant whose answer is flipped repeatedly.
- Sample 3 (N=1, M=1, K=1): the single participant passes only when its answer is correct, with the flip done.
