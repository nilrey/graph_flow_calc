# Скрипт расчёта надёжности узла связи.
import logging
import networkx as nx
import sys

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Sequence


from .algorithm import calc_reliability, calc_reliability_simple
from .generator import (
    build_default_graph_1,
    build_default_graph_2,
    generate_random_tree,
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


SCRIPT_NAME = "CN Reliability"
SCRIPT_VERSION = "1.0.0"

LOG_FILE_NAME = "calc_events.log"

logger = logging.getLogger(__name__)


HELP_TEXT = f"""
{SCRIPT_NAME}, версия {SCRIPT_VERSION}

Назначение:
    Расчёт надёжности узла связи для подготовленного
    или случайно сгенерированного графа.

Формат запуска:
    python -m scripts.cn_reliability_001 [параметры]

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

    m:Value
        Режим выполнения расчёта.

        Value == 0 — генерация случайного графа;
        Value == 1 — первый подготовленный граф;
        Value == 2 — второй подготовленный граф.

        Параметр обязательный.

Параметры генерации случайного графа:

    Следующие параметры обязательны только при -m:0.

    gd:Value
        Максимальная глубина графа.

        Value > 0.

    cn:Value
        Максимальное количество дочерних узлов
        у одного родительского узла.

        Value > 0.

    ev:Value
        Режим генерации ошибок в значениях параметров.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    ep:Value
        Режим генерации ошибок в составе параметров.

        Value == 0 — ошибки не создаются;
        Value != 0 — ошибки создаются.

    e:Value
        Максимальное значение параметра k.

        Value > 0.

    re:Value
        Максимальное значение параметра m.

        Value > 0.
        Значение re не должно быть меньше e.

Примеры:

    Показать версию:

        python -m scripts.cn_reliability_001 ver

    Показать справку:

        python -m scripts.cn_reliability_001 ?

    Выполнить расчёт для первого подготовленного графа:

        python -m scripts.cn_reliability_001
            m:1
            of:C:\\Results\\CN

    Выполнить расчёт для второго подготовленного графа
    и открыть оба интерактивных графа:

        python -m scripts.cn_reliability_001
            m:2
            ii:1
            io:1
            of:C:\\Results\\CN

    Сгенерировать случайный граф:

        python -m scripts.cn_reliability_001
            m:0
            gd:4
            cn:5
            ev:0
            ep:0
            e:5
            re:10
            ii:1
            io:1
            of:C:\\Results\\CN
""".strip()


@dataclass(frozen=True)
class ScriptArguments:
    """
    Проверенные входные параметры скрипта.
    """

    output_dir: Path
    mode: int

    show_input_graph: bool = False
    show_output_graph: bool = False

    calc_mode: int = 1
    input_graph_path: Path | None = None

    graph_depth: int | None = None
    children_number: int | None = None

    error_value: int = 0
    error_parameter: int = 0

    max_k: int | None = None
    max_m: int | None = None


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

    # Предотвращает дублирование сообщений
    # при повторном вызове setup_logger().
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
    а параметры m, gd, cn, ev, ep, e и re игнорируются.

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
        "gd",
        "cn",
        "ev",
        "ep",
        "e",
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

    # Эти параметры нужны независимо от источника графа.
    required_common_parameters = [
        "of",
        "a",
    ]

    for parameter_name in required_common_parameters:
        if parameter_name not in parsed_values:
            raise ValueError(
                f"Не задан обязательный параметр {parameter_name}."
            )

    output_dir = Path(
        parsed_values["of"]
    ).expanduser().resolve()

    calc_mode = parse_integer(
        "a",
        parsed_values["a"],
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

        # По условию должен быть передан полный путь.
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
            calc_mode=calc_mode,
            input_graph_path=input_graph_path,
            mode=None,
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
        if mode not in (1, 2):
            raise ValueError(
                "В текущей реализации подготовлены только "
                "режимы m:1 и m:2."
            )

        return ScriptArguments(
            output_dir=output_dir,
            calc_mode=calc_mode,
            mode=mode,
            input_graph_path=None,
            show_input_graph=show_input_graph,
            show_output_graph=show_output_graph,
        )

    # Параметры случайной генерации проверяются
    # только при отсутствии ig и при m:0.
    random_graph_parameters = [
        "gd",
        "cn",
        "ev",
        "ep",
        "e",
        "re",
    ]

    for parameter_name in random_graph_parameters:
        if parameter_name not in parsed_values:
            raise ValueError(
                f"При m:0 необходимо задать параметр "
                f"{parameter_name}."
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

    max_k = parse_integer(
        "e",
        parsed_values["e"],
    )

    max_m = parse_integer(
        "re",
        parsed_values["re"],
    )

    if graph_depth <= 0:
        raise ValueError(
            "Параметр gd должен быть больше 0."
        )

    if children_number <= 0:
        raise ValueError(
            "Параметр cn должен быть больше 0."
        )

    if max_k <= 0:
        raise ValueError(
            "Параметр e должен быть больше 0."
        )

    if max_m <= 0:
        raise ValueError(
            "Параметр re должен быть больше 0."
        )
    
    if(error_parameter < 0):
        raise ValueError(
            "Параметр ep должен быть больше 0."
        )
    
    if(error_value < 0):
        raise ValueError(
            "Параметр ev должен быть больше 0."
        )

    if error_value == 0:
        max_k = 1

    if max_k > max_m:
        raise ValueError(
            "Максимальное значение параметра k (e) "
            "не может быть больше максимального значения "
            "параметра m (re)."
        )

    return ScriptArguments(
        output_dir=output_dir,
        calc_mode=calc_mode,
        input_graph_path=None,
        mode=mode,
        show_input_graph=show_input_graph,
        show_output_graph=show_output_graph,
        graph_depth=graph_depth,
        children_number=children_number,
        error_value=error_value,
        error_parameter=error_parameter,
        max_k=max_k,
        max_m=max_m,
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
        graph = generate_random_tree(
            max_depth=arguments.graph_depth,
            max_children=arguments.children_number,
            error_parametr=arguments.error_parameter,
            error_value=arguments.error_value,
            e=arguments.max_k,
            re=arguments.max_m,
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
        "Запущен скрипт расчёта надёжности: "
        "version=%s, mode=%s, input_graph=%s, output_dir=%s",
        SCRIPT_VERSION,
        arguments.mode,
        arguments.input_graph_path,
        output_dir,
    )

    created_files: list[Path] = []

    graph = build_input_graph(arguments)

    try: 
        # Сначала сохраняем входной граф.
        # Это позволяет проверить его даже в случае,
        # если валидация завершится ошибкой.
        input_graph_path = Path(
            draw_graph(
                graph,
                file_name=str(
                    output_dir / "in_graph.png"
                ),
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
            a=arguments.calc_mode,
        )

        created_files.append(input_data_path)

        input_data_pdf_path = save_input_data_pdf(
            graph,
            graph_image_path=input_graph_path,
            file_name="in_data.pdf",
            output_dir=output_dir,
        )
        created_files.append(input_data_pdf_path)

        # Проверка выполняется после создания
        # входных представлений графа.
        validate_graph(graph)

        if arguments.calc_mode == 2:
            calculated_graph = calc_reliability(graph)
        else :
            calculated_graph = calc_reliability_simple(graph)

        output_graph_path = Path(
            draw_graph(
                calculated_graph,
                file_name=str(
                    output_dir / "out_graph.png"
                ),
                attr="CRP",
            )
        )

        created_files.append(output_graph_path)

        def output_label(
            node,
            node_data,
        ) -> str | None:
            """
            Возвращает подпись вычисленного параметра узла.
            """

            if node == calculated_graph.graph.get("root"):
                reliability = node_data.get("P")

                if reliability is None:
                    return None
                
                reliability = int(reliability/100000)/100

                return f"  P: {float(reliability):.2f}"

            crp = node_data.get("CRP")

            if crp is None:
                return None
            
            crp = int(crp/100000)/100

            return f"CRP: {float(crp):.2f}"

        output_interactive_path = Path(
            draw_graph_interactive(
                calculated_graph,
                file_name=str(
                    output_dir
                    / "out_graph.html"
                ),
                node_size=25,
                attr=output_label,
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
                "Таблица характеристик "
                "надежности узла связи"
            ),
        )

        save_graph_path = save_graph_json(
            calculated_graph,
            file_name="out_graph.json",
            output_dir=output_dir,
            )

        created_files.append(output_data_path)

        root = calculated_graph.graph.get("root")
        reliability = calculated_graph.nodes[root].get(
            "P"
        )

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
        )

        created_files.append(output_pdf_path)

        logger.info(
            "Скрипт успешно завершён: "
            "created_files=%d, reliability=%s",
            len(created_files),
            reliability,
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
            "python -m scripts.cn_reliability_001 ?",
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