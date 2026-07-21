import logging
import networkx as nx
from time import perf_counter

logger = logging.getLogger(__name__)


def calc_channel_bandwidth(G: nx.Graph) -> nx.Graph:
    """
    Рассчитывает пропускную способность мульти-маршрутного направления связи
    при канальной коммутации.

    Алгоритм:
    1. Для каждого ребра задаётся вес LW = 1 / LP.
    2. Находится путь с максимальной пропускной способностью (узкое место)
       с помощью модифицированного алгоритма Дейкстры (вес = 1/LP).
    3. Вычисляется P = min(LP) по рёбрам найденного пути.

    Параметры:
        G: nx.Graph — граф сети связи.
            Должен содержать:
            - G.graph['source'] — идентификатор начального узла
            - G.graph['target'] — идентификатор конечного узла
            - у каждого ребра атрибут 'LP' (пропускная способность, число >= 0)

    Возвращает:
        nx.Graph — исходный граф с добавленными атрибутами:
            G.graph['P'] — пропускная способность направления
            G.graph['path'] — список узлов найденного маршрута
    """
    start_time = perf_counter()

    source = G.graph.get("source")
    target = G.graph.get("target")

    logger.info(
        "Запущен расчёт пропускной способности (канальная коммутация): "
        "source=%s, target=%s, nodes=%d, edges=%d",
        source,
        target,
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        # Временный вес для Дейкстры
        for u, v, attrs in G.edges(data=True):
            lp = attrs.get("LP")
            if lp is not None and lp > 0:
                attrs["LW"] = 1.0 / lp
            else:
                # Если LP = 0 или None, задаём большой вес, чтобы исключить ребро
                attrs["LW"] = float("inf")

        # Поиск пути с максимальной пропускной способностью
        try:
            path = nx.dijkstra_path(G, source, target, weight="LW")
        except nx.NetworkXNoPath:
            raise ValueError(
                f"Нет пути между узлами {source} и {target}"
            )

        # Вычисление P = min(LP) по рёбрам пути
        path_edges = list(zip(path, path[1:]))
        lp_values = [G.edges[u, v]["LP"] for u, v in path_edges]
        P = min(lp_values)

        # Сохраняем результат
        G.graph["P"] = int(P)
        G.graph["path"] = path

        # Удаляем временные веса
        for u, v in G.edges():
            if "LW" in G.edges[u, v]:
                del G.edges[u, v]["LW"]

        execution_time = perf_counter() - start_time

        logger.info(
            "Расчёт пропускной способности успешно завершён: "
            "source=%s, target=%s, path=%s, bandwidth=%s, execution_time=%.4f sec",
            source,
            target,
            path,
            P,
            execution_time,
        )

        return G

    except Exception:
        execution_time = perf_counter() - start_time

        # Удаляем временные веса в случае ошибки
        for u, v in G.edges():
            if "LW" in G.edges[u, v]:
                del G.edges[u, v]["LW"]

        logger.exception(
            "Ошибка при расчёте пропускной способности: "
            "source=%s, target=%s, execution_time=%.4f sec",
            source,
            target,
            execution_time,
        )

        raise