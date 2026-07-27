import logging
from time import perf_counter

import networkx as nx

logger = logging.getLogger(__name__)


def calc_packet_bandwidth(G: nx.Graph) -> nx.Graph:
    """
    Рассчитывает пропускную способность мульти-маршрутного направления связи
    при пакетной коммутации.

    Используется алгоритм Эдмондса-Карпа (maximum_flow).
    Граф должен быть направленным (nx.DiGraph).

    Параметры:
        G: nx.DiGraph — направленный граф сети связи.
            Должен содержать:
            - G.graph['source'] — идентификатор начального узла
            - G.graph['target'] — идентификатор конечного узла
            - у каждого ребра атрибут 'LP' (пропускная способность, число >= 0)

    Возвращает:
        nx.DiGraph — исходный граф с добавленными атрибутами:
            G.graph['P'] — пропускная способность направления
            G.graph['flow'] — словарь распределения потока по рёбрам
    """
    start_time = perf_counter()

    source = G.graph.get("source")
    target = G.graph.get("target")

    logger.info(
        "Запущен расчёт пропускной способности (пакетная коммутация): "
        "source=%s, target=%s, nodes=%d, edges=%d",
        source,
        target,
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        flow_value, flow_dict = nx.maximum_flow(
            G,
            source,
            target,
            flow_func=nx.algorithms.flow.edmonds_karp,
            capacity="LP",
        )

        G.graph["P"] = int(flow_value)
        G.graph["flow"] = flow_dict

        execution_time = perf_counter() - start_time

        logger.info(
            "Расчёт пропускной способности успешно завершён: "
            "source=%s, target=%s, bandwidth=%s, execution_time=%.4f sec",
            source,
            target,
            flow_value,
            execution_time,
        )

        return G

    except Exception:
        execution_time = perf_counter() - start_time

        logger.exception(
            "Ошибка при расчёте пропускной способности: "
            "source=%s, target=%s, execution_time=%.4f sec",
            source,
            target,
            execution_time,
        )

        raise