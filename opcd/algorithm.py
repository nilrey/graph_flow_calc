import logging
import networkx as nx
from time import perf_counter

logger = logging.getLogger(__name__)


def calc_bandwidth(G: nx.Graph) -> nx.Graph:
    start_time = perf_counter()

    source = G.graph.get("source")
    target = G.graph.get("target")

    logger.info(
        "Запущен расчёт пропускной способности: "
        "source=%s, target=%s, nodes=%d, edges=%d",
        source,
        target,
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    try:
        flow_value, _ = nx.maximum_flow(
            G,
            source,
            target,
            flow_func=nx.algorithms.flow.edmonds_karp,
            capacity="LP",
        )

        G.graph["P"] = flow_value

        execution_time = perf_counter() - start_time

        logger.info(
            "Расчёт пропускной способности успешно завершён: "
            "source=%s, target=%s, bandwidth=%s, execution_time=%.4f sec",
            source,
            target,
            flow_value,
            execution_time,
        )

        # Округление до целого (пропускная способность в Мбит/сек)
        G.graph["P"] = int(flow_value)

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