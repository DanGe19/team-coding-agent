import heapq
import sys


def main():
    data = sys.stdin.read().split()
    n, q = int(data[0]), int(data[1])
    pos = 2
    a = [int(x) for x in data[pos:pos + n]]
    pos += n
    b = [int(x) for x in data[pos:pos + n]]
    pos += n
    hub = n + 1
    adj = [[] for _ in range(n + 2)]
    for i in range(1, n + 1):
        j = i % n + 1
        adj[i].append((j, a[i - 1]))
        adj[j].append((i, a[i - 1]))
        adj[i].append((hub, b[i - 1]))
        adj[hub].append((i, b[i - 1]))
    out = []
    for _ in range(q):
        s = int(data[pos])
        t = int(data[pos + 1])
        pos += 2
        dist = [None] * (n + 2)
        dist[s] = 0
        pq = [(0, s)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]:
                continue
            for v, w in adj[u]:
                nd = d + w
                if dist[v] is None or nd < dist[v]:
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        out.append(str(dist[t]))
    print("\n".join(out))


main()
