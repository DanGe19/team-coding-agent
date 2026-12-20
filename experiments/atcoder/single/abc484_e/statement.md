# ABC484_E - Subsegment Sum Finder

Time limit: 2 sec, Memory limit: 1024 MiB

Score : $450$ points

### Problem Statement
You are given a sequence $A=(A_1,A_2,\dots,A_N)$ of length $N$. Find the number of (non-empty) contiguous subsequences whose sum is between $L$ and $R$, inclusive.
Here, even if two contiguous subsequences are equal as sequences, they are counted separately if they are taken from different positions.

### Constraints

- All input values are integers.
- $1 \le N \le 3 \times 10^5$
- $-10^{18} \le L \le R \le 10^{18}$
- $-10^{12} \le A_i \le 10^{12}$

### Input
The input is given from Standard Input in the following format:

```
$N$ $L$ $R$
$A_1$ $A_2$ $\dots$ $A_N$
```

### Output
Print the answer.

### Sample Input 1

```
5 -2 3
3 -1 -4 -1 5
```

### Sample Output 1

```
8
```

For this input, there are $8$ pairs $(l,r)$ such that the contiguous subsequence from the $l$-th through $r$-th elements satisfies the condition:

- $(1,1),(1,2),(1,3),(1,5),(2,2),(2,5),(3,5),(4,4)$

### Sample Input 2

```
6 0 0
0 0 0 0 0 0
```

### Sample Output 2

```
21
```

It is possible that $L=R$.

### Sample Input 3

```
10 -126566 92319
11087 76694 -94782 -28589 -77903 -75549 31253 60353 -69062 -49587
```

### Sample Output 3

```
34
```

-------
Read input from standard input and write output to standard output. Write the solution in Python 3 as sol.py. Hidden tests go up to the full constraints.
