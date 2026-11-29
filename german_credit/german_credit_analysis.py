"""
Лабораторная работа № 3: Обработка и анализ данных на языке Python.
Набор данных: Statlog (German Credit Data) из репозитория UCI.

Скрипт проходит весь цикл аналитики:
1. Загрузка исходного файла, назначение читаемых имён столбцов и очистка пропусков.
2. Статистический анализ чисел и категорий + кодирование категорий в числа.
3. Поиск связей (корреляции, группировки, агрегации) и сохранение 4 графиков.
4. Запись очищенной таблицы в базу данных SQLite и выполнение SQL-запросов.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

# Ссылка на оригинальный датасет в архиве UCI
DATA_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data"

# Пути к локальным файлам и папкам, которые создаст скрипт
LOCAL_DATA_PATH = Path("data/german.data")
CHARTS_DIR = Path("charts")
DB_PATH = Path("german_credit.db")

# В исходном файле 21 колонка без заголовков: 20 признаков клиента + 1 целевая переменная риска.
# Целевая переменная credit_risk: 1 = хороший заёмщик, 2 = плохой (рискованный) заёмщик.
COLUMN_NAMES: list[str] = [
    "checking_account",         # Состояние текущего счёта
    "duration_months",          # Срок кредита в месяцах
    "credit_history",           # Кредитная история
    "purpose",                  # Цель кредита
    "credit_amount",            # Сумма кредита
    "savings_account",          # Сберегательный счёт / вклады
    "employment_since",         # Текущий стаж работы
    "installment_rate",         # Процент ежемесячного платежа от дохода
    "personal_status_sex",      # Семейное положение и пол
    "other_debtors",            # Поручители / созаёмщики
    "present_residence_since",  # Сколько лет живёт по текущему адресу
    "property",                 # Имеющееся имущество
    "age_years",                # Возраст клиента в годах
    "other_installment_plans",  # Другие рассрочки / кредиты вне банка
    "housing",                  # Тип жилья (аренда, собственность, бесплатное)
    "existing_credits",         # Количество текущих кредитов в этом банке
    "job",                      # Тип занятости / уровень квалификации
    "num_dependents",           # Число иждивенцев
    "telephone",                # Наличие зарегистрированного телефона
    "foreign_worker",           # Иностранный работник
    "credit_risk",              # Целевой признак: 1 — надёжный, 2 — рискованный
]

# Признаки, которые по смыслу являются числами (количества, суммы, сроки, возраст)
NUMERICAL_COLS: list[str] = [
    "duration_months",
    "credit_amount",
    "installment_rate",
    "present_residence_since",
    "age_years",
    "existing_credits",
    "num_dependents",
]

# Все остальные признаки (кроме целевого credit_risk) — категориальные (коды групп/статусов)
CATEGORICAL_COLS: list[str] = [
    col for col in COLUMN_NAMES if col not in NUMERICAL_COLS + ["credit_risk"]
]


def step1_load_and_clean() -> pd.DataFrame:
    """
    Шаг 1. Загрузка и подготовка данных:
    - скачивает файл german.data (если ещё не скачан) и читает его в DataFrame;
    - назначает понятные имена всем столбцам;
    - приводит числовые столбцы к числовому типу;
    - заполняет пропуски: числа — медианой, категории — модой;
    - добавляет текстовый столбец risk_label ('Good' / 'Bad') для удобства чтения.
    """
    # Создаём папку data/, если её ещё нет
    LOCAL_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Скачиваем файл с UCI только если его нет локально, чтобы не дергать сеть при каждом запуске
    if not LOCAL_DATA_PATH.exists():
        try:
            with urlopen(DATA_URL, timeout=15) as response:
                LOCAL_DATA_PATH.write_text(response.read().decode("utf-8"), encoding="utf-8")
            print(f"[Шаг 1] Файл скачан и сохранён в {LOCAL_DATA_PATH}")
        except (URLError, TimeoutError, OSError) as exc:
            raise RuntimeError(
                f"Не удалось скачать датасет ({exc}). Положите german.data в {LOCAL_DATA_PATH}."
            ) from exc

    # В файле значения разделены пробелами (sep=r"\s+"), строки заголовков нет (header=None)
    df = pd.read_csv(
        LOCAL_DATA_PATH,
        sep=r"\s+",
        header=None,
        names=COLUMN_NAMES,
        na_values=["?", "NA", "na", ""],
    )

    # Приводим числовые столбцы и целевую переменную к числам; некорректные значения станут NaN
    for col in NUMERICAL_COLS + ["credit_risk"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    print(f"[Шаг 1] Пропусков до обработки: {int(df.isna().sum().sum())}")

    # Для чисел берём медиану — она не искажается из-за редких очень больших сумм/сроков
    for col in NUMERICAL_COLS:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].median())

    # Для категорий берём моду — самое часто встречающееся значение в столбце
    for col in CATEGORICAL_COLS:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].mode(dropna=True)[0])

    # Убираем строки без целевой метки (если вдруг такие есть) и приводим credit_risk к int
    df = df.dropna(subset=["credit_risk"]).copy()
    df["credit_risk"] = df["credit_risk"].astype(int)

    # Добавляем читаемую расшифровку целевого класса рядом с числовым кодом 1 / 2
    df["risk_label"] = df["credit_risk"].map({1: "Good", 2: "Bad"})

    print(f"[Шаг 1] Пропусков после обработки: {int(df.isna().sum().sum())}, строк: {len(df)}")
    return df


def step2_describe_and_encode(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Шаг 2. Анализ распределений и кодирование категориальных признаков:
    - выводит базовые статистики по числовым признакам + асимметрию (skew);
    - показывает баланс классов (Good/Bad) и частые значения в категориях;
    - переводит категориальные признаки в числа двумя способами: One-Hot и Ordinal.
    """
    print("\n[Шаг 2] Статистика числовых признаков:")
    # describe().T переворачивает таблицу, чтобы признаки шли строками, а метрики — столбцами
    stats = df[NUMERICAL_COLS].describe().T[["count", "mean", "std", "min", "50%", "max"]]
    # Асимметрия (skew) показывает, насколько хвост распределения «тянет» вправо или влево
    stats["skew"] = df[NUMERICAL_COLS].skew()
    print(stats.round(2))

    print("\n[Шаг 2] Распределение целевой переменной (1=Good, 2=Bad):")
    print(df["risk_label"].value_counts())

    print("\n[Шаг 2] Популярные значения в ключевых категориях:")
    for col in ["purpose", "housing", "credit_history"]:
        top_vals = ", ".join(f"{k}: {v}" for k, v in df[col].value_counts().head(3).items())
        print(f"  {col} -> {top_vals}")

    # Берём признаки без целевой переменной credit_risk и служебной метки risk_label
    features = df[NUMERICAL_COLS + CATEGORICAL_COLS].copy()

    # Способ 1: One-Hot Encoding — для каждой категории создаёт отдельные бинарные столбцы (0/1).
    # Подходит для моделей, которым нельзя «навязывать» искусственный порядок между категориями.
    ohe_transformer = ColumnTransformer(
        transformers=[
            ("num", "passthrough", NUMERICAL_COLS),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_COLS),
        ]
    )
    ohe_data = ohe_transformer.fit_transform(features)
    df_ohe = pd.DataFrame(ohe_data, columns=ohe_transformer.get_feature_names_out(), index=df.index)
    df_ohe["credit_risk"] = df["credit_risk"]

    # Способ 2: Ordinal Encoding — заменяет категории на целые числа (0, 1, 2...).
    # Удобен, когда нужно сохранить компактное числовое представление без раздувания числа столбцов.
    ordinal_encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    df_ordinal = features.copy()
    df_ordinal[CATEGORICAL_COLS] = ordinal_encoder.fit_transform(df_ordinal[CATEGORICAL_COLS])
    df_ordinal["credit_risk"] = df["credit_risk"]

    print(f"[Шаг 2] Кодирование готово: One-Hot форма {df_ohe.shape}, Ordinal форма {df_ordinal.shape}")
    return df_ohe, df_ordinal


def step3_relationships_and_charts(df: pd.DataFrame) -> None:
    """
    Шаг 3. Исследование взаимосвязей и визуализация:
    - считает матрицу линейных корреляций между числовыми признаками и риском;
    - группирует клиентов по статусу риска и считает средние показатели;
    - строит и сохраняет в папку charts/ 4 разных типа графиков.
    """
    # Матрица корреляций Пирсона помогает увидеть, какие числовые признаки связаны друг с другом
    corr_matrix = df[NUMERICAL_COLS + ["credit_risk"]].corr()

    print("\n[Шаг 3] Корреляция с credit_risk:")
    print(corr_matrix["credit_risk"].sort_values(ascending=False).round(3))

    print("\n[Шаг 3] Средние показатели по статусу заёмщика:")
    print(
        df.groupby("risk_label", as_index=False)
        .agg(
            count=("credit_amount", "count"),
            avg_amount=("credit_amount", "mean"),
            avg_duration=("duration_months", "mean"),
            avg_age=("age_years", "mean"),
        )
        .round(2)
    )

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # График 1. Гистограмма: хорошо показывает форму распределения и «хвост» больших сумм кредита
    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.histplot(data=df, x="credit_amount", hue="risk_label", bins=25, kde=True, ax=ax)
    ax.set_title("Распределение суммы кредита по статусу заёмщика")
    ax.set_xlabel("Сумма кредита")
    ax.set_ylabel("Число клиентов")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "1_hist_credit_amount.png", dpi=150)
    plt.close(fig)  # Закрываем фигуру, чтобы освободить память

    # График 2. Boxplot («ящик с усами»): наглядно сравнивает медиану, разброс и выбросы по группам
    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.boxplot(data=df, x="housing", y="credit_amount", hue="risk_label", ax=ax)
    ax.set_title("Сумма кредита по типу жилья и статусу")
    ax.set_xlabel("Тип жилья (housing)")
    ax.set_ylabel("Сумма кредита")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "2_boxplot_housing_amount.png", dpi=150)
    plt.close(fig)

    # График 3. Тепловая карта: цветом показывает силу корреляции между всеми числовыми столбцами
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr_matrix, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax)
    ax.set_title("Корреляционная матрица числовых признаков")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "3_heatmap_correlation.png", dpi=150)
    plt.close(fig)

    # График 4. Горизонтальная столбчатая диаграмма: удобно сравнивать средние значения по категориям
    by_purpose = (
        df.groupby("purpose", as_index=False)["credit_amount"]
        .mean()
        .sort_values("credit_amount", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(by_purpose["purpose"], by_purpose["credit_amount"], color="#4C72B0")
    ax.set_title("Средняя сумма кредита по целям (purpose)")
    ax.set_xlabel("Средняя сумма кредита")
    ax.set_ylabel("Цель кредита")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "4_bar_purpose_avg.png", dpi=150)
    plt.close(fig)

    print(f"[Шаг 3] Графики сохранены в папку '{CHARTS_DIR}/'")


def step4_sqlite_queries(df: pd.DataFrame) -> None:
    """
    Шаг 4. Работа с базой данных SQLite:
    - пересоздаёт файл базы german_credit.db и таблицу credit_applications;
    - массово вставляет обработанные строки из DataFrame;
    - выполняет примеры SQL-запросов: выборку с фильтром, группировку с агрегатами и сводку.
    """
    # Удаляем старую базу при перезапуске, чтобы не задублировать записи
    if DB_PATH.exists():
        DB_PATH.unlink()

    # Список столбцов, которые кладём в таблицу (id сгенерируется автоматически в SQLite)
    insert_cols = [
        "checking_account",
        "duration_months",
        "credit_history",
        "purpose",
        "credit_amount",
        "savings_account",
        "employment_since",
        "installment_rate",
        "personal_status_sex",
        "other_debtors",
        "present_residence_since",
        "property",
        "age_years",
        "other_installment_plans",
        "housing",
        "existing_credits",
        "job",
        "num_dependents",
        "telephone",
        "foreign_worker",
        "credit_risk",
        "risk_label",
    ]

    # Контекстный менеджер with sqlite3.connect(...) сам зафиксирует изменения или откатит при ошибке
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # Создаём таблицу с явными типами колонок (INTEGER / TEXT) и первичным ключом id
        cursor.execute("""
            CREATE TABLE credit_applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                checking_account TEXT NOT NULL,
                duration_months INTEGER NOT NULL,
                credit_history TEXT NOT NULL,
                purpose TEXT NOT NULL,
                credit_amount INTEGER NOT NULL,
                savings_account TEXT NOT NULL,
                employment_since TEXT NOT NULL,
                installment_rate INTEGER NOT NULL,
                personal_status_sex TEXT NOT NULL,
                other_debtors TEXT NOT NULL,
                present_residence_since INTEGER NOT NULL,
                property TEXT NOT NULL,
                age_years INTEGER NOT NULL,
                other_installment_plans TEXT NOT NULL,
                housing TEXT NOT NULL,
                existing_credits INTEGER NOT NULL,
                job TEXT NOT NULL,
                num_dependents INTEGER NOT NULL,
                telephone TEXT NOT NULL,
                foreign_worker TEXT NOT NULL,
                credit_risk INTEGER NOT NULL,
                risk_label TEXT NOT NULL
            )
        """)

        # Превращаем строки DataFrame в список кортежей и вставляем пачкой через executemany
        placeholders = ", ".join(["?"] * len(insert_cols))
        rows = [tuple(row) for row in df[insert_cols].itertuples(index=False, name=None)]
        cursor.executemany(
            f"INSERT INTO credit_applications ({', '.join(insert_cols)}) VALUES ({placeholders})",
            rows,
        )
        conn.commit()
        print(f"\n[Шаг 4] В базу '{DB_PATH}' записано строк: {len(rows)}")

        # 1) Выборка с условием WHERE, сортировкой ORDER BY и ограничением LIMIT
        print("\n[SQL 1] Крупные кредиты (> 10000), ТОП-5:")
        for row in cursor.execute("""
            SELECT id, purpose, credit_amount, duration_months, risk_label
            FROM credit_applications
            WHERE credit_amount > 10000
            ORDER BY credit_amount DESC
            LIMIT 5
        """):
            print(" ", row)

        # 2) Группировка GROUP BY с агрегатами (COUNT, AVG), фильтром групп HAVING и долей риска
        print("\n[SQL 2] Средний кредит и доля риска по целям (где заявок >= 10):")
        for row in cursor.execute("""
            SELECT
                purpose,
                COUNT(*) AS loans_cnt,
                ROUND(AVG(credit_amount), 2) AS avg_amount,
                ROUND(AVG(CASE WHEN credit_risk = 2 THEN 1.0 ELSE 0.0 END) * 100, 2) AS bad_pct
            FROM credit_applications
            GROUP BY purpose
            HAVING COUNT(*) >= 10
            ORDER BY avg_amount DESC
        """):
            print(" ", row)

        # 3) Группировка по двум признакам (тип жилья + статус риска) со средним возрастом и сроком
        print("\n[SQL 3] Средний возраст и срок кредита по жилью и статусу:")
        for row in cursor.execute("""
            SELECT
                housing,
                risk_label,
                COUNT(*) AS cnt,
                ROUND(AVG(age_years), 1) AS avg_age,
                ROUND(AVG(duration_months), 1) AS avg_months
            FROM credit_applications
            GROUP BY housing, risk_label
            ORDER BY housing, risk_label
        """):
            print(" ", row)


def main() -> None:
    """Главная функция: последовательно запускает все этапы лабораторной работы."""
    df = step1_load_and_clean()
    step2_describe_and_encode(df)
    step3_relationships_and_charts(df)
    step4_sqlite_queries(df)
    print("\nГотово! Все этапы лабораторной работы № 3 выполнены.")


if __name__ == "__main__":
    # Запускаем main() только при прямом запуске файла, а не при импорте из другого модуля
    main()