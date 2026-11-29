"""Пользовательские исключения для консольного приложения учёта студентов."""


class LabError(Exception):
    """Базовое исключение лабораторной работы."""


class ValidationError(LabError):
    """Ошибка валидации входных данных или данных из CSV."""


class StudentNotFoundError(LabError):
    """Студент с указанным ID не найден."""


class DuplicateStudentError(LabError):
    """Студент с указанным ID уже существует."""


class FileOperationError(LabError):
    """Ошибка при чтении или записи файла."""