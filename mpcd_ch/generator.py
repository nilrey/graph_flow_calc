import logging
import random
import networkx as nx

logger = logging.getLogger(__name__)


# ==================== КОНТРОЛЬНЫЕ ПРИМЕРЫ ====================

def build_default_graph_1() -> nx.Graph:
    """
    Контрольный пример 1: два параллельных пути.
    Путь 1: УС1-УС2-УС4 (LP: 100, 80)  -> минимум 80
    Путь 2: УС1-УС3-УС4 (LP: 90, 95)   -> минимум 90
    Ожидаемый результат: P = 90 (путь 2)
    """
    G = nx.Graph()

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
        "Создан стандартный граф №1: nodes=%d, edges=%d, expected_P=90",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_2() -> nx.Graph:
    """
    Контрольный пример 2: три параллельных пути.
    Путь 1: УС1-УС2-УС5 (LP: 50, 60)   -> мин 50
    Путь 2: УС1-УС3-УС5 (LP: 70, 80)   -> мин 70
    Путь 3: УС1-УС4-УС5 (LP: 100, 40)  -> мин 40
    Ожидаемый результат: P = 70 (путь 2)
    """
    G = nx.Graph()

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
        "Создан стандартный граф №2: nodes=%d, edges=%d, expected_P=70",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


def build_default_graph_3() -> nx.Graph:
    """
    Контрольный пример 3: сложная сеть с общими узлами.
    УС1-УС2 (100), УС2-УС4 (30), УС4-УС6 (50)
    УС1-УС3 (80), УС3-УС4 (90), УС4-УС5 (40), УС5-УС6 (60)
    УС1-УС3-УС4-УС6 -> мин(80,90,50) = 50
    УС1-УС2-УС4-УС5-УС6 -> мин(100,30,40,60) = 30
    Ожидаемый результат: P = 50
    """
    G = nx.Graph()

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
        "Создан стандартный граф №3: nodes=%d, edges=%d, expected_P=50",
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return G


# ==================== ВАЛИДАЦИЯ ====================

def validate_graph(G: nx.Graph) -> bool:
    """
    Проверяет граф перед расчётом.

    Проверяется:
    - заданы ли source и target;
    - существуют ли source и target;
    - является ли граф связным;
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


# ==================== ГЕНЕРАЦИЯ ОШИБОК ====================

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
        "Искажение параметров рёбер завершено: count_ep=%d, count_ev=%d",
        count_ep,
        count_ev,
    )

    return G


# ==================== ГЕНЕРАЦИЯ СЛУЧАЙНОГО ГРАФА ====================

def generate_random_graph(
    num_nodes: int,
    num_edges: int,
    lp_min: int = 10,
    lp_max: int = 100,
    error_parameter: int = 0,
    error_value: int = 0,
) -> nx.Graph:
    """
    Генерирует случайный связный граф с заданным числом узлов и рёбер.

    Параметры:
        num_nodes: количество узлов (>= 2)
        num_edges: количество рёбер (>= num_nodes - 1)
        lp_min: минимальное значение LP
        lp_max: максимальное значение LP
        error_parameter: количество рёбер с удалённым LP
        error_value: количество рёбер с некорректным LP
    """
    if num_nodes < 2:
        raise ValueError("Количество узлов должно быть не меньше 2.")

    if num_edges < num_nodes - 1:
        raise ValueError(
            f"Количество рёбер должно быть не меньше {num_nodes - 1} "
            f"(для связности графа)."
        )

    if lp_min < 0:
        raise ValueError("lp_min должен быть >= 0.")

    if lp_max <= 0:
        raise ValueError("lp_max должен быть > 0.")

    if lp_max <= lp_min:
        raise ValueError("lp_max должен быть больше lp_min.")

    # Создаём дерево (остов) для гарантии связности
    G = nx.Graph()

    nodes = [f"УС{i+1}" for i in range(num_nodes)]
    for node in nodes:
        G.add_node(node)

    G.graph["source"] = nodes[0]
    G.graph["target"] = nodes[-1]

    # Добавляем рёбра дерева (цепочка для простоты)
    for i in range(num_nodes - 1):
        lp = random.randint(lp_min, lp_max)
        G.add_edge(nodes[i], nodes[i + 1], LP=lp)

    # Добавляем дополнительные рёбра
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
            "Не удалось добавить все рёбра: добавлено %d из %d",
            num_edges - additional_edges - (num_nodes - 1),
            num_edges - (num_nodes - 1),
        )

    if error_parameter != 0 or error_value != 0:
        G = distort_edge_parameters(G, error_parameter, error_value)

    logger.info(
        "Случайный граф создан: nodes=%d, edges=%d, lp_min=%d, lp_max=%d",
        num_nodes,
        G.number_of_edges(),
        lp_min,
        lp_max,
    )

    return G