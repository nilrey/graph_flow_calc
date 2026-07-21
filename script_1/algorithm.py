import copy
import logging
from time import perf_counter

import networkx as nx


logger = logging.getLogger(__name__)

def calc_reliability(G: nx.Graph) -> nx.Graph:
    start_time = perf_counter()
    root = G.graph.get("root")
    logger.info(
        "Запущен расчёт надёжности графа: "
        "root=%s, nodes=%d, edges=%d",
        root,
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        #задаём начальные параметры узлов
        for node in G.nodes:
            if node == root:
                nx.set_node_attributes(G, { node: { "P": 1}})
            else:
                nx.set_node_attributes(G, { node: {"IP": 1, "IRP": 1, "CP": 1, "CRP": 1}})
        
        #cоздаём копию графа, чтобы не менять основной 
        temp = copy.deepcopy(G)

        #пробегаемся по изначальным листьям и рассчитываем параметры
        for node in temp:
            if temp.degree[node] == 1 and node != root:
                G.nodes[node]['IP'] = G.nodes[node]['to'] / (G.nodes[node]['to'] + G.nodes[node]['tb'])
                G.nodes[node]['IRP'] = 1 - (1 -  G.nodes[node]['IP'])**G.nodes[node]['m']
                G.nodes[node]['CP'] = G.nodes[node]['IP']**G.nodes[node]['k']
                G.nodes[node]['CRP'] = (G.nodes[node]['IRP'] )**G.nodes[node]['k']
        
        while nx.eccentricity(temp, root) > 1:
            delete_nodes = []
            for node in temp:
                if temp.degree[node] == 1 and node != root and not temp.has_edge(node, root):
                    parent = list(temp.neighbors(node))[0]

                    parent_k = G.nodes[parent]["k"]
                    child_k = G.nodes[node]["k"]
                    new_k = parent_k + child_k

                    To = G.nodes[parent]["to"] * parent_k + G.nodes[node]["to"] * child_k

                    G.nodes[parent]['k'] = new_k
                    G.nodes[parent]['m'] += G.nodes[node]['m']
                    #G.nodes[parent]['to'] = To / new_k
                    G.nodes[parent]['to'] = min(G.nodes[parent]['to'], G.nodes[node]['to'])

                    G.nodes[parent]['IP'] *= G.nodes[node]['IP']
                    G.nodes[parent]['IRP'] *= G.nodes[node]['IRP']
                    G.nodes[parent]['CP'] *= G.nodes[node]['CP']
                    G.nodes[parent]['CRP'] *= G.nodes[node]['CRP']

                    delete_nodes.append(node)
                
            temp.remove_nodes_from(delete_nodes)
        
        for node in temp.neighbors(root):
            G.nodes[root]['P'] *= G.nodes[node]['CRP']
        
        execution_time = perf_counter() - start_time

        logger.info(
            "Расчёт надёжности успешно завершён: "
            "root=%s, reliability=%s, execution_time=%.4f sec",
            root,
            G.nodes[root]["P"],
            execution_time,
        )

        for node in G.nodes:
            if node == root:
                G.nodes[root]['P'] = int(G.nodes[root]['P']*10000000)
            else:
                G.nodes[node]['IP'] = int(G.nodes[node]['IP']*10000000) 
                G.nodes[node]['IRP'] = int(G.nodes[node]['IRP']*10000000)
                G.nodes[node]['CP'] = int(G.nodes[node]['CP']*10000000)
                G.nodes[node]['CRP'] = int(G.nodes[node]['CRP']*10000000)

        return G
    except Exception:
        execution_time = perf_counter() - start_time

        logger.exception(
            "Ошибка при расчёте надёжности графа: "
            "root=%s, execution_time=%.4f sec",
            root,
            execution_time,
        )

        raise


def calc_reliability_simple(G: nx.Graph) -> nx.Graph:
    start_time = perf_counter()
    root = G.graph.get("root")
    logger.info(
        "Запущен простой расчёт надёжности графа: "
        "root=%s, nodes=%d, edges=%d",
        root,
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        #задаём начальные параметры узлов
        for node in G.nodes:
            if node == root:
                nx.set_node_attributes(G, { node: { "P": 1}})
            else:
                nx.set_node_attributes(G, { node: {"IP": 1, "IRP": 1, "CP": 1, "CRP": 1}})
        
        #пробегаемся по изначальным листьям и рассчитываем параметры
        for node in G:
            if G.degree[node] == 1 and node != root:
                G.nodes[node]['IP'] = G.nodes[node]['to'] / (G.nodes[node]['to'] + G.nodes[node]['tb'])
                G.nodes[node]['IRP'] = 1 - (1 -  G.nodes[node]['IP'])**G.nodes[node]['m']
                G.nodes[node]['CP'] = G.nodes[node]['IP']**G.nodes[node]['k']
                G.nodes[node]['CRP'] = (G.nodes[node]['IRP'] )**G.nodes[node]['k']
        
        for node in G.neighbors(root):
            G.nodes[root]['P'] *= G.nodes[node]['CRP']
        
        execution_time = perf_counter() - start_time

        logger.info(
            "Простой расчёт надёжности успешно завершён: "
            "root=%s, reliability=%s, execution_time=%.4f sec",
            root,
            G.nodes[root]["P"],
            execution_time,
        )

        for node in G.nodes:
            if node == root:
                G.nodes[root]['P'] *= 10000000 
            else:
                G.nodes[node]['IP'] *= 10000000
                G.nodes[node]['IRP'] *= 10000000
                G.nodes[node]['CP'] *= 10000000
                G.nodes[node]['CRP'] *= 10000000

        return G
    except Exception:
        execution_time = perf_counter() - start_time

        logger.exception(
            "Ошибка при простом расчёте надёжности графа: "
            "root=%s, execution_time=%.4f sec",
            root,
            execution_time,
        )

        raise