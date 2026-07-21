import logging
import random

import networkx as nx

logger = logging.getLogger(__name__)


def build_default_graph_1() -> nx.Graph:
    """Контрольный пример 1: цепочка из 4 узлов, 3 ребра."""
    G = nx.Graph()

    G.add_node("УС1")
    G.add_node("УС2")
    G.add_node("УС3")
    G.add_node("УС4")

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС4"

    G.add_edge("УС1", "УС2", LP=1000)
    G.add_edge("УС2", "УС3", LP=50)
    G.add_edge("УС3", "УС4", LP=100)

    logger.info(
        "Создан стандартный граф №1: nodes=%d, edges=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_2() -> nx.Graph:
    """Контрольный пример 2: цепочка из 5 узлов, 4 ребра."""
    G = nx.Graph()

    G.add_node("УС1")
    G.add_node("УС2")
    G.add_node("УС3")
    G.add_node("УС4")
    G.add_node("УС5")

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС5"

    G.add_edge("УС1", "УС2", LP=200)
    G.add_edge("УС2", "УС3", LP=300)
    G.add_edge("УС3", "УС4", LP=150)
    G.add_edge("УС4", "УС5", LP=400)

    logger.info(
        "Создан стандартный граф №2: nodes=%d, edges=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G

# Контрольный пример №3: цепочка из 10 узлов, 9 рёбер.
# Ожидаемый результат: P = 45 (минимальное значение среди всех LP)

def build_default_graph_3() -> nx.Graph:
    G = nx.Graph()

    nodes = ["УС1", "УС2", "УС3", "УС4", "УС5", "УС6", "УС7", "УС8", "УС9", "УС10"]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС10"

    lp_values = [100, 75, 120, 45, 90, 110, 60, 85, 95]

    for i in range(len(nodes) - 1):
        G.add_edge(nodes[i], nodes[i + 1], LP=lp_values[i])

    logger.info(
        "Создан стандартный граф №3: nodes=%d, edges=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G

    
def validate_graph(G: nx.Graph) -> bool:
    """
    Проверяет граф перед расчётом.

    Проверяется:
    - заданы ли source и target;
    - существуют ли source и target;
    - является ли граф связным;
    - является ли граф путём (цепочкой);
    - есть ли у всех рёбер атрибут LP;
    - LP является числом >= 0.
    """

    if G.number_of_nodes() == 0:
        raise ValueError("Graph is empty!")

    source = G.graph.get("source")
    target = G.graph.get("target")

    if source is None:
        raise ValueError("Source is not set: G.graph['source']!")

    if target is None:
        raise ValueError("Target is not set: G.graph['target']!")

    if source not in G.nodes:
        raise ValueError(f"Source node {source} does not exist in graph!")

    if target not in G.nodes:
        raise ValueError(f"Target node {target} does not exist in graph!")

    if not nx.is_connected(G):
        raise ValueError("Graph must be connected!")

    # Проверка, что граф является путём (цепочкой):
    # - у source и target степень 1
    # - у всех остальных узлов степень 2
    for node in G.nodes:
        degree = G.degree[node]
        if node == source or node == target:
            if degree != 1:
                raise ValueError(
                    f"Source/target node {node} must have degree 1, got {degree}"
                )
        else:
            if degree != 2:
                raise ValueError(
                    f"Transit node {node} must have degree 2, got {degree}"
                )

    required_attrs = ["LP"]

    for u, v, attrs in G.edges(data=True):
        for attr in required_attrs:
            if attr not in attrs:
                raise ValueError(
                    f"Edge ({u}, {v}) has no required attribute {attr}!"
                )

            try:
                value = float(attrs[attr])
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Attribute {attr} of edge ({u}, {v}) must be numeric! "
                    f"Current value: {attrs[attr]!r}"
                ) from error

            if value < 0:
                raise ValueError(
                    f"Edge ({u}, {v}) has invalid LP value: "
                    f"LP must be >= 0, got {value}"
                )

    logger.info(
        "Проверка графа успешно завершена: source=%s, target=%s, nodes=%d",
        source,
        target,
        G.number_of_nodes(),
    )

    return True


def distort_edge_parameters(
    G: nx.Graph,
    error_parameter: int = 0,
    error_value: int = 0,
) -> nx.Graph:
    """
    Искажает параметры рёбер графа.

    error_parameter:
        Количество рёбер, у которых будет удалён атрибут LP.
    error_value:
        Количество рёбер, у которых значение LP будет заменено на некорректное.
    """

    if error_parameter < 0:
        raise ValueError(
            "Количество ошибок состава параметров "
            "не может быть отрицательным."
        )

    if error_value < 0:
        raise ValueError(
            "Количество ошибок значений параметров "
            "не может быть отрицательным."
        )

    edges = list(G.edges())

    if not edges:
        G.graph["count_ep"] = 0
        G.graph["count_ev"] = 0
        return G

    count_ep = min(error_parameter, len(edges))
    count_ev = min(error_value, len(edges))

    # Удаление параметра LP
    if count_ep > 0:
        error_edges = random.sample(edges, k=count_ep)
        for u, v in error_edges:
            G.edges[u, v].pop("LP", None)

    # Искажение значения LP
    if count_ev > 0:
        error_edges = random.sample(edges, k=count_ev)
        invalid_values = [-1, None, "error", "abc"]
        for u, v in error_edges:
            if "LP" in G.edges[u, v]:
                G.edges[u, v]["LP"] = random.choice(invalid_values)

    G.graph["count_ep"] = count_ep
    G.graph["count_ev"] = count_ev

    logger.info(
        "Искажение параметров рёбер завершено: "
        "count_ep=%d, count_ev=%d",
        count_ep,
        count_ev,
    )

    return G


def generate_random_path(
    num_nodes: int,
    error_parameter: int = 0,
    error_value: int = 0,
    lp_min: int = 10,
    lp_max: int = 100,
) -> nx.Graph:
    """
    Генерирует случайную цепочку (путь) из num_nodes узлов.

    Параметры:
        num_nodes: количество узлов (>= 2)
        error_parameter: количество рёбер с удалённым LP
        error_value: количество рёбер с некорректным LP
        lp_min: минимальное значение LP
        lp_max: максимальное значение LP
    """

    if num_nodes < 2:
        raise ValueError(
            "Количество узлов должно быть не меньше 2."
        )

    if lp_min < 0:
        raise ValueError(
            "lp_min должен быть >= 0."
        )

    if lp_max <= 0:
        raise ValueError(
            "lp_max должен быть > 0."
        )

    if lp_max <= lp_min:
        raise ValueError(
            "lp_max должен быть больше lp_min."
        )

    G = nx.Graph()

    nodes = [f"УС{i+1}" for i in range(num_nodes)]

    for node in nodes:
        G.add_node(node)

    G.graph["source"] = nodes[0]
    G.graph["target"] = nodes[-1]

    # Генерация случайных LP для каждого ребра
    for i in range(num_nodes - 1):
        lp = random.randint(lp_min, lp_max)
        G.add_edge(nodes[i], nodes[i + 1], LP=lp)

    if error_parameter != 0 or error_value != 0:
        G = distort_edge_parameters(
            G,
            error_parameter=error_parameter,
            error_value=error_value,
        )

    logger.info(
        "Случайный граф-путь создан: "
        "num_nodes=%d, edges=%d, lp_min=%d, lp_max=%d",
        num_nodes,
        G.number_of_edges(),
        lp_min,
        lp_max,
    )

    return G