# Скрипт расчёта пропускной способности мульти-маршрутного направления связи при канальной коммутации.
import logging
import networkx as nx
import sys

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Sequence

from .algorithm import calc_bandwidth
from .generator import (
    build_default_graph_1,
    build_default_graph_2,
    build_default_graph_3,
    generate_random_graph,
    validate_graph,
)
from .output_data import (
    draw_graph,
    draw_graph_interactive,
    save_input_graph_table_html,
    save_output_graph_table_html,
    save_report_html,
    save_graph_json,
    load_graph_json,
    save_input_data_pdf,
    save_output_data_pdf,
)

SCRIPT_NAME = "MPCD CH Bandwidth"
SCRIPT_VERSION = "1.0.0"

LOG_FILE_NAME = "calc_events.log"

logger = logging.getLogger(__name__)

HELP_TEXT = f"""
{SCRIPT_NAME}, версия {SCRIPT_VERSION}

Назначение:
    Расчёт пропускной способности мульти-маршрутного направления связи
    при канальной коммутации для подготовленного или случайно сгенерированного графа.

Формат запуска:
    python -m mpcd_ch.mpcd_ch_bandwidth_001 [параметры]

Служебные параметры:

    ver
        Вывести название и номер версии скрипта.

    ?
        Вывести название, номер версии и краткую справку.

Параметры вывода:

    ii:Value
        Открыть интерактивное представление входного графа.

        Value == 1  — открыть граф в браузере;
        Value != 1  — не открывать.

        Параметр необязательный.
        Значение по умолчанию: 0.

    io:Value
        Открыть интерактивное представление выходного графа.

        Value == 1  — открыть граф в браузере;
        Value != 1  — не открывать.

        Параметр необязательный.
        Значение по умолчанию: 0.

    of:Value
        Полный путь к каталогу выходных файлов.

        Параметр обязательный.

Параметры режима расчёта:

    a:Value
        Номер алгоритма, используемого при расчёте (Value >= 1).

        Параметр обязательный.

    m:Value
        Режим выполнения расчёта.

        Value == 0 — генерация случайного графа;
        Value == 1 — первый подготовленный граф;
        Value == 2 — второй подготовленный граф;
        Value == 3 — третий подготовленный граф.

        Параметр обязательный.

Параметры генерации случайного графа:

    Следующие параметры обязательны только при -m:0.

    pn:Value
        Максимальное количество узлов в графе.

        Value >= 2.

    pe:Value
        Максимальное количество рёбер в графе.

        Value >= pn - 1.

    ev:Value
        Режим генерации ошибок в значениях параметров рёбер.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    ep:Value
        Режим генерации ошибок в составе параметров рёбер.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    bl:Value
        Минимальное значение пропускной способности ребра (LP).

        Value >= 0.

    bh:Value
        Максимальное значение пропускной способности ребра (LP).

        Value > 0.
        bh должно быть больше bl.

Примеры:

    Показать версию:

        python -m mpcd_ch.mpcd_ch_bandwidth_001 ver

    Показать справку:

        python -m mpcd_ch.mpcd_ch_bandwidth_001 ?

    Выполнить расчёт для первого подготовленного графа:

        python -m mpcd_ch.mpcd_ch_bandwidth_001
            a:1
            m:1
            of:C:\\Results\\MPCD_CH

    Выполнить расчёт для второго подготовленного графа
    и открыть оба интерактивных графа:

        python -m mpcd_ch.mpcd_ch_bandwidth_001
            a:1
            m:2
            ii:1
            io:1
            of:C:\\Results\\MPCD_CH

    Сгенерировать случайный граф:

        python -m mpcd_ch.mpcd_ch_bandwidth_001
            a:1
            m:0
            pn:10
            pe:15
            ev:0
            ep:0
            bl:10
            bh:100
            ii:1
            io:1
            of:C:\\Results\\MPCD_CH
""".strip()


@dataclass(frozen=True)
class ScriptArguments:
    """
    Проверенные входные параметры скрипта.
    """

    output_dir: Path
    algorithm: int
    mode: int

    show_input_graph: bool = False
    show_output_graph: bool = False

    input_graph_path: Path | None = None

    num_nodes: int | None = None
    num_edges: int | None = None
    error_value: int = 0
    error_parameter: int = 0
    lp_min: int | None = None
    lp_max: int | None = None


def setup_logger(
    log_path: str | Path,
) -> logging.Logger:
    """
    Настраивает журналирование скрипта.

    Логи записываются:
    - в указанный файл;
    - в консоль.
    """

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
    """
    Преобразует значение параметра в целое число.
    """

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
    """
    Разбирает аргументы командной строки.

    Если задан параметр ig, граф загружается из JSON,
    а параметры m, pn, pe, ev, ep, bl, bh игнорируются.

    Возвращает None, если были запрошены
    версия или справка.
    """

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
        "pe",
        "ev",
        "ep",
        "bl",
        "bh",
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

    # Параметры of и a обязательны всегда.
    if "of" not in parsed_values:
        raise ValueError(
            "Не задан обязательный параметр of."
        )

    if "a" not in parsed_values:
        raise ValueError(
            "Не задан обязательный параметр a."
        )

    output_dir = Path(
        parsed_values["of"]
    ).expanduser().resolve()

    algorithm = parse_integer(
        "a",
        parsed_values["a"],
    )

    if algorithm < 1:
        raise ValueError(
            "Параметр a должен быть >= 1."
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

    # Параметр ig имеет приоритет над всеми параметрами,
    # отвечающими за создание входного графа.
    if "ig" in parsed_values:
        input_graph_path = Path(
            parsed_values["ig"]
        ).expanduser()

        if not input_graph_path.is_absolute():
            raise ValueError(
                "Параметр ig должен содержать полный путь "
                "к JSON-файлу входного графа."
            )

        input_graph_path = input_graph_path.resolve()

        if not input_graph_path.exists():
            raise ValueError(
                "Файл входного графа не найден: "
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
            algorithm=algorithm,
            mode=None,
            input_graph_path=input_graph_path,
            show_input_graph=show_input_graph,
            show_output_graph=show_output_graph,
        )

    # Если ig отсутствует, параметр m обязателен.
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

    # Подготовленные графы.
    if mode != 0:
        if mode not in (1, 2, 3):
            raise ValueError(
                "В текущей реализации подготовлены только "
                "режимы m:1, m:2 и m:3."
            )

        return ScriptArguments(
            output_dir=output_dir,
            algorithm=algorithm,
            mode=mode,
            input_graph_path=None,
            show_input_graph=show_input_graph,
            show_output_graph=show_output_graph,
        )

    # Параметры случайной генерации проверяются
    # только при отсутствии ig и при m:0.
    random_graph_parameters = [
        "pn",
        "pe",
        "ev",
        "ep",
        "bl",
        "bh",
    ]

    for parameter_name in random_graph_parameters:
        if parameter_name not in parsed_values:
            raise ValueError(
                f"При m:0 необходимо задать параметр "
                f"{parameter_name}."
            )

    num_nodes = parse_integer(
        "pn",
        parsed_values["pn"],
    )

    num_edges = parse_integer(
        "pe",
        parsed_values["pe"],
    )

    error_value = parse_integer(
        "ev",
        parsed_values["ev"],
    )

    error_parameter = parse_integer(
        "ep",
        parsed_values["ep"],
    )

    lp_min = parse_integer(
        "bl",
        parsed_values["bl"],
    )

    lp_max = parse_integer(
        "bh",
        parsed_values["bh"],
    )

    if num_nodes < 2:
        raise ValueError(
            "Параметр pn должен быть >= 2."
        )

    if num_edges < num_nodes - 1:
        raise ValueError(
            f"Параметр pe должен быть >= {num_nodes - 1} "
            f"(для связности графа)."
        )

    if lp_min < 0:
        raise ValueError(
            "Параметр bl должен быть >= 0."
        )

    if lp_max <= 0:
        raise ValueError(
            "Параметр bh должен быть > 0."
        )

    if lp_max <= lp_min:
        raise ValueError(
            "Параметр bh должен быть больше bl."
        )

    if error_parameter < 0:
        raise ValueError(
            "Параметр ep должен быть >= 0."
        )

    if error_value < 0:
        raise ValueError(
            "Параметр ev должен быть >= 0."
        )

    return ScriptArguments(
        output_dir=output_dir,
        algorithm=algorithm,
        mode=mode,
        input_graph_path=None,
        show_input_graph=show_input_graph,
        show_output_graph=show_output_graph,
        num_nodes=num_nodes,
        num_edges=num_edges,
        error_value=error_value,
        error_parameter=error_parameter,
        lp_min=lp_min,
        lp_max=lp_max,
    )


def build_input_graph(
    arguments: ScriptArguments,
) -> nx.Graph:
    """
    Создаёт или загружает входной граф.

    При наличии input_graph_path граф загружается
    из JSON-файла. Параметр mode и параметры
    генерации в этом случае не используются.
    """

    if arguments.input_graph_path is not None:
        graph = load_graph_json(
            arguments.input_graph_path
        )

        logger.info(
            "Входной граф загружен из JSON-файла: "
            "file=%s, nodes=%d, edges=%d",
            arguments.input_graph_path,
            graph.number_of_nodes(),
            graph.number_of_edges(),
        )

        return graph

    if arguments.mode == 0:
        graph = generate_random_graph(
            num_nodes=arguments.num_nodes,
            num_edges=arguments.num_edges,
            error_parameter=arguments.error_parameter,
            error_value=arguments.error_value,
            lp_min=arguments.lp_min,
            lp_max=arguments.lp_max,
        )

        logger.info(
            "Выбран режим генерации случайного графа"
        )

        return graph

    if arguments.mode == 1:
        graph = build_default_graph_1()

        logger.info(
            "Выбран подготовленный граф №1"
        )

        return graph

    if arguments.mode == 2:
        graph = build_default_graph_2()

        logger.info(
            "Выбран подготовленный граф №2"
        )

        return graph

    if arguments.mode == 3:
        graph = build_default_graph_3()

        logger.info(
            "Выбран подготовленный граф №3"
        )

        return graph

    raise ValueError(
        "Не задан источник входного графа. "
        "Укажите параметр ig или корректный режим m."
    )


def get_error_code(error: Exception) -> str:
    """
    Возвращает код ошибки для итогового отчёта.
    """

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
    """
    Выполняет основной сценарий работы скрипта.
    """
    start_time = datetime.now()
    start_counter = perf_counter()

    output_dir = arguments.output_dir

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger.info(
        "Запущен скрипт расчёта пропускной способности (канальная коммутация): "
        "version=%s, algorithm=%s, mode=%s, input_graph=%s, output_dir=%s",
        SCRIPT_VERSION,
        arguments.algorithm,
        arguments.mode,
        arguments.input_graph_path,
        output_dir,
    )

    created_files: list[Path] = []

    graph = build_input_graph(arguments)

    try:
        # Входной граф
        input_graph_path = Path(
            draw_graph(
                graph,
                file_name=str(
                    output_dir / "in_graph.png"
                ),
                edge_label="LP",
                highlight_path=False,
            )
        )

        created_files.append(input_graph_path)

        input_interactive_path = Path(
            draw_graph_interactive(
                graph,
                file_name=str(
                    output_dir
                    / "in_graph.html"
                ),
                node_size=25,
                edge_label="LP",
                highlight_path=False,
                show_window=(
                    1
                    if arguments.show_input_graph
                    else None
                ),
            )
        )

        created_files.append(input_interactive_path)

        save_graph_path = save_graph_json(
            graph,
            file_name="in_graph.json",
            output_dir=output_dir,
        )
        created_files.append(save_graph_path)

        input_data_path = save_input_graph_table_html(
            graph,
            file_name="in_data.html",
            output_dir=output_dir,
        )

        created_files.append(input_data_path)

        input_data_pdf_path = save_input_data_pdf(
            graph,
            graph_image_path=input_graph_path,
            file_name="in_data.pdf",
            output_dir=output_dir,
        )
        created_files.append(input_data_pdf_path)

        validate_graph(graph)

        # Расчет
        calculated_graph = calc_bandwidth(graph)

        path = calculated_graph.graph.get("path", [])
        bandwidth = calculated_graph.graph.get("P")

        # Выходной граф с подсветкой пути
        output_graph_path = Path(
            draw_graph(
                calculated_graph,
                file_name=str(
                    output_dir / "out_graph.png"
                ),
                edge_label="LP",
                highlight_path=True,
                path=path,
                show_bandwidth=True,
            )
        )

        created_files.append(output_graph_path)

        output_interactive_path = Path(
            draw_graph_interactive(
                calculated_graph,
                file_name=str(
                    output_dir
                    / "out_graph.html"
                ),
                node_size=25,
                edge_label="LP",
                highlight_path=True,
                path=path,
                show_bandwidth=True,
                show_window=(
                    1
                    if arguments.show_output_graph
                    else None
                ),
            )
        )

        created_files.append(
            output_interactive_path
        )

        output_data_path = save_output_graph_table_html(
            calculated_graph,
            file_name="out_data.html",
            output_dir=output_dir,
            title=(
                "Таблица характеристик пропускной способности "
                "мульти-маршрутного направления связи (канальная коммутация)"
            ),
            path=path,
        )

        created_files.append(output_data_path)

        save_graph_path = save_graph_json(
            calculated_graph,
            file_name="out_graph.json",
            output_dir=output_dir,
        )

        created_files.append(save_graph_path)

        end_time = datetime.now()
        elapsed_seconds = perf_counter() - start_counter

        report_path = save_report_html(
            status="SUCCESS",
            output_dir=output_dir,
            file_name="calc_report.html",
            error_code=None,
            error_message=None,
            start_time=start_time,
            end_time=end_time,
            elapsed_seconds=elapsed_seconds,
            graph=graph,
            bandwidth=bandwidth,
            path=path,
        )

        created_files.append(report_path)

        output_pdf_path = save_output_data_pdf(
            calculated_graph,
            graph_image_path=output_graph_path,
            input_graph=graph,
            status="SUCCESS",
            error_code=None,
            error_message=None,
            start_time=start_time,
            end_time=end_time,
            elapsed_seconds=elapsed_seconds,
            file_name="out_data.pdf",
            output_dir=output_dir,
            bandwidth=bandwidth,
            path=path,
        )

        created_files.append(output_pdf_path)

        logger.info(
            "Скрипт успешно завершён: "
            "created_files=%d, bandwidth=%s, path=%s",
            len(created_files),
            bandwidth,
            path,
        )

        return created_files

    except Exception as error:
        end_time = datetime.now()
        elapsed_seconds = (
            perf_counter() - start_counter
        )

        error_code = get_error_code(error)

        logger.error(
            "Расчёт завершён с ошибкой: "
            "code=%s, message=%s, "
            "elapsed_seconds=%.6f",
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
                graph=graph,
                bandwidth=None,
                path=None,
            )

        except Exception:
            logger.exception(
                "Не удалось сформировать отчёт об ошибке"
            )

        raise


def main(
    arguments: Sequence[str] | None = None,
) -> int:
    """
    Точка входа в скрипт.
    """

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
            "python -m mpcd_ch.mpcd_ch_bandwidth_001 ?",
            file=sys.stderr,
        )

        return 1

    # Был выполнен ver или ?.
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