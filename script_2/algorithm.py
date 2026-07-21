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


def calc_opcd_reliability(
    G: nx.Graph,
) -> nx.Graph:
    """
    Рассчитывает итоговую надёжность главного графа.

    Итоговая надёжность P равна произведению:
    - надёжностей p всех узлов главного графа;
    - надёжностей p всех рёбер главного графа.

    Результат сохраняется в G.graph["P"].
    """

    start_time = perf_counter()

    logger.info(
        "Запущен расчёт надёжности главного графа: "
        "nodes=%d, edges=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        if G.number_of_nodes() == 0:
            raise ValueError(
                "Главный граф не содержит узлов."
            )

        P = 1.0

        for node, attrs in G.nodes(data=True):
            if "p" not in attrs:
                raise ValueError(
                    f"Узел {node!r} не имеет "
                    "обязательного параметра p."
                )

            p = attrs["p"]

            if p is None:
                raise ValueError(
                    f"Для узла {node!r} не рассчитана надёжность p."
                )

            try:
                p = float(p/10_000_000)

            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Параметр p узла {node!r} "
                    f"должен быть числом. "
                    f"Текущее значение: {p!r}."
                ) from error

            if not 0 <= p <= 1:
                raise ValueError(
                    f"Параметр p узла {node!r} "
                    "должен находиться в диапазоне "
                    f"от 0 до 1. Текущее значение: {p}."
                )

            P *= p

        for u, v, attrs in G.edges(data=True):
            if "p" not in attrs:
                raise ValueError(
                    f"Ребро {u!r} -- {v!r} не имеет "
                    "обязательного параметра p."
                )

            p = attrs["p"]

            if p is None:
                raise ValueError(
                    f"Для ребра {u!r} -- {v!r} "
                    "не задана надёжность p."
                )

            try:
                p = float(p/10_000_000)

            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Параметр p ребра "
                    f"{u!r} -- {v!r} должен быть числом. "
                    f"Текущее значение: {p!r}."
                ) from error

            if not 0 <= p <= 1:
                raise ValueError(
                    f"Параметр p ребра "
                    f"{u!r} -- {v!r} должен находиться "
                    "в диапазоне от 0 до 1. "
                    f"Текущее значение: {p}."
                )

            P *= p

        G.graph["P"] = P * 10_000_000

        execution_time = (
            perf_counter() - start_time
        )

        logger.info(
            "Расчёт надёжности главного графа "
            "успешно завершён: "
            "P=%s, execution_time=%.4f sec",
            P,
            execution_time,
        )

        return G

    except Exception:
        execution_time = (
            perf_counter() - start_time
        )

        logger.exception(
            "Ошибка при расчёте надёжности "
            "главного графа: "
            "execution_time=%.4f sec",
            execution_time,
        )

        raise