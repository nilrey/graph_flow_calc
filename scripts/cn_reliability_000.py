# script/cn_reliability_001.py
# This script defines the algorithm for calculating 
# the reliability of a communication node.
import logging

from pathlib import Path
from .algorithm import (
    calc_reliability,
    )
from .output_data import (
    draw_graph,
    draw_graph_interactive,
    save_graph_table_html,
    save_report_html,
    )
from .generator import (
    build_default_graph_1,
    build_default_graph_2,
    validate_graph,
    generate_random_tree,
    )


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "result"
LOG_PATH = OUTPUT_DIR / "calc_events.log"


def setup_logger(
    log_path: str | Path,
) -> logging.Logger:
    """
    Настраивает журналирование скрипта.

    Логи записываются:
    - в указанный файл;
    - в консоль.

    Повторный вызов функции не создаёт дублирующиеся обработчики.
    """

    log_path = Path(log_path).resolve()

    log_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Удаляем ранее добавленные обработчики,
    # чтобы сообщения не дублировались.
    logger.handlers.clear()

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

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(
        "Логирование настроено: file=%s",
        log_path,
    )

    return logger


logger = setup_logger(LOG_PATH)

# Main function for run script
def run():
    """
    Демонстрационный запуск скрипта.

    Проверяет:
    - построение тестовых графов;
    - валидацию графов;
    - сохранение входных PNG;
    - сохранение входных HTML;
    - выполнение расчёта;
    - сохранение выходных PNG;
    - сохранение выходных HTML;
    - сохранение отчёта.
    """

    base_output_dir = Path("results")
    base_output_dir.mkdir(parents=True, exist_ok=True)


    test_graphs = [
        ("graph_depth_1", build_default_graph_1()),
        ("graph_depth_more_than_1", build_default_graph_2()),
        ("graph_generated", generate_random_tree(4, 5)),
    ]

    created_files = []

    try:
        for graph_name, G in test_graphs:
            graph_output_dir = base_output_dir / graph_name
            graph_output_dir.mkdir(parents=True, exist_ok=True)

            validate_graph(G)

            input_graph_path = draw_graph(
                G,
                file_name=str(graph_output_dir / "input_graph.png"),
                show_window=1,
            )

            input_interactive_graph_path = draw_graph_interactive(
                G,
                file_name=str(graph_output_dir / "input_graph_interactive.html"),
                node_size=25,
            )

            input_data_path = save_graph_table_html(
                G,
                file_name="input_data.html",
                output_dir=graph_output_dir,
                title="Табличное представление входных данных графа",
            )

            G = calc_reliability(G)

            output_graph_path = draw_graph(
                G,
                file_name=str(graph_output_dir / "output_graph.png"),
                attr='CRP'
            )

                        # для лямбда функции
            def label_value(n, d):
                if n == G.graph['root']:
                    return f"P: {float(d['P']):.2f}"
                return f"CRP: {float(d['CRP']):.2f}"

            output_interactive_graph_path = draw_graph_interactive(
                G,
                file_name=str(graph_output_dir / "output_graph_interactive.html"),
                node_size=25,
                attr=label_value,
                show_window=True,
            )

            output_data_path = save_graph_table_html(
                G,
                file_name="out_data.html",
                output_dir=graph_output_dir,
                title="Табличное представление выходных данных графа",
            )

            created_files.extend([
                input_graph_path,
                input_data_path,
                output_graph_path,
                output_data_path,
                input_interactive_graph_path,
                output_interactive_graph_path,
            ])

        report_path = save_report_html(
            status="SUCCESS",
            message="Расчёт выполнен успешно для всех тестовых графов.",
            output_dir=base_output_dir,
            file_name="calculation_report.html",
        )

        created_files.append(report_path)

        print("Расчёт выполнен успешно.")
        print("Созданные файлы:")

        for file_path in created_files:
            print(file_path)

        return created_files

    except Exception as error:
        report_path = save_report_html(
            status="ERROR",
            message=str(error),
            output_dir=base_output_dir,
            file_name="calculation_report.html",
        )

        print("Ошибка при выполнении расчёта:")
        print(error)
        print("Отчёт сохранён:", report_path)

        raise


if __name__ == "__main__":
    run()