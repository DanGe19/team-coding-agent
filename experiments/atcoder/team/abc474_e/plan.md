# ABC474_E plan (status: COMPLETE)

## 1. Task
T test cases. Each has N products; product i costs A_i (earns one coupon) or B_i (uses one coupon), with 1 <= B_i < A_i. Buy every product at least once, starting with no coupons. Minimise total cost. Sum of N <= 2e5, T <= 2e5.

## 2. Reduction
Let X be the set of products bought with a coupon (cost B), Y the rest (cost A). Let x = |X|, n = N.
- Buying a product at full price earns a coupon. An extra full-price purchase of any product j costs A_j and earns one coupon. The cheapest such extra coupon costs m = min_i A_i.
- Coupons needed: x. Coupons available: |Y| plus extras. Order does not matter: buy all Y first.
- Extras needed: e = max(0, x - (n - x)) = max(0, 2x - n).
- Extra purchases are never worse than the cheapest option, so their cost is m * e.
- Total cost for a fixed x, choosing X as the x items with largest saving d_i = A_i - B_i:
  f(x) = sumA - (sum of top-x values of d) + m * max(0, 2x - n).
- Answer = min over x in [0, n] of f(x).

## 3. Algorithm
Per test case: compute sumA, m, the d values, sort d descending, prefix sums, evaluate f(x) for x = 0..n, take the minimum. O(N log N) per test, O(sum N log N) overall.

## 4. Python notes
Read all input at once with sys.stdin.buffer.read().split(). Sorting per test is fine. Use integers only. Output joined with newlines.

## 5. Sample walk-through
Test 1: n=5, A = 11,6,2,8,7 and B = 6,5,1,3,4. sumA = 34, m = 2. d = 5,1,1,5,3 sorted: 5,5,3,1,1.
- x=0: 34.
- x=1: 34-5 = 29 (2x-n <0).
- x=2: 34-10 = 24 (2x-n = -1).
- x=3: 34-13 + 2*(6-5) = 23.
- x=4: 34-14 + 2*3 = 26.
- x=5: 34-15 + 2*5 = 29.
Minimum 23. Matches.
Test 2: n=4, A all 5, B = 1,2,3,4, sumA = 20, m = 5. d = 4,3,2,1.
- x=2: 20-7 + 0 = 13. x=3: 20-9 + 5*2 = 21. Minimum 13? x=1: 16. So 13. Matches sample 13.

## 6. Tricky cases
- n = 1: answer is B_1 cannot be used without a coupon, so answer = A_1 (x=0). The formula gives that: f(0) = A_1, f(1) = B_1 + m*1 = B_1 + A_1 which is larger.
- Ties in d: any order works.
- Values up to 1e9, sums up to 2e14: fine.
- Sum of N across tests is bounded, but T can be 2e5 with N=1 each: keep per-test overhead small.
