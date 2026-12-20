# ABC482_E - Diameter Endpoint Colors

Time limit: 2 sec, Memory limit: 1024 MiB

Score : $475$ points

### Problem Statement
You are given a tree $T$ with $N$ vertices numbered $1,2,\dots,N$.
For $i=1,2,\dots,N-1$, the $i$-th edge connects vertices $u_i$ and $v_i$.

Each vertex is painted in a color; vertex $v$ is painted in color $C_v$.

Find the number of integer pairs $(u,v)$ with $1 \leq u < v \leq N$ that satisfy all of the following conditions.

- Vertices $u$ and $v$ are painted in the same color.
- The length of the simple path connecting vertices $u$ and $v$ equals the diameter of the tree $T$.

Here, the length of a path is the number of edges in it, and the diameter of a tree is the maximum length of a simple path in the tree.

### Constraints

- $2 \leq N \leq 2 \times 10^5$
- $1 \leq u_i, v_i \leq N$
- The given graph is a tree.
- $1 \leq C_i \leq N$
- All input values are integers.

### Input
The input is given from Standard Input in the following format:

```
$N$
$u_1$ $v_1$
$u_2$ $v_2$
$\vdots$
$u_{N-1}$ $v_{N-1}$
$C_1$ $C_2$ $\dots$ $C_N$
```

### Output
Print the answer.

### Sample Input 1

```
5
1 2
2 3
2 4
4 5
2 1 3 1 2
```

### Sample Output 1

```
1
```

There is $1$ integer pair that satisfies the conditions: $(1,5)$.

### Sample Input 2

```
8
3 2
5 8
2 7
8 1
2 8
1 4
6 5
2 1 5 2 6 5 2 5
```

### Sample Output 2

```
2
```

There are $2$ integer pairs that satisfy the conditions: $(3,6)$ and $(4,7)$.

### Sample Input 3

```
9
2 3
4 8
6 1
3 6
1 9
8 6
2 5
7 2
3 2 1 3 3 4 2 3 3
```

### Sample Output 3

```
2
```

There are $2$ integer pairs that satisfy the conditions: $(4,5)$ and $(5,9)$.

-------
Read input from standard input and write output to standard output. Write the solution in Python 3 as sol.py. Hidden tests go up to the full constraints.
