"""Модели данных для приложения учёта студентов."""  

from __future__ import annotations  # Позволяет писать современные аннотации типов (вроде list[int | None]) без лишних проблем с версиями

from dataclasses import dataclass, field  # Импортируем декоратор @dataclass и функцию field для удобного создания классов данных

from lab.errors import ValidationError  # Импортируем наше собственное исключение ValidationError из пакета lab.errors


def validate_student_id(student_id: int) -> int:  # Объявляем функцию проверки ID студента; ожидаем int и возвращаем int
    """Проверяет корректность ID студента."""  # Докстринг функции: что она делает
    if isinstance(student_id, bool) or not isinstance(student_id, int):  # Если передан bool (True/False) или вообще не int...
        raise ValidationError("ID студента должен быть целым числом.")  # ...выбрасываем ошибку ValidationError с пояснением
    if student_id <= 0:  # Если число меньше или равно нулю...
        raise ValidationError("ID студента должен быть положительным числом (> 0).")  # ...выбрасываем ошибку: ID должен быть положительным
    return student_id  # Если все проверки прошли, возвращаем проверенный ID


def validate_student_name(name: str) -> str:  # Объявляем функцию проверки и очистки имени/ФИО студента
    """Проверяет и нормализует имя/ФИО студента."""  # Докстринг функции
    if not isinstance(name, str):  # Проверяем, что name — именно строка (str)
        raise ValidationError("Имя студента должно быть строкой.")  # Если нет — выбрасываем ValidationError
    cleaned = " ".join(name.strip().split())  # .strip() убирает пробелы по краям, .split() разбивает по пробелам, " ".join() склеивает в один пробел между словами
    if not cleaned:  # Если после очистки строка оказалась пустой...
        raise ValidationError("Имя студента не может быть пустым.")  # ...выбрасываем ошибку
    return cleaned  # Возвращаем аккуратно очищенное имя


def validate_grade_value(grade: int | None) -> int | None:  # Проверяем одну оценку: допускается целое число или None (пустая оценка)
    """Проверяет одну оценку: допустимы целые числа 0..100 или None."""  # Докстринг функции
    if grade is None:  # Если оценка отсутствует (None)...
        return None  # ...просто возвращаем None — это допустимо[cite: 1, 2, 3]
    if isinstance(grade, bool) or not isinstance(grade, int):  # Если передан bool или не целое число...
        raise ValidationError(f"Некорректная оценка: {grade!r}. Ожидается целое число 0..100 или None.")  # ...выбрасываем ошибку (в f-строке {grade!r} выводит значение в кавычках для наглядности)
    if not (0 <= grade <= 100):  # Проверяем, входит ли оценка в диапазон от 0 до 100 включительно[cite: 3]
        raise ValidationError(f"Оценка {grade} вне допустимого диапазона [0, 100].")  # Если меньше 0 или больше 100 — выбрасываем ошибку
    return grade  # Возвращаем корректную оценку


def normalize_grades(grades: list[int | None] | None) -> list[int | None]:  # Проверяем и приводим к норме весь список оценок
    """Проверяет список оценок и возвращает его копию."""  # Докстринг функции
    if grades is None:  # Если вместо списка передали None...
        return []  # ...возвращаем пустой список
    if not isinstance(grades, list):  # Если передан не список (list)...
        raise ValidationError("Список оценок должен быть списком (list).")  # ...выбрасываем ошибку
    return [validate_grade_value(g) for g in grades]  # Списковое включение: прогоняем каждую оценку g через validate_grade_value и собираем новый список


@dataclass  # Декоратор: автоматически генерирует __init__ (конструктор), __repr__ (красивый вывод) и сравнение для класса ниже
class Student:  # Объявляем класс Student — модель одного студента[cite: 4]
    """Представляет студента и его оценки."""  # Докстринг класса

    student_id: int  # Поле 1: числовой идентификатор студента[cite: 3]
    name: str  # Поле 2: ФИО студента[cite: 3]
    grades: list[int | None] = field(default_factory=list)  # Поле 3: список оценок; default_factory=list создаёт новый пустой список для каждого нового студента, а не один общий на всех

    def __post_init__(self) -> None:  # Специальный метод dataclass: запускается сразу после создания объекта Student
        self.student_id = validate_student_id(self.student_id)  # Проверяем и записываем проверенный student_id
        self.name = validate_student_name(self.name)  # Проверяем, очищаем и записываем name
        self.grades = normalize_grades(self.grades)  # Проверяем каждую оценку и записываем новый список grades

    @property  # Декоратор свойства: позволяет писать student.valid_grades как обычное поле, без круглых скобок
    def valid_grades(self) -> list[int]:  # Метод возвращает список только выставленных числовых оценок
        """Возвращает только выставленные числовые оценки (без None)."""  # Докстринг свойства
        return [g for g in self.grades if g is not None]  # Отбираем только те оценки g, которые не равны None (сужающий тип до int)

    @property  # Декоратор свойства: средний балл можно читать как student.average[cite: 4]
    def average(self) -> float:  # Возвращает средний балл в виде числа с плавающей точкой (float)
        """Возвращает средний балл студента (0.0, если оценок нет)."""  # Докстринг свойства
        nums = self.valid_grades  # Берём список числовых оценок студента
        if not nums:  # Если выставленных оценок нет (список пуст)...
            return 0.0  # ...возвращаем 0.0 по условию задания[cite: 3]
        return sum(nums) / len(nums)  # Делим сумму оценок на их количество и возвращаем средний балл