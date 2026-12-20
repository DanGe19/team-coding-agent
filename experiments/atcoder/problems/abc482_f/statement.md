# ABC482_F - Mod M Divisor

Time limit: 2 sec, Memory limit: 1024 MiB

Score : $525$ points

### Problem Statement
You are given positive integers $N$ and $M$. For each $k = 0, 1, \dots, M-1$, solve the following problem.

- Determine whether there exists a positive integer $t$ satisfying the following condition, and if it exists, find the minimum such $t$.
- There exists a positive divisor $x$ of $N^t$ such that $x \equiv k \pmod{M}$.

### Constraints

- $1 \leq N \leq 10^{14}$
- $1 \leq M \leq 4 \times 10^5$
- $N$ and $M$ are integers.

### Input
The input is given from Standard Input in the following format:

```
$N$ $M$
```

### Output
Print $M$ lines. The $i$-th line should contain the minimum positive integer $t$ satisfying the condition in the problem statement for $k=i-1$ if such $t$ exists, and $-1$ otherwise.

### Sample Input 1

```
6 7
```

### Sample Output 1

```
-1
1
1
1
2
2
1
```

For example, when $k=3$, $x=3$ is a divisor of $N^1=6$ and satisfies $x\equiv k \pmod{M}$, so the minimum positive integer $t$ satisfying the condition is $t=1$.

### Sample Input 2

```
4 8
```

### Sample Output 2

```
2
1
1
-1
1
-1
-1
-1
```

### Sample Input 3

```
1 5
```

### Sample Output 3

```
-1
1
-1
-1
-1
```

-------
Read input from standard input and write output to standard output. Write the solution in Python 3 as sol.py. Hidden tests go up to the full constraints.
