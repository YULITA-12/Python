"""Бизнес-логика обработки списка студентов и их оценок."""  # Докстринг модуля: описывает назначение файла

from __future__ import annotations  # Включает отложенную обработку аннотаций типов

from dataclasses import dataclass  # Импортируем dataclass для создания структур данных

from lab.errors import DuplicateStudentError, StudentNotFoundError, ValidationError  # Импортируем свои исключения
from lab.models import Student, normalize_grades, validate_student_id, validate_student_name  # Импортируем модель и проверки из models.py


@dataclass(frozen=True)  # Декоратор создаёт неизменяемый (frozen=True) класс для хранения статистики
class GroupStats:  # Объявляем класс статистики группы
    """Сводная статистика по группе студентов."""  # Докстринг класса

    count: int  # Общее число студентов в группе
    overall_avg: float  # Общий средний балл по всем выставленным оценкам
    best_student: Student | None  # Лучший студент по среднему баллу (или None, если студентов нет)
    worst_student: Student | None  # Худший студент по среднему баллу (или None, если студентов нет)


def find_student_index(students: list[Student], student_id: int) -> int:  # Ищет позицию студента в списке по его ID
    """Возвращает индекс студента с заданным ID или выбрасывает StudentNotFoundError."""  # Докстринг функции
    validate_student_id(student_id)  # Проверяем, что ID — положительное целое число
    for idx, student in enumerate(students):  # Перебираем список с индексами (idx) и объектами (student)
        if student.student_id == student_id:  # Если нашли студента с нужным ID...
            return idx  # ...сразу возвращаем его индекс
    raise StudentNotFoundError(f"Студент с ID={student_id} не найден.")  # Если цикл дошёл до конца и не нашёл — выбрасываем ошибку


def get_student_by_id(students: list[Student], student_id: int) -> Student:  # Возвращает самого студента по его ID
    """Возвращает объект Student по ID или выбрасывает StudentNotFoundError."""  # Докстринг функции
    idx = find_student_index(students, student_id)  # Находим индекс студента (если его нет, сразу вылетит StudentNotFoundError)
    return students[idx]  # Возвращаем объект Student по найденному индексу


def add_student(  # Функция добавления нового студента в список
    students: list[Student],  # Список студентов, в который добавляем
    student_id: int,  # ID нового студента
    name: str,  # ФИО нового студента
    grades: list[int | None] | None = None,  # Необязательный список оценок (по умолчанию None -> станет [])
) -> Student:  # Возвращает созданный объект Student
    """Добавляет нового студента в список, проверяя уникальность ID."""  # Докстринг функции
    clean_id = validate_student_id(student_id)  # Проверяем ID
    clean_name = validate_student_name(name)  # Проверяем и очищаем имя
    clean_grades = normalize_grades(grades)  # Проверяем и нормализуем список оценок

    if any(s.student_id == clean_id for s in students):  # Проверяем, нет ли уже студента с таким же ID в списке
        raise DuplicateStudentError(f"Студент с ID={clean_id} уже существует.")  # Если дубликат — выбрасываем DuplicateStudentError

    student = Student(student_id=clean_id, name=clean_name, grades=clean_grades)  # Создаём объект Student
    students.append(student)  # Добавляем его в конец списка students
    return student  # Возвращаем добавленного студента


def remove_student_by_id(students: list[Student], student_id: int) -> Student:  # Удаляет студента из списка по ID
    """Удаляет студента по ID и возвращает удалённый объект."""  # Докстринг функции
    idx = find_student_index(students, student_id)  # Находим индекс студента (или получаем StudentNotFoundError)
    return students.pop(idx)  # Удаляем элемент с индексом idx из списка и возвращаем его


def update_student_grades(  # Обновляет оценки существующего студента
    students: list[Student],  # Список студентов
    student_id: int,  # ID студента, которому меняем оценки
    new_grades: list[int | None],  # Новый список оценок (может содержать None)
) -> Student:  # Возвращает обновлённого студента
    """Обновляет список оценок студента с указанным ID."""  # Докстринг функции
    student = get_student_by_id(students, student_id)  # Находим студента по ID
    student.grades = normalize_grades(new_grades)  # Проверяем новые оценки и перезаписываем student.grades
    return student  # Возвращаем студента с обновлёнными оценками


def filter_students(  # Фильтрует студентов по минимальному среднему баллу и/или части имени
    students: list[Student],  # Исходный список студентов
    min_avg: float | None = None,  # Минимальный средний балл (если задан)
    name_query: str | None = None,  # Подстрока для поиска в ФИО (если задана)
) -> list[Student]:  # Возвращает новый отфильтрованный список
    """Фильтрует студентов по минимальному среднему баллу и/или подстроке имени."""  # Докстринг функции
    result = list(students)  # Делаем копию списка, чтобы не портить исходный список students

    if min_avg is not None:  # Если задан порог среднего балла...
        if isinstance(min_avg, bool) or not isinstance(min_avg, (int, float)):  # ...проверяем, что это число (не bool)
            raise ValidationError("Минимальный средний балл должен быть числом.")  # Если нет — выбрасываем ValidationError
        result = [s for s in result if s.average >= float(min_avg)]  # Оставляем только студентов со средним баллом >= min_avg

    if name_query is not None:  # Если задан поисковый запрос по имени...
        query = name_query.strip().lower()  # Убираем лишние пробелы и приводим к нижнему регистру для поиска без учёта регистра
        if query:  # Если после strip() строка не пустая...
            result = [s for s in result if query in s.name.lower()]  # ...оставляем студентов, у которых подстрока есть в ФИО

    return result  # Возвращаем отфильтрованный список


def sort_students(students: list[Student], by: str = "id") -> list[Student]:  # Сортирует студентов по выбранному критерию
    """Возвращает новый отсортированный список студентов по ключу avg, name или id."""  # Докстринг функции
    key_name = by.strip().lower()  # Приводим ключ сортировки к нижнему регистру без лишних пробелов
    if key_name == "avg":  # Сортировка по среднему баллу
        return sorted(students, key=lambda s: (-round(s.average, 12), s.name.lower(), s.student_id))  # Сначала по убыванию среднего (-), затем по имени и ID
    if key_name == "name":  # Сортировка по имени
        return sorted(students, key=lambda s: (s.name.lower(), s.student_id))  # По алфавиту (имени), при совпадении — по ID
    if key_name == "id":  # Сортировка по ID
        return sorted(students, key=lambda s: s.student_id)  # По возрастанию ID
    raise ValidationError(f"Неизвестный ключ сортировки: {by!r}. Используйте avg, name или id.")  # При другом ключе — ошибка


def calculate_group_stats(students: list[Student]) -> GroupStats:  # Считает общую статистику по всей группе
    """Вычисляет статистику по группе: число студентов, общий средний, лучший и худший."""  # Докстринг функции
    count = len(students)  # Считаем количество студентов в списке
    if count == 0:  # Если студентов нет вообще...
        return GroupStats(  # ...возвращаем нулевую статистику без лучших/худших студентов
            count=0,
            overall_avg=0.0,
            best_student=None,
            worst_student=None,
        )

    all_grades: list[int] = []  # Сюда соберём все выставленные оценки всех студентов
    for student in students:  # Идём по каждому студенту в группе
        all_grades.extend(student.valid_grades)  # Добавляем его числовые оценки (без None) в общий список

    overall_avg = (sum(all_grades) / len(all_grades)) if all_grades else 0.0  # Среднее по всем оценкам группы (или 0.0, если оценок нет)

    best_student = max(students, key=lambda s: (s.average, -s.student_id))  # Лучший: максимум по average, при равенстве — меньший ID
    worst_student = min(students, key=lambda s: (s.average, s.student_id))  # Худший: минимум по average, при равенстве — меньший ID

    return GroupStats(  # Возвращаем заполненный объект GroupStats
        count=count,
        overall_avg=overall_avg,
        best_student=best_student,
        worst_student=worst_student,
    )