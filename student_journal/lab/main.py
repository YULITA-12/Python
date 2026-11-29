"""Консольный интерфейс (CLI) приложения управления студентами и оценками."""  # Докстринг модуля: описывает назначение файла

from __future__ import annotations  # Включает отложенную обработку аннотаций типов

from lab.errors import LabError, ValidationError  # Импортируем базовое исключение LabError и ValidationError
from lab.io_utils import (  # Импортируем функции работы с CSV и таблицей
    export_top_students_csv,
    format_students_table,
    load_students_csv,
    save_students_csv,
)
from lab.models import Student, validate_grade_value  # Импортируем модель Student и проверку оценки
from lab.processing import (  # Импортируем функции обработки списка студентов
    add_student,
    calculate_group_stats,
    remove_student_by_id,
    sort_students,
    update_student_grades,
)

MENU_TEXT = """
=== ЖУРНАЛ УСПЕВАЕМОСТИ СТУДЕНТОВ ===
1. Загрузка из CSV
2. Сохранение в CSV
3. Показ всех студентов
4. Добавление студента
5. Удаление по id
6. Обновление оценок по id
7. Показ статистики по группе
8. Экспорт ТОП-N студентов в CSV по среднему баллу
9. Сортировка по avg|name|id и показ результата
0. Выход
"""  # Текст главного меню с пунктами из задания


def parse_grades_input(raw_input: str) -> list[int | None]:  # Превращает строку оценок пользователя в список int | None
    """Разбирает строку оценок пользователя (поддерживает пустые отметки)."""  # Докстринг функции
    cleaned = raw_input.strip()  # Убираем пробелы по краям введённой строки
    if not cleaned:  # Если пользователь ничего не ввёл...
        return []  # ...возвращаем пустой список оценок

    parts = cleaned.split(",") if "," in cleaned else cleaned.split()  # Если есть запятые — режем по ним, иначе по пробелам
    grades: list[int | None] = []  # Сюда соберём распарсенные оценки

    for part in parts:  # Перебираем каждый кусочек строки
        token = part.strip()  # Убираем пробелы вокруг конкретной отметки
        if token == "" or token == "-":  # Пустая отметка (например, в '80, , 90') или '-' означает пропуск оценки[cite: 1, 2, 3]
            grades.append(None)  # Добавляем None вместо числа
        else:  # Иначе ожидаем целое число
            try:  # Пробуем превратить строку в int
                number = int(token)  # Преобразуем текст в целое число
            except ValueError as exc:  # Если введено не число...
                raise ValidationError(  # ...выбрасываем понятную ValidationError
                    f"Оценка {token!r} должна быть целым числом от 0 до 100 или пустой."
                ) from exc
            grades.append(validate_grade_value(number))  # Проверяем диапазон 0..100 и добавляем в список[cite: 3]

    return grades  # Возвращаем готовый список оценок


def prompt_grades_interactive(input_func=input) -> list[int | None]:  # Интерактивный ввод оценок (строкой или по одной)
    """Запрашивает оценки: строкой или по одной (пустой Enter -> пропуск/None)."""  # Докстринг функции
    print(  # Подсказка пользователю о форматах ввода оценок
        "Введите оценки через запятую или пробел (пустую оценку можно задать как ',,' или '-'),\n"
        "либо нажмите Enter, чтобы ввести оценки по одной (пустой Enter = пустая отметка):"
    )
    first_line = input_func("Оценки: ").strip()  # Читаем первую строку ввода (input_func удобно подменять в тестах)
    if first_line:  # Если пользователь сразу ввёл строку с оценками...
        return parse_grades_input(first_line)  # ...разбираем её сразу

    grades: list[int | None] = []  # Иначе запускаем поочерёдный ввод оценок
    print("Построчный ввод оценок (введите 'done' для завершения):")  # Инструкция для построчного режима
    while True:  # Цикл ввода оценок по одной, пока не напишут 'done'
        item = input_func(f"  Оценка #{len(grades) + 1} (или 'done'): ").strip()  # Запрашиваем следующую оценку
        if item.lower() in {"done", "стоп", "готово"}:  # Команда завершения ввода оценок
            break  # Выходим из цикла
        if item == "" or item == "-":  # Пустой Enter или '-' — пустая оценка (None)[cite: 1, 2, 3]
            grades.append(None)  # Добавляем None
        else:  # Иначе пробуем прочитать целое число
            try:  # Пытаемся перевести ввод в int
                num = int(item)  # Преобразуем строку в число
            except ValueError as exc:  # Если ввели буквы или мусор...
                raise ValidationError(  # ...выбрасываем ValidationError
                    f"Некорректная оценка {item!r}. Введите целое число 0..100, '-' или пустую строку."
                ) from exc
            grades.append(validate_grade_value(num))  # Проверяем диапазон 0..100 и добавляем оценку
    return grades  # Возвращаем итоговый список оценок


def _read_int(prompt_text: str, input_func=input) -> int:  # Вспомогательная функция чтения целого числа из меню
    """Читает целое число из консоли с понятной ошибкой при некорректном вводе."""  # Докстринг функции
    raw = input_func(prompt_text).strip()  # Считываем ввод и убираем пробелы по краям
    try:  # Пробуем преобразовать в int
        return int(raw)  # Возвращаем целое число
    except ValueError as exc:  # Если ввели не число...
        raise ValidationError(f"Ожидалось целое число, получено: {raw!r}.") from exc  # ...выбрасываем ValidationError


def handle_choice(  # Выполняет действие для выбранного пункта меню
    choice: str,  # Строка с номером пункта меню
    students: list[Student],  # Текущий список студентов в памяти
    input_func=input,  # Функция ввода (по умолчанию встроенный input)
    print_func=print,  # Функция вывода (по умолчанию встроенный print)
) -> tuple[list[Student], bool]:  # Возвращает (актуальный список студентов, нужно ли продолжать цикл меню)
    """Обрабатывает один пункт меню. Возвращает (актуальный_список, продолжать_ли_работу)."""  # Докстринг
    cmd = choice.strip()  # Убираем лишние пробелы вокруг выбора пользователя

    if cmd == "0":  # Пункт 0: выход из программы
        print_func("Выход из программы. До свидания!")  # Сообщение о выходе
        return students, False  # False сигнализирует циклу меню остановиться

    if cmd == "1":  # Пункт 1: загрузка списка студентов из CSV-файла[cite: 3]
        path_str = input_func("Введите путь к CSV-файлу для загрузки: ").strip()  # Спрашиваем путь к файлу
        if not path_str:  # Если путь пустой...
            raise ValidationError("Путь к файлу не может быть пустым.")  # ...выбрасываем ошибку
        loaded = load_students_csv(path_str)  # Загружаем студентов из CSV
        print_func(f"Загружено студентов: {len(loaded)}.")  # Сообщаем, сколько студентов загружено
        return loaded, True  # Заменяем текущий список на загруженный и продолжаем работу

    if cmd == "2":  # Пункт 2: сохранение текущего списка студентов в CSV[cite: 3]
        path_str = input_func("Введите путь к CSV-файлу для сохранения: ").strip()  # Спрашиваем путь для сохранения
        if not path_str:  # Путь не должен быть пустым
            raise ValidationError("Путь к файлу не может быть пустым.")
        saved_path = save_students_csv(path_str, students)  # Сохраняем в CSV
        print_func(f"Данные сохранены в файл: {saved_path}")  # Подтверждаем сохранение
        return students, True  # Возвращаем тот же список и продолжаем

    if cmd == "3":  # Пункт 3: показ всех студентов в виде таблицы[cite: 1, 3]
        print_func("\n" + format_students_table(students))  # Формируем и печатаем таблицу
        return students, True

    if cmd == "4":  # Пункт 4: добавление нового студента[cite: 3]
        student_id = _read_int("Введите ID студента: ", input_func)  # Читаем ID
        name = input_func("Введите ФИО студента: ")  # Читаем ФИО
        grades = prompt_grades_interactive(input_func)  # Читаем оценки
        created = add_student(students, student_id=student_id, name=name, grades=grades)  # Добавляем в список
        print_func(f"Добавлен студент: ID={created.student_id}, {created.name}, ср. балл={created.average:.2f}")  # Вывод результата
        return students, True

    if cmd == "5":  # Пункт 5: удаление студента по ID[cite: 3]
        student_id = _read_int("Введите ID студента для удаления: ", input_func)  # Читаем ID
        removed = remove_student_by_id(students, student_id)  # Удаляем студента
        print_func(f"Студент ID={removed.student_id} ({removed.name}) удалён.")  # Подтверждаем удаление
        return students, True

    if cmd == "6":  # Пункт 6: обновление оценок студента по ID[cite: 1, 3]
        student_id = _read_int("Введите ID студента для обновления оценок: ", input_func)  # Читаем ID
        grades = prompt_grades_interactive(input_func)  # Читаем новый список оценок (с поддержкой пустых отметок)
        updated = update_student_grades(students, student_id=student_id, new_grades=grades)  # Обновляем оценки
        print_func(f"Оценки обновлены для {updated.name} (ID={updated.student_id}). Новый ср. балл: {updated.average:.2f}")  # Вывод
        return students, True

    if cmd == "7":  # Пункт 7: показ статистики по группе[cite: 3]
        stats = calculate_group_stats(students)  # Считаем статистику
        print_func("\n--- Статистика по группе ---")  # Заголовок блока статистики
        print_func(f"Число студентов: {stats.count}")  # Количество студентов
        print_func(f"Общий средний балл: {stats.overall_avg:.2f}")  # Общий средний балл
        if stats.best_student is not None:  # Если есть лучший студент...
            print_func(  # ...выводим его данные
                f"Лучший студент: {stats.best_student.name} "
                f"(ID={stats.best_student.student_id}, ср. балл={stats.best_student.average:.2f})"
            )
        else:  # Если группа пуста...
            print_func("Лучший студент: нет данных")  # ...выводим заглушку
        if stats.worst_student is not None:  # Если есть худший студент...
            print_func(  # ...выводим его данные
                f"Худший студент: {stats.worst_student.name} "
                f"(ID={stats.worst_student.student_id}, ср. балл={stats.worst_student.average:.2f})"
            )
        else:  # Если группа пуста...
            print_func("Худший студент: нет данных")  # ...выводим заглушку
        return students, True

    if cmd == "8":  # Пункт 8: экспорт ТОП-N студентов по среднему баллу в CSV[cite: 3]
        top_n = _read_int("Сколько лучших студентов экспортировать (N)? ", input_func)  # Спрашиваем N
        path_str = input_func("Введите путь к файлу экспорта CSV: ").strip()  # Спрашиваем путь к файлу
        if not path_str:  # Путь не должен быть пустым
            raise ValidationError("Путь к файлу не может быть пустым.")
        exported = export_top_students_csv(path_str, students, top_n=top_n)  # Экспортируем ТОП-N
        print_func(f"ТОП-{top_n} экспортирован в файл: {exported}")  # Подтверждаем экспорт
        return students, True

    if cmd == "9":  # Пункт 9: сортировка по avg|name|id и показ результата[cite: 3]
        criterion = input_func("Сортировать по (avg | name | id): ").strip().lower()  # Спрашиваем критерий сортировки
        sorted_list = sort_students(students, by=criterion)  # Получаем отсортированный список
        print_func("\n" + format_students_table(sorted_list))  # Выводим его в виде таблицы
        return students, True

    print_func("Неизвестный пункт меню. Выберите число от 0 до 9.")  # Если ввели другое число/строку — подсказываем
    return students, True  # Продолжаем работу меню


def run_cli(input_func=input, print_func=print) -> None:  # Главный цикл консольного приложения
    """Запускает основной цикл консольного меню."""  # Докстринг функции
    students: list[Student] = []  # Изначально список студентов пуст
    running = True  # Флаг работы цикла меню

    while running:  # Повторяем, пока running истинно
        print_func(MENU_TEXT)  # Печатаем меню
        choice = input_func("Выберите пункт меню: ")  # Читаем выбор пользователя
        try:  # Пробуем выполнить выбранный пункт
            students, running = handle_choice(  # Вызываем обработчик пункта
                choice=choice,
                students=students,
                input_func=input_func,
                print_func=print_func,
            )
        except LabError as exc:  # Ловим любую ошибку нашего приложения (валидация, файл, дубликат и т.д.)[cite: 2, 3, 6]
            print_func(f"Ошибка: {exc}")  # Печатаем понятное сообщение без падения программы[cite: 3, 4]
        except KeyboardInterrupt:  # Если пользователь нажал Ctrl+C...
            print_func("\nРабота прервана пользователем.")  # ...аккуратно завершаем работу
            break  # Выходим из цикла


def main() -> None:  # Точка входа для запуска через python -m lab.main[cite: 3]
    """Точка входа приложения."""  # Докстринг функции
    run_cli()  # Запускаем консольное меню


if __name__ == "__main__":  # Выполняется только при прямом запуске этого файла как скрипта
    main()  # Вызываем main()