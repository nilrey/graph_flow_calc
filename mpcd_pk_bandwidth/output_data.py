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

from jinja2 import Environment, FileSystemLoader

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
    file_name: str = "calculation_report.html",
):
    template_dir = Path(__file__).parent / "templates"
    output_dir = Path(__file__).parent / "reports"

    env = Environment(loader=FileSystemLoader(template_dir))
    print(template_dir)
    template = env.get_template("report.html")

    html = template.render(
        title="Отчет",
        items=["Python", "Docker", "GitLab"]
    )

    output_path = output_dir / file_name

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)