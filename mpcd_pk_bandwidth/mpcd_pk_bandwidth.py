import argparse
import networkx as nx
import matplotlib.pyplot as plt

from .constants import HELP_TEXT, SCRIPT_VERSION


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


def get_test_graph():
    G = nx.DiGraph()
    G.add_edge('S', 'A', capacity=4)
    G.add_edge('S', 'B', capacity=2)
    G.add_edge('A', 'C', capacity=3)
    G.add_edge('B', 'C', capacity=2)
    G.add_edge('B', 'D', capacity=1)
    G.add_edge('C', 'T', capacity=4)
    G.add_edge('D', 'T', capacity=1)
    return G, 'S', 'T'


def compute_max_flow(G, s, t):
    return nx.maximum_flow(G, s, t, flow_func=nx.algorithms.flow.edmonds_karp)


def format_output(flow_val, flow_dict, G):
    lines = []
    lines.append(f"max flow: {flow_val}")
    lines.append("flow dict:")
    for u in flow_dict:
        for v in flow_dict[u]:
            if flow_dict[u][v] > 0:
                lines.append(f"  {u} -> {v} : {flow_dict[u][v]}")
    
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
    
    lines.append("\nflow distribution table:")
    lines.append(f"{'#':<4} {'from':<6} {'to':<6} {'flow':<8} {'cap':<8}")
    for row in flow_table:
        lines.append(f"{row['n']:<4} {row['from']:<6} {row['to']:<6} {row['flow']:<8} {row['cap']:<8}")
    
    lines.append(f"\nmmns bandwidth: {flow_val}")
    return "\n".join(lines)


def handle_flags(args):
    if args.ver:
        print(f"mpcd_pk_bandwidth {SCRIPT_VERSION}")
        return True
    if args.help:
        print(HELP_TEXT)
        return True
    return False

def main():
    args = parse_args()
    if handle_flags(args):
        return
    
    G, start, end = get_test_graph()
    flow_val, flow_dict = compute_max_flow(G, start, end)
    # output = format_output(flow_val, flow_dict, G)
    # print(output)
    draw_graph(G, start, end, flow_val, flow_dict )
        

def draw_graph(G, start, end, flow_val, flow_dict):
    # Визуализация выходного графа

    pos = nx.spring_layout(G)
    # Фиксация координат узлов в абстрактной системе координат (не зависят от размера графика)
    pos = {
        'S': (0, 0),
        'A': (1, 1),
        'B': (1, -1),
        'C': (2, 0.5),
        'D': (2, -0.5),
        'T': (5, 0)
    }
    plt.figure(figsize=(10, 10))

    # Разный цвет для крайних точек
    node_colors = []
    for node in G.nodes():
        if node == start:
            node_colors.append('red')
        elif node == end:
            node_colors.append('green')
        else:
            node_colors.append('lightblue')

    nx.draw_networkx_nodes(G, pos, node_color=node_colors)
    nx.draw_networkx_labels(G, pos)
    nx.draw_networkx_edges(G, pos )

    flow_edge_labels = {}
    for u in flow_dict:
        for v in flow_dict[u]:
            if flow_dict[u][v] > 0:
                flow_edge_labels[(u, v)] = f"{flow_dict[u][v]} / {G[u][v]['capacity']}"

    nx.draw_networkx_edge_labels(G, pos, edge_labels=flow_edge_labels, font_size=10)

    plt.title(f"Максимальный поток: {flow_val}")
    plt.axis('off')
    plt.show()


if __name__ == "__main__":
    main()