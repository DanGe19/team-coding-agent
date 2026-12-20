# ABC483_E - Typo Pairs

Time limit: 4 sec, Memory limit: 1024 MiB

Score : $450$ points

### Problem Statement
There are $N$ strings of length $M$ consisting of lowercase English letters.
The $i$-th string $(1\leq i\leq N)$ is $S_i$.

Find the number of integer pairs $(i,j)$ $(1\leq i < j \leq N)$ satisfying the following condition.

- The Hamming distance between $S_i$ and $S_j$ is at most $2$.

What is Hamming distance?
The Hamming distance between strings $A$ and $B$, both of length $k$, is the number of integers $i$ satisfying $1\leq i\leq k$ such that the $i$-th character of $A$ and the $i$-th character of $B$ are different.
For example, the Hamming distance between abc and bac is $2$, and the Hamming distance between atcoder and contest is $7$.

### Constraints

- $2 \leq N \leq 2\times 10^5$
- $2 \leq M \leq 6$
- $N$ and $M$ are integers.
- $S_i$ is a string of length $M$ consisting of lowercase English letters.

### Input
The input is given from Standard Input in the following format:

```
$N$ $M$
$S_1$
$S_2$
$\vdots$
$S_N$
```

### Output
Print the number of integer pairs $(i,j)$ $(1\leq i < j \leq N)$ satisfying the condition.

### Sample Input 1

```
3 3
abc
abd
bac
```

### Sample Output 1

```
2
```

- The Hamming distance between $S_1=$abc and $S_2=$abd is $1$.
- The Hamming distance between $S_1=$abc and $S_3=$bac is $2$.
- The Hamming distance between $S_2=$abd and $S_3=$bac is $3$.

Thus, the pairs satisfying the condition are the $2$ pairs $(i,j)=(1,2)$, $(1,3)$, so print $2$.

### Sample Input 2

```
9 5
aaaaa
aaaaa
aaaab
aaaba
aaabb
aabaa
aabab
aabba
aabbb
```

### Sample Output 2

```
31
```

The same string may appear multiple times.

-------
Read input from standard input and write output to standard output. Write the solution in Python 3 as sol.py. Hidden tests go up to the full constraints.
