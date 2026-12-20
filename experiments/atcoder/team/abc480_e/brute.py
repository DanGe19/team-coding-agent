import sys


# Enumerate first term a >= 1, common difference d >= 1, length k >= 3,
# and count those with product of the k terms <= N.
# Both loops stop as soon as the product of the first three terms exceeds N,
# which is monotone in a and in d.

def main():
    n = int(sys.stdin.read().split()[0])
    cnt = 0
    a = 1
    while a * (a + 1) * (a + 2) <= n:
        d = 1
        while a * (a + d) * (a + 2 * d) <= n:
            prod = 1
            term = a
            k = 0
            while True:
                prod *= term
                if prod > n:
                    break
                k += 1
                if k >= 3:
                    cnt += 1
                term += d
            d += 1
        a += 1
    print(cnt)


main()
