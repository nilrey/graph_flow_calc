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


float_params=['IP', 'IRP', 'CP', 'CRP', 'P']
def _get_node_params(node, data):
    """Формирует всплывающий лист со всеми параметрами узла"""

    lines = [
        f"Узел: {escape(str(node))}"
    ]

    for param_name, param_value in data.items():
        if param_name in float_params:
            value = f"{int(param_value/1000)/10000:.4f}"
        elif isinstance(param_value, float):
            value = f"{param_value:.4f}"
        else:
            value = str(param_value)

        lines.append(
            f"\n{escape(str(param_name))}: {escape(value)}"
        )

    return lines


def save_input_graph_table_html(
    G: nx.Graph,
    file_name: str = "in_data.html",
    output_dir: str | Path = ".",
    a: int = 2,
) -> Path:
    """
    Формирует HTML-файл с таблицей.

    Поля таблицы:
    имя вершины, k, m, to, tb.

    Параметры:
        G: граф;
        file_name: имя HTML-файла, например "input_data.html" или "out_data.html";
        output_dir: папка для сохранения файла;
        a: номер алгоритма

    Возвращает:
        Path — путь к сохранённому HTML-файлу.
    """
    title = f"Табличное представление входного графа для алгоритма {a}"
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / file_name

    root = G.graph.get("root")

    node_numbers = {
        node: node_number
        for node_number, node in enumerate(
            G.nodes,
            start=1,
        )
    }

    columns = [
        ("node_number", "№ п/п"),
        ("node_name", "Наименование компонента узла связи"),
        ("k", "Количество экземпляров компонента узла связи (k)"),
        ("m", "Количество экземпляров компонента узла связи с учетом их резервирования (m)"),
        ("to", "Среднее время наработки на отказ экземпляра компонента узла связи, часов (t0)"),
        ("tb", "Среднее время восстановления работоспособности экземпляра компонента узла связи, часов (tb)"),
    ]

    def format_value(value: Any) -> str:
        if value is None:
            return ""

        if isinstance(value, float):
            return f"{value:.6g}"

        return str(value)

    def make_cell(value: Any, tag: str = "td") -> str:
        return f"<{tag}>{escape(format_value(value))}</{tag}>"

    # Заголовок таблицы
    header_html = "<tr>"
    for _, column_title in columns:
        header_html += make_cell(column_title, tag="th")
    header_html += "</tr>"

    rows_html = []

    # Основные строки таблицы по вершинам графа
    for node, attrs in G.nodes(data=True):
        #if node == root: continue
        row_values = {
            "node_number" : node_numbers[node],
            "node_name": node,
            "k": attrs.get("k"),
            "m": attrs.get("m"),
            "to": attrs.get("to"),
            "tb": attrs.get("tb"),
        }

        row_html = "<tr>"
        for key, _ in columns:
            row_html += make_cell(row_values.get(key))
        row_html += "</tr>"

        rows_html.append(row_html)
    
    if root is not None and root in G.nodes:
        node_depths = dict(
            nx.single_source_shortest_path_length(
                G,
                root,
            )
        )
    else:
        node_depths = {}

    ordered_edges = []

    for first_node, second_node in G.edges:
        first_depth = node_depths.get(
            first_node,
            float("inf"),
        )

        second_depth = node_depths.get(
            second_node,
            float("inf"),
        )

        # Старшим считается узел, который расположен
        # ближе к корню графа.
        if first_depth < second_depth:
            senior_node = first_node
            junior_node = second_node

        elif second_depth < first_depth:
            senior_node = second_node
            junior_node = first_node

        # Если узлы находятся на одном уровне,
        # старшим считается узел с меньшим номером.
        elif (
            node_numbers[first_node]
            <= node_numbers[second_node]
        ):
            senior_node = first_node
            junior_node = second_node

        else:
            senior_node = second_node
            junior_node = first_node

        ordered_edges.append(
            (
                senior_node,
                junior_node,
            )
        )

    # Сначала располагаются рёбра старшего узла
    # с меньшим номером.
    ordered_edges.sort(
        key=lambda edge: (
            node_numbers[edge[0]],
            node_numbers[edge[1]],
        )
    )

    edge_columns = [
        ("edge_number", "№"),
        ("first_node", "Вершина 1"),
        ("second_node", "Вершина 2"),
    ]

    edge_header_html = "<tr>"

    for _, column_title in edge_columns:
        edge_header_html += make_cell(
            column_title,
            tag="th",
        )

    edge_header_html += "</tr>"

    edge_rows_html = []

    for edge_number, (senior_node,junior_node,) in enumerate( ordered_edges,start=1,):
        edge_values = {
            "edge_number": edge_number,
            "first_node": node_numbers[senior_node],
            "second_node": node_numbers[junior_node],
        }

        row_html = "<tr>"

        for key, _ in edge_columns:
            row_html += make_cell(
                edge_values.get(key)
            )

        row_html += "</tr>"

        edge_rows_html.append(row_html)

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
            font-size: 22px;
            margin-bottom: 20px;
        }}

        h2 {{
            margin-top: 30px;
            margin-bottom: 12px;
            font-size: 18px;
        }}

        table {{
            border-collapse: collapse;
            width: 100%;
            font-size: 14px;
        }}

        th, td {{
            border: 1px solid #999999;
            padding: 8px 10px;
            text-align: center;
        }}

        th {{
            background: #eeeeee;
            font-weight: bold;
        }}

        td:first-child,
        th:first-child {{
            text-align: left;
        }}

        .result-row td {{
            font-weight: bold;
            background: #f5f5f5;
        }}

        .edges-table {{
            width: auto;
            min-width: 360px;
            max-width: 100%;
            table-layout: auto;
        }}

        .edges-table th,
        .edges-table td {{
            padding: 8px 18px;
            text-align: center;
            white-space: nowrap;
        }}

        .edges-table th:first-child,
        .edges-table td:first-child {{
            width: 50px;
            text-align: center;
        }}

        .edges-table th:nth-child(2),
        .edges-table td:nth-child(2),
        .edges-table th:nth-child(3),
        .edges-table td:nth-child(3) {{
            width: 110px;
        }}
    </style>
</head>
<body>
    <h1>{escape(title)}</h1>

    <table>
        <thead>
            {header_html}
        </thead>
        <tbody>
            {"".join(rows_html)}
        </tbody>
    </table>
    
    <h2>Таблица рёбер входного графа</h2>

    <table class="edges-table">
        <thead>
            {edge_header_html}
        </thead>
        <tbody>
            {"".join(edge_rows_html)}
        </tbody>
    </table>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")

    logger.info(
        "Табличное представление графа сохранено: "
        "file=%s, nodes=%d",
        output_path.resolve(),
        G.number_of_nodes(),
    )

    return output_path


def save_output_graph_table_html(
    G: nx.Graph,
    file_name: str = "out_data.html",
    output_dir: str | Path = ".",
    title: str = "Таблица характеристик надежности узла связи",
) -> Path:
    """Сохраняет таблицу рассчитанных параметров выходного графа."""

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    root = G.graph.get("root")

    # Используется та же нумерация, что и для входного графа.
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
            "Количество экземпляров компонента узла связи (k)",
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
            "компонента узла связи без учета его резервирования (IP)",
        ),
        (
            "IRP",
            "Вероятность безотказной работы экземпляра "
            "компонента узла связи с учетом его резервирования (IRP)",
        ),
        (
            "CP",
            "Вероятность безотказной работы компонента "
            "узла связи без учета резервирования его экземпляров (CP)",
        ),
        (
            "CRP",
            "Вероятность безотказной работы компонента "
            "узла связи с учетом резервирования его экземпляров (CRP)",
        ),
    ]

    def format_value(value: Any) -> str:
        if value is None:
            return ""

        if isinstance(value, float):
            return f"{value:.6g}"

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

    # Заголовок таблицы.
    header_html = "<tr>"

    for _, column_title in columns:
        header_html += make_cell(
            column_title,
            tag="th",
        )

    header_html += "</tr>"

    rows_html = []

    # Строки с рассчитанными параметрами узлов.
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

        row_html = "<tr>"

        for key, _ in columns:
            row_html += make_cell(
                row_values.get(key)
            )

        row_html += "</tr>"

        rows_html.append(row_html)

    # Итоговая надёжность корневого узла.
    root_p = ""

    if root is not None and root in G.nodes:
        root_p = int(G.nodes[root].get("P","",)/10)/1000000

    merged_columns_count = len(columns) - 1

    rows_html.append(
        f"""
        <tr class="result-row">
            <td colspan="{merged_columns_count}">
                Надежность узла связи (P)
            </td>

            <td>
                {escape(format_value(root_p))}
            </td>
        </tr>
        """
    )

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
            font-size: 22px;
            margin-bottom: 20px;
        }}

        table {{
            border-collapse: collapse;
            width: 100%;
            font-size: 14px;
        }}

        th,
        td {{
            border: 1px solid #999999;
            padding: 8px 10px;
            text-align: center;
        }}

        th {{
            background: #eeeeee;
            font-weight: bold;
        }}

        .result-row td {{
            font-weight: bold;
            background: #f5f5f5;
        }}
    </style>
</head>

<body>
    <h1>{escape(title)}</h1>

    <table>
        <thead>
            {header_html}
        </thead>

        <tbody>
            {"".join(rows_html)}
        </tbody>
    </table>
</body>
</html>
"""

    output_path.write_text(
        html,
        encoding="utf-8",
    )

    logger.info(
        "Табличное представление выходного графа сохранено: "
        "file=%s, nodes=%d",
        output_path.resolve(),
        G.number_of_nodes(),
    )

    return output_path


def draw_graph(G, file_name="tree.png", node_size=600, font_size=8, dpi=150,
              attr=None, attr_font_size=None, node_color="#1975CB", 
              root_color="#CB3B19", attr_color="#565656", show_window=None):
    """
    Рисует граф NetworkX в PNG, размер картинки растёт с числом узлов.
    """
    n = G.number_of_nodes()
    pos = nx.spring_layout(G, k=3 / math.sqrt(n), iterations=200, seed=42)

    # масштабируем раскладку так, чтобы любые два узла (не только соседние)
    # отстояли друг от друга минимум на полтора своих диаметра
    node_d_in = 2 * math.sqrt(node_size / math.pi) / 72
    min_dist = min(math.dist(pos[u], pos[v]) for u, v in combinations(pos, 2))
    scale = (node_d_in * 1.5) / min_dist
    pos = {k: (x * scale, y * scale) for k, (x, y) in pos.items()}

    xs, ys = zip(*pos.values())
    w, h = max(xs) - min(xs) + 1.5, max(ys) - min(ys) + 1.5
    
    root = G.graph.get("root")
    colors = [root_color if node == root else node_color for node in G.nodes()]
    
    fig, ax = plt.subplots(figsize=(w, h))
    nx.draw(G, pos, ax=ax, node_size=node_size, font_size=font_size,
            with_labels=True, node_color=colors,
            edge_color="gray", edgecolors="black", linewidths=0.8)

    if attr is not None:
        offset = node_d_in * 0.37
        get_val = attr if callable(attr) else (lambda d: d.get(attr, ""))
        for node, (x, y) in pos.items():
            val = get_val(G.nodes[node])
            if val != "" and val is not None:
                val = int(val/100000)/100
                ax.text(x - offset, y - offset, str(f"{attr}: {val:.2f}"),
                        fontsize=attr_font_size or max(font_size - 2, 5),
                        color=attr_color, ha="right", va="top")
            if node == G.graph["root"]:
                ax.text(x - offset, y - offset, str(f"{'P'}: {int(G.nodes[node]['P']/100000)/100:.2f}"),
                        fontsize=attr_font_size or max(font_size - 2, 5),
                        color=attr_color, ha="right", va="top")
    
    fig.savefig(file_name, dpi=dpi, bbox_inches="tight")
    if show_window != None:
        plt.show()
    
    plt.close(fig)

    logger.info(
        "Статическое изображение графа сохранено: "
        "file=%s, nodes=%d, edges=%d",
        Path(file_name).resolve(),
        G.number_of_nodes(),
        G.number_of_edges(),
    )

    return file_name


def draw_graph_interactive(G, file_name="graph.html", node_size=25, font_size=14,
                            attr=None, node_color="#6FA7DC", root_color="#CB3B19", 
                            edge_color="#999999", show_window=None): 
    """Интерактивный граф
    размер узла фиксирован, доп. параметр узла показывается второй строкой
    подписи под узлом. avoidOverlap не даёт узлам накладываться друг на друга.

    attr : callable(node, data) -> значение | None
    """
    net = Network(height="800px", width="100%", directed=G.is_directed(),
                  cdn_resources="in_line")
    net.set_options(f'''{{
      "physics": {{
        "barnesHut": {{"springLength": {100 + node_size * 3}, "avoidOverlap": 1}}
      }}
    }}''')

    for node, data in G.nodes(data=True):
        label = str(node)
        val = attr(node, data) if attr else None
        if val not in ("", None):
            #val_str = f"{attr}: {val:.2f}" if isinstance(val, float) else str(val)
            val_str = str(val)
            label += f"\n{val_str}"
        color = root_color if node == G.graph.get("root") else node_color
        params = _get_node_params(node, data)
        net.add_node(node, label=label, title=params, shape="circle", size=node_size, color=color, 
                     font={"size": font_size, "align": "center",})

    for u, v in G.edges():
        net.add_edge(u, v, color=edge_color)

    html = net.generate_html()
    with open(str(file_name), "w", encoding="utf-8") as f:
        f.write(html)

    html_path = Path(file_name).resolve()
    if show_window != None:
        webbrowser.open_new_tab(html_path.as_uri())
        time.sleep(1)
    
    logger.info(
        "Интерактивное представление графа сохранено: "
        "file=%s, nodes=%d, edges=%d, browser_opened=%s",
        html_path.resolve(),
        G.number_of_nodes(),
        G.number_of_edges(),
        show_window,
    )
    return file_name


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
    - код и текст ошибки;
    - время начала и окончания расчёта;
    - продолжительность расчёта;
    - характеристики входного графа.
    """

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    normalized_status = status.upper()

    if normalized_status == "SUCCESS":
        status_text = "Успешно"
        status_class = "status-success"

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
            error_message
            if error_message
            else "Описание ошибки отсутствует"
        )

        error_value_class = "error-text"

    def format_datetime(
        value: datetime | None,
    ) -> str:
        """
        Форматирует дату и время с точностью
        до миллисекунд.
        """

        if value is None:
            return "Не определено"

        return value.strftime(
            "%d.%m.%Y %H:%M:%S.%f"
        )[:-3]

    def format_duration(
        value: float | None,
    ) -> str:
        """
        Форматирует продолжительность расчёта
        в виде ЧЧ:ММ:СС.МС.
        """

        if value is None:
            return "Не определено"

        total_milliseconds = round(
            max(value, 0) * 1000
        )

        hours = (
            total_milliseconds
            // 3_600_000
        )

        remaining_milliseconds = (
            total_milliseconds
            % 3_600_000
        )

        minutes = (
            remaining_milliseconds
            // 60_000
        )

        remaining_milliseconds %= 60_000

        seconds = (
            remaining_milliseconds
            // 1000
        )

        milliseconds = (
            remaining_milliseconds
            % 1000
        )

        return (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}."
            f"{milliseconds:03d}"
        )

    nodes_count: int | str = "Не определено"
    edges_count: int | str = "Не определено"
    max_depth: int | str = "Не определено"

    value_errors_count: int | str = (
        "Не определено"
    )

    parameter_errors_count: int | str = (
        "Не определено"
    )

    if graph is not None:
        nodes_count = graph.number_of_nodes()
        edges_count = graph.number_of_edges()

        value_errors_count = int(
            graph.graph.get(
                "count_ev",
                0,
            )
        )

        parameter_errors_count = int(
            graph.graph.get(
                "count_ep",
                0,
            )
        )

        root = graph.graph.get("root")

        if (
            root is not None
            and root in graph.nodes
            and graph.number_of_nodes() > 0
        ):
            path_lengths = (
                nx.single_source_shortest_path_length(
                    graph,
                    root,
                )
            )

            max_depth = max(
                path_lengths.values(),
                default=0,
            )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">

    <title>
        Отчёт о выполнении расчёта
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
            border-collapse: collapse;
            width: 100%;
            max-width: 950px;
            font-size: 14px;
        }}

        th,
        td {{
            border: 1px solid #999999;
            padding: 9px 12px;
            text-align: left;
            vertical-align: top;
        }}

        th {{
            background: #eeeeee;
            font-weight: bold;
        }}

        td:first-child {{
            width: 58%;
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
        Отчёт о выполнении расчёта
    </h1>

    <section>
        <h2>
            Статус выполнения расчёта
        </h2>

        <table>
            <thead<thead>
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
        <h2>
            Время расчёта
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
            Характеристики входного графа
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
                    <td>Узлов, шт.</td>

                    <td>
                        {escape(str(nodes_count))}
                    </td>
                </tr>

                <tr>
                    <td>Рёбер, шт.</td>

                    <td>
                        {escape(str(edges_count))}
                    </td>
                </tr>

                <tr>
                    <td>
                        Максимальная глубина,
                        уровней, шт.
                    </td>

                    <td>
                        {escape(str(max_depth))}
                    </td>
                </tr>

                <tr>
                    <td>
                        Сгенерированных ошибок значений
                        свойств узлов, шт.
                    </td>

                    <td>
                        {escape(str(value_errors_count))}
                    </td>
                </tr>

                <tr>
                    <td>
                        Сгенерированных ошибок состава
                        свойств узлов, шт.
                    </td>

                    <td>
                        {escape(str(parameter_errors_count))}
                    </td>
                </tr>
            </tbody>
        </table>
    </section>
</body>
</html>
"""

    output_path.write_text(
        html,
        encoding="utf-8",
    )

    logger.info(
        "Отчёт о выполнении расчёта сохранён: "
        "file=%s, status=%s, nodes=%s, edges=%s, "
        "elapsed=%s",
        output_path.resolve(),
        normalized_status,
        nodes_count,
        edges_count,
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
    title: str = "Представление входных данных для расчета",
    font_path: str | Path | None = None,
    bold_font_path: str | Path | None = None,
) -> Path:
    """
    Сохраняет входные данные для расчета в PDF формата A4.

    PDF содержит:
    - изображение входного графа;
    - таблицу узлов входного графа;
    - таблицу рёбер входного графа.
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
        graph_image_path = output_dir / "in_data.png"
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

    # Автоматический поиск шрифтов с кириллицей.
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

    # Вертикальный лист A4: 210 × 297 мм.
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

    heading_style = ParagraphStyle(
        name="InputDataHeading",
        fontName=bold_font_name,
        fontSize=12,
        leading=15,
        spaceBefore=3 * mm,
        spaceAfter=4 * mm,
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
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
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
        return Paragraph(
            xml_escape(format_value(value)),
            style,
        )

    def set_table_style(table: Table) -> None:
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
                        4,
                    ),
                    (
                        "RIGHTPADDING",
                        (0, 0),
                        (-1, -1),
                        4,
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

    # Нумерация узлов начинается с единицы.
    node_numbers = {
        node: node_number
        for node_number, node in enumerate(
            G.nodes,
            start=1,
        )
    }

    node_columns = [
        (
            "node_number",
            "№ п/п",
        ),
        (
            "node_name",
            "Наименование компонента узла связи",
        ),
        (
            "k",
            "Количество экземпляров "
            "компонента узла связи (k)",
        ),
        (
            "m",
            "Количество экземпляров компонента "
            "узла связи с учетом их резервирования (m)",
        ),
        (
            "to",
            "Среднее время наработки на отказ "
            "экземпляра компонента узла связи, часов (t0)",
        ),
        (
            "tb",
            "Среднее время восстановления "
            "работоспособности экземпляра компонента "
            "узла связи, часов (tb)",
        ),
    ]

    node_table_data = [
        [
            make_paragraph(
                column_title,
                header_style,
            )
            for _, column_title in node_columns
        ]
    ]

    for node, attrs in G.nodes(data=True):
        node_values = {
            "node_number": node_numbers[node],
            "node_name": node,
            "k": attrs.get("k"),
            "m": attrs.get("m"),
            "to": attrs.get("to"),
            "tb": attrs.get("tb"),
        }

        node_table_data.append(
            [
                make_paragraph(
                    node_values.get(key),
                    cell_style,
                )
                for key, _ in node_columns
            ]
        )

    # Общая ширина составляет 180 мм:
    # ширина A4 минус левое и правое поля.
    node_table = Table(
        node_table_data,
        colWidths=[
            10 * mm,
            32 * mm,
            28 * mm,
            32 * mm,
            39 * mm,
            39 * mm,
        ],
        repeatRows=1,
        splitByRow=1,
        hAlign="CENTER",
    )

    set_table_style(node_table)

    root = G.graph.get("root")

    if root is not None and root in G.nodes:
        node_depths = dict(
            nx.single_source_shortest_path_length(
                G,
                root,
            )
        )
    else:
        node_depths = {}

    ordered_edges = []

    for first_node, second_node in G.edges:
        first_depth = node_depths.get(
            first_node,
            float("inf"),
        )

        second_depth = node_depths.get(
            second_node,
            float("inf"),
        )

        if first_depth < second_depth:
            senior_node = first_node
            junior_node = second_node

        elif second_depth < first_depth:
            senior_node = second_node
            junior_node = first_node

        elif (
            node_numbers[first_node]
            <= node_numbers[second_node]
        ):
            senior_node = first_node
            junior_node = second_node

        else:
            senior_node = second_node
            junior_node = first_node

        ordered_edges.append(
            (
                senior_node,
                junior_node,
            )
        )

    ordered_edges.sort(
        key=lambda edge: (
            node_numbers[edge[0]],
            node_numbers[edge[1]],
        )
    )

    edge_table_data = [
        [
            make_paragraph(
                "№",
                header_style,
            ),
            make_paragraph(
                "Вершина 1",
                header_style,
            ),
            make_paragraph(
                "Вершина 2",
                header_style,
            ),
        ]
    ]

    for edge_number, (
        senior_node,
        junior_node,
    ) in enumerate(
        ordered_edges,
        start=1,
    ):
        edge_table_data.append(
            [
                make_paragraph(
                    edge_number,
                    cell_style,
                ),
                make_paragraph(
                    node_numbers[senior_node],
                    cell_style,
                ),
                make_paragraph(
                    node_numbers[junior_node],
                    cell_style,
                ),
            ]
        )

    edge_table = Table(
        edge_table_data,
        colWidths=[
            18 * mm,
            35 * mm,
            35 * mm,
        ],
        repeatRows=1,
        splitByRow=1,
        hAlign="LEFT",
    )

    set_table_style(edge_table)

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
            "Входной граф",
            heading_style,
        ),
        graph_image,
        PageBreak(),
        Paragraph(
            "Таблица узлов входного графа",
            heading_style,
        ),
        node_table,
        Spacer(
            1,
            8 * mm,
        ),
        Paragraph(
            "Таблица рёбер входного графа",
            heading_style,
        ),
        edge_table,
    ]

    document.build(story)

    logger.info(
        "PDF-представление входных данных сохранено: "
        "file=%s, image=%s, nodes=%d, edges=%d",
        output_path.resolve(),
        graph_image_path.resolve(),
        G.number_of_nodes(),
        G.number_of_edges(),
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

