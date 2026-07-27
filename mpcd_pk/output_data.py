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


def _get_node_params(node, data):
    lines = [f"Узел: {escape(str(node))}"]
    for param_name, param_value in data.items():
        if isinstance(param_value, float):
            value = f"{param_value:.4f}"
        else:
            value = str(param_value)
        lines.append(f"{escape(str(param_name))}: {escape(value)}")
    return "\n".join(lines)


def _get_edge_params(u, v, data):
    lines = [f"Ребро: {escape(str(u))} → {escape(str(v))}"]
    for param_name, param_value in data.items():
        if isinstance(param_value, float):
            value = f"{param_value:.4f}"
        else:
            value = str(param_value)
        lines.append(f"{escape(str(param_name))}: {escape(value)}")
    return "\n".join(lines)


def save_input_graph_table_html(
    G: nx.Graph,
    file_name: str = "in_data.html",
    output_dir: str | Path = ".",
) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / file_name

    source = G.graph.get("source")
    target = G.graph.get("target")

    node_numbers = {node: i+1 for i, node in enumerate(G.nodes)}

    def format_value(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.6g}"
        return str(value)

    def make_cell(value: Any, tag: str = "td") -> str:
        return f"<{tag}>{escape(format_value(value))}</{tag}>"

    # Таблица узлов
    node_columns = [
        ("node_number", "№ п/п"),
        ("node_name", "Наименование узла связи"),
        ("node_type", "Тип узла"),
    ]

    header_html = "<tr>" + "".join(make_cell(col, tag="th") for _, col in node_columns) + "</tr>"

    rows_html = []
    for node in G.nodes:
        node_type = ""
        if node == source:
            node_type = "Начальный"
        elif node == target:
            node_type = "Конечный"
        else:
            node_type = "Транзитный"

        row_values = {
            "node_number": node_numbers[node],
            "node_name": node,
            "node_type": node_type,
        }

        row_html = "<tr>" + "".join(make_cell(row_values[key]) for key, _ in node_columns) + "</tr>"
        rows_html.append(row_html)

    # Таблица рёбер
    edge_columns = [
        ("edge_number", "№"),
        ("from_node", "От узла"),
        ("to_node", "В узел"),
        ("lp", "Пропускная способность, Мбит/сек (LP)"),
    ]

    edge_header_html = "<tr>" + "".join(make_cell(col, tag="th") for _, col in edge_columns) + "</tr>"

    edge_rows_html = []
    for i, (u, v, attrs) in enumerate(G.edges(data=True), start=1):
        edge_values = {
            "edge_number": i,
            "from_node": u,
            "to_node": v,
            "lp": attrs.get("LP"),
        }
        row_html = "<tr>" + "".join(make_cell(edge_values[key]) for key, _ in edge_columns) + "</tr>"
        edge_rows_html.append(row_html)

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Табличное представление входного графа</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 30px; background: #ffffff; color: #222222; }}
        h1 {{ font-size: 22px; margin-bottom: 20px; }}
        h2 {{ margin-top: 30px; margin-bottom: 12px; font-size: 18px; }}
        table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
        th, td {{ border: 1px solid #999999; padding: 8px 10px; text-align: center; }}
        th {{ background: #eeeeee; font-weight: bold; }}
        .edges-table {{ width: auto; min-width: 400px; max-width: 100%; table-layout: auto; }}
        .edges-table th, .edges-table td {{ padding: 8px 18px; text-align: center; white-space: nowrap; }}
    </style>
</head>
<body>
    <h1>Табличное представление входного графа</h1>
    <h2>Таблица узлов входного графа</h2>
    <table><thead>{header_html}</thead><tbody>{"".join(rows_html)}</tbody></table>
    <h2>Таблица рёбер входного графа</h2>
    <table class="edges-table"><thead>{edge_header_html}</thead><tbody>{"".join(edge_rows_html)}</tbody></table>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")
    logger.info("Табличное представление входного графа сохранено: file=%s", output_path.resolve())
    return output_path


def save_output_graph_table_html(
    G: nx.Graph,
    file_name: str = "out_data.html",
    output_dir: str | Path = ".",
    title: str = "Таблица характеристик пропускной способности мульти-маршрутного направления связи (пакетная коммутация)",
    flow_dict: dict | None = None,
) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / file_name

    bandwidth = G.graph.get("P")

    def format_value(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.6g}"
        return str(value)

    def make_cell(value: Any, tag: str = "td") -> str:
        return f"<{tag}>{escape(format_value(value))}</{tag}>"

    # Таблица рёбер с потоком
    edge_columns = [
        ("edge_number", "№ п/п"),
        ("from_node", "От узла связи"),
        ("to_node", "В узел связи"),
        ("lp", "Пропускная способность линии, Мбит/сек (LP)"),
        ("flow", "Поток по линии, Мбит/сек"),
    ]

    header_html = "<tr>" + "".join(make_cell(col, tag="th") for _, col in edge_columns) + "</tr>"

    rows_html = []
    for i, (u, v, attrs) in enumerate(G.edges(data=True), start=1):
        flow = 0
        if flow_dict and u in flow_dict and v in flow_dict[u]:
            flow = flow_dict[u][v]

        row_values = {
            "edge_number": i,
            "from_node": u,
            "to_node": v,
            "lp": attrs.get("LP"),
            "flow": flow,
        }
        row_html = "<tr>" + "".join(make_cell(row_values[key]) for key, _ in edge_columns) + "</tr>"
        rows_html.append(row_html)

    merged_columns_count = len(edge_columns) - 1

    rows_html.append(
        f"""
        <tr class="result-row">
            <td colspan="{merged_columns_count}">
                Пропускная способность мульти-маршрутного направления связи (P)
            </td>
            <td>{escape(format_value(bandwidth))}</td>
        </tr>
        """
    )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>{escape(title)}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 30px; background: #ffffff; color: #222222; }}
        h1 {{ font-size: 22px; margin-bottom: 20px; }}
        table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
        th, td {{ border: 1px solid #999999; padding: 8px 10px; text-align: center; }}
        th {{ background: #eeeeee; font-weight: bold; }}
        .result-row td {{ font-weight: bold; background: #f5f5f5; }}
    </style>
</head>
<body>
    <h1>{escape(title)}</h1>
    <table><thead>{header_html}</thead><tbody>{"".join(rows_html)}</tbody></table>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")
    logger.info("Табличное представление выходного графа сохранено: file=%s", output_path.resolve())
    return output_path


def draw_graph(
    G,
    file_name="graph.png",
    node_size=600,
    font_size=8,
    dpi=150,
    edge_label=None,
    show_flow=False,
    flow_dict=None,
    node_color="#1975CB",
    source_color="#CB3B19",
    target_color="#2B7CE9",
    show_window=None,
):
    n = G.number_of_nodes()
    pos = nx.spring_layout(G, k=3 / math.sqrt(n), iterations=200, seed=42)

    node_d_in = 2 * math.sqrt(node_size / math.pi) / 72
    min_dist = min(math.dist(pos[u], pos[v]) for u, v in combinations(pos, 2))
    scale = (node_d_in * 1.5) / min_dist
    pos = {k: (x * scale, y * scale) for k, (x, y) in pos.items()}

    xs, ys = zip(*pos.values())
    padding = 3.0
    w, h = max(xs) - min(xs) + padding, max(ys) - min(ys) + padding

    source = G.graph.get("source")
    target = G.graph.get("target")
    bandwidth = G.graph.get("P")

    colors = [source_color if node == source else (target_color if node == target else node_color) for node in G.nodes]

    fig, ax = plt.subplots(figsize=(w, h))

    # Рёбра
    for u, v, attrs in G.edges(data=True):
        x1, y1 = pos[u]
        x2, y2 = pos[v]

        flow = 0
        if flow_dict and u in flow_dict and v in flow_dict[u]:
            flow = flow_dict[u][v]

        # Цвет и толщина зависят от потока
        if flow > 0:
            color = "#FF4500"  # оранжевый — есть поток
            linewidth = 2.0 + flow / 50
        else:
            color = "gray"
            linewidth = 1.0

        ax.plot([x1, x2], [y1, y2], color=color, linewidth=linewidth)

        # Подпись ребра: LP / поток
        label = ""
        if edge_label is not None:
            lp = attrs.get(edge_label)
            if lp is not None:
                label = f"LP={lp}"
                if show_flow and flow > 0:
                    label += f"\nflow={flow}"

        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            ax.text(
                mx,
                my,
                label,
                fontsize=max(font_size - 2, 6),
                color="#333333",
                ha="center",
                va="bottom",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.7),
            )

    # Узлы
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=node_size, node_color=colors, edgecolors="black", linewidths=0.8)
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=font_size)

    # P на начальном узле
    if source is not None and bandwidth is not None:
        x, y = pos[source]
        ax.text(
            x,
            y - node_d_in * 0.5,
            f"P = {bandwidth}",
            fontsize=max(font_size, 8),
            color="#CB3B19",
            ha="center",
            va="top",
            fontweight="bold",
        )

    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.savefig(file_name, dpi=dpi, bbox_inches="tight", pad_inches=0.5)
    if show_window is not None:
        plt.show()

    plt.close(fig)

    logger.info("Статическое изображение графа сохранено: file=%s", Path(file_name).resolve())
    return file_name


def draw_graph_interactive(
    G,
    file_name="graph.html",
    node_size=25,
    font_size=14,
    edge_label=None,
    show_flow=False,
    flow_dict=None,
    node_color="#6FA7DC",
    source_color="#CB3B19",
    target_color="#2B7CE9",
    edge_color="#999999",
    show_window=None,
):
    net = Network(
        height="800px",
        width="100%",
        directed=True,
        cdn_resources="in_line"
    )

    net.set_options("""
    var options = {
      "physics": {
        "barnesHut": {
          "springLength": 175,
          "avoidOverlap": 1
        }
      }
    }
    """)

    source = G.graph.get("source")
    target = G.graph.get("target")
    bandwidth = G.graph.get("P")

    # Узлы
    for node, data in G.nodes(data=True):
        label = str(node)
        color = source_color if node == source else (target_color if node == target else node_color)
        if node == source and bandwidth is not None:
            label += f"\nP = {bandwidth}"
        params = _get_node_params(node, data)
        net.add_node(
            node,
            label=label,
            title=params,
            shape="circle",
            size=node_size,
            color=color,
            font={"size": font_size, "align": "center"},
        )

    # Рёбра
    for u, v, data in G.edges(data=True):
        flow = 0
        if flow_dict and u in flow_dict and v in flow_dict[u]:
            flow = flow_dict[u][v]

        color = "#FF4500" if flow > 0 else edge_color
        width = 2 + flow / 50 if flow > 0 else 1

        label = ""
        if edge_label is not None:
            lp = data.get(edge_label)
            if lp is not None:
                label = f"LP={lp}"
                if show_flow and flow > 0:
                    label += f"\nflow={flow}"

        title = _get_edge_params(u, v, data)

        net.add_edge(
            u,
            v,
            color=color,
            width=width,
            label=label,
            title=title,
            font={"size": font_size - 2, "align": "middle"},
        )

    html = net.generate_html()
    with open(str(file_name), "w", encoding="utf-8") as f:
        f.write(html)

    html_path = Path(file_name).resolve()
    if show_window is not None:
        webbrowser.open_new_tab(html_path.as_uri())
        time.sleep(1)

    logger.info("Интерактивное представление графа сохранено: file=%s", html_path.resolve())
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
    bandwidth: int | float | None = None,
    flow_dict: dict | None = None,
) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / file_name

    normalized_status = status.upper()

    if normalized_status == "SUCCESS":
        status_text = "Успешно"
        status_class = "status-success"
        formatted_error_code = str(error_code) if error_code is not None else "—"
        formatted_error_message = error_message if error_message else "Ошибки отсутствуют"
        error_value_class = ""
    else:
        status_text = "Ошибка выполнения"
        status_class = "status-error"
        formatted_error_code = str(error_code) if error_code is not None else "Не определён"
        formatted_error_message = error_message if error_message else "Описание ошибки отсутствует"
        error_value_class = "error-text"

    def format_datetime(value: datetime | None) -> str:
        if value is None:
            return "Не определено"
        return value.strftime("%d.%m.%Y %H:%M:%S.%f")[:-3]

    def format_duration(value: float | None) -> str:
        if value is None:
            return "Не определено"
        total_milliseconds = round(max(value, 0) * 1000)
        hours = total_milliseconds // 3_600_000
        remaining = total_milliseconds % 3_600_000
        minutes = remaining // 60_000
        remaining %= 60_000
        seconds = remaining // 1000
        milliseconds = remaining % 1000
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"

    nodes_count = "Не определено"
    edges_count = "Не определено"
    min_lp = "Не определено"
    max_lp = "Не определено"
    edge_value_errors = "Не определено"
    edge_parameter_errors = "Не определено"

    if graph is not None:
        nodes_count = graph.number_of_nodes()
        edges_count = graph.number_of_edges()
        lp_values = [attrs.get("LP") for _, _, attrs in graph.edges(data=True) if attrs.get("LP") is not None]
        if lp_values:
            min_lp = min(lp_values)
            max_lp = max(lp_values)
        edge_value_errors = int(graph.graph.get("count_ev", 0))
        edge_parameter_errors = int(graph.graph.get("count_ep", 0))

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Отчёт о выполнении расчёта</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 30px; background: #ffffff; color: #222222; }}
        h1 {{ margin-bottom: 25px; font-size: 24px; }}
        h2 {{ margin-top: 30px; margin-bottom: 12px; font-size: 18px; }}
        table {{ border-collapse: collapse; width: 100%; max-width: 950px; font-size: 14px; }}
        th, td {{ border: 1px solid #999999; padding: 9px 12px; text-align: left; vertical-align: top; }}
        th {{ background: #eeeeee; font-weight: bold; }}
        td:first-child {{ width: 58%; font-weight: bold; }}
        .status-success {{ color: #167a2e; font-weight: bold; }}
        .status-error {{ color: #b42318; font-weight: bold; }}
        .error-text {{ color: #b42318; white-space: pre-wrap; word-break: break-word; }}
    </style>
</head>
<body>
    <h1>Отчёт о выполнении расчёта</h1>

    <section>
        <h2>Статус выполнения расчёта</h2>
        <table>
            <thead><tr><th>Характеристика</th><th>Значение</th></tr></thead>
            <tbody>
                <tr><td>Статус выполнения расчёта</td><td class="{status_class}">{escape(status_text)}</td></tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>Сообщение об ошибке выполнения расчёта</h2>
        <table>
            <thead><tr><th>Характеристика</th><th>Значение</th></tr></thead>
            <tbody>
                <tr><td>Код ошибки</td><td class="{error_value_class}">{escape(formatted_error_code)}</td></tr>
                <tr><td>Текстовое описание ошибки</td><td class="{error_value_class}">{escape(formatted_error_message)}</td></tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>Время расчёта</h2>
        <table>
            <thead><tr><th>Характеристика</th><th>Значение</th></tr></thead>
            <tbody>
                <tr><td>Начало</td><td>{escape(format_datetime(start_time))}</td></tr>
                <tr><td>Окончание</td><td>{escape(format_datetime(end_time))}</td></tr>
                <tr><td>Затрачено, ЧЧ:ММ:СС.МС</td><td>{escape(format_duration(elapsed_seconds))}</td></tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>Характеристики входного графа</h2>
        <table>
            <thead><tr><th>Характеристика</th><th>Значение</th></tr></thead>
            <tbody>
                <tr><td>Узлов, шт.</td><td>{escape(str(nodes_count))}</td></tr>
                <tr><td>Рёбер, шт.</td><td>{escape(str(edges_count))}</td></tr>
                <tr><td>Минимальная пропускная способность ребра, Мбит/сек</td><td>{escape(str(min_lp))}</td></tr>
                <tr><td>Максимальная пропускная способность ребра, Мбит/сек</td><td>{escape(str(max_lp))}</td></tr>
                <tr><td>Сгенерированных ошибок значений свойств рёбер, шт.</td><td>{escape(str(edge_value_errors))}</td></tr>
                <tr><td>Сгенерированных ошибок состава свойств рёбер, шт.</td><td>{escape(str(edge_parameter_errors))}</td></tr>
            </tbody>
        </table>
    </section>

    <section>
        <h2>Результат расчёта</h2>
        <table>
            <thead><tr><th>Характеристика</th><th>Значение</th></tr></thead>
            <tbody>
                <tr>
                    <td>Пропускная способность мульти-маршрутного направления связи (P), Мбит/сек</td>
                    <td>{escape(str(bandwidth) if bandwidth is not None else "Не определено")}</td>
                </tr>
            </tbody>
        </table>
    </section>
</body>
</html>
"""

    output_path.write_text(html, encoding="utf-8")
    logger.info("Отчёт сохранён: file=%s, status=%s", output_path.resolve(), normalized_status)
    return output_path


def save_graph_json(G: nx.Graph, file_name: str = "in_graph.json", output_dir: str | Path = ".") -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / file_name

    graph_data = nx.node_link_data(G)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(graph_data, f, ensure_ascii=False, indent=4)

    logger.info("Граф сохранён в JSON: file=%s", output_path.resolve())
    return output_path


def load_graph_json(file_path: str | Path) -> nx.Graph:
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"JSON-файл не найден: {file_path.resolve()}")

    with open(file_path, "r", encoding="utf-8") as f:
        graph_data = json.load(f)

    graph = nx.node_link_graph(graph_data, edges="edges")
    logger.info("Граф загружен из JSON: file=%s, nodes=%d, edges=%d", file_path.resolve(), graph.number_of_nodes(), graph.number_of_edges())
    return graph


def save_input_data_pdf(
    G: nx.Graph,
    graph_image_path: str | Path | None = None,
    file_name: str = "in_data.pdf",
    output_dir: str | Path = ".",
    title: str = "Представление входных данных для расчета (пакетная коммутация)",
    font_path: str | Path | None = None,
    bold_font_path: str | Path | None = None,
) -> Path:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        from xml.sax.saxutils import escape as xml_escape
    except ImportError:
        raise ImportError("Для создания PDF установите reportlab: pip install reportlab")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / file_name

    if graph_image_path is None:
        graph_image_path = output_dir / "in_graph.png"
    else:
        graph_image_path = Path(graph_image_path)

    if not graph_image_path.is_file():
        raise FileNotFoundError(f"Изображение не найдено: {graph_image_path.resolve()}")

    # Шрифты (упрощённо)
    if font_path is None:
        font_path = Path("C:/Windows/Fonts/arial.ttf")
        bold_font_path = Path("C:/Windows/Fonts/arialbd.ttf")
        if not font_path.is_file():
            font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
            bold_font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

    regular_font_name = "Regular"
    bold_font_name = "Bold"
    pdfmetrics.registerFont(TTFont(regular_font_name, str(font_path)))
    pdfmetrics.registerFont(TTFont(bold_font_name, str(bold_font_path)))

    document = SimpleDocTemplate(str(output_path), pagesize=A4, leftMargin=15*mm, rightMargin=15*mm,
                                 topMargin=15*mm, bottomMargin=15*mm)

    title_style = ParagraphStyle(name="Title", fontName=bold_font_name, fontSize=16, leading=20,
                                 alignment=TA_CENTER, spaceAfter=8*mm)
    heading_style = ParagraphStyle(name="Heading", fontName=bold_font_name, fontSize=12, leading=15,
                                   spaceBefore=3*mm, spaceAfter=4*mm)
    header_style = ParagraphStyle(name="Header", fontName=bold_font_name, fontSize=6.5, leading=7.5,
                                  alignment=TA_CENTER)
    cell_style = ParagraphStyle(name="Cell", fontName=regular_font_name, fontSize=8, leading=10,
                                alignment=TA_CENTER)

    def make_p(value, style):
        if value is None:
            value = ""
        return Paragraph(xml_escape(str(value)), style)

    source = G.graph.get("source")
    target = G.graph.get("target")

    # Таблица узлов
    node_columns = [("node_number", "№ п/п"), ("node_name", "Узел"), ("node_type", "Тип")]
    node_data = [[make_p(col, header_style) for _, col in node_columns]]
    for i, node in enumerate(G.nodes, 1):
        node_type = "Начальный" if node == source else ("Конечный" if node == target else "Транзитный")
        node_data.append([make_p(i, cell_style), make_p(node, cell_style), make_p(node_type, cell_style)])

    node_table = Table(node_data, colWidths=[10*mm, 40*mm, 30*mm], repeatRows=1)
    node_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eeeeee")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#777777")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))

    # Таблица рёбер
    edge_columns = [("num", "№"), ("from", "От"), ("to", "В"), ("lp", "LP")]
    edge_data = [[make_p(col, header_style) for _, col in edge_columns]]
    for i, (u, v, attrs) in enumerate(G.edges(data=True), 1):
        edge_data.append([
            make_p(i, cell_style),
            make_p(u, cell_style),
            make_p(v, cell_style),
            make_p(attrs.get("LP"), cell_style),
        ])

    edge_table = Table(edge_data, colWidths=[10*mm, 30*mm, 30*mm, 30*mm], repeatRows=1)
    edge_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eeeeee")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#777777")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
    ]))

    img = Image(str(graph_image_path))
    scale = min(document.width / img.drawWidth, (150*mm) / img.drawHeight, 1)
    img.drawWidth *= scale
    img.drawHeight *= scale
    img.hAlign = "CENTER"

    story = [
        Paragraph(xml_escape(title), title_style),
        Paragraph("Входной граф", heading_style),
        img,
        PageBreak(),
        Paragraph("Таблица узлов", heading_style),
        node_table,
        Spacer(1, 8*mm),
        Paragraph("Таблица рёбер", heading_style),
        edge_table,
    ]

    document.build(story)
    logger.info("PDF сохранён: file=%s", output_path.resolve())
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
    title: str = "Представление выходных данных для расчета (пакетная коммутация)",
    font_path: str | Path | None = None,
    bold_font_path: str | Path | None = None,
    bandwidth: int | float | None = None,
    flow_dict: dict | None = None,
) -> Path:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.pagesizes import A4, portrait
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        from xml.sax.saxutils import escape as xml_escape
    except ImportError:
        raise ImportError("Для создания PDF установите reportlab: pip install reportlab")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / file_name

    if graph_image_path is None:
        graph_image_path = output_dir / "out_graph.png"
    else:
        graph_image_path = Path(graph_image_path)

    if not graph_image_path.is_file():
        raise FileNotFoundError(f"Изображение не найдено: {graph_image_path.resolve()}")

    # Шрифты (упрощённо)
    if font_path is None:
        font_path = Path("C:/Windows/Fonts/arial.ttf")
        bold_font_path = Path("C:/Windows/Fonts/arialbd.ttf")
        if not font_path.is_file():
            font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
            bold_font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

    regular_font_name = "Regular"
    bold_font_name = "Bold"
    pdfmetrics.registerFont(TTFont(regular_font_name, str(font_path)))
    pdfmetrics.registerFont(TTFont(bold_font_name, str(bold_font_path)))

    document = SimpleDocTemplate(str(output_path), pagesize=portrait(A4), leftMargin=10*mm, rightMargin=10*mm,
                                 topMargin=15*mm, bottomMargin=15*mm)

    title_style = ParagraphStyle(name="Title", fontName=bold_font_name, fontSize=16, leading=20,
                                 alignment=TA_CENTER, spaceAfter=8*mm)
    heading_style = ParagraphStyle(name="Heading", fontName=bold_font_name, fontSize=12, leading=15,
                                   spaceBefore=3*mm, spaceAfter=4*mm)
    header_style = ParagraphStyle(name="Header", fontName=bold_font_name, fontSize=5.8, leading=7.2,
                                  alignment=TA_CENTER)
    cell_style = ParagraphStyle(name="Cell", fontName=regular_font_name, fontSize=6.8, leading=8.4,
                                alignment=TA_CENTER)
    result_style = ParagraphStyle(name="Result", fontName=bold_font_name, fontSize=7, leading=9,
                                  alignment=TA_CENTER)

    def make_p(value, style):
        if value is None:
            value = ""
        return Paragraph(xml_escape(str(value)), style)

    # Таблица рёбер с потоком
    edge_columns = [("num", "№"), ("from", "От"), ("to", "В"), ("lp", "LP"), ("flow", "Поток")]
    edge_data = [[make_p(col, header_style) for _, col in edge_columns]]
    for i, (u, v, attrs) in enumerate(G.edges(data=True), 1):
        flow = 0
        if flow_dict and u in flow_dict and v in flow_dict[u]:
            flow = flow_dict[u][v]
        edge_data.append([
            make_p(i, cell_style),
            make_p(u, cell_style),
            make_p(v, cell_style),
            make_p(attrs.get("LP"), cell_style),
            make_p(flow, cell_style),
        ])

    # Итоговая строка
    edge_data.append([
        make_p("Пропускная способность (P)", result_style),
        "", "", "",
        make_p(bandwidth if bandwidth is not None else "", result_style),
    ])

    edge_table = Table(edge_data, colWidths=[9*mm, 25*mm, 25*mm, 25*mm, 25*mm], repeatRows=1)
    edge_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eeeeee")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#777777")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("LEFTPADDING", (0,0), (-1,-1), 3),
        ("RIGHTPADDING", (0,0), (-1,-1), 3),
        ("SPAN", (0, len(edge_data)-1), (3, len(edge_data)-1)),
        ("BACKGROUND", (0, len(edge_data)-1), (-1, len(edge_data)-1), colors.HexColor("#f5f5f5")),
    ]))

    img = Image(str(graph_image_path))
    scale = min(document.width / img.drawWidth, (150*mm) / img.drawHeight, 1)
    img.drawWidth *= scale
    img.drawHeight *= scale
    img.hAlign = "CENTER"

    story = [
        Paragraph(xml_escape(title), title_style),
        Paragraph("Выходной граф", heading_style),
        img,
        PageBreak(),
        Paragraph("Таблица распределения потока", heading_style),
        edge_table,
    ]

    document.build(story)
    logger.info("PDF сохранён: file=%s", output_path.resolve())
    return output_path