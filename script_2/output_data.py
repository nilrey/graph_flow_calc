from datetime import datetime
from itertools import combinations
from html import escape
from pathlib import Path
from pyvis.network import Network
from typing import Any

import json
import logging
import math
import matplotlib.pyplot as plt
import networkx as nx
import time
import webbrowser


logger = logging.getLogger(__name__)


float_params=['IP', 'IRP', 'CP', 'CRP', 'P', 'p']

def _format_param_value(
    param_name,
    param_value,
):
    """Форматирует значение параметра для всплывающей подсказки."""

    if param_value is None or param_value == "":
        return ""

    if param_name in float_params:
        try:
            value = float(param_value)

            if (
                isinstance(param_value, int)
                or abs(value) > 1
            ):
                value = int(value/100)/10000

            return f"{value:.4f}"

        except (TypeError, ValueError):
            return str(param_value)

    if isinstance(param_value, float):
        return f"{param_value:.4f}"

    return str(param_value)


def _get_node_params(node, data):
    """Формирует всплывающий лист со всеми параметрами узла"""

    lines = [
        f"Узел: {escape(str(node))}"
    ]

    for param_name, param_value in data.items():
        value = _format_param_value(
            param_name,
            param_value,
        )

        lines.append(
            f"\n{escape(str(param_name))}: {escape(value)}"
        )

    return lines


def _get_edge_params(
    u,
    v,
    data,
):
    """Формирует всплывающий список параметров ребра."""

    lines = [
        (
            f"Ребро: {escape(str(u))} — "
            f"{escape(str(v))}"
        )
    ]

    for param_name, param_value in data.items():
        value = _format_param_value(
            param_name,
            param_value,
        )

        lines.append(
            f"{escape(str(param_name))}: {escape(value)}"
        )

    return lines


def save_input_graph_table_html(
    G: nx.Graph,
    subgraphs: dict[str, nx.Graph] | None = None,
    file_name: str = "in_data.html",
    output_dir: str | Path = ".",
    a: int = 2,
) -> Path:
    """
    Сохраняет табличное представление входного набора графов.

    HTML-файл содержит:
    - отдельные таблицы узлов и рёбер каждого подчинённого графа;
    - надёжность каждого узла связи;
    - таблицу привязок подчинённых графов к узлам основного графа;
    - таблицу рёбер основного графа.

    Если subgraphs не переданы, подчинённые графы автоматически
    выделяются из объединённого графа G.
    """

    title = (
        "Табличное представление входного набора графов "
        f"для алгоритма {a}"
    )

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    property_titles = {
        "name": "Название",
        "k": (
            "Количество экземпляров компонента узла связи (k)"
        ),
        "m": (
            "Количество экземпляров компонента узла связи с учётом их резервирования (m)"
        ),
        "to": (
            "Среднее время наработки на отказ экземпляра компонента узла связи, часов (to)"
        ),
        "tb": (
            "Среднее время восстановления работоспособности экземпляра компонента узла связи, часов (tb)"
        ),
    }

    property_order = [
        "name",
        "k",
        "m",
        "to",
        "tb",
    ]

    excluded_properties = { "p", "P", }

    def format_value(
        value: Any,
    ) -> str:
        if value is None:
            return ""

        if isinstance(
            value,
            (dict, list, tuple, set),
        ):
            return json.dumps(
                value,
                ensure_ascii=False,
                default=str,
            )

        return str(value)

    def format_reliability(
        value: Any,
    ) -> str:
        if value in (None, ""):
            return "?"

        try:
            reliability = float(value)

            # В программе вероятность хранится в диапазоне от 0 до 10 000 000.
            if reliability > 1:
                reliability /= 10_000_000

            return f"{reliability:.6f}"

        except (TypeError, ValueError):
            return str(value)

    def make_cell(
        value: Any,
        tag: str = "td",
    ) -> str:
        return (
            f"<{tag}>"
            f"{escape(format_value(value))}"
            f"</{tag}>"
        )

    def make_header(
        columns: list[tuple[str, str]],
    ) -> str:
        return (
            "<tr>"
            + "".join(
                make_cell(
                    column_title,
                    tag="th",
                )
                for _, column_title in columns
            )
            + "</tr>"
        )

    def get_property_names(
        attributes: list[dict[str, Any]],
    ) -> list[str]:
        names = {
            str(name)
            for attrs in attributes
            for name in attrs
            if str(name) not in excluded_properties
        }

        ordered_names = [
            name
            for name in property_order
            if name in names
        ]

        ordered_names.extend(
            sorted( names - set(ordered_names) )
        )

        return ordered_names

    def get_property_title(
        name: str,
    ) -> str:
        return property_titles.get(
            name,
            f"Свойство {name}",
        )

    def get_ordered_nodes(
        graph: nx.Graph,
    ) -> list[Any]:
        nodes = list(graph.nodes)
        root = graph.graph.get("root")

        if root in nodes:
            nodes.remove(root)
            nodes.insert(0, root)

        return nodes

    def get_node_numbers(
        graph: nx.Graph,
    ) -> dict[Any, int]:
        return {
            node: number
            for number, node in enumerate(
                get_ordered_nodes(graph),
                start=1,
            )
        }

    def get_ordered_edges(
        graph: nx.Graph,
        node_numbers: dict[Any, int],
    ) -> list[tuple[Any, Any, dict[str, Any]]]:
        ordered_edges = []

        for first_node, second_node, attrs in graph.edges(
            data=True
        ):
            if (
                node_numbers[first_node]
                <= node_numbers[second_node]
            ):
                node_1 = first_node
                node_2 = second_node
            else:
                node_1 = second_node
                node_2 = first_node

            ordered_edges.append(
                ( node_1, node_2, attrs, )
            )

        ordered_edges.sort(
            key=lambda edge: ( node_numbers[edge[0]], node_numbers[edge[1]], )
        )

        return ordered_edges

    def make_nodes_table(
        graph: nx.Graph,
    ) -> str:
        node_numbers = get_node_numbers(graph)

        node_items = [
            ( node, graph.nodes[node], )
            for node in get_ordered_nodes(graph)
        ]

        property_names = get_property_names(
            [ attrs for _, attrs in node_items ]
        )

        columns = [
            ( "node_number", "№ узла", ),
            ( "node_name", "Название узла", ),
        ]

        columns.extend(
            ( name, get_property_title(name), )
            for name in property_names
        )

        rows = []

        for node, attrs in node_items:
            values = {
                "node_number": node_numbers[node],
                "node_name": node,
                **attrs,
            }

            rows.append(
                "<tr>"
                + "".join(
                    make_cell(
                        values.get(key)
                    )
                    for key, _ in columns
                )
                + "</tr>"
            )

        if not rows:
            rows.append(
                (
                    f'<tr><td colspan="{len(columns)}">'
                    "Узлы отсутствуют"
                    "</td></tr>"
                )
            )

        return f"""
        <div class="table-wrapper">
            <table>
                <thead>
                    {make_header(columns)}
                </thead>
                <tbody>
                    {"".join(rows)}
                </tbody>
            </table>
        </div>
        """

    def make_subgraph_edges_table(
        graph: nx.Graph,
    ) -> str:
        node_numbers = get_node_numbers(graph)

        edge_items = get_ordered_edges( graph, node_numbers, )

        property_names = get_property_names(
            [ attrs for _, _, attrs in edge_items ]
        )

        columns = [
            ( "edge_number", "№ ребра", ),
            ( "first_node_number", "№ первого узла", ),
            ( "first_node_name", "Первый узел", ),
            ( "second_node_number", "№ второго узла", ),
            ( "second_node_name", "Второй узел", ),
        ]

        columns.extend(
            ( name, get_property_title(name), )
            for name in property_names
        )

        rows = []

        for edge_number, (
            first_node,
            second_node,
            attrs,
        ) in enumerate(
            edge_items,
            start=1,
        ):
            values = {
                "edge_number": edge_number,
                "first_node_number": ( node_numbers[first_node] ),
                "first_node_name": first_node,
                "second_node_number": ( node_numbers[second_node] ),
                "second_node_name": second_node,
                **attrs,
            }

            rows.append(
                "<tr>"
                + "".join(
                    make_cell(
                        values.get(key)
                    )
                    for key, _ in columns
                )
                + "</tr>"
            )

        if not rows:
            rows.append(
                (
                    f'<tr><td colspan="{len(columns)}">'
                    "Рёбра отсутствуют"
                    "</td></tr>"
                )
            )

        return f"""
        <div class="table-wrapper">
            <table>
                <thead>
                    {make_header(columns)}
                </thead>
                <tbody>
                    {"".join(rows)}
                </tbody>
            </table>
        </div>
        """

    def is_us_node( node: Any, ) -> bool:
        node_name = str(node)

        return (
            node_name.startswith("УС")
            and "_" not in node_name
        )

    # Определяем узлы основного графа.
    if subgraphs is not None:
        main_nodes = [
            node
            for node in G.nodes
            if node in subgraphs
        ]
    else:
        main_nodes = [
            node
            for node in G.nodes
            if is_us_node(node)
        ]

        # Дополнительно учитываем концы рёбер ЛС.
        for first_node, second_node, attrs in G.edges(
            data=True
        ):
            edge_name = str(attrs.get("name", ""))

            if edge_name.startswith("ЛС"):
                if first_node not in main_nodes:
                    main_nodes.append(first_node)

                if second_node not in main_nodes:
                    main_nodes.append(second_node)

        for graph_parameter in (
            "start",
            "end",
            "root",
        ):
            node = G.graph.get(graph_parameter)

            if (
                node in G
                and node not in main_nodes
                and is_us_node(node)
            ):
                main_nodes.append(node)

    main_nodes_set = set(main_nodes)

    # Рёбра между двумя УС являются рёбрами основного графа.
    main_edge_items = [
        ( first_node, second_node, attrs, )
        for first_node, second_node, attrs
        in G.edges(data=True)
        if (
            first_node in main_nodes_set
            and second_node in main_nodes_set
        )
    ]

    # Если подграфы не переданы отдельно, выделяем их из объединённого графа.
    if subgraphs is None:
        separated_graph = G.copy()

        separated_graph.remove_edges_from(
            [
                ( first_node, second_node, )
                for first_node, second_node, _
                in main_edge_items
            ]
        )

        found_subgraphs: dict[str, nx.Graph] = {}

        for us in main_nodes:
            if us not in separated_graph:
                continue

            component_nodes = (
                nx.node_connected_component( separated_graph, us, )
            )

            subgraph = separated_graph.subgraph( component_nodes ).copy()

            subgraph.graph["root"] = us
            subgraph.graph["us"] = us

            found_subgraphs[str(us)] = subgraph

        subgraphs = found_subgraphs

    def get_us_reliability(
        us: Any,
        subgraph: nx.Graph,
    ) -> str:
        root = subgraph.graph.get( "root", us, )

        reliability = None

        # Сначала ищем P или p в корневом узле подчинённого графа.
        if root in subgraph:
            root_attrs = subgraph.nodes[root]

            reliability = root_attrs.get("P")

            if reliability in (None, ""):
                reliability = root_attrs.get("p")

        # Затем ищем P или p в соответствующем узле основного графа.
        if (
            reliability in (None, "")
            and us in G
        ):
            main_attrs = G.nodes[us]

            reliability = main_attrs.get("P")

            if reliability in (None, ""):
                reliability = main_attrs.get("p")

        return format_reliability(reliability)

    # Формируем секции подчинённых графов.
    subgraph_sections = []

    for subgraph_name, subgraph in subgraphs.items():
        root = subgraph.graph.get(
            "root",
            subgraph_name,
        )

        us = (
            subgraph.graph.get("us")
            or root
            or subgraph_name
        )

        reliability = get_us_reliability( us, subgraph, )

        subgraph_sections.append(
            f"""
            <section>
                <h2>
                    Подчинённый граф
                    {escape(str(subgraph_name))}
                </h2>

                <p class="reliability">
                    Надежность {escape(str(us))} P:
                    <strong>{escape(reliability)}</strong>
                </p>

                <h3>Таблица узлов</h3>
                {make_nodes_table(subgraph)}

                <h3>Таблица рёбер</h3>
                {make_subgraph_edges_table(subgraph)}
            </section>
            """
        )

    # Таблица привязок подчинённых графов.
    main_node_numbers = {
        node: number
        for number, node in enumerate(
            main_nodes,
            start=1,
        )
    }

    binding_columns = [
        ( "binding_number", "№ привязки", ),
        ( "subgraph_name", "Подчинённый граф", ),
        ( "subgraph_root_number", "№ корневого узла в подчинённом графе", ),
        ( "subgraph_root_name", "Корневой узел подчинённого графа", ),
        ( "main_node_number", "№ узла в основном графе", ),
        ( "main_node_name", "Узел основного графа", ),
    ]

    binding_rows = []

    for binding_number, (
        subgraph_name,
        subgraph,
    ) in enumerate(
        subgraphs.items(),
        start=1,
    ):
        root = subgraph.graph.get( "root", subgraph_name, )

        subgraph_node_numbers = get_node_numbers( subgraph )

        main_node = ( subgraph.graph.get("us") or root or subgraph_name )

        values = {
            "binding_number": binding_number,
            "subgraph_name": subgraph_name,
            "subgraph_root_number": ( subgraph_node_numbers.get(root) ),
            "subgraph_root_name": root,
            "main_node_number": ( main_node_numbers.get(main_node) ),
            "main_node_name": main_node,
        }

        binding_rows.append(
            "<tr>"
            + "".join(
                make_cell( values.get(key) )
                for key, _ in binding_columns
            )
            + "</tr>"
        )

    if not binding_rows:
        binding_rows.append(
            (
                f'<tr><td colspan="{len(binding_columns)}">'
                "Привязки отсутствуют"
                "</td></tr>"
            )
        )

    bindings_table = f"""
    <div class="table-wrapper">
        <table>
            <thead>
                {make_header(binding_columns)}
            </thead>
            <tbody>
                {"".join(binding_rows)}
            </tbody>
        </table>
    </div>
    """

    # Таблица рёбер основного графа.
    main_edge_columns = [
        ( "edge_number", "№ ребра", ),
        ( "edge_name", "Название ребра", ),
        ( "first_us", "УС первый", ),
        ( "second_us", "УС второй", ),
        ( "reliability", "Надёжность", ),
    ]

    main_edge_items.sort(
        key=lambda edge: (
            min(
                main_node_numbers.get( edge[0], float("inf"), ),
                main_node_numbers.get( edge[1], float("inf"), ),
            ),
            max(
                main_node_numbers.get( edge[0], float("inf"), ),
                main_node_numbers.get( edge[1], float("inf"), ),
            ),
        )
    )

    main_edge_rows = []

    for edge_number, ( first_node,second_node,attrs,
    ) in enumerate(main_edge_items,start=1,):
        if (
            main_node_numbers.get( first_node, float("inf"), )
            > main_node_numbers.get( second_node, float("inf"), )
        ):
            first_node, second_node = ( second_node, first_node, )

        edge_name = attrs.get("name")
        reliability = attrs.get("p")

        values = {
            "edge_number": edge_number,
            "edge_name": (
                edge_name
                if edge_name not in (None, "")
                else "?"
            ),
            "first_us": first_node,
            "second_us": second_node,
            "reliability": format_reliability(reliability),
        }

        main_edge_rows.append(
            "<tr>"
            + "".join(
                make_cell(values.get(key))
                for key, _ in main_edge_columns
            )
            + "</tr>"
        )

    if not main_edge_rows:
        main_edge_rows.append(
            (
                f'<tr><td colspan="{len(main_edge_columns)}">'
                "Рёбра основного графа отсутствуют"
                "</td></tr>"
            )
        )

    main_edges_table = f"""
    <div class="table-wrapper">
        <table>
            <thead>
                {make_header(main_edge_columns)}
            </thead>
            <tbody>
                {"".join(main_edge_rows)}
            </tbody>
        </table>
    </div>
    """

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">

    <title>{escape(title)}</title>

    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 30px;
            background: #ffffff;
            color: #222222;
        }}

        h1 {{
            margin-bottom: 24px;
            font-size: 22px;
        }}

        h2 {{
            margin-top: 36px;
            margin-bottom: 12px;
            font-size: 18px;
        }}

        h3 {{
            margin-top: 22px;
            margin-bottom: 10px;
            font-size: 16px;
        }}

        section {{
            margin-bottom: 42px;
        }}

        .reliability {{
            margin: 12px 0 20px;
            font-size: 16px;
        }}

        .table-wrapper {{
            overflow-x: auto;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
        }}

        th,
        td {{
            padding: 8px 10px;
            border: 1px solid #999999;
            text-align: center;
        }}

        th {{
            background: #eeeeee;
            font-weight: bold;
        }}
    </style>
</head>

<body>
    <h1>{escape(title)}</h1>

    {"".join(subgraph_sections)}

    <section>
        <h2>
            Таблица привязок подчинённых графов
            к узлам основного графа
        </h2>
        {bindings_table}
    </section>

    <section>
        <h2>Основной граф</h2>
        <h3>Таблица рёбер основного графа</h3>
        {main_edges_table}
    </section>
</body>
</html>
"""

    output_path.write_text(
        html,
        encoding="utf-8",
    )

    total_nodes = sum(
        graph.number_of_nodes()
        for graph in subgraphs.values()
    )

    total_edges = (
        len(main_edge_items)
        + sum(
            graph.number_of_edges()
            for graph in subgraphs.values()
        )
    )

    logger.info(
        "Табличное представление входного "
        "набора графов сохранено: "
        "file=%s, subgraphs=%d, nodes=%d, edges=%d",
        output_path.resolve(),
        len(subgraphs),
        total_nodes,
        total_edges,
    )

    return output_path


def save_output_graph_table_html(
    G: nx.Graph,
    file_name: str = "out_data.html",
    output_dir: str | Path = ".",
    title: str = (
        "Таблица характеристик надежности "
        "одно-маршрутного направления связи"
    ),
) -> Path:
    """
    Сохраняет таблицу характеристик надёжности
    одно-маршрутного направления связи.

    Таблица содержит:
    - узлы связи основного графа;
    - линии связи основного графа;
    - надёжность каждого элемента;
    - статус значения надёжности;
    - итоговую надёжность направления связи.
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True, )

    output_path = output_dir / file_name

    def format_reliability(
        value: Any,
    ) -> str:
        if value in (None, ""):
            return "?"

        try:
            reliability = float(value)

            # В программе надёжность хранится в диапазоне от 0 до 10 000 000.
            if reliability > 1:
                reliability /= 10_000_000

            return f"{reliability:.6f}"

        except (TypeError, ValueError):
            return str(value)

    def make_cell(
        value: Any,
        tag: str = "td",
        attributes: str = "",
    ) -> str:
        attributes_html = (
            f" {attributes}"
            if attributes
            else ""
        )

        return (
            f"<{tag}{attributes_html}>"
            f"{escape(str(value))}"
            f"</{tag}>"
        )

    def is_us_node(
        node: Any,
        attrs: dict[str, Any],
    ) -> bool:
        node_name = str(node)

        return (
            "p" in attrs
            or ( node_name.startswith("УС") and "_" not in node_name )
        )

    # Определяем узлы связи основного графа.
    main_nodes = [
        node
        for node, attrs in G.nodes(data=True)
        if is_us_node(node, attrs)
    ]

    # Дополнительно учитываем концы линий связи.
    for first_node, second_node, attrs in G.edges( data=True ):
        edge_name = str(
            attrs.get("name", "")
        )

        if edge_name.startswith("ЛС"):
            if first_node not in main_nodes:
                main_nodes.append(first_node)

            if second_node not in main_nodes:
                main_nodes.append(second_node)

    # Начальный и конечный узлы также относятся
    # к основному графу.
    for graph_parameter in (
        "start",
        "end",
        "root",
    ):
        node = G.graph.get(graph_parameter)

        if (node in G and node not in main_nodes ):
            main_nodes.append(node)

    main_nodes_set = set(main_nodes)

    # Создаём основной граф только из УС и ЛС.
    main_graph = nx.Graph()

    for node in main_nodes:
        main_graph.add_node( node, **G.nodes[node], )

    for first_node, second_node, attrs in G.edges(
        data=True
    ):
        if (
            first_node in main_nodes_set
            and second_node in main_nodes_set
        ):
            main_graph.add_edge( first_node, second_node, **attrs, )

    # Определяем порядок элементов вдоль одно-маршрутного направления связи.
    route_nodes = []

    if main_graph.number_of_nodes() == 1:
        route_nodes = list(main_graph.nodes)

    elif main_graph.number_of_nodes() > 1:
        start_node = G.graph.get("start")
        end_node = G.graph.get("end")

        if start_node not in main_graph:
            end_nodes = [
                node
                for node in main_graph.nodes
                if main_graph.degree[node] == 1
            ]

            start_node = (
                end_nodes[0]
                if end_nodes
                else next(iter(main_graph.nodes))
            )

        if end_node not in main_graph:
            end_nodes = [
                node
                for node in main_graph.nodes
                if (
                    main_graph.degree[node] == 1
                    and node != start_node
                )
            ]

            end_node = (
                end_nodes[-1]
                if end_nodes
                else None
            )

        if (
            end_node is not None
            and nx.has_path( main_graph, start_node, end_node, )
        ):
            route_nodes = nx.shortest_path(
                main_graph,
                source=start_node,
                target=end_node,
            )
        else:
            route_nodes = list(main_graph.nodes)

    rows_html = []
    element_number = 1

    # Узлы и линии выводятся в порядке прохождения маршрута:
    # УС1, УС1 – УС2, УС2, УС2 – УС3, УС3.
    for node_index, node in enumerate(
        route_nodes
    ):
        node_reliability = G.nodes[node].get("p")

        rows_html.append(
            "<tr>"
            + make_cell(element_number)
            + make_cell(node)
            + make_cell(
                format_reliability(node_reliability)
            )
            + make_cell("рассчитано")
            + "</tr>"
        )

        element_number += 1

        if node_index >= len(route_nodes) - 1:
            continue

        next_node = route_nodes[node_index + 1]

        edge_attrs = G.get_edge_data( node, next_node, default={}, )

        edge_reliability = edge_attrs.get("p")

        edge_title = ( f"{node} – {next_node}" )

        rows_html.append(
            "<tr>"
            + make_cell(element_number)
            + make_cell(edge_title)
            + make_cell(format_reliability(edge_reliability))
            + make_cell("задано")
            + "</tr>"
        )

        element_number += 1

    if not rows_html:
        rows_html.append(
            """
            <tr>
                <td colspan="4">
                    Элементы одно-маршрутного направления
                    связи отсутствуют
                </td>
            </tr>
            """
        )

    total_reliability = format_reliability( G.graph.get("P") )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">

    <title>{escape(title)}</title>

    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 30px;
            background: #ffffff;
            color: #222222;
        }}

        h1 {{
            margin-bottom: 14px;
            font-size: 22px;
            text-align: center;
        }}

        .description {{
            margin-bottom: 22px;
            font-size: 16px;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            font-size: 14px;
        }}

        th,
        td {{
            padding: 9px 10px;
            border: 1px solid #777777;
            text-align: center;
            vertical-align: middle;
        }}

        th {{
            background: #dddddd;
            font-weight: normal;
        }}

        .number-column {{
            width: 8%;
        }}

        .element-column {{
            width: 40%;
        }}

        .value-column {{
            width: 25%;
        }}

        .status-column {{
            width: 27%;
        }}

        .result-row td {{
            background: #eeeeee;
            font-weight: bold;
        }}

        .result-row .result-value {{
            background: #ffffff;
        }}

        sup {{
            font-size: 70%;
        }}
    </style>
</head>

<body>
    <h1>{escape(title)}</h1>

    <p class="description">
        <i>p</i><sup>ОмНС</sup> —
        вероятность безотказной работы (надёжность)
        одно-маршрутного направления связи.
    </p>

    <table>
        <thead>
            <tr>
                <th
                    rowspan="2"
                    class="number-column"
                >
                    № п/п
                </th>

                <th
                    rowspan="2"
                    class="element-column"
                >
                    Элемент одно-маршрутного направления связи
                    <br>
                    (узел связи / линия связи)
                </th>

                <th colspan="2">
                    Надёжность элемента одно-маршрутного
                    направления связи (<i>p</i>)
                </th>
            </tr>

            <tr>
                <th class="value-column">
                    Значение
                </th>

                <th class="status-column">
                    Статус значения
                    <br>
                    (рассчитано / задано)
                </th>
            </tr>
        </thead>

        <tbody>
            {"".join(rows_html)}

            <tr class="result-row">
                <td colspan="3">
                    Надёжность одно-маршрутного
                    направления связи
                    (<i>p</i><sup>ОмНС</sup>)
                </td>

                <td class="result-value">
                    {escape(total_reliability)}
                </td>
            </tr>
        </tbody>
    </table>
</body>
</html>
"""

    output_path.write_text( html, encoding="utf-8", )

    logger.info(
        "Таблица характеристик надёжности "
        "одно-маршрутного направления связи сохранена: "
        "file=%s, nodes=%d, lines=%d, reliability=%s",
        output_path.resolve(),
        main_graph.number_of_nodes(),
        main_graph.number_of_edges(),
        total_reliability,
    )

    return output_path


def draw_graph(
    G,
    file_name="tree.png",
    node_size=600,
    font_size=8,
    dpi=150,
    attr=None,
    attr_font_size=None,
    node_color="#1975CB",
    root_color="#CB3B19",
    attr_color="#565656",
    show_window=None,
    subgraph_root_color="#4CAF50",
    edge_color="#999999",
    main_edge_color="#2E7D32",
    edge_width=1.0,
    main_edge_width=2.5,
):
    """
    Рисует граф NetworkX и сохраняет его в PNG.

    Корни подчинённых графов, являющиеся узлами основного
    графа, выделяются зелёным цветом. Рёбра основного графа
    выделяются отдельным цветом и увеличенной толщиной.

    Значения вероятностей в графе хранятся как целые числа
    от 0 до 10_000_000. При отображении они преобразуются
    в диапазон от 0 до 1.
    """
    probability_scale = 10_000_000

    n = G.number_of_nodes()

    if n == 0:
        raise ValueError("Нельзя нарисовать пустой граф.")

    if n == 1:
        node = next(iter(G.nodes))
        pos = {
            node: (0.0, 0.0),
        }
    else:
        pos = nx.spring_layout(
            G,
            k=3 / math.sqrt(n),
            iterations=200,
            seed=42,
        )

        # Диаметр узла в дюймах.
        node_d_in = (
            2 * math.sqrt(node_size / math.pi) / 72
        )

        min_dist = min(
            math.dist(pos[u], pos[v])
            for u, v in combinations(pos, 2)
        )

        if min_dist > 0:
            scale = (
                node_d_in * 1.5
            ) / min_dist

            pos = {
                node: (
                    x * scale,
                    y * scale,
                )
                for node, (x, y) in pos.items()
            }

    xs, ys = zip(*pos.values())

    width = max(
        max(xs) - min(xs) + 1.5,
        3.0,
    )
    height = max(
        max(ys) - min(ys) + 1.5,
        3.0,
    )

    root = G.graph.get("root")

    main_edges = []

    for u, v, data in G.edges(data=True):
        edge_name = data.get("name")

        if (
            "p" in data
            or (
                isinstance(edge_name, str)
                and edge_name.startswith("ЛС")
            )
        ):
            main_edges.append((u, v))

    main_edge_set = {
        frozenset((u, v))
        for u, v in main_edges
    }

    main_nodes = {
        node
        for node, data in G.nodes(data=True)
        if "p" in data
    }

    for u, v in main_edges:
        main_nodes.add(u)
        main_nodes.add(v)

    for graph_parameter in ("start", "end"):
        node = G.graph.get(graph_parameter)

        if node in G.nodes:
            main_nodes.add(node)

    colors = [
        (
            subgraph_root_color
            if node in main_nodes
            else root_color
            if node == root
            else node_color
        )
        for node in G.nodes
    ]

    edge_colors = []
    edge_widths = []

    for u, v in G.edges:
        if frozenset((u, v)) in main_edge_set:
            edge_colors.append(main_edge_color)
            edge_widths.append(main_edge_width)
        else:
            edge_colors.append(edge_color)
            edge_widths.append(edge_width)

    fig, ax = plt.subplots(
        figsize=(width, height),
    )

    nx.draw(
        G,
        pos,
        ax=ax,
        node_size=node_size,
        font_size=font_size,
        with_labels=True,
        node_color=colors,
        edge_color=edge_colors,
        width=edge_widths,
        edgecolors="black",
        linewidths=0.8,
    )

    if attr is not None:
        node_d_in = (
            2 * math.sqrt(node_size / math.pi) / 72
        )
        offset = node_d_in * 0.37

        for node, (x, y) in pos.items():
            node_data = G.nodes[node]

            if node == root:
                param_name = "P"
                param_value = node_data.get("P")
            else:
                param_name = attr
                param_value = node_data.get(attr)

            if param_value is None or param_value == "":
                continue

            # Преобразование выполняется только для отображения.
            displayed_value = (
                param_value / probability_scale
            )

            ax.text(
                x - offset,
                y - offset,
                f"{param_name}: {displayed_value:.7f}",
                fontsize=(
                    attr_font_size
                    or max(font_size - 2, 5)
                ),
                color=attr_color,
                ha="right",
                va="top",
            )

    output_path = Path(file_name)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fig.savefig(
        output_path,
        dpi=dpi,
        bbox_inches="tight",
    )

    if show_window is not None:
        plt.show()

    plt.close(fig)

    logger.info(
        "Статическое изображение графа сохранено: "
        "file=%s, nodes=%d, edges=%d, "
        "main_nodes=%d, main_edges=%d",
        output_path.resolve(),
        G.number_of_nodes(),
        G.number_of_edges(),
        len(main_nodes),
        len(main_edges),
    )

    return output_path


def draw_graph_interactive( G, file_name="graph.html", node_size=25, font_size=14,
                            attr=None, node_color="#6FA7DC", root_color="#CB3B19",
                            edge_color="#999999", show_window=None, subgraph_root_color="#4CAF50",
                            main_edge_color="#2E7D32", edge_width=1.0, main_edge_width=4.0, ):
    """
    Создаёт интерактивное HTML-представление графа.

    Размер узлов фиксирован. Дополнительная характеристика
    отображается второй строкой внутри узла.

    Корни подчинённых графов выделяются зелёным цветом.
    Рёбра основного графа выделяются отдельным цветом
    и увеличенной толщиной. При наведении на ребро
    основного графа отображаются его параметры.

    attr:
        Функция вида attr(node, data), возвращающая готовую
        строку подписи или None.
    """
    output_path = Path(file_name)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    root = G.graph.get("root")

    main_edges = []

    for u, v, data in G.edges(data=True):
        edge_name = data.get("name")

        if (
            "p" in data
            or (
                isinstance(edge_name, str)
                and edge_name.startswith("ЛС")
            )
        ):
            main_edges.append((u, v))

    main_edge_set = {
        frozenset((u, v))
        for u, v in main_edges
    }

    main_nodes = {
        node
        for node, data in G.nodes(data=True)
        if "p" in data
    }

    for u, v in main_edges:
        main_nodes.add(u)
        main_nodes.add(v)

    for graph_parameter in ("start", "end"):
        node = G.graph.get(graph_parameter)

        if node in G.nodes:
            main_nodes.add(node)

    net = Network( height="800px", width="100%", directed=G.is_directed(), 
                  cdn_resources="in_line")
    net.set_options(
        json.dumps({"physics": {"barnesHut": {"springLength": ( 100 + node_size * 3 ), "avoidOverlap": 1,}}})
    )

    for node, data in G.nodes(data=True):
        label = str(node)
        attr_value = attr(node, data) if attr else None
        if attr_value not in ("", None):
            label += f"\n{attr_value}"
        color = (
            subgraph_root_color
            if node in main_nodes
            else root_color
            if node == root
            else node_color
        )
        params = _get_node_params( node, data, )
        net.add_node( node, label=label, title=params, shape="circle", size=node_size, 
                    color=color, font={ "size": font_size, "align": "center", },)

    for u, v, data in G.edges(data=True):
        is_main_edge = (frozenset((u, v)) in main_edge_set)

        if is_main_edge:
            params = _get_edge_params( u, v, data, )

            title = "\n".join(
                str(param).strip()
                for param in params
            )

            net.add_edge(
                u,
                v,
                color=main_edge_color,
                width=main_edge_width,
                title=title,
            )
        else:
            net.add_edge(
                u,
                v,
                color=edge_color,
                width=edge_width,
            )

    html = net.generate_html()

    output_path.write_text(
        html,
        encoding="utf-8",
    )

    html_path = output_path.resolve()
    browser_opened = bool(show_window)

    if browser_opened:
        webbrowser.open_new_tab(
            html_path.as_uri()
        )

    logger.info(
        "Интерактивное представление графа сохранено: "
        "file=%s, nodes=%d, edges=%d, "
        "main_nodes=%d, main_edges=%d, browser_opened=%s",
        html_path,
        G.number_of_nodes(),
        G.number_of_edges(),
        len(main_nodes),
        len(main_edges),
        browser_opened,
    )

    return output_path


def save_report_html(
    status: str,
    output_dir: str | Path = ".",
    file_name: str = "calc_report.html",
    error_code: str | int | None = None,
    error_message: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    elapsed_seconds: float | None = None,
    graph: nx.Graph | None = None,
) -> Path:
    """
    Сохраняет HTML-отчёт о выполнении расчёта.

    Отчёт содержит:
    - статус выполнения расчёта;
    - код и описание ошибки;
    - время начала и окончания расчёта;
    - продолжительность расчёта;
    - характеристики основного и подчинённых графов;
    - количество сгенерированных ошибок свойств
      узлов и рёбер.
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    normalized_status = str(status).upper()

    if normalized_status == "SUCCESS":
        status_text = "Успешно"
        status_class = "status-success"

        formatted_error_code = (
            str(error_code)
            if error_code is not None
            else "—"
        )

        formatted_error_message = (
            str(error_message)
            if error_message
            else "Ошибки отсутствуют"
        )

        error_value_class = ""

    else:
        status_text = "Ошибка выполнения"
        status_class = "status-error"

        formatted_error_code = (
            str(error_code)
            if error_code is not None
            else "Не определён"
        )

        formatted_error_message = (
            str(error_message)
            if error_message
            else "Описание ошибки отсутствует"
        )

        error_value_class = "error-text"

    def format_datetime(
        value: datetime | None,
    ) -> str:
        if value is None:
            return "Не определено"

        return value.strftime("%d.%m.%Y %H:%M:%S.%f")[:-3]

    def format_duration(
        value: float | None,
    ) -> str:
        if value is None:
            return "Не определено"

        total_milliseconds = round(max(value, 0) * 1000)

        hours = total_milliseconds // 3_600_000

        remaining_milliseconds = total_milliseconds % 3_600_000

        minutes = remaining_milliseconds // 60_000

        remaining_milliseconds %= 60_000

        seconds = remaining_milliseconds // 1000

        milliseconds = remaining_milliseconds % 1000

        return (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}."
            f"{milliseconds:03d}"
        )

    def is_us_node(
        node: Any,
        attrs: dict[str, Any],
    ) -> bool:
        node_name = str(node)

        return (
            "p" in attrs
            or (node_name.startswith("УС") and "_" not in node_name )
        )

    def is_valid_probability(
        value: Any,
        allow_none: bool = False,
    ) -> bool:
        if value is None:
            return allow_none

        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
        ):
            return False

        return 0 <= value <= 10_000_000

    main_nodes_count: int | str = "Не определено"
    main_edges_count: int | str = "Не определено"
    subgraphs_count: int | str = "Не определено"

    average_subgraph_nodes: str = "Не определено"
    min_subgraph_depth: int | str = "Не определено"
    max_subgraph_depth: int | str = "Не определено"

    node_value_errors: int | str = "Не определено"
    node_property_errors: int | str = "Не определено"
    edge_value_errors: int | str = "Не определено"
    edge_property_errors: int | str = "Не определено"

    if graph is not None:
        # Определяем узлы основного графа.
        main_nodes = [
            node
            for node, attrs in graph.nodes(data=True)
            if is_us_node(node, attrs)
        ]

        # Учитываем концы рёбер ЛС.
        for first_node, second_node, attrs in graph.edges(
            data=True
        ):
            edge_name = str(attrs.get("name", ""))

            if edge_name.startswith("ЛС"):
                if first_node not in main_nodes:
                    main_nodes.append(first_node)

                if second_node not in main_nodes:
                    main_nodes.append(second_node)

        # Учитываем начальный, конечный и корневой узлы.
        for graph_parameter in (
            "start",
            "end",
            "root",
        ):
            node = graph.graph.get( graph_parameter )

            if (
                node in graph
                and node not in main_nodes
            ):
                main_nodes.append(node)

        main_nodes_set = set(main_nodes)

        # Рёбра между двумя УС являются рёбрами основного графа.
        main_edges = [
            ( first_node, second_node, attrs, )
            for first_node, second_node, attrs
            in graph.edges(data=True)
            if (
                first_node in main_nodes_set
                and second_node in main_nodes_set
            )
        ]

        main_nodes_count = len(main_nodes)
        main_edges_count = len(main_edges)

        # Удаляем рёбра основного графа, чтобы выделить подчинённые графы.
        separated_graph = graph.copy()

        separated_graph.remove_edges_from(
            [
                ( first_node, second_node, )
                for first_node, second_node, _
                in main_edges
            ]
        )

        subgraph_node_sets = []
        subgraph_depths = []
        processed_nodes = set()

        for us in main_nodes:
            if us not in separated_graph:
                continue

            component_nodes = set(
                nx.node_connected_component( separated_graph, us, )
            )

            if component_nodes & processed_nodes:
                continue

            processed_nodes.update( component_nodes )

            subgraph_node_sets.append( component_nodes )

            path_lengths = dict(
                nx.single_source_shortest_path_length(
                    separated_graph.subgraph( component_nodes ), us,
                )
            )

            subgraph_depths.append(
                max(
                    path_lengths.values(),
                    default=0,
                )
            )

        subgraphs_count = len(
            subgraph_node_sets
        )

        if subgraph_node_sets:
            average_nodes = (
                sum( len(nodes) for nodes in subgraph_node_sets ) / len(subgraph_node_sets)
            )

            average_subgraph_nodes = ( f"{average_nodes:.2f}" )

            min_subgraph_depth = min( subgraph_depths )

            max_subgraph_depth = max( subgraph_depths )

        else:
            average_subgraph_nodes = "0.00"
            min_subgraph_depth = 0
            max_subgraph_depth = 0

        node_value_errors = 0
        node_property_errors = 0
        edge_value_errors = 0
        edge_property_errors = 0

        # Проверяем состав и значения свойств УС.
        for node in main_nodes:
            attrs = graph.nodes[node]

            if "p" not in attrs:
                node_property_errors += 1

            elif not is_valid_probability(
                attrs.get("p"),
                allow_none=True,
            ):
                node_value_errors += 1

        # Проверяем состав и значения свойств компонентов подчинённых графов.
        for node, attrs in graph.nodes(
            data=True
        ):
            if node in main_nodes_set:
                continue

            expected_properties = (
                "k",
                "m",
                "to",
                "tb",
            )

            for property_name in expected_properties:
                if property_name not in attrs:
                    node_property_errors += 1

            k = attrs.get("k")
            m = attrs.get("m")
            to = attrs.get("to")
            tb = attrs.get("tb")

            if "k" in attrs:
                if (
                    not isinstance(k, int)
                    or isinstance(k, bool)
                    or k != 1
                ):
                    node_value_errors += 1

            if "m" in attrs:
                if (
                    not isinstance(m, int)
                    or isinstance(m, bool)
                    or m < 1
                    or (
                        isinstance(k, int)
                        and not isinstance(k, bool)
                        and m < k
                    )
                ):
                    node_value_errors += 1

            if "to" in attrs:
                if (
                    not isinstance(to, (int, float))
                    or isinstance(to, bool)
                    or to <= 0
                ):
                    node_value_errors += 1

            if "tb" in attrs:
                if (
                    not isinstance(tb, (int, float))
                    or isinstance(tb, bool)
                    or tb < 0
                ):
                    node_value_errors += 1

        # Проверяем состав и значения свойств
        # рёбер основного графа.
        for _, _, attrs in main_edges:
            if "name" not in attrs:
                edge_property_errors += 1

            else:
                name = attrs.get("name")

                if ( not isinstance(name, str) or not name.strip() ):
                    edge_value_errors += 1

            if "p" not in attrs:
                edge_property_errors += 1

            elif not is_valid_probability(attrs.get("p"), allow_none=False, ):
                edge_value_errors += 1

    characteristics = [
        ("Узлов основного графа, шт.", main_nodes_count, ),
        ("Рёбер основного графа, шт.", main_edges_count, ),
        ("Подчинённых графов, шт.", subgraphs_count, ),
        ("Среднее арифметическое число узлов в подчинённом графе, шт.", average_subgraph_nodes, ),
        ("Минимальная глубина подчинённого графа, уровней, шт.", min_subgraph_depth, ),
        ("Максимальная глубина подчинённого графа, уровней, шт.", max_subgraph_depth, ),
        ("Сгенерированных ошибок значений свойств узлов, шт.", node_value_errors, ),
        ("Сгенерированных ошибок состава свойств узлов, шт.", node_property_errors, ),
        ("Сгенерированных ошибок значений свойств рёбер, шт.", edge_value_errors, ),
        ("Сгенерированных ошибок состава свойств рёбер, шт.", edge_property_errors, ),
    ]

    characteristics_rows = "".join(
        f"""
        <tr>
            <td>{escape(name)}</td>
            <td>{escape(str(value))}</td>
        </tr>
        """
        for name, value in characteristics
    )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">

    <title>
        Табличное представление отчёта
        о выполнении расчёта
    </title>

    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 30px;
            background: #ffffff;
            color: #222222;
        }}

        h1 {{
            margin-bottom: 25px;
            font-size: 24px;
        }}

        h2 {{
            margin-top: 30px;
            margin-bottom: 12px;
            font-size: 18px;
        }}

        table {{
            width: 100%;
            max-width: 1000px;
            border-collapse: collapse;
            font-size: 14px;
        }}

        th,
        td {{
            padding: 9px 12px;
            border: 1px solid #999999;
            text-align: left;
            vertical-align: top;
        }}

        th {{
            background: #eeeeee;
            font-weight: bold;
        }}

        td:first-child {{
            width: 68%;
            font-weight: bold;
        }}

        .status-success {{
            color: #167a2e;
            font-weight: bold;
        }}

        .status-error {{
            color: #b42318;
            font-weight: bold;
        }}

        .error-text {{
            color: #b42318;
            white-space: pre-wrap;
            word-break: break-word;
        }}
    </style>
</head>

<body>
    <h1>
        Табличное представление отчёта
        о выполнении расчёта
    </h1>

    <section>
        <h2>Статус выполнения расчёта</h2>

        <table>
            <thead>
                <tr>
                    <th>Характеристика</th>
                    <th>Значение</th>
                </tr>
            </thead>

            <tbody>
                <tr>
                    <td>Статус выполнения расчёта</td>

                    <td class="{status_class}">
                        {escape(status_text)}
                    </td>
                </tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>
            Сообщение об ошибке выполнения расчёта
        </h2>

        <table>
            <thead>
                <tr>
                    <th>Характеристика</th>
                    <th>Значение</th>
                </tr>
            </thead>

            <tbody>
                <tr>
                    <td>Код ошибки</td>

                    <td class="{error_value_class}">
                        {escape(formatted_error_code)}
                    </td>
                </tr>

                <tr>
                    <td>Текстовое описание ошибки</td>

                    <td class="{error_value_class}">
                        {escape(formatted_error_message)}
                    </td>
                </tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>Время расчёта</h2>

        <table>
            <thead>
                <tr>
                    <th>Характеристика</th>
                    <th>Значение</th>
                </tr>
            </thead>

            <tbody>
                <tr>
                    <td>Начало</td>
                    <td>
                        {escape(format_datetime(start_time))}
                    </td>
                </tr>

                <tr>
                    <td>Окончание</td>
                    <td>
                        {escape(format_datetime(end_time))}
                    </td>
                </tr>

                <tr>
                    <td>Затрачено, ЧЧ:ММ:СС.МС</td>
                    <td>
                        {escape(format_duration(elapsed_seconds))}
                    </td>
                </tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>
            Характеристики входного набора графов
        </h2>

        <table>
            <thead>
                <tr>
                    <th>Характеристика</th>
                    <th>Значение</th>
                </tr>
            </thead>

            <tbody>
                {characteristics_rows}
            </tbody>
        </table>
    </section>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8", )

    logger.info(
        "Отчёт о выполнении расчёта сохранён: "
        "file=%s, status=%s, main_nodes=%s, "
        "main_edges=%s, subgraphs=%s, elapsed=%s",
        output_path.resolve(),
        normalized_status,
        main_nodes_count,
        main_edges_count,
        subgraphs_count,
        format_duration(elapsed_seconds),
    )

    return output_path


def save_graph_json(
    G: nx.Graph,
    file_name: str = "in_graph.json",
    output_dir: str | Path = ".",
) -> Path:
    """
    Сохраняет граф NetworkX в JSON-файл.

    Параметры:
        G: сохраняемый граф NetworkX;
        file_name: имя JSON-файла;
        output_dir: каталог сохранения.

    Возвращает:
        Path — путь к созданному JSON-файлу.
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    # Преобразование графа в структуру,
    # подходящую для записи в JSON.
    graph_data = nx.node_link_data(G)

    with output_path.open(
        mode="w",
        encoding="utf-8",
    ) as file:
        json.dump(
            graph_data,
            file,
            ensure_ascii=False,
            indent=4,
        )

    logger.info(
        "Граф сохранён в формате JSON: "
        "file=%s, nodes=%d, edges=%d",
        output_path.resolve(),
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return output_path


def load_graph_json(
    file_path: str | Path,
) -> nx.Graph:
    """
    Загружает граф NetworkX из JSON-файла.

    Параметры:
        file_path: путь к JSON-файлу.

    Возвращает:
        nx.Graph — восстановленный граф NetworkX.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"JSON-файл графа не найден: "
            f"{file_path.resolve()}"
        )

    if not file_path.is_file():
        raise ValueError(
            f"Указанный путь не является файлом: "
            f"{file_path.resolve()}"
        )

    try:
        with file_path.open(
            mode="r",
            encoding="utf-8",
        ) as file:
            graph_data = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            "Не удалось прочитать граф: "
            f"файл содержит некорректный JSON. "
            f"Строка {error.lineno}, "
            f"столбец {error.colno}: "
            f"{error.msg}"
        ) from error

    except OSError as error:
        raise OSError(
            f"Не удалось открыть JSON-файл графа: {error}"
        ) from error

    if not isinstance(graph_data, dict):
        raise ValueError(
            "Некорректная структура JSON: "
            "корневой элемент должен быть объектом."
        )

    if "nodes" not in graph_data:
        raise ValueError(
            "Некорректная структура JSON: "
            "отсутствует список вершин 'nodes'."
        )

    if "edges" not in graph_data:
        raise ValueError(
            "Некорректная структура JSON: "
            "отсутствует список рёбер 'edges'"
        )

    try:
        if "edges" in graph_data:
            graph = nx.node_link_graph(
                graph_data,
                edges="edges",
            )

    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Не удалось создать граф NetworkX: "
            "JSON содержит неправильную структуру "
            f"данных графа. Причина: {error}"
        ) from error

    logger.info(
        "Граф загружен из JSON: "
        "file=%s, type=%s, nodes=%d, edges=%d, root=%s",
        file_path.resolve(),
        type(graph).__name__,
        graph.number_of_nodes(),
        graph.number_of_edges(),
        graph.graph.get("root"),
    )

    return graph


def save_input_data_pdf(
    G: nx.Graph,
    graph_image_path: str | Path | None = None,
    file_name: str = "in_data.pdf",
    output_dir: str | Path = ".",
    title: str = "Представление входных данных для расчёта",
    font_path: str | Path | None = None,
    bold_font_path: str | Path | None = None,
    subgraphs: dict[str, nx.Graph] | None = None,
) -> Path:
    """
    Сохраняет входные данные для расчёта в PDF.

    PDF содержит:
    - графическое представление входного набора графов;
    - отдельные таблицы узлов и рёбер каждого подчинённого графа;
    - надёжность каждого узла связи;
    - таблицу привязок подчинённых графов к узлам основного графа;
    - таблицу рёбер основного графа.

    Если subgraphs не переданы, подчинённые графы автоматически
    выделяются из объединённого графа G.
    """

    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import (
            Image,
            PageBreak,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
        from xml.sax.saxutils import escape as xml_escape

    except ImportError as error:
        raise ImportError(
            "Для создания PDF необходимо установить "
            "библиотеку reportlab: pip install reportlab"
        ) from error

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    if graph_image_path is None:
        graph_image_path = output_dir / "in_graph.png"
    else:
        graph_image_path = Path(graph_image_path)

    if not graph_image_path.is_file():
        raise FileNotFoundError(
            "Изображение входного графа не найдено: "
            f"{graph_image_path.resolve()}"
        )

    if (font_path is None) != (bold_font_path is None):
        raise ValueError(
            "Параметры font_path и bold_font_path "
            "должны задаваться вместе."
        )

    if font_path is None:
        font_candidates = [
            (
                Path("C:/Windows/Fonts/arial.ttf"),
                Path("C:/Windows/Fonts/arialbd.ttf"),
            ),
            (
                Path(
                    "/usr/share/fonts/truetype/"
                    "dejavu/DejaVuSans.ttf"
                ),
                Path(
                    "/usr/share/fonts/truetype/"
                    "dejavu/DejaVuSans-Bold.ttf"
                ),
            ),
            (
                Path(
                    "/usr/share/fonts/dejavu/"
                    "DejaVuSans.ttf"
                ),
                Path(
                    "/usr/share/fonts/dejavu/"
                    "DejaVuSans-Bold.ttf"
                ),
            ),
            (
                Path(
                    "/System/Library/Fonts/"
                    "Supplemental/Arial.ttf"
                ),
                Path(
                    "/System/Library/Fonts/"
                    "Supplemental/Arial Bold.ttf"
                ),
            ),
        ]

        for regular_candidate, bold_candidate in font_candidates:
            if (
                regular_candidate.is_file()
                and bold_candidate.is_file()
            ):
                font_path = regular_candidate
                bold_font_path = bold_candidate
                break

    if font_path is None or bold_font_path is None:
        raise FileNotFoundError(
            "Не найден шрифт с поддержкой кириллицы. "
            "Передайте пути к шрифтам через "
            "font_path и bold_font_path."
        )

    font_path = Path(font_path)
    bold_font_path = Path(bold_font_path)

    if not font_path.is_file():
        raise FileNotFoundError(
            f"Файл шрифта не найден: "
            f"{font_path.resolve()}"
        )

    if not bold_font_path.is_file():
        raise FileNotFoundError(
            f"Файл жирного шрифта не найден: "
            f"{bold_font_path.resolve()}"
        )

    regular_font_name = "InputDataRegular"
    bold_font_name = "InputDataBold"

    if (
        regular_font_name
        not in pdfmetrics.getRegisteredFontNames()
    ):
        pdfmetrics.registerFont(
            TTFont(
                regular_font_name,
                str(font_path),
            )
        )

    if (
        bold_font_name
        not in pdfmetrics.getRegisteredFontNames()
    ):
        pdfmetrics.registerFont(
            TTFont(
                bold_font_name,
                str(bold_font_path),
            )
        )

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
    )

    title_style = ParagraphStyle(
        name="InputDataTitle",
        fontName=bold_font_name,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )

    graph_heading_style = ParagraphStyle(
        name="InputDataGraphHeading",
        fontName=bold_font_name,
        fontSize=13,
        leading=16,
        alignment=TA_CENTER,
        spaceBefore=3 * mm,
        spaceAfter=4 * mm,
    )

    section_style = ParagraphStyle(
        name="InputDataSection",
        fontName=bold_font_name,
        fontSize=13,
        leading=16,
        spaceBefore=3 * mm,
        spaceAfter=4 * mm,
    )

    heading_style = ParagraphStyle(
        name="InputDataHeading",
        fontName=bold_font_name,
        fontSize=11,
        leading=14,
        spaceBefore=3 * mm,
        spaceAfter=3 * mm,
    )

    reliability_style = ParagraphStyle(
        name="InputDataReliability",
        fontName=bold_font_name,
        fontSize=11,
        leading=14,
        spaceAfter=5 * mm,
    )

    header_style = ParagraphStyle(
        name="InputDataTableHeader",
        fontName=bold_font_name,
        fontSize=6.5,
        leading=7.5,
        alignment=TA_CENTER,
    )

    cell_style = ParagraphStyle(
        name="InputDataTableCell",
        fontName=regular_font_name,
        fontSize=7.5,
        leading=9,
        alignment=TA_CENTER,
    )

    property_titles = {
        "name": "Название",
        "k": (
            "Количество экземпляров компонента "
            "узла связи (k)"
        ),
        "m": (
            "Количество экземпляров компонента узла связи "
            "с учётом их резервирования (m)"
        ),
        "to": (
            "Среднее время наработки на отказ экземпляра "
            "компонента узла связи, часов (to)"
        ),
        "tb": (
            "Среднее время восстановления работоспособности "
            "экземпляра компонента узла связи, часов (tb)"
        ),
    }

    property_order = [
        "name",
        "k",
        "m",
        "to",
        "tb",
    ]

    excluded_properties = {
        "p",
        "P",
    }

    def format_value(
        value: Any,
    ) -> str:
        if value is None:
            return ""

        if isinstance(
            value,
            (dict, list, tuple, set),
        ):
            return json.dumps(
                value,
                ensure_ascii=False,
                default=str,
            )

        if isinstance(value, float):
            return f"{value:.6g}"

        return str(value)

    def format_reliability(
        value: Any,
    ) -> str:
        if value in (None, ""):
            return "?"

        try:
            reliability = float(value)

            if reliability > 1:
                reliability /= 10_000_000

            return f"{reliability:.6f}"

        except (TypeError, ValueError):
            return str(value)

    def make_paragraph(
        value: Any,
        style: ParagraphStyle,
    ) -> Paragraph:
        return Paragraph(
            xml_escape(format_value(value)),
            style,
        )

    def set_table_style(
        table: Table,
    ) -> None:
        table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor("#eeeeee"),
                    ),
                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.5,
                        colors.HexColor("#777777"),
                    ),
                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "MIDDLE",
                    ),
                    (
                        "ALIGN",
                        (0, 0),
                        (-1, -1),
                        "CENTER",
                    ),
                    (
                        "LEFTPADDING",
                        (0, 0),
                        (-1, -1),
                        3,
                    ),
                    (
                        "RIGHTPADDING",
                        (0, 0),
                        (-1, -1),
                        3,
                    ),
                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, -1),
                        4,
                    ),
                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        4,
                    ),
                ]
            )
        )

    def make_column_widths(
        columns: list[tuple[str, str]],
    ) -> list[float]:
        width_weights = {
            "node_number": 12,
            "node_name": 32,
            "edge_number": 12,
            "first_node_number": 18,
            "first_node_name": 27,
            "second_node_number": 18,
            "second_node_name": 27,
            "binding_number": 12,
            "subgraph_name": 25,
            "subgraph_root_number": 32,
            "subgraph_root_name": 32,
            "main_node_number": 32,
            "main_node_name": 32,
            "edge_name": 30,
            "first_us": 30,
            "second_us": 30,
            "reliability": 30,
            "name": 28,
            "k": 28,
            "m": 32,
            "to": 39,
            "tb": 39,
        }

        weights = [
            width_weights.get(
                key,
                28,
            )
            for key, _ in columns
        ]

        total_weight = sum(weights)

        return [
            document.width * weight / total_weight
            for weight in weights
        ]

    def make_table(
        columns: list[tuple[str, str]],
        rows: list[dict[str, Any]],
        empty_text: str,
    ) -> Table:
        table_data = [
            [
                make_paragraph(
                    column_title,
                    header_style,
                )
                for _, column_title in columns
            ]
        ]

        is_empty = not rows

        if rows:
            for values in rows:
                table_data.append(
                    [
                        make_paragraph(
                            values.get(key),
                            cell_style,
                        )
                        for key, _ in columns
                    ]
                )
        else:
            table_data.append(
                [
                    make_paragraph(
                        empty_text,
                        cell_style,
                    )
                ]
                + [
                    make_paragraph(
                        "",
                        cell_style,
                    )
                    for _ in columns[1:]
                ]
            )

        table = Table(
            table_data,
            colWidths=make_column_widths(
                columns
            ),
            repeatRows=1,
            splitByRow=1,
            hAlign="CENTER",
        )

        set_table_style(table)

        if is_empty:
            table.setStyle(
                TableStyle(
                    [
                        (
                            "SPAN",
                            (0, 1),
                            (-1, 1),
                        ),
                    ]
                )
            )

        return table

    def get_property_names(
        attributes: list[dict[str, Any]],
    ) -> list[str]:
        names = {
            str(name)
            for attrs in attributes
            for name in attrs
            if str(name) not in excluded_properties
        }

        ordered_names = [
            name
            for name in property_order
            if name in names
        ]

        ordered_names.extend(
            sorted(
                names - set(ordered_names)
            )
        )

        return ordered_names

    def get_property_title(
        name: str,
    ) -> str:
        return property_titles.get(
            name,
            f"Свойство {name}",
        )

    def get_ordered_nodes(
        graph: nx.Graph,
    ) -> list[Any]:
        nodes = list(graph.nodes)
        root = graph.graph.get("root")

        if root in nodes:
            nodes.remove(root)
            nodes.insert(0, root)

        return nodes

    def get_node_numbers(
        graph: nx.Graph,
    ) -> dict[Any, int]:
        return {
            node: number
            for number, node in enumerate(
                get_ordered_nodes(graph),
                start=1,
            )
        }

    def get_ordered_edges(
        graph: nx.Graph,
        node_numbers: dict[Any, int],
    ) -> list[tuple[Any, Any, dict[str, Any]]]:
        ordered_edges = []

        for first_node, second_node, attrs in graph.edges(
            data=True
        ):
            if (
                node_numbers[first_node]
                <= node_numbers[second_node]
            ):
                node_1 = first_node
                node_2 = second_node
            else:
                node_1 = second_node
                node_2 = first_node

            ordered_edges.append(
                (
                    node_1,
                    node_2,
                    attrs,
                )
            )

        ordered_edges.sort(
            key=lambda edge: (
                node_numbers[edge[0]],
                node_numbers[edge[1]],
            )
        )

        return ordered_edges

    def make_nodes_table(
        graph: nx.Graph,
    ) -> Table:
        node_numbers = get_node_numbers(graph)

        node_items = [
            (
                node,
                graph.nodes[node],
            )
            for node in get_ordered_nodes(graph)
        ]

        property_names = get_property_names(
            [
                attrs
                for _, attrs in node_items
            ]
        )

        columns = [
            (
                "node_number",
                "№ узла",
            ),
            (
                "node_name",
                "Название узла",
            ),
        ]

        columns.extend(
            (
                name,
                get_property_title(name),
            )
            for name in property_names
        )

        rows = []

        for node, attrs in node_items:
            values = {
                "node_number": node_numbers[node],
                "node_name": node,
            }

            values.update(attrs)
            rows.append(values)

        return make_table(
            columns,
            rows,
            "Узлы отсутствуют",
        )

    def make_subgraph_edges_table(
        graph: nx.Graph,
    ) -> Table:
        node_numbers = get_node_numbers(graph)

        edge_items = get_ordered_edges(
            graph,
            node_numbers,
        )

        property_names = get_property_names(
            [
                attrs
                for _, _, attrs in edge_items
            ]
        )

        columns = [
            (
                "edge_number",
                "№ ребра",
            ),
            (
                "first_node_number",
                "№ первого узла",
            ),
            (
                "first_node_name",
                "Первый узел",
            ),
            (
                "second_node_number",
                "№ второго узла",
            ),
            (
                "second_node_name",
                "Второй узел",
            ),
        ]

        columns.extend(
            (
                name,
                get_property_title(name),
            )
            for name in property_names
        )

        rows = []

        for edge_number, (
            first_node,
            second_node,
            attrs,
        ) in enumerate(
            edge_items,
            start=1,
        ):
            values = {
                "edge_number": edge_number,
                "first_node_number": (
                    node_numbers[first_node]
                ),
                "first_node_name": first_node,
                "second_node_number": (
                    node_numbers[second_node]
                ),
                "second_node_name": second_node,
            }

            values.update(attrs)
            rows.append(values)

        return make_table(
            columns,
            rows,
            "Рёбра отсутствуют",
        )

    def is_us_node(
        node: Any,
    ) -> bool:
        node_name = str(node)

        return (
            node_name.startswith("УС")
            and "_" not in node_name
        )

    # Определяем узлы основного графа.
    if subgraphs is not None:
        main_nodes = [
            node
            for node in G.nodes
            if node in subgraphs
        ]
    else:
        main_nodes = [
            node
            for node in G.nodes
            if is_us_node(node)
        ]

        for first_node, second_node, attrs in G.edges(
            data=True
        ):
            edge_name = str(
                attrs.get("name", "")
            )

            if edge_name.startswith("ЛС"):
                if first_node not in main_nodes:
                    main_nodes.append(first_node)

                if second_node not in main_nodes:
                    main_nodes.append(second_node)

        for graph_parameter in (
            "start",
            "end",
            "root",
        ):
            node = G.graph.get(graph_parameter)

            if (
                node in G
                and node not in main_nodes
                and is_us_node(node)
            ):
                main_nodes.append(node)

    main_nodes_set = set(main_nodes)

    main_edge_items = [
        (
            first_node,
            second_node,
            attrs,
        )
        for first_node, second_node, attrs
        in G.edges(data=True)
        if (
            first_node in main_nodes_set
            and second_node in main_nodes_set
        )
    ]

    # Выделяем подчинённые графы из объединённого графа.
    if subgraphs is None:
        separated_graph = G.copy()

        separated_graph.remove_edges_from(
            [
                (
                    first_node,
                    second_node,
                )
                for first_node, second_node, _
                in main_edge_items
            ]
        )

        found_subgraphs: dict[str, nx.Graph] = {}

        for us in main_nodes:
            if us not in separated_graph:
                continue

            component_nodes = (
                nx.node_connected_component(
                    separated_graph,
                    us,
                )
            )

            subgraph = separated_graph.subgraph(
                component_nodes
            ).copy()

            subgraph.graph["root"] = us
            subgraph.graph["us"] = us

            found_subgraphs[str(us)] = subgraph

        subgraphs = found_subgraphs

    def get_us_reliability(
        us: Any,
        subgraph: nx.Graph,
    ) -> str:
        root = subgraph.graph.get(
            "root",
            us,
        )

        reliability = None

        if root in subgraph:
            root_attrs = subgraph.nodes[root]

            reliability = root_attrs.get("P")

            if reliability in (None, ""):
                reliability = root_attrs.get("p")

        if (
            reliability in (None, "")
            and us in G
        ):
            main_attrs = G.nodes[us]

            reliability = main_attrs.get("P")

            if reliability in (None, ""):
                reliability = main_attrs.get("p")

        return format_reliability(reliability)

    # Таблица привязок.
    main_node_numbers = {
        node: number
        for number, node in enumerate(
            main_nodes,
            start=1,
        )
    }

    binding_columns = [
        (
            "binding_number",
            "№ привязки",
        ),
        (
            "subgraph_name",
            "Подчинённый граф",
        ),
        (
            "subgraph_root_number",
            "№ корневого узла в подчинённом графе",
        ),
        (
            "subgraph_root_name",
            "Корневой узел подчинённого графа",
        ),
        (
            "main_node_number",
            "№ узла в основном графе",
        ),
        (
            "main_node_name",
            "Узел основного графа",
        ),
    ]

    binding_rows = []

    for binding_number, (
        subgraph_name,
        subgraph,
    ) in enumerate(
        subgraphs.items(),
        start=1,
    ):
        root = subgraph.graph.get(
            "root",
            subgraph_name,
        )

        subgraph_node_numbers = get_node_numbers(
            subgraph
        )

        main_node = (
            subgraph.graph.get("us")
            or root
            or subgraph_name
        )

        binding_rows.append(
            {
                "binding_number": binding_number,
                "subgraph_name": subgraph_name,
                "subgraph_root_number": (
                    subgraph_node_numbers.get(root)
                ),
                "subgraph_root_name": root,
                "main_node_number": (
                    main_node_numbers.get(main_node)
                ),
                "main_node_name": main_node,
            }
        )

    bindings_table = make_table(
        binding_columns,
        binding_rows,
        "Привязки отсутствуют",
    )

    # Таблица рёбер основного графа.
    main_edge_columns = [
        (
            "edge_number",
            "№ ребра",
        ),
        (
            "edge_name",
            "Название ребра",
        ),
        (
            "first_us",
            "УС первый",
        ),
        (
            "second_us",
            "УС второй",
        ),
        (
            "reliability",
            "Надёжность",
        ),
    ]

    main_edge_items.sort(
        key=lambda edge: (
            min(
                main_node_numbers.get(
                    edge[0],
                    float("inf"),
                ),
                main_node_numbers.get(
                    edge[1],
                    float("inf"),
                ),
            ),
            max(
                main_node_numbers.get(
                    edge[0],
                    float("inf"),
                ),
                main_node_numbers.get(
                    edge[1],
                    float("inf"),
                ),
            ),
        )
    )

    main_edge_rows = []

    for edge_number, (
        first_node,
        second_node,
        attrs,
    ) in enumerate(
        main_edge_items,
        start=1,
    ):
        if (
            main_node_numbers.get(
                first_node,
                float("inf"),
            )
            > main_node_numbers.get(
                second_node,
                float("inf"),
            )
        ):
            first_node, second_node = (
                second_node,
                first_node,
            )

        edge_name = attrs.get("name")
        reliability = attrs.get("p")

        main_edge_rows.append(
            {
                "edge_number": edge_number,
                "edge_name": (
                    edge_name
                    if edge_name not in (None, "")
                    else "?"
                ),
                "first_us": first_node,
                "second_us": second_node,
                "reliability": format_reliability(
                    reliability
                ),
            }
        )

    main_edges_table = make_table(
        main_edge_columns,
        main_edge_rows,
        "Рёбра основного графа отсутствуют",
    )

    # Добавляем изображение графа.
    graph_image = Image(
        str(graph_image_path)
    )

    image_scale = min(
        document.width / graph_image.drawWidth,
        (210 * mm) / graph_image.drawHeight,
        1,
    )

    graph_image.drawWidth *= image_scale
    graph_image.drawHeight *= image_scale
    graph_image.hAlign = "CENTER"

    story = [
        Paragraph(
            xml_escape(title),
            title_style,
        ),
        Paragraph(
            "Графическое представление входного графа",
            graph_heading_style,
        ),
        graph_image,
    ]

    # Добавляем таблицы каждого подчинённого графа.
    for subgraph_name, subgraph in subgraphs.items():
        story.append(
            PageBreak()
        )

        root = subgraph.graph.get(
            "root",
            subgraph_name,
        )

        us = (
            subgraph.graph.get("us")
            or root
            or subgraph_name
        )

        reliability = get_us_reliability(
            us,
            subgraph,
        )

        story.extend(
            [
                Paragraph(
                    xml_escape(
                        f"Подчинённый граф {subgraph_name}"
                    ),
                    section_style,
                ),
                Paragraph(
                    xml_escape(
                        f"Надежность {us} P: "
                        f"{reliability}"
                    ),
                    reliability_style,
                ),
                Paragraph(
                    "Таблица узлов",
                    heading_style,
                ),
                make_nodes_table(
                    subgraph
                ),
                Spacer(
                    1,
                    7 * mm,
                ),
                Paragraph(
                    "Таблица рёбер",
                    heading_style,
                ),
                make_subgraph_edges_table(
                    subgraph
                ),
            ]
        )

    story.extend(
        [
            PageBreak(),
            Paragraph(
                (
                    "Таблица привязок подчинённых графов "
                    "к узлам основного графа"
                ),
                section_style,
            ),
            bindings_table,
            PageBreak(),
            Paragraph(
                "Основной граф",
                section_style,
            ),
            Paragraph(
                "Таблица рёбер основного графа",
                heading_style,
            ),
            main_edges_table,
        ]
    )

    document.build(story)

    total_nodes = sum(
        graph.number_of_nodes()
        for graph in subgraphs.values()
    )

    total_edges = (
        len(main_edge_items)
        + sum(
            graph.number_of_edges()
            for graph in subgraphs.values()
        )
    )

    logger.info(
        "PDF-представление входных данных сохранено: "
        "file=%s, image=%s, subgraphs=%d, "
        "nodes=%d, edges=%d",
        output_path.resolve(),
        graph_image_path.resolve(),
        len(subgraphs),
        total_nodes,
        total_edges,
    )

    return output_path


def save_output_data_pdf(
    G: nx.Graph,
    graph_image_path: str | Path | None = None,
    input_graph: nx.Graph | None = None,
    status: str = "SUCCESS",
    error_code: str | int | None = None,
    error_message: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    elapsed_seconds: float | None = None,
    file_name: str = "out_data.pdf",
    output_dir: str | Path = ".",
    title: str = "Представление выходных данных для расчета",
    font_path: str | Path | None = None,
    bold_font_path: str | Path | None = None,
) -> Path:
    """
    Сохраняет выходные данные для расчёта в PDF формата A4.

    PDF содержит:
    - изображение выходного графа;
    - единую таблицу рассчитанных параметров;
    - отчёт о выполнении расчёта.
    """

    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.pagesizes import A4, portrait
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import (
            Image,
            LongTable,
            PageBreak,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
        from xml.sax.saxutils import escape as xml_escape

    except ImportError as error:
        raise ImportError(
            "Для создания PDF необходимо установить "
            "библиотеку reportlab: pip install reportlab"
        ) from error

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    if graph_image_path is None:
        graph_image_path = output_dir / "out_graph.png"
    else:
        graph_image_path = Path(graph_image_path)

    if not graph_image_path.is_file():
        raise FileNotFoundError(
            "Изображение выходного графа не найдено: "
            f"{graph_image_path.resolve()}"
        )

    if (font_path is None) != (bold_font_path is None):
        raise ValueError(
            "Параметры font_path и bold_font_path "
            "должны задаваться вместе."
        )

    # Автоматический поиск шрифтов с поддержкой кириллицы.
    if font_path is None:
        font_candidates = [
            (
                Path("C:/Windows/Fonts/arial.ttf"),
                Path("C:/Windows/Fonts/arialbd.ttf"),
            ),
            (
                Path(
                    "/usr/share/fonts/truetype/"
                    "dejavu/DejaVuSans.ttf"
                ),
                Path(
                    "/usr/share/fonts/truetype/"
                    "dejavu/DejaVuSans-Bold.ttf"
                ),
            ),
            (
                Path(
                    "/usr/share/fonts/dejavu/"
                    "DejaVuSans.ttf"
                ),
                Path(
                    "/usr/share/fonts/dejavu/"
                    "DejaVuSans-Bold.ttf"
                ),
            ),
            (
                Path(
                    "/System/Library/Fonts/"
                    "Supplemental/Arial.ttf"
                ),
                Path(
                    "/System/Library/Fonts/"
                    "Supplemental/Arial Bold.ttf"
                ),
            ),
        ]

        for regular_candidate, bold_candidate in font_candidates:
            if (
                regular_candidate.is_file()
                and bold_candidate.is_file()
            ):
                font_path = regular_candidate
                bold_font_path = bold_candidate
                break

    if font_path is None or bold_font_path is None:
        raise FileNotFoundError(
            "Не найден шрифт с поддержкой кириллицы. "
            "Передайте пути к шрифтам через "
            "font_path и bold_font_path."
        )

    font_path = Path(font_path)
    bold_font_path = Path(bold_font_path)

    if not font_path.is_file():
        raise FileNotFoundError(
            "Файл шрифта не найден: "
            f"{font_path.resolve()}"
        )

    if not bold_font_path.is_file():
        raise FileNotFoundError(
            "Файл жирного шрифта не найден: "
            f"{bold_font_path.resolve()}"
        )

    regular_font_name = "OutputDataRegular"
    bold_font_name = "OutputDataBold"

    if (
        regular_font_name
        not in pdfmetrics.getRegisteredFontNames()
    ):
        pdfmetrics.registerFont(
            TTFont(
                regular_font_name,
                str(font_path),
            )
        )

    if (
        bold_font_name
        not in pdfmetrics.getRegisteredFontNames()
    ):
        pdfmetrics.registerFont(
            TTFont(
                bold_font_name,
                str(bold_font_path),
            )
        )

    # Вертикальный лист A4.
    # Поля по 10 мм дают таблице ширину 190 мм.
    document = SimpleDocTemplate(
        str(output_path),
        pagesize=portrait(A4),
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
    )

    title_style = ParagraphStyle(
        name="OutputDataTitle",
        fontName=bold_font_name,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )

    heading_style = ParagraphStyle(
        name="OutputDataHeading",
        fontName=bold_font_name,
        fontSize=12,
        leading=15,
        spaceBefore=3 * mm,
        spaceAfter=4 * mm,
    )

    header_style = ParagraphStyle(
        name="OutputDataTableHeader",
        fontName=bold_font_name,
        fontSize=5.8,
        leading=7.2,
        alignment=TA_CENTER,
    )

    cell_style = ParagraphStyle(
        name="OutputDataTableCell",
        fontName=regular_font_name,
        fontSize=6.8,
        leading=8.4,
        alignment=TA_CENTER,
    )

    node_name_style = ParagraphStyle(
        name="OutputDataNodeName",
        parent=cell_style,
        alignment=TA_LEFT,
    )

    result_style = ParagraphStyle(
        name="OutputDataResult",
        fontName=bold_font_name,
        fontSize=7,
        leading=9,
        alignment=TA_CENTER,
    )

    report_header_style = ParagraphStyle(
        name="OutputDataReportHeader",
        fontName=bold_font_name,
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
    )

    report_label_style = ParagraphStyle(
        name="OutputDataReportLabel",
        fontName=bold_font_name,
        fontSize=8,
        leading=10,
        alignment=TA_LEFT,
    )

    report_value_style = ParagraphStyle(
        name="OutputDataReportValue",
        fontName=regular_font_name,
        fontSize=8,
        leading=10,
        alignment=TA_LEFT,
    )

    success_style = ParagraphStyle(
        name="OutputDataSuccess",
        parent=report_value_style,
        fontName=bold_font_name,
        textColor=colors.HexColor("#167A2E"),
    )

    error_style = ParagraphStyle(
        name="OutputDataError",
        parent=report_value_style,
        fontName=bold_font_name,
        textColor=colors.HexColor("#B42318"),
    )

    def format_value(value: Any) -> str:
        if value is None:
            return ""

        if isinstance(value, float):
            return f"{value:.6g}"

        return str(value)

    def make_paragraph(
        value: Any,
        style: ParagraphStyle,
    ) -> Paragraph:
        text = xml_escape(
            format_value(value)
        )

        text = text.replace(
            "\n",
            "<br/>",
        )

        return Paragraph(
            text,
            style,
        )

    def format_datetime(
        value: datetime | None,
    ) -> str:
        if value is None:
            return "Не определено"

        return value.strftime(
            "%d.%m.%Y %H:%M:%S.%f"
        )[:-3]

    def format_duration(
        value: float | None,
    ) -> str:
        if value is None:
            return "Не определено"

        total_milliseconds = round(
            max(value, 0) * 1000
        )

        hours, remainder = divmod(
            total_milliseconds,
            3_600_000,
        )

        minutes, remainder = divmod(
            remainder,
            60_000,
        )

        seconds, milliseconds = divmod(
            remainder,
            1000,
        )

        return (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}."
            f"{milliseconds:03d}"
        )

    def set_table_style(
        table: Table,
        extra_commands: list[tuple] | None = None,
    ) -> None:
        commands = [
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#eeeeee"),
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor("#777777"),
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE",
            ),
            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER",
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                3,
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                3,
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
        ]

        if extra_commands:
            commands.extend(
                extra_commands
            )

        table.setStyle(
            TableStyle(commands)
        )

    def create_report_table(
        rows: list[tuple[Any, Paragraph]],
    ) -> Table:
        table_data = [
            [
                make_paragraph(
                    "Характеристика",
                    report_header_style,
                ),
                make_paragraph(
                    "Значение",
                    report_header_style,
                ),
            ]
        ]

        for label, value in rows:
            table_data.append(
                [
                    make_paragraph(
                        label,
                        report_label_style,
                    ),
                    value,
                ]
            )

        table = Table(
            table_data,
            colWidths=[
                document.width * 0.64,
                document.width * 0.36,
            ],
            repeatRows=1,
            splitByRow=1,
            hAlign="LEFT",
        )

        set_table_style(
            table,
            [
                (
                    "ALIGN",
                    (0, 1),
                    (-1, -1),
                    "LEFT",
                ),
            ],
        )

        return table

    root = G.graph.get("root")

    # Используется такая же нумерация,
    # как в save_output_graph_table_html().
    node_numbers = {
        node: node_number
        for node_number, node in enumerate(
            G.nodes,
            start=1,
        )
    }

    columns = [
        (
            "node_number",
            "Номер узла",
        ),
        (
            "node_name",
            "Наименование компонента узла связи",
        ),
        (
            "k",
            "Количество экземпляров компонента "
            "узла связи (k)",
        ),
        (
            "m",
            "Количество экземпляров компонента узла связи "
            "с учетом их резервирования (m)",
        ),
        (
            "to",
            "Среднее время наработки на отказ экземпляра "
            "компонента узла связи, часов (t0)",
        ),
        (
            "IP",
            "Вероятность безотказной работы экземпляра "
            "компонента узла связи без учета его "
            "резервирования (IP)",
        ),
        (
            "IRP",
            "Вероятность безотказной работы экземпляра "
            "компонента узла связи с учетом его "
            "резервирования (IRP)",
        ),
        (
            "CP",
            "Вероятность безотказной работы компонента "
            "узла связи без учета резервирования "
            "его экземпляров (CP)",
        ),
        (
            "CRP",
            "Вероятность безотказной работы компонента "
            "узла связи с учетом резервирования "
            "его экземпляров (CRP)",
        ),
    ]

    output_table_data = [
        [
            make_paragraph(
                column_title,
                header_style,
            )
            for _, column_title in columns
        ]
    ]

    # Рассчитанные параметры узлов.
    for node, attrs in G.nodes(data=True):
        if node == root:
            continue

        row_values = {
            "node_number": node_numbers[node],
            "node_name": node,
            "k": attrs.get("k"),
            "m": attrs.get("m"),
            "to": attrs.get("to"),
            "IP": int(attrs.get("IP")/10)/1000000,
            "IRP": int(attrs.get("IRP")/10)/1000000,
            "CP": int(attrs.get("CP")/10)/1000000,
            "CRP": int(attrs.get("CRP")/10)/1000000,
        }

        row = []

        for key, _ in columns:
            style = (
                node_name_style
                if key == "node_name"
                else cell_style
            )

            row.append(
                make_paragraph(
                    row_values.get(key),
                    style,
                )
            )

        output_table_data.append(row)

    # Итоговая надёжность корневого узла.
    root_p = ""

    if root is not None and root in G.nodes:
        root_p = (G.nodes[root].get("P","", )/10)/1000000

    result_row_index = len(
        output_table_data
    )

    output_table_data.append(
        [
            make_paragraph(
                "Надёжность узла связи (P)",
                result_style,
            ),
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            make_paragraph(
                root_p,
                result_style,
            ),
        ]
    )

    # Общая ширина таблицы — 190 мм.
    output_table = LongTable(
        output_table_data,
        colWidths=[
            9 * mm,
            28 * mm,
            15 * mm,
            16 * mm,
            23 * mm,
            24 * mm,
            24 * mm,
            25.5 * mm,
            25.5 * mm,
        ],
        repeatRows=1,
        splitByRow=1,
        hAlign="CENTER",
    )

    set_table_style(
        output_table,
        [
            (
                "ALIGN",
                (1, 1),
                (1, result_row_index - 1),
                "LEFT",
            ),
            (
                "SPAN",
                (0, result_row_index),
                (-2, result_row_index),
            ),
            (
                "BACKGROUND",
                (0, result_row_index),
                (-1, result_row_index),
                colors.HexColor("#f5f5f5"),
            ),
            (
                "ALIGN",
                (0, result_row_index),
                (-1, result_row_index),
                "CENTER",
            ),
        ],
    )

    # Данные для отчёта берутся из входного графа,
    # если он был передан.
    report_graph = (
        input_graph
        if input_graph is not None
        else G
    )

    nodes_count = report_graph.number_of_nodes()
    edges_count = report_graph.number_of_edges()

    value_errors_count = int(
        report_graph.graph.get(
            "count_ev",
            0,
        )
    )

    parameter_errors_count = int(
        report_graph.graph.get(
            "count_ep",
            0,
        )
    )

    max_depth: int | str = "Не определено"

    input_root = report_graph.graph.get("root")

    if (
        input_root is not None
        and input_root in report_graph.nodes
        and report_graph.number_of_nodes() > 0
    ):
        path_lengths = (
            nx.single_source_shortest_path_length(
                report_graph,
                input_root,
            )
        )

        max_depth = max(
            path_lengths.values(),
            default=0,
        )

    normalized_status = status.upper()

    if normalized_status == "SUCCESS":
        status_text = "Успешно"
        status_value_style = success_style

        formatted_error_code = (
            str(error_code)
            if error_code is not None
            else "—"
        )

        formatted_error_message = (
            error_message
            if error_message
            else "Ошибки отсутствуют"
        )

        error_value_style = report_value_style

    else:
        status_text = "Ошибка выполнения"
        status_value_style = error_style

        formatted_error_code = (
            str(error_code)
            if error_code is not None
            else "Не определён"
        )

        formatted_error_message = (
            error_message
            if error_message
            else "Описание ошибки отсутствует"
        )

        error_value_style = error_style

    status_table = create_report_table(
        [
            (
                "Статус выполнения расчёта",
                make_paragraph(
                    status_text,
                    status_value_style,
                ),
            ),
        ]
    )

    error_table = create_report_table(
        [
            (
                "Код ошибки",
                make_paragraph(
                    formatted_error_code,
                    error_value_style,
                ),
            ),
            (
                "Текстовое описание ошибки",
                make_paragraph(
                    formatted_error_message,
                    error_value_style,
                ),
            ),
        ]
    )

    time_table = create_report_table(
        [
            (
                "Начало",
                make_paragraph(
                    format_datetime(start_time),
                    report_value_style,
                ),
            ),
            (
                "Окончание",
                make_paragraph(
                    format_datetime(end_time),
                    report_value_style,
                ),
            ),
            (
                "Затрачено, ЧЧ:ММ:СС.МС",
                make_paragraph(
                    format_duration(elapsed_seconds),
                    report_value_style,
                ),
            ),
        ]
    )

    graph_characteristics_table = create_report_table(
        [
            (
                "Узлов, шт.",
                make_paragraph(
                    nodes_count,
                    report_value_style,
                ),
            ),
            (
                "Рёбер, шт.",
                make_paragraph(
                    edges_count,
                    report_value_style,
                ),
            ),
            (
                "Максимальная глубина, уровней, шт.",
                make_paragraph(
                    max_depth,
                    report_value_style,
                ),
            ),
            (
                "Сгенерированных ошибок значений "
                "свойств узлов, шт.",
                make_paragraph(
                    value_errors_count,
                    report_value_style,
                ),
            ),
            (
                "Сгенерированных ошибок состава "
                "свойств узлов, шт.",
                make_paragraph(
                    parameter_errors_count,
                    report_value_style,
                ),
            ),
        ]
    )

    graph_image = Image(
        str(graph_image_path)
    )

    # Масштабируем изображение под вертикальный A4.
    image_scale = min(
        document.width / graph_image.drawWidth,
        (150 * mm) / graph_image.drawHeight,
        1,
    )

    graph_image.drawWidth *= image_scale
    graph_image.drawHeight *= image_scale
    graph_image.hAlign = "CENTER"

    story = [
        Paragraph(
            xml_escape(title),
            title_style,
        ),
        Paragraph(
            "Выходной граф",
            heading_style,
        ),
        graph_image,

        PageBreak(),

        Paragraph(
            "Таблица характеристик выходного графа",
            heading_style,
        ),
        output_table,

        PageBreak(),

        Paragraph(
            "Отчёт о выполнении расчёта",
            title_style,
        ),
        Paragraph(
            "Статус выполнения расчёта",
            heading_style,
        ),
        status_table,

        Spacer(
            1,
            5 * mm,
        ),

        Paragraph(
            "Сообщение об ошибке выполнения расчёта",
            heading_style,
        ),
        error_table,

        Spacer(
            1,
            5 * mm,
        ),

        Paragraph(
            "Время расчёта",
            heading_style,
        ),
        time_table,

        Spacer(
            1,
            5 * mm,
        ),

        Paragraph(
            "Характеристики входного графа",
            heading_style,
        ),
        graph_characteristics_table,
    ]

    # Нумерация страниц не добавляется.
    document.build(story)

    logger.info(
        "PDF-представление выходных данных сохранено: "
        "file=%s, image=%s, status=%s, "
        "nodes=%d, edges=%d",
        output_path.resolve(),
        graph_image_path.resolve(),
        normalized_status,
        nodes_count,
        edges_count,
    )

    return output_path

