import logging
import random
import networkx as nx

logger = logging.getLogger(__name__)


# Создание предустановленных графов

def build_default_graph_1() -> nx.DiGraph:
    # два параллельных пути (направленный граф). Ожидаемый результат: P = 170
    G = nx.DiGraph()

    nodes = ["УС1", "УС2", "УС3", "УС4"]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС4"

    G.add_edge("УС1", "УС2", LP=100)
    G.add_edge("УС2", "УС4", LP=80)
    G.add_edge("УС1", "УС3", LP=90)
    G.add_edge("УС3", "УС4", LP=95)

    logger.info(
        "Создан стандартный граф №1: nodes=%d, edges=%d, expected_P=170",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_2() -> nx.DiGraph:
    # Граф состоит из трех параллельных путей. Ожидаемый результат: P = 160
    G = nx.DiGraph()

    nodes = ["УС1", "УС2", "УС3", "УС4", "УС5"]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС5"

    G.add_edge("УС1", "УС2", LP=50)
    G.add_edge("УС2", "УС5", LP=60)

    G.add_edge("УС1", "УС3", LP=70)
    G.add_edge("УС3", "УС5", LP=80)

    G.add_edge("УС1", "УС4", LP=100)
    G.add_edge("УС4", "УС5", LP=40)

    logger.info(
        "Создан стандартный граф №2: nodes=%d, edges=%d, expected_P=160",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_3() -> nx.DiGraph:
    # Граф с общими узлами - поиск максимального потока. Ожидаемый результат: P = 90
    G = nx.DiGraph()

    nodes = ["УС1", "УС2", "УС3", "УС4", "УС5", "УС6"]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС6"

    G.add_edge("УС1", "УС2", LP=100)
    G.add_edge("УС2", "УС4", LP=30)
    G.add_edge("УС4", "УС6", LP=50)

    G.add_edge("УС1", "УС3", LP=80)
    G.add_edge("УС3", "УС4", LP=90)
    G.add_edge("УС4", "УС5", LP=40)
    G.add_edge("УС5", "УС6", LP=60)

    logger.info(
        "Создан стандартный граф №3: nodes=%d, edges=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_4() -> nx.DiGraph:
    # Пример где два узла с разной пропускной способностью в обе стороны. Ожидаемый результат: P = 80 (поток - ветка от УС1 к УС3 через УС2). При смене направления (поток - ветка от УС3 к УС1 через УС2) ожидаемый результат 50
    G = nx.DiGraph()

    nodes = ["УС1", "УС2", "УС3"]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = "УС1"
    G.graph["target"] = "УС3"

    G.add_edge("УС1", "УС2", LP=100)
    G.add_edge("УС2", "УС1", LP=50)   # обратное направление с другой пропускной способностью
    G.add_edge("УС2", "УС3", LP=80)
    G.add_edge("УС3", "УС2", LP=80)   # симметричное, но отдельное ребро

    logger.info(
        "Создан стандартный граф №4: nodes=%d, edges=%d, expected_P=80",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def validate_graph(G: nx.Graph) -> bool:
    """
    Проверяет граф перед расчетом.

    Проверяется:
    - заданы ли source и target;
    - существуют ли source и target;
    - является ли граф направленным;
    - есть ли у всех ребер атрибут LP;
    - LP является числом >= 0.
    """
    if G.number_of_nodes() == 0:
        raise ValueError("Graph is empty!")

    if not isinstance(G, nx.DiGraph):
        raise ValueError("Graph must be directed (nx.DiGraph)!")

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

    required_attrs = ["LP"]

    for u, v, attrs in G.edges(data=True):
        for attr in required_attrs:
            if attr not in attrs:
                raise ValueError(
                    f"Edge ({u}->{v}) has no required attribute {attr}!"
                )

            try:
                value = float(attrs[attr])
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Attribute {attr} of edge ({u}->{v}) must be numeric! "
                    f"Current value: {attrs[attr]!r}"
                ) from error

            if value < 0:
                raise ValueError(
                    f"Edge ({u}->{v}) has invalid LP value: "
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
    if error_parameter < 0:
        raise ValueError("Количество ошибок состава параметров не может быть отрицательным.")

    if error_value < 0:
        raise ValueError("Количество ошибок значений параметров не может быть отрицательным.")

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
        "Искажение параметров ребер завершено: count_ep=%d, count_ev=%d",
        count_ep,
        count_ev,
    )

    return G


# Генерация случайного связного направленного граф

def generate_random_graph(
    num_nodes: int,
    num_edges: int,
    lp_min: int = 10,
    lp_max: int = 100,
    error_parameter: int = 0,
    error_value: int = 0,
) -> nx.DiGraph:

    if num_nodes < 2:
        raise ValueError("Количество узлов должно быть не меньше 2.")

    if num_edges < num_nodes - 1:
        raise ValueError(
            f"Количество ребер должно быть не меньше {num_nodes - 1} "
            f"(для связности графа)."
        )

    if lp_min < 0:
        raise ValueError("lp_min должен быть >= 0.")

    if lp_max <= 0:
        raise ValueError("lp_max должен быть > 0.")

    if lp_max <= lp_min:
        raise ValueError("lp_max должен быть больше lp_min.")

    G = nx.DiGraph()

    nodes = [f"УС{i+1}" for i in range(num_nodes)]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = nodes[0]
    G.graph["target"] = nodes[-1]

    # Создаем направленный путь (гарантирует связность)
    for i in range(num_nodes - 1):
        lp = random.randint(lp_min, lp_max)
        G.add_edge(nodes[i], nodes[i + 1], LP=lp)

    # Добавляем дополнительные ребра (для работы в обе стороны)
    additional_edges = num_edges - (num_nodes - 1)
    attempts = 0
    max_attempts = additional_edges * 10

    while additional_edges > 0 and attempts < max_attempts:
        attempts += 1
        u = random.choice(nodes)
        v = random.choice(nodes)
        if u != v and not G.has_edge(u, v):
            lp = random.randint(lp_min, lp_max)
            G.add_edge(u, v, LP=lp)
            additional_edges -= 1

    if additional_edges > 0:
        logger.warning(
            "Не удалось добавить все ребра: добавлено %d из %d",
            num_edges - additional_edges - (num_nodes - 1),
            num_edges - (num_nodes - 1),
        )

    if error_parameter != 0 or error_value != 0:
        G = distort_edge_parameters(G, error_parameter, error_value)

    logger.info(
        "Случайный направленный граф создан: nodes=%d, edges=%d, lp_min=%d, lp_max=%d",
        num_nodes,
        G.number_of_edges(),
        lp_min,
        lp_max,
    )

    return G