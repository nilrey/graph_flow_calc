# Скрипт расчёта надёжности набора графов.
import copy
import json
import logging
import random
import sys

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Sequence

import networkx as nx

from .algorithm import (
    calc_opcd_reliability,
    calc_reliability,
    calc_reliability_simple,
)
from .generator import (
    GraphSet,
    build_default_graph_1,
    build_default_graph_2,
    generate_random_tree,
    validate_subgraph,
)
from .output_data import (
    draw_graph,
    draw_graph_interactive,
    save_input_data_pdf,
    save_input_graph_table_html,
    save_output_data_pdf,
    save_output_graph_table_html,
    save_report_html,
)


SCRIPT_NAME = "CN Reliability"
SCRIPT_VERSION = "1.0.0"

LOG_FILE_NAME = "calc_events.log"
PROBABILITY_SCALE = 10_000_000
DEFAULT_LINE_RELIABILITY = 9_989_000

logger = logging.getLogger(__name__)


HELP_TEXT = f"""
{SCRIPT_NAME}, версия {SCRIPT_VERSION}

Назначение:
    Расчёт надёжности набора графов, состоящего
    из основного и подчинённых графов.

Формат запуска:
    python -m script_1.cn_reliability_001 [параметры]

Служебные параметры:

    ver
        Вывести название и номер версии скрипта.

    ?
        Вывести название, номер версии и краткую справку.

Параметры вывода:

    ii:Value
        Открыть интерактивное представление входного
        набора графов.

        Value == 1 — открыть представление в браузере;
        Value != 1 — не открывать.

        Параметр необязательный.
        Значение по умолчанию: 0.

    io:Value
        Открыть интерактивное представление выходного
        набора графов.

        Value == 1 — открыть представление в браузере;
        Value != 1 — не открывать.

        Параметр необязательный.
        Значение по умолчанию: 0.

    of:Value
        Полный путь к каталогу выходных файлов.

        Параметр обязательный.

Параметры расчёта:

    a:Value
        Номер алгоритма, используемого при расчёте.

        Value >= 1.

        Параметр обязательный.

Параметры источника входных данных:

    ig:Value
        Полный путь к JSON-файлу с входным набором графов.

        При наличии ig параметры m, pn, gd, cn,
        ev, ep и re игнорируются.

        Параметр необязательный.

    m:Value
        Режим формирования входного набора графов.

        Value == 0 — случайная генерация;
        Value >= 1 — использование встроенного
        контрольного примера с номером Value.

        Параметр обязателен при отсутствии ig.

Параметры случайной генерации:

    Следующие параметры обязательны только при m:0.

    pn:Value
        Максимальное число узлов основного графа.

        Value >= 0.

    gd:Value
        Максимальная глубина подчинённого графа.

        Value >= 0.

    cn:Value
        Максимальное число дочерних узлов у одного
        родительского узла подчинённого графа.

        Value >= 0.

    ev:Value
        Режим генерации ошибочных значений свойств
        узлов и рёбер.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    ep:Value
        Режим генерации ошибок состава свойств
        узлов и рёбер.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    re:Value
        Максимальное значение параметра m узла
        подчинённого графа.

        Value >= 1.

Примеры:

    Показать версию:

        python -m script_1.cn_reliability_001 ver

    Показать справку:

        python -m script_1.cn_reliability_001 ?

    Использовать контрольный пример №1:

        python -m script_1.cn_reliability_001
            a:1
            m:1
            of:C:\\Results\\CN

    Загрузить входной набор графов из JSON:

        python -m script_1.cn_reliability_001
            a:1
            ig:C:\\Data\\in_graph.json
            ii:1
            io:1
            of:C:\\Results\\CN

    Сгенерировать случайный набор графов:

        python -m script_1.cn_reliability_001
            a:1
            m:0
            pn:5
            gd:4
            cn:3
            ev:0
            ep:0
            re:6
            ii:1
            io:1
            of:C:\\Results\\CN
""".strip()


@dataclass(frozen=True)
class ScriptArguments:
    """Проверенные входные параметры скрипта."""

    output_dir: Path
    calc_mode: int

    mode: int | None = None
    input_graph_path: Path | None = None

    show_input_graph: bool = False
    show_output_graph: bool = False

    main_nodes_number: int | None = None
    graph_depth: int | None = None
    children_number: int | None = None

    error_value: int = 0
    error_parameter: int = 0

    max_m: int | None = None


def setup_logger(
    log_path: str | Path,
) -> logging.Logger:
    """Настраивает запись событий в файл и консоль."""

    log_path = Path(log_path).resolve()

    log_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | "
            "%(levelname)-8s | "
            "%(name)s | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(
        filename=log_path,
        mode="a",
        encoding="utf-8",
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(
        stream=sys.stdout,
    )
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    script_logger = logging.getLogger(__name__)
    script_logger.info(
        "Логирование настроено: file=%s",
        log_path,
    )

    return script_logger


def parse_integer(
    parameter_name: str,
    value: str,
) -> int:
    """Преобразует значение параметра в целое число."""

    try:
        return int(value)
    except ValueError as error:
        raise ValueError(
            f"Параметр {parameter_name} должен содержать целое число. "
            f"Получено значение: {value!r}."
        ) from error


def parse_arguments(
    arguments: Sequence[str],
) -> ScriptArguments | None:
    """Разбирает и проверяет аргументы командной строки."""

    if "?" in arguments:
        print(HELP_TEXT)
        return None

    if "ver" in arguments:
        print(
            f"{SCRIPT_NAME}, версия {SCRIPT_VERSION}"
        )
        return None

    allowed_parameters = {
        "ig",
        "ii",
        "io",
        "of",
        "a",
        "m",
        "pn",
        "gd",
        "cn",
        "ev",
        "ep",
        "re",
    }

    parsed_values: dict[str, str] = {}

    for argument in arguments:
        if ":" not in argument:
            raise ValueError(
                f"Для параметра {argument!r} не задано значение. "
                "Используйте формат параметр:значение."
            )

        parameter_name, parameter_value = argument.split(
            ":",
            maxsplit=1,
        )

        if parameter_name not in allowed_parameters:
            raise ValueError(
                f"Неизвестный параметр: {parameter_name}."
            )

        if parameter_name in parsed_values:
            raise ValueError(
                f"Параметр {parameter_name} указан несколько раз."
            )

        if parameter_value == "":
            raise ValueError(
                f"Не задано значение параметра {parameter_name}."
            )

        parsed_values[parameter_name] = parameter_value

    for parameter_name in ("of", "a"):
        if parameter_name not in parsed_values:
            raise ValueError(
                f"Не задан обязательный параметр {parameter_name}."
            )

    output_dir = Path(
        parsed_values["of"]
    ).expanduser()

    if not output_dir.is_absolute():
        raise ValueError(
            "Параметр of должен содержать полный путь "
            "к каталогу выходных файлов."
        )

    output_dir = output_dir.resolve()

    calc_mode = parse_integer(
        "a",
        parsed_values["a"],
    )

    if calc_mode < 1:
        raise ValueError(
            "Параметр a должен быть не меньше 1."
        )

    show_input_graph = (
        parse_integer(
            "ii",
            parsed_values.get("ii", "0"),
        )
        == 1
    )

    show_output_graph = (
        parse_integer(
            "io",
            parsed_values.get("io", "0"),
        )
        == 1
    )

    if "ig" in parsed_values:
        input_graph_path = Path(
            parsed_values["ig"]
        ).expanduser()

        if not input_graph_path.is_absolute():
            raise ValueError(
                "Параметр ig должен содержать полный путь "
                "к JSON-файлу входного набора графов."
            )

        input_graph_path = input_graph_path.resolve()

        if not input_graph_path.exists():
            raise ValueError(
                "Файл входного набора графов не найден: "
                f"{input_graph_path}"
            )

        if not input_graph_path.is_file():
            raise ValueError(
                "Значение параметра ig не является файлом: "
                f"{input_graph_path}"
            )

        if input_graph_path.suffix.lower() != ".json":
            raise ValueError(
                "Параметр ig должен указывать на файл "
                "с расширением .json."
            )

        return ScriptArguments(
            output_dir=output_dir,
            calc_mode=calc_mode,
            input_graph_path=input_graph_path,
            show_input_graph=show_input_graph,
            show_output_graph=show_output_graph,
        )

    if "m" not in parsed_values:
        raise ValueError(
            "Не задан обязательный параметр m. "
            "Укажите m:Value или ig:полный_путь_к_JSON."
        )

    mode = parse_integer(
        "m",
        parsed_values["m"],
    )

    if mode < 0:
        raise ValueError(
            "Параметр m не может быть отрицательным."
        )

    if mode >= 1:
        return ScriptArguments(
            output_dir=output_dir,
            calc_mode=calc_mode,
            mode=mode,
            show_input_graph=show_input_graph,
            show_output_graph=show_output_graph,
        )

    random_graph_parameters = (
        "pn",
        "gd",
        "cn",
        "ev",
        "ep",
        "re",
    )

    for parameter_name in random_graph_parameters:
        if parameter_name not in parsed_values:
            raise ValueError(
                f"При m:0 необходимо задать параметр "
                f"{parameter_name}."
            )

    main_nodes_number = parse_integer(
        "pn",
        parsed_values["pn"],
    )
    graph_depth = parse_integer(
        "gd",
        parsed_values["gd"],
    )
    children_number = parse_integer(
        "cn",
        parsed_values["cn"],
    )
    error_value = parse_integer(
        "ev",
        parsed_values["ev"],
    )
    error_parameter = parse_integer(
        "ep",
        parsed_values["ep"],
    )
    max_m = parse_integer(
        "re",
        parsed_values["re"],
    )

    if main_nodes_number < 0:
        raise ValueError(
            "Параметр pn не может быть отрицательным."
        )

    if graph_depth < 0:
        raise ValueError(
            "Параметр gd не может быть отрицательным."
        )

    if children_number < 0:
        raise ValueError(
            "Параметр cn не может быть отрицательным."
        )

    if max_m < 1:
        raise ValueError(
            "Параметр re должен быть не меньше 1."
        )

    return ScriptArguments(
        output_dir=output_dir,
        calc_mode=calc_mode,
        mode=mode,
        show_input_graph=show_input_graph,
        show_output_graph=show_output_graph,
        main_nodes_number=main_nodes_number,
        graph_depth=graph_depth,
        children_number=children_number,
        error_value=error_value,
        error_parameter=error_parameter,
        max_m=max_m,
    )


def _prepare_control_subgraph(
    G: nx.Graph,
) -> nx.Graph:
    """Подготавливает старый контрольный граф к GraphSet."""

    G = copy.deepcopy(G)
    us = G.graph["root"]
    G.graph["us"] = us
    G.nodes[us].pop("P", None)

    return G


def _build_control_graph_set(
    mode: int,
) -> GraphSet:
    """Создаёт набор графов из контрольного примера."""

    if mode == 1:
        subgraph = _prepare_control_subgraph(
            build_default_graph_1()
        )
    elif mode == 2:
        subgraph = _prepare_control_subgraph(
            build_default_graph_2()
        )
    else:
        raise ValueError(
            f"Контрольный пример с номером {mode} не реализован."
        )

    us = subgraph.graph["root"]
    G = nx.Graph()
    G.add_node(
        us,
        p=None,
    )
    G.graph["start"] = us
    G.graph["end"] = us
    G.graph["sg"] = 1
    G.graph["control_example"] = mode

    return GraphSet(
        G=G,
        subgraphs={us: subgraph},
    )


def _build_random_graph_set(
    arguments: ScriptArguments,
) -> GraphSet:
    """Генерирует основной и подчинённые графы."""

    pn = int(arguments.main_nodes_number or 0)
    gd = int(arguments.graph_depth or 0)
    cn = int(arguments.children_number or 0)
    re = int(arguments.max_m or 1)

    G = nx.Graph()
    subgraphs: dict[str, nx.Graph] = {}
    main_nodes = []

    for index in range(1, pn + 1):
        us = f"УС{index}"
        main_nodes.append(us)

        effective_depth = gd
        effective_children = cn

        if cn == 0:
            effective_depth = 0

        subgraph = generate_random_tree(
            max_depth=effective_depth,
            max_children=effective_children,
            error_parametr=0,
            error_value=0,
            e=1,
            re=re,
        )

        subgraph = GraphSet._prepare_subgraph(
            G=subgraph,
            us=us,
        )

        subgraphs[us] = subgraph

        G.add_node(
            us,
            p=None,
        )

    for index, (u, v) in enumerate(
        zip(main_nodes, main_nodes[1:]),
        start=1,
    ):
        G.add_edge(
            u,
            v,
            name=f"ЛС{index}",
            p=DEFAULT_LINE_RELIABILITY,
        )

    G.graph["start"] = (
        main_nodes[0]
        if main_nodes
        else None
    )
    G.graph["end"] = (
        main_nodes[-1]
        if main_nodes
        else None
    )
    G.graph["sg"] = len(main_nodes)

    graph_set = GraphSet(
        G=G,
        subgraphs=subgraphs,
    )

    _distort_graph_set(
        graph_set,
        error_parameter=arguments.error_parameter,
        error_value=arguments.error_value,
    )

    return graph_set


def _distort_graph_set(
    graph_set: GraphSet,
    error_parameter: int,
    error_value: int,
) -> None:
    """Создаёт по одной случайной ошибке заданных режимов."""

    properties: list[tuple[dict, str]] = []

    for _, attrs in graph_set.G.nodes(data=True):
        if "p" in attrs:
            properties.append((attrs, "p"))

    for _, _, attrs in graph_set.G.edges(data=True):
        for name in ("name", "p"):
            if name in attrs:
                properties.append((attrs, name))

    for subgraph in graph_set.subgraphs.values():
        for node, attrs in subgraph.nodes(data=True):
            if node == subgraph.graph.get("root"):
                continue

            for name in ("k", "m", "to", "tb"):
                if name in attrs:
                    properties.append((attrs, name))

    count_ep = 0
    count_ev = 0

    if error_parameter != 0 and properties:
        attrs, name = random.choice(properties)
        attrs.pop(name, None)
        count_ep = 1

        properties = [
            item
            for item in properties
            if item != (attrs, name)
        ]

    if error_value != 0 and properties:
        attrs, name = random.choice(properties)

        invalid_values = {
            "name": "",
            "p": -1,
            "k": 0,
            "m": 0,
            "to": 0,
            "tb": -1,
        }

        attrs[name] = invalid_values[name]
        count_ev = 1

    graph_set.G.graph["count_ep"] = count_ep
    graph_set.G.graph["count_ev"] = count_ev

    logger.info(
        "Искажение набора графов завершено: "
        "count_ep=%d, count_ev=%d",
        count_ep,
        count_ev,
    )


def _encode_graph(
    G: nx.Graph,
) -> dict[str, Any]:
    """Преобразует NetworkX-граф в JSON-структуру."""

    return nx.node_link_data(G)


def _decode_graph(
    graph_data: dict[str, Any],
) -> nx.Graph:
    """Восстанавливает NetworkX-граф из JSON-структуры."""

    if not isinstance(graph_data, dict):
        raise ValueError(
            "Описание графа в JSON должно быть объектом."
        )

    normalized_data = copy.deepcopy(graph_data)

    if (
        "links" in normalized_data
        and "edges" not in normalized_data
    ):
        normalized_data["edges"] = normalized_data.pop("links")

    if "nodes" not in normalized_data:
        raise ValueError(
            "В описании графа отсутствует список nodes."
        )

    if "edges" not in normalized_data:
        raise ValueError(
            "В описании графа отсутствует список edges."
        )

    try:
        return nx.node_link_graph(
            normalized_data,
            edges="edges",
        )
    except TypeError:
        return nx.node_link_graph(normalized_data)
    except (KeyError, ValueError) as error:
        raise ValueError(
            "Не удалось восстановить граф из JSON: "
            f"{error}"
        ) from error


def save_graph_set_json(
    graph_set: GraphSet,
    file_name: str,
    output_dir: str | Path,
) -> Path:
    """Сохраняет основной и подчинённые графы в JSON."""

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = output_dir / file_name

    graph_data = {
        "format": "graph_set",
        "main_graph": _encode_graph(graph_set.G),
        "subgraphs": {
            us: _encode_graph(subgraph)
            for us, subgraph in graph_set.subgraphs.items()
        },
    }

    output_path.write_text(
        json.dumps(
            graph_data,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )

    logger.info(
        "Набор графов сохранён в JSON: "
        "file=%s, main_nodes=%d, subgraphs=%d",
        output_path.resolve(),
        graph_set.G.number_of_nodes(),
        len(graph_set.subgraphs),
    )

    return output_path


def load_graph_set_json(
    file_path: str | Path,
) -> GraphSet:
    """Загружает основной и подчинённые графы из JSON."""

    file_path = Path(file_path)

    try:
        graph_data = json.loads(
            file_path.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as error:
        raise ValueError(
            "Файл входного набора графов содержит "
            f"некорректный JSON: {error.msg}."
        ) from error
    except OSError as error:
        raise OSError(
            "Не удалось прочитать JSON-файл набора графов: "
            f"{error}"
        ) from error

    if not isinstance(graph_data, dict):
        raise ValueError(
            "Корневой элемент JSON должен быть объектом."
        )

    if "main_graph" in graph_data:
        G = _decode_graph(graph_data["main_graph"])

        subgraphs_data = graph_data.get(
            "subgraphs",
            {},
        )

        if not isinstance(subgraphs_data, dict):
            raise ValueError(
                "Поле subgraphs должно быть объектом."
            )

        subgraphs = {
            str(us): _decode_graph(subgraph_data)
            for us, subgraph_data in subgraphs_data.items()
        }
    else:
        # Поддержка старого JSON, содержащего один граф.
        G = _decode_graph(graph_data)
        subgraphs = {}

    graph_set = GraphSet(
        G=G,
        subgraphs=subgraphs,
    )

    _normalize_probability_storage(graph_set)

    logger.info(
        "Набор графов загружен из JSON: "
        "file=%s, main_nodes=%d, subgraphs=%d",
        file_path.resolve(),
        G.number_of_nodes(),
        len(subgraphs),
    )

    return graph_set


def _normalize_probability(
    value: Any,
) -> Any:
    """Переводит корректную вероятность в целый масштаб."""

    if value is None or isinstance(value, bool):
        return value

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        if 0 <= value <= 1:
            return int(value * PROBABILITY_SCALE)

        if 0 <= value <= PROBABILITY_SCALE:
            return int(value)

    return value


def _normalize_probability_storage(
    graph_set: GraphSet,
) -> None:
    """Нормализует вероятности основного графа."""

    for _, attrs in graph_set.G.nodes(data=True):
        if "p" in attrs:
            attrs["p"] = _normalize_probability(attrs["p"])

    for _, _, attrs in graph_set.G.edges(data=True):
        if "p" in attrs:
            attrs["p"] = _normalize_probability(attrs["p"])

    if "P" in graph_set.G.graph:
        graph_set.G.graph["P"] = _normalize_probability(
            graph_set.G.graph["P"]
        )


def _validate_probability(
    value: Any,
    description: str,
    allow_none: bool = False,
) -> None:
    """Проверяет целочисленное представление вероятности."""

    if value is None and allow_none:
        return

    if (
        not isinstance(value, int)
        or isinstance(value, bool)
    ):
        raise ValueError(
            f"{description} должна быть целым числом. "
            f"Текущее значение: {value!r}."
        )

    if not 0 <= value <= PROBABILITY_SCALE:
        raise ValueError(
            f"{description} должна находиться в диапазоне "
            f"от 0 до {PROBABILITY_SCALE}. "
            f"Текущее значение: {value}."
        )


def validate_graph_set(
    graph_set: GraphSet,
) -> bool:
    """Проверяет основной и все подчинённые графы."""

    G = graph_set.G

    if G.number_of_nodes() == 0:
        raise ValueError(
            "Основной граф не содержит узлов."
        )

    if not nx.is_tree(G):
        raise ValueError(
            "Основной граф должен быть связным "
            "и не содержать циклов."
        )

    if G.number_of_nodes() > 1:
        end_nodes = 0

        for node in G.nodes:
            degree = G.degree[node]

            if degree == 1:
                end_nodes += 1
            elif degree != 2:
                raise ValueError(
                    "Основной граф должен быть линейным."
                )

        if end_nodes != 2:
            raise ValueError(
                "Основной граф должен иметь два конечных узла."
            )

    for node, attrs in G.nodes(data=True):
        if "p" not in attrs:
            raise ValueError(
                f"Узел {node!r} не имеет свойства p."
            )

        _validate_probability(
            attrs["p"],
            f"Надёжность p узла {node!r}",
            allow_none=(node in graph_set.subgraphs),
        )

    for u, v, attrs in G.edges(data=True):
        name = attrs.get("name")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"Ребро {u!r} -- {v!r} "
                "имеет пустое свойство name."
            )

        if "p" not in attrs:
            raise ValueError(
                f"Ребро {u!r} -- {v!r} не имеет свойства p."
            )

        _validate_probability(
            attrs["p"],
            f"Надёжность p ребра {u!r} -- {v!r}",
        )

    for us, subgraph in graph_set.subgraphs.items():
        if us not in G:
            raise ValueError(
                f"Подчинённый граф {us!r} не связан "
                "с узлом основного графа."
            )

        validate_subgraph(subgraph)

        if subgraph.graph.get("root") != us:
            raise ValueError(
                f"Корнем подчинённого графа {us!r} "
                f"должен быть узел {us!r}."
            )

    logger.info(
        "Проверка набора графов успешно завершена: "
        "main_nodes=%d, main_edges=%d, subgraphs=%d",
        G.number_of_nodes(),
        G.number_of_edges(),
        len(graph_set.subgraphs),
    )

    return True


def build_input_graph(
    arguments: ScriptArguments,
) -> GraphSet:
    """Создаёт или загружает входной набор графов."""

    if arguments.input_graph_path is not None:
        return load_graph_set_json(
            arguments.input_graph_path
        )

    if arguments.mode == 0:
        graph_set = _build_random_graph_set(arguments)

        logger.info(
            "Выбран режим генерации случайного набора графов"
        )

        return graph_set

    if arguments.mode is not None:
        graph_set = _build_control_graph_set(
            arguments.mode
        )

        logger.info(
            "Выбран контрольный пример №%d",
            arguments.mode,
        )

        return graph_set

    raise ValueError(
        "Не задан источник входного набора графов."
    )


def _normalize_calculated_subgraph(
    G: nx.Graph,
) -> None:
    """Приводит результаты алгоритма к целым числам."""

    root = G.graph.get("root")

    for node, attrs in G.nodes(data=True):
        probability_names = (
            ("P",)
            if node == root
            else ("IP", "IRP", "CP", "CRP")
        )

        for name in probability_names:
            if name in attrs:
                attrs[name] = int(attrs[name])


def calculate_graph_set(
    graph_set: GraphSet,
    calc_mode: int,
) -> GraphSet:
    """Рассчитывает подчинённые и основной графы."""

    calculated_set = copy.deepcopy(graph_set)

    for us, subgraph in calculated_set.subgraphs.items():
        if calc_mode == 2:
            calculated_subgraph = calc_reliability(
                subgraph
            )
        else:
            calculated_subgraph = calc_reliability_simple(
                subgraph
            )

        _normalize_calculated_subgraph(
            calculated_subgraph
        )

        root = calculated_subgraph.graph["root"]
        p = calculated_subgraph.nodes[root]["P"]

        _validate_probability(
            p,
            f"Надёжность подчинённого графа {us!r}",
        )

        calculated_set.subgraphs[us] = calculated_subgraph
        calculated_set.G.nodes[us]["p"] = p

    calculated_set.G = calc_opcd_reliability(
        calculated_set.G
    )
    calculated_set.G.graph["P"] = int(
        calculated_set.G.graph["P"]
    )

    _validate_probability(
        calculated_set.G.graph["P"],
        "Итоговая надёжность P основного графа",
    )

    return calculated_set


def combine_graph_set(
    graph_set: GraphSet,
    calculated: bool = False,
) -> nx.Graph:
    """Объединяет набор графов для вывода одним графом."""

    combined_graph = copy.deepcopy(graph_set.G)

    for subgraph in graph_set.subgraphs.values():
        combined_graph = nx.compose(
            combined_graph,
            copy.deepcopy(subgraph),
        )

    combined_graph.graph.update(graph_set.G.graph)

    root = graph_set.G.graph.get("start")

    if root not in combined_graph:
        root = (
            next(iter(combined_graph.nodes))
            if combined_graph.number_of_nodes() > 0
            else None
        )

    combined_graph.graph["root"] = root
    combined_graph.graph["count_ep"] = graph_set.G.graph.get(
        "count_ep",
        0,
    )
    combined_graph.graph["count_ev"] = graph_set.G.graph.get(
        "count_ev",
        0,
    )

    if calculated and root is not None:
        for us, attrs in graph_set.G.nodes(data=True):
            p = attrs.get("p")

            combined_graph.nodes[us].pop("P", None)

            if p is None:
                continue

            combined_graph.nodes[us]["p"] = p

    elif root is not None:
        for us in graph_set.G.nodes:
            combined_graph.nodes[us].pop("P", None)

    return combined_graph


def get_error_code(
    error: Exception,
) -> str:
    """Возвращает код ошибки для итогового отчёта."""

    if isinstance(error, nx.NetworkXException):
        return "E2001"

    if isinstance(error, ValueError):
        return "E1001"

    if isinstance(error, OSError):
        return "E3001"

    return "E9999"


def run(
    arguments: ScriptArguments,
) -> list[Path]:
    """Выполняет основной сценарий работы скрипта."""

    start_time = datetime.now()
    start_counter = perf_counter()
    output_dir = arguments.output_dir

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger.info(
        "Запущен скрипт расчёта надёжности: "
        "version=%s, algorithm=%d, mode=%s, "
        "input_graph=%s, output_dir=%s",
        SCRIPT_VERSION,
        arguments.calc_mode,
        arguments.mode,
        arguments.input_graph_path,
        output_dir,
    )

    created_files: list[Path] = []
    input_display_graph: nx.Graph | None = None

    try:
        graph_set = build_input_graph(arguments)
        _normalize_probability_storage(graph_set)

        input_display_graph = combine_graph_set(graph_set)

        input_graph_path = Path(
            draw_graph(
                input_display_graph,
                file_name=output_dir / "in_graph.png",
            )
        )
        created_files.append(input_graph_path)

        input_interactive_path = Path(
            draw_graph_interactive(
                input_display_graph,
                file_name=output_dir / "in_graph.html",
                node_size=25,
                show_window=(
                    1
                    if arguments.show_input_graph
                    else None
                ),
            )
        )
        created_files.append(input_interactive_path)

        input_json_path = save_graph_set_json(
            graph_set,
            file_name="in_graph.json",
            output_dir=output_dir,
        )
        created_files.append(input_json_path)

        input_data_path = save_input_graph_table_html(
            input_display_graph,
            file_name="in_data.html",
            output_dir=output_dir,
            a=arguments.calc_mode,
        )
        created_files.append(input_data_path)

        input_pdf_path = save_input_data_pdf(
            input_display_graph,
            graph_image_path=input_graph_path,
            file_name="in_data.pdf",
            output_dir=output_dir,
        )
        created_files.append(input_pdf_path)

        validate_graph_set(graph_set)

        calculated_set = calculate_graph_set(
            graph_set,
            calc_mode=arguments.calc_mode,
        )

        output_display_graph = combine_graph_set(
            calculated_set,
            calculated=True,
        )

        output_graph_path = Path(
            draw_graph(
                output_display_graph,
                file_name=output_dir / "out_graph.png",
                attr="CRP",
            )
        )
        created_files.append(output_graph_path)

        main_nodes = set(calculated_set.G.nodes)
        output_root = output_display_graph.graph.get("root")

        def output_label(
            node,
            node_data,
        ) -> str | None:
            if node == output_root:
                value = calculated_set.G.graph.get("P")
                name = "P"
            elif node in main_nodes:
                value = calculated_set.G.nodes[node].get("p")
                name = "p"
            else:
                value = node_data.get("CRP")
                name = "CRP"

            if value is None:
                return None

            return (
                f"{name}: "
                f"{value / PROBABILITY_SCALE:.7f}"
            )

        output_interactive_path = Path(
            draw_graph_interactive(
                output_display_graph,
                file_name=output_dir / "out_graph.html",
                node_size=25,
                attr=output_label,
                show_window=(
                    1
                    if arguments.show_output_graph
                    else None
                ),
            )
        )
        created_files.append(output_interactive_path)

        output_data_path = save_output_graph_table_html(
            output_display_graph,
            file_name="out_data.html",
            output_dir=output_dir,
            title=( "Таблица характеристик надёжности набора графов" ),
        )
        created_files.append(output_data_path)

        output_json_path = save_graph_set_json(
            calculated_set,
            file_name="out_graph.json",
            output_dir=output_dir,
        )
        created_files.append(output_json_path)

        end_time = datetime.now()
        elapsed_seconds = perf_counter() - start_counter

        print("\n___________________________________MARK__2__!!!!_________________________________\n")

        report_path = save_report_html(
            status="SUCCESS",
            output_dir=output_dir,
            file_name="calc_report.html",
            error_code=None,
            error_message=None,
            start_time=start_time,
            end_time=end_time,
            elapsed_seconds=elapsed_seconds,
            graph=input_display_graph,
        )
        created_files.append(report_path)

        output_pdf_path = save_output_data_pdf(
            output_display_graph,
            graph_image_path=output_graph_path,
            input_graph=input_display_graph,
            status="SUCCESS",
            error_code=None,
            error_message=None,
            start_time=start_time,
            end_time=end_time,
            elapsed_seconds=elapsed_seconds,
            file_name="out_data.pdf",
            output_dir=output_dir,
        )
        created_files.append(output_pdf_path)

        reliability = calculated_set.G.graph["P"]

        logger.info(
            "Скрипт успешно завершён: "
            "created_files=%d, reliability=%s",
            len(created_files),
            reliability,
        )

        return created_files

    except Exception as error:
        end_time = datetime.now()
        elapsed_seconds = perf_counter() - start_counter
        error_code = get_error_code(error)

        logger.error(
            "Расчёт завершён с ошибкой: "
            "code=%s, message=%s, elapsed_seconds=%.6f",
            error_code,
            error,
            elapsed_seconds,
        )

        try:
            save_report_html(
                status="ERROR",
                output_dir=output_dir,
                file_name="calc_report.html",
                error_code=error_code,
                error_message=str(error),
                start_time=start_time,
                end_time=end_time,
                elapsed_seconds=elapsed_seconds,
                graph=input_display_graph,
            )
        except Exception:
            logger.exception(
                "Не удалось сформировать отчёт об ошибке"
            )

        raise


def main(
    arguments: Sequence[str] | None = None,
) -> int:
    """Точка входа в скрипт."""

    if arguments is None:
        arguments = sys.argv[1:]

    try:
        parsed_arguments = parse_arguments(arguments)
    except ValueError as error:
        print(
            f"Ошибка входных параметров: {error}",
            file=sys.stderr,
        )
        print(
            "\nДля просмотра справки выполните:\n"
            "python -m script_1.cn_reliability_001 ?",
            file=sys.stderr,
        )
        return 1

    if parsed_arguments is None:
        return 0

    try:
        parsed_arguments.output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        setup_logger(
            parsed_arguments.output_dir
            / LOG_FILE_NAME
        )
    except OSError as error:
        print(
            "Не удалось создать каталог результатов "
            f"или файл журнала: {error}",
            file=sys.stderr,
        )
        return 1

    try:
        created_files = run(parsed_arguments)

        print()
        print("Расчёт выполнен успешно.")
        print("Созданные файлы:")

        for file_path in created_files:
            print(
                f"  {Path(file_path).resolve()}"
            )

        print(
            f"  "
            f"{(parsed_arguments.output_dir / LOG_FILE_NAME).resolve()}"
        )

        return 0

    except Exception as error:
        logger.error(
            "Скрипт завершён с ошибкой: %s",
            error,
            exc_info=False,
        )

        report_path = (
            parsed_arguments.output_dir
            / "calc_report.html"
        )

        print(
            f"Ошибка при выполнении расчёта: {error}",
            file=sys.stderr,
        )

        if report_path.exists():
            print(
                f"Отчёт об ошибке сохранён: "
                f"{report_path.resolve()}",
                file=sys.stderr,
            )
        else:
            print(
                "Отчёт об ошибке не был сформирован.",
                file=sys.stderr,
            )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())