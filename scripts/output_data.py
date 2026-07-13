from datetime import datetime
from itertools import combinations
from html import escape
from pathlib import Path
from pyvis.network import Network
from typing import Any

import logging
import math
import matplotlib.pyplot as plt
import networkx as nx
import time
import webbrowser


logger = logging.getLogger(__name__)


def save_graph_table_html(
    G: nx.Graph,
    file_name: str = "out_data.html",
    output_dir: str | Path = ".",
    title: str = "Табличное представление данных графа",
    ) -> Path:
    """
    Формирует HTML-файл с таблицей.

    Поля таблицы:
    имя вершины, k, m, t0, tb, IP, IRP, CP, CRP.

    Параметры:
        G: граф;
        file_name: имя HTML-файла, например "input_data.html" или "out_data.html";
        output_dir: папка для сохранения файла;
        title: заголовок HTML.

    Возвращает:
        Path — путь к сохранённому HTML-файлу.
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / file_name

    root = G.graph.get("root")

    columns = [
        ("node_name", "Имя вершины"),
        ("k", "k"),
        ("m", "m"),
        ("t0", "t0"),
        ("tb", "tb"),
        ("IP", "IP"),
        ("IRP", "IRP"),
        ("CP", "CP"),
        ("CRP", "CRP"),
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
    # в последствии придумать как использовать с django-tables2 !!!
    header_html = "<tr>"
    for _, column_title in columns:
        header_html += make_cell(column_title, tag="th")
    header_html += "</tr>"

    rows_html = []

    # Основные строки таблицы по вершинам графа
    for node, attrs in G.nodes(data=True):
        row_values = {
            "node_name": node,
            "k": attrs.get("k"),
            "m": attrs.get("m"),
            "t0": attrs.get("t0"),
            "tb": attrs.get("tb"),
            "IP": attrs.get("IP"),
            "IRP": attrs.get("IRP"),
            "CP": attrs.get("CP"),
            "CRP": attrs.get("CRP"),
        }

        row_html = "<tr>"
        for key, _ in columns:
            row_html += make_cell(row_values.get(key))
        row_html += "</tr>"

        rows_html.append(row_html)

    # Cтрока с итоговой надёжностью P
    root_p = ""

    if root is not None and root in G.nodes:
        root_p = G.nodes[root].get("P", "")

    result_row_values = {
        "node_name": "Надёжность P",
        "k": "",
        "m": "",
        "t0": "",
        "tb": "",
        "IP": "",
        "IRP": "",
        "CP": "",
        "CRP": root_p,
    }

    result_row_html = '<tr class="result-row">'
    for key, _ in columns:
        result_row_html += make_cell(result_row_values.get(key))
    result_row_html += "</tr>"

    rows_html.append(result_row_html)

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

    output_path.write_text(html, encoding="utf-8")

    logger.info(
        "Табличное представление графа сохранено: "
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
                ax.text(x - offset, y - offset, str(f"{attr}: {val:.2f}"),
                        fontsize=attr_font_size or max(font_size - 2, 5),
                        color=attr_color, ha="right", va="top")
            if node == G.graph["root"]:
                ax.text(x - offset, y - offset, str(f"{'P'}: {G.nodes[node]['P']:.2f}"),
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
                            attr=None, node_color="#1975CB", root_color="#CB3B19", 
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
            val_str = f"{attr}: {val:.2f}" if isinstance(val, float) else str(val)
            label += f"\n{val_str}"
        color = root_color if node == G.graph.get("root") else node_color
        net.add_node(node, label=label, size=node_size, color=color,
                     font={"size": font_size})

    for u, v in G.edges():
        net.add_edge(u, v, color=edge_color)

    html = net.generate_html()
    with open(str(file_name), "w", encoding="utf-8") as f:
        f.write(html)

    html_path = Path(file_name).resolve()
    if show_window != None:
        webbrowser.open_new_tab(html_path.as_uri())
        time.sleep(0.5)
    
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
    file_name: str = "calculation_report.html",
    error_code: str | int | None = None,
    error_message: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    elapsed_seconds: float | None = None,
    graph: nx.Graph | None = None,
) -> Path:
    """
    Сохраняет итоговый HTML-отчёт о выполнении расчёта.

    Отчёт содержит:
    - статус выполнения;
    - код и описание ошибки;
    - время начала, окончания и продолжительность расчёта;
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
        status_text = "Выполнено успешно"
        status_class = "status-success"
    else:
        status_text = "Завершено с ошибкой"
        status_class = "status-error"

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

        return f"{value:.6f} сек."

    nodes_count: int | str = "Не определено"
    max_depth: int | str = "Не определено"
    value_errors_count = 0
    parameter_errors_count = 0

    if graph is not None:
        nodes_count = graph.number_of_nodes()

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

    error_section = ""

    if error_code is not None or error_message:
        formatted_error_code = (
            str(error_code)
            if error_code is not None
            else "Не определён"
        )

        formatted_error_message = (
            error_message
            if error_message
            else "Описание отсутствует"
        )

        error_section = f"""
        <section>
            <h2>Сведения об ошибке</h2>

            <table>
                <tr>
                    <th>Параметр</th>
                    <th>Значение</th>
                </tr>
                <tr>
                    <td>Код ошибки</td>
                    <td class="error-text">
                        {escape(formatted_error_code)}
                    </td>
                </tr>
                <tr>
                    <td>Описание ошибки</td>
                    <td class="error-text">
                        {escape(formatted_error_message)}
                    </td>
                </tr>
            </table>
        </section>
        """

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">

    <title>Отчёт о выполнении расчёта</title>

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
            width: 42%;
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

        .report-footer {{
            margin-top: 25px;
            color: #666666;
            font-size: 12px;
        }}
    </style>
</head>

<body>
    <h1>Отчёт о выполнении расчёта</h1>

    <section>
        <h2>Результат выполнения</h2>

        <table>
            <tr>
                <th>Параметр</th>
                <th>Значение</th>
            </tr>
            <tr>
                <td>Статус расчёта</td>
                <td class="{status_class}">
                    {escape(status_text)}
                </td>
            </tr>
        </table>
    </section>

    {error_section}

    <section>
        <h2>Время выполнения</h2>

        <table>
            <tr>
                <th>Параметр</th>
                <th>Значение</th>
            </tr>
            <tr>
                <td>Время начала расчёта</td>
                <td>{escape(format_datetime(start_time))}</td>
            </tr>
            <tr>
                <td>Время окончания расчёта</td>
                <td>{escape(format_datetime(end_time))}</td>
            </tr>
            <tr>
                <td>Затраченное время</td>
                <td>{escape(format_duration(elapsed_seconds))}</td>
            </tr>
        </table>
    </section>

    <section>
        <h2>Характеристики входного графа</h2>

        <table>
            <tr>
                <th>Характеристика</th>
                <th>Значение</th>
            </tr>
            <tr>
                <td>Количество узлов</td>
                <td>{escape(str(nodes_count))}</td>
            </tr>
            <tr>
                <td>Максимальная глубина графа</td>
                <td>{escape(str(max_depth))}</td>
            </tr>
            <tr>
                <td>
                    Количество сгенерированных ошибок
                    значений свойств узлов
                </td>
                <td>{value_errors_count}</td>
            </tr>
            <tr>
                <td>
                    Количество сгенерированных ошибок
                    состава свойств узлов
                </td>
                <td>{parameter_errors_count}</td>
            </tr>
        </table>
    </section>

    <div class="report-footer">
        Отчёт сформирован автоматически.
    </div>
</body>
</html>
"""

    output_path.write_text(
        html,
        encoding="utf-8",
    )

    logger.info(
        "Отчёт о выполнении расчёта сохранён: "
        "file=%s, status=%s",
        output_path.resolve(),
        normalized_status,
    )

    return output_path