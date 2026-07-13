import argparse
import networkx as nx
import matplotlib.pyplot as plt

from .constants  import *

def parse_args():
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument('--ver', action='store_true')
    p.add_argument('-?', '--help', action='store_true')
    p.add_argument('--ii', type=int, default=0)
    p.add_argument('--io', type=int, default=0)
    p.add_argument('--of', required=None)
    p.add_argument('--a', type=int, required=None)
    p.add_argument('--ig', type=str, default=None)
    p.add_argument('--m', type=int, required=None)
    p.add_argument('--pn', type=int, default=0)
    p.add_argument('--pe', type=int, default=0)
    p.add_argument('--ev', type=int, default=0)
    p.add_argument('--ep', type=int, default=0)
    p.add_argument('--bl', type=int, default=0)
    p.add_argument('--bh', type=int, default=0)
    return p.parse_args()

def main():
    args = parse_args()
    
    if args.ver:
        print("mpcd_pk_bandwidth v1.0")
        return
    if args.help:
        print("usage: ...")
        return
    
    G = nx.DiGraph()
    start = 'S'
    end = 'T'
    
    G.add_edge('S', 'A', capacity=4)
    G.add_edge('S', 'B', capacity=2)
    G.add_edge('A', 'C', capacity=3)
    G.add_edge('B', 'C', capacity=2)
    G.add_edge('B', 'D', capacity=1)
    G.add_edge('C', 'T', capacity=4)
    G.add_edge('D', 'T', capacity=1)
    
    flow_val, flow_dict = nx.maximum_flow(G, start, end, flow_func=nx.algorithms.flow.edmonds_karp)
    
    print(f"max flow: {flow_val}")
    print("flow dict:")
    for u in flow_dict:
        for v in flow_dict[u]:
            if flow_dict[u][v] > 0:
                print(f"  {u} -> {v} : {flow_dict[u][v]}")
    
    flow_table = []
    idx = 1
    for u in flow_dict:
        for v in flow_dict[u]:
            if flow_dict[u][v] > 0:
                cap = G[u][v]['capacity']
                flow_table.append({
                    'n': idx,
                    'from': u,
                    'to': v,
                    'flow': flow_dict[u][v],
                    'cap': cap
                })
                idx += 1
    
    print("\nflow distribution table:")
    print(f"{'#':<4} {'from':<6} {'to':<6} {'flow':<8} {'cap':<8}")
    for row in flow_table:
        print(f"{row['n']:<4} {row['from']:<6} {row['to']:<6} {row['flow']:<8} {row['cap']:<8}")
    
    print(f"\nmmns bandwidth: {flow_val}")

if __name__ == "__main__":
    main()