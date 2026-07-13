# File with functions for generation different graphs
import logging
import random

import networkx as nx


logger = logging.getLogger(__name__)


# Create default graph with MaxDepth=1
def build_default_graph_1() -> nx.Graph:
    US = nx.Graph()

    #Add root node with name 'US' and parameter 'p'
    US.add_node('US', P='')

    #Save the vertex as the root in the graph structure
    US.graph['root'] = 'US'

    #Add a leaf to the graph
    US.add_node('K1', k=1, m=2, to=37000, tb=0.5)
    US.add_node('K2', k=5, m=5, to=50000, tb=0.5)
    US.add_node('K3', k=1, m=1, to=10000, tb=0.5)

    #Connect the vertex with the root vertex
    US.add_edges_from([('US', 'K1'), ('US', 'K2'), ('US','K3')])

    logger.info(
        "Создан стандартный граф №1: nodes=%d, edges=%d",
        US.number_of_nodes(),
        US.number_of_edges(),
    )

    return US


# Create default graph with MaxDepth>1
def build_default_graph_2() -> nx.Graph:
    US = nx.Graph()

    #Add root node with name 'US' and parameter 'З'
    US.add_node('US', P='')

    #Save the vertex as the root in the graph structure
    US.graph['root'] = 'US'

    #Add a leaf to the graph
    US.add_node('K1', k=1, m=2, to=1, tb=1)
    US.add_node('K2', k=1, m=2, to=1, tb=1)
    US.add_node('K3', k=1, m=1, to=4, tb=1)
    US.add_node('K4', k=1, m=2, to=1, tb=1)
    US.add_node('K5', k=1, m=2, to=3, tb=1)

    #Connect the vertex with the root vertex
    US.add_edges_from([('US', 'K1'), ('US', 'K2'), ('K2','K5'), ('K1','K3'), ('K1','K4')])

    logger.info(
        "Создан стандартный граф №2: nodes=%d, edges=%d",
        US.number_of_nodes(),
        US.number_of_edges(),
    )

    return US


def validate_graph(G: nx.Graph):
    """
    Проверяет граф перед расчётом.

    Проверяется:
    - задан ли корень;
    - существует ли корневая вершина;
    - является ли граф деревом;
    - есть ли у всех некорневых вершин параметры k, m, t0, tb;
    - можно ли привести параметры к числам.
    """

    if G.number_of_nodes() == 0:
        raise ValueError("Graph is empty!")

    root = G.graph.get("root")

    if root is None:
        raise ValueError("Root is not set: G.graph['root']!")

    if root not in G.nodes:
        raise ValueError(f"Root node {root} does not exist in graph!")

    if not nx.is_tree(G):
        raise ValueError("Graph must be a tree!")

    required_attrs = ["k", "m", "to", "tb"]

    for node, attrs in G.nodes(data=True):
        if node == root:
            continue

        for attr in required_attrs:
            if attr not in attrs:
                raise ValueError(f"Node {node} has no required attribute {attr}!")

            try:
                float(attrs[attr])

            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Attribute {attr} of node {node} must be numeric! "
                    f"Current value: {attrs[attr]!r}"
                ) from error

        t0 = float(attrs["to"])
        tb = float(attrs["tb"])

        if t0 + tb == 0:
            raise ValueError(
                f"Node {node} has invalid values: t0 + tb must not be zero!"
            )

    logger.info(
        "Проверка графа успешно завершена: root=%s, nodes=%d",
        root,
        G.number_of_nodes(),
    )
        
    return True


def distort_parameters(
    tree: nx.Graph,
    error_parametr: int = 0,
    error_value: int = 0,
) -> nx.Graph:
    parameters = [
        "k",
        "m",
        "to",
        "tb",
    ]
    count_ep = 0
    count_ev = 0

    nodes = list(tree.nodes)

    if not nodes:
        return tree

    # Искажение состава параметров:
    # удаление от 1 до 3 параметров
    # у 1–3 случайных узлов
    if error_parametr != 0:
        error_nodes = random.sample(
            nodes,
            k=random.randint(
                1,
                min(3, len(nodes)),
            ),
        )

        for error_node in error_nodes:
            existing_parameters = [
                parameter
                for parameter in parameters
                if parameter in tree.nodes[error_node]
            ]

            if not existing_parameters:
                continue

            error_parameters = random.sample(
                existing_parameters,
                k=random.randint(
                    1,
                    min(3, len(existing_parameters)),
                ),
            )
            count_ep = len(error_parameters)

            for parameter in error_parameters:
                tree.nodes[error_node].pop(parameter)

    # Искажение значений параметров:
    # замена значений от 1 до 3 параметров
    # у 1–3 случайных узлов
    if error_value != 0:
        error_nodes = random.sample(
            nodes,
            k=random.randint(
                1,
                min(3, len(nodes)),
            ),
        )
        count_ev = len(error_nodes)

        invalid_values = [
            0,
            -1,
            None,
            "error",
        ]

        for error_node in error_nodes:
            existing_parameters = [
                parameter
                for parameter in parameters
                if parameter in tree.nodes[error_node]
            ]

            if not existing_parameters:
                continue

            error_parameters = random.sample(
                existing_parameters,
                k=random.randint(
                    1,
                    min(3, len(existing_parameters)),
                ),
            )

            for parameter in error_parameters:
                tree.nodes[error_node][parameter] = random.choice(
                    invalid_values
                )
    
    logger.info(
        "Искажение параметров графа завершено: "
        "error_parametr=%s, error_value=%s",
        bool(error_parametr),
        bool(error_value),
    )
    tree.graph['count_ep'] = count_ep
    tree.graph['count_ev'] = count_ev
    return tree


def generate_random_tree(
    max_depth: int,
    max_children: int,
    error_parametr: int = 0,
    error_value: int = 0,
    e: int = 0,
    re: int = 0,
) -> nx.Graph:
    """
    Генерирует случайное неориентированное дерево.

    max_depth:
        Максимальная глубина дерева.
        Корень имеет глубину 0.

    max_children:
        Максимальное количество детей у одного родителя.
    """

    if max_depth < 0:
        raise ValueError(
            "Максимальная глубина не может быть отрицательной."
        )

    if max_depth > 0 and max_children < 1:
        raise ValueError(
            "При глубине больше 0 максимальное количество детей "
            "должно быть не меньше 1."
        )
    
    if re != 0 : 
        if e >= re :
            raise ValueError(
                "Количество экземпляров (k) не может быть меньше"
                "количества экземпляров с учётом резервов (m)"
            )
    else:
        re = e + 10


    tree = nx.Graph()

    root = 0

    tree.add_node(
        root,
        P=0,
    )

    tree.graph["root"] = root

    current_level = [root]
    next_node_id = 1

    for depth in range(max_depth):
        next_level = []

        # Гарантирует, что хотя бы одна ветвь
        # достигнет следующего уровня
        required_parent = random.choice(current_level)

        for parent in current_level:
            min_children = 1 if parent == required_parent else 0

            children_count = random.randint(
                min_children,
                max_children,
            )

            for _ in range(children_count):
                child = next_node_id
                next_node_id += 1

                #добавляем параметры
                #максимальная k задаётся как параметр функции
                k = 1
                if max_depth == 1:
                  if e > 1:
                    k = random.randint(1, e)
                #максимальная m задаётся как параметр функции
                if re > 1:
                  m = random.randint(k, re) 
                else:
                  m = random.randint(k, k + 5)
                to = random.randint(1000, 10000)

                tree.add_node(
                    child,
                    k=k,
                    m=m,
                    to=to,
                    tb=0.5
                )

                tree.add_edge(
                    parent,
                    child,
                )

                next_level.append(child)

        current_level = next_level

    if error_parametr != 0 or error_value != 0:
      tree = distort_parameters(
          tree=tree,
          error_parametr=error_parametr,
          error_value=error_value,
      )

    logger.info(
        "Случайное дерево создано: "
        "max_depth=%d, nodes=%d, edges=%d",
        max_depth,
        tree.number_of_nodes(),
        tree.number_of_edges(),
    )

    return tree