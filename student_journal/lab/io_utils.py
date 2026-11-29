"""Чтение, запись CSV и форматирование табличного вывода."""  # Докстринг модуля: описывает назначение файла

from __future__ import annotations  # Включает отложенную обработку аннотаций типов

import csv  # Встроенный модуль Python для корректного чтения и записи CSV-файлов
from pathlib import Path  # Удобный объектно-ориентированный путь к файлам и папкам

from lab.errors import FileOperationError, ValidationError  # Импортируем свои исключения
from lab.models import Student, validate_grade_value, validate_student_id, validate_student_name  # Импортируем модель и проверки
from lab.processing import sort_students  # Импортируем сортировку для экспорта ТОП-N


def parse_grade_token(raw_value: str | None) -> int | None:  # Превращает ячейку CSV в int (0..100) или None
    """Преобразует строковую ячейку CSV в оценку (int 0..100) или None."""  # Докстринг функции
    if raw_value is None:  # Если ячейка равна None...
        return None  # ...возвращаем None (пустая оценка)
    text = raw_value.strip()  # Убираем пробелы по краям строки
    if text == "" or text == "-":  # Пустая ячейка или прочерк означает отсутствие оценки
        return None  # Возвращаем None
    try:  # Пробуем превратить строку в целое число
        value = int(text)  # Конвертируем текст в int
    except ValueError as exc:  # Если в строке буквы или дробь...
        raise ValidationError(f"Оценка {text!r} не является целым числом.") from exc  # ...выбрасываем ValidationError
    return validate_grade_value(value)  # Проверяем диапазон 0..100 и возвращаем оценку


def _is_header_row(row: list[str]) -> bool:  # Вспомогательная функция: проверяет, заголовок ли это (id, name, ...)
    """Определяет, является ли первая строка заголовком таблицы."""  # Докстринг функции
    if len(row) < 2:  # В строке должно быть минимум два столбца
        return False  # Иначе это точно не стандартный заголовок
    first = row[0].strip().lower()  # Первый столбец в нижнем регистре без пробелов
    second = row[1].strip().lower()  # Второй столбец в нижнем регистре без пробелов
    return first in {"id", "student_id"} and second in {"name", "fio", "фио"}  # Возвращает True, если похоже на шапку таблицы


def load_students_csv(file_path: str | Path) -> list[Student]:  # Загружает студентов из CSV-файла
    """Загружает список студентов из CSV-файла (с заголовком или без него)."""  # Докстринг функции
    path = Path(file_path)  # Приводим путь к объекту Path
    if not path.exists():  # Проверяем, существует ли файл
        raise FileOperationError(f"Файл не найден: {path}")  # Если нет — выбрасываем понятную FileOperationError
    if not path.is_file():  # Проверяем, что это именно файл, а не папка
        raise FileOperationError(f"Указанный путь не является файлом: {path}")  # Если не файл — выбрасываем ошибку

    try:  # Пытаемся открыть и прочитать файл в кодировке UTF-8
        with path.open("r", encoding="utf-8", newline="") as f:  # newline="" обязательно для модуля csv
            reader = csv.reader(f)  # Создаём читатель CSV
            rows = list(reader)  # Считываем все строки в список списков
    except PermissionError as exc:  # Если нет прав доступа к файлу...
        raise FileOperationError(f"Недостаточно прав для чтения файла: {path}") from exc  # ...выбрасываем FileOperationError
    except OSError as exc:  # Любая другая файловая ошибка ОС...
        raise FileOperationError(f"Ошибка чтения файла {path}: {exc}") from exc  # ...оборачиваем в FileOperationError
    except csv.Error as exc:  # Если сам CSV синтаксически повреждён...
        raise FileOperationError(f"Неверный формат CSV в файле {path}: {exc}") from exc  # ...выбрасываем FileOperationError

    non_empty_rows = [row for row in rows if any(cell.strip() for cell in row)]  # Отбрасываем полностью пустые строки
    if not non_empty_rows:  # Если файл пустой или только из пустых строк...
        return []  # ...возвращаем пустой список студентов

    start_index = 1 if _is_header_row(non_empty_rows[0]) else 0  # Если первая строка — заголовок, начинаем со второй (индекс 1)
    students: list[Student] = []  # Итоговый список объектов Student
    seen_ids: set[int] = set()  # Множество уже встреченных ID для проверки дублей внутри файла

    for line_no, row in enumerate(non_empty_rows[start_index:], start=start_index + 1):  # Перебираем строки с номером строки
        if len(row) < 2:  # Минимум должны быть ID и имя
            raise ValidationError(  # Если колонок меньше двух — ошибка валидации
                f"Строка {line_no}: недостаточно колонок (ожидается минимум id и name)."
            )

        raw_id = row[0].strip()  # Берём ID и убираем пробелы по краям
        if not raw_id:  # Если ID пустой...
            raise ValidationError(f"Строка {line_no}: пустое поле id.")  # ...выбрасываем ошибку
        try:  # Пробуем перевести ID в целое число
            student_id = int(raw_id)  # Преобразуем строку ID в int
        except ValueError as exc:  # Если ID не число...
            raise ValidationError(f"Строка {line_no}: некорректное значение id={raw_id!r}.") from exc  # ...выбрасываем ошибку

        student_id = validate_student_id(student_id)  # Проверяем, что ID > 0
        if student_id in seen_ids:  # Если такой ID уже встречался в этом файле...
            raise ValidationError(f"Строка {line_no}: дублирующийся id={student_id} в CSV.")  # ...выбрасываем ошибку

        name = validate_student_name(row[1])  # Проверяем и нормализуем ФИО из второго столбца
        grades = [parse_grade_token(cell) for cell in row[2:]]  # Все остальные столбцы считаем оценками

        student = Student(student_id=student_id, name=name, grades=grades)  # Создаём студента
        seen_ids.add(student_id)  # Запоминаем ID в seen_ids
        students.append(student)  # Добавляем студента в список

    return students  # Возвращаем загруженный список студентов


def save_students_csv(file_path: str | Path, students: list[Student]) -> Path:  # Сохраняет студентов в CSV с выравниванием колонок
    """Сохраняет список студентов в CSV с заголовком и выравниванием колонок оценок."""  # Докстринг функции
    path = Path(file_path)  # Преобразуем путь в Path
    max_grades = max((len(s.grades) for s in students), default=0)  # Находим максимальное число оценок среди всех студентов
    header = ["id", "name"] + [f"grade{i}" for i in range(1, max_grades + 1)]  # Формируем заголовок id,name,grade1,grade2,...

    try:  # Пытаемся записать файл
        if path.parent and str(path.parent) not in {"", "."}:  # Если указана подпапка (например, out/result.csv)...
            path.parent.mkdir(parents=True, exist_ok=True)  # ...создаём её при необходимости
        with path.open("w", encoding="utf-8", newline="") as f:  # Открываем на запись в UTF-8 с newline=""
            writer = csv.writer(f)  # Создаём писатель CSV
            writer.writerow(header)  # Записываем строку заголовка
            for student in students:  # Перебираем каждого студента
                grade_cells = [  # Превращаем оценки в строки: None -> пустая строка ""
                    "" if g is None else str(g)
                    for g in student.grades
                ]
                grade_cells.extend([""] * (max_grades - len(grade_cells)))  # Дополняем пустыми ячейками до max_grades
                writer.writerow([student.student_id, student.name, *grade_cells])  # Записываем строку студента
    except PermissionError as exc:  # Нет прав на запись...
        raise FileOperationError(f"Недостаточно прав для записи в файл: {path}") from exc  # ...выбрасываем FileOperationError
    except OSError as exc:  # Другая ошибка записи...
        raise FileOperationError(f"Ошибка записи файла {path}: {exc}") from exc  # ...выбрасываем FileOperationError

    return path  # Возвращаем путь к сохранённому файлу


def export_top_students_csv(file_path: str | Path, students: list[Student], top_n: int) -> Path:  # Экспортирует ТОП-N в CSV
    """Экспортирует ТОП-N студентов по среднему баллу в CSV."""  # Докстринг функции
    if isinstance(top_n, bool) or not isinstance(top_n, int) or top_n <= 0:  # Проверяем, что N — положительное целое число
        raise ValidationError("Параметр top_n должен быть положительным целым числом (> 0).")  # Иначе ошибка валидации

    path = Path(file_path)  # Преобразуем путь в Path
    ranked = sort_students(students, by="avg")[:top_n]  # Сортируем по среднему баллу (убывание) и берём первых top_n

    try:  # Пытаемся записать файл ТОП-N
        if path.parent and str(path.parent) not in {"", "."}:  # Создаём родительскую папку, если нужно
            path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:  # Открываем файл в UTF-8 с newline=""
            writer = csv.writer(f)  # Создаём писатель CSV
            writer.writerow(["id", "name", "average", "grades"])  # Записываем требуемые колонки ТОП-N
            for student in ranked:  # Идём по отобранным лучшим студентам
                grades_str = " ".join("-" if g is None else str(g) for g in student.grades)  # Оценки в одной ячейке через пробел
                writer.writerow([  # Записываем строку студента
                    student.student_id,
                    student.name,
                    f"{student.average:.2f}",
                    grades_str,
                ])
    except PermissionError as exc:  # Нет прав на запись...
        raise FileOperationError(f"Недостаточно прав для экспорта в файл: {path}") from exc  # ...выбрасываем FileOperationError
    except OSError as exc:  # Другая ошибка записи...
        raise FileOperationError(f"Ошибка записи файла {path}: {exc}") from exc  # ...выбрасываем FileOperationError

    return path  # Возвращаем путь к экспортированному файлу


def format_students_table(students: list[Student]) -> str:  # Формирует красивую выровненную таблицу для консоли
    """Формирует выровненную консольную таблицу со студентами и их оценками."""  # Докстринг функции
    if not students:  # Если список пуст...
        return "Список студентов пуст."  # ...возвращаем понятное сообщение

    max_grades = max((len(s.grades) for s in students), default=0)  # Сколько максимально колонок оценок нужно показать
    id_width = max(len("ID"), max(len(str(s.student_id)) for s in students))  # Ширина столбца ID
    name_width = max(len("ФИО"), max(len(s.name) for s in students), 12)  # Ширина столбца ФИО (минимум 12 символов)
    avg_width = len("Средний")  # Ширина столбца среднего балла
    grade_widths = [  # Для каждой колонки оценок вычисляем свою ширину
        max(
            len(f"Оц{i + 1}"),
            max(
                (len("-" if i < len(s.grades) and s.grades[i] is None else str(s.grades[i]))
                 for s in students if i < len(s.grades)),
                default=1,
            ),
        )
        for i in range(max_grades)
    ]

    header_parts = [  # Собираем заголовки столбцов с выравниванием по ширине
        f"{'ID':>{id_width}}",
        f"{'ФИО':<{name_width}}",
        f"{'Средний':>{avg_width}}",
    ] + [f"{f'Оц{i + 1}':>{grade_widths[i]}}" for i in range(max_grades)]

    header_line = " | ".join(header_parts)  # Склеиваем заголовки разделителем " | "
    separator = "-" * len(header_line)  # Линия-разделитель под заголовком ровно по ширине шапки

    lines = [header_line, separator]  # Начинаем собирать строки таблицы
    for student in students:  # Формируем строку для каждого студента
        row_parts = [
            f"{student.student_id:>{id_width}}",
            f"{student.name:<{name_width}}",
            f"{student.average:>{avg_width}.2f}",
        ]
        for i in range(max_grades):  # Заполняем колонки оценок
            if i < len(student.grades) and student.grades[i] is not None:  # Если оценка есть и не None...
                cell_text = str(student.grades[i])  # ...берём число строкой
            else:  # Если оценки нет или она None...
                cell_text = "-"  # ...ставим прочерк "-"
            row_parts.append(f"{cell_text:>{grade_widths[i]}}")  # Выравниваем ячейку по ширине колонки
        lines.append(" | ".join(row_parts))  # Склеиваем ячейки строки и добавляем в таблицу

    return "\n".join(lines)  # Возвращаем готовую таблицу одной многострочной строкой