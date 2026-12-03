"""Лабораторная работа № 3: анализ German Credit Data."""
from pathlib import Path  # Работа с путями к файлам.
import sqlite3  # Работа с локальной базой SQLite.
import pandas as pd  # Обработка табличных данных.
import matplotlib.pyplot as plt  # Построение и сохранение графиков.
import seaborn as sns  # Статистическая визуализация.

ROOT = Path(__file__).resolve().parent  # Папка с программой.
OUT = ROOT / 'results_revised'  # Папка для результатов.
URL = 'https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data'  # Источник UCI.
COLUMNS = [  # Названия 20 признаков и целевой переменной по спецификации UCI.
    'checking_status', 'duration', 'credit_history', 'purpose',  # Счет, срок, история, цель.
    'credit_amount', 'savings', 'employment', 'installment_rate',  # Сумма, сбережения, стаж, платеж.
    'personal_status', 'other_debtors', 'residence_since', 'property',  # Семейный статус, поручители, жилье.
    'age', 'other_installment_plans', 'housing', 'existing_credits',  # Возраст, платежи, жилье, кредиты.
    'job', 'dependents', 'telephone', 'foreign_worker', 'risk',  # Работа, иждивенцы, телефон, статус, риск.
]  # Конец списка столбцов.
NUM = ['duration', 'credit_amount', 'installment_rate', 'residence_since', 'age', 'existing_credits', 'dependents']  # Числовые признаки.
CAT = [c for c in COLUMNS if c not in NUM and c != 'risk']  # Категориальные признаки.
PURPOSE = {'A40':'Автомобиль (новый)', 'A41':'Автомобиль (б/у)', 'A42':'Мебель', 'A43':'Радио/ТВ', 'A44':'Бытовая техника', 'A45':'Ремонт', 'A46':'Образование', 'A47':'Отпуск', 'A48':'Переподготовка', 'A49':'Бизнес', 'A410':'Прочее'}  # Расшифровка целей.

def load_data():  # Загрузка и очистка данных.
    local = ROOT / 'german.data'  # Путь к локальной копии.
    df = pd.read_csv(local if local.exists() else URL, sep=r'\s+', header=None, names=COLUMNS, na_values=['?', 'NA'])  # Читаем данные с разделителем-пробелом.
    print('Размер:', df.shape, '\nПропуски:\n', df.isna().sum())  # Проверяем структуру и пропуски.
    df = df.dropna(subset=['risk']).copy()  # Не восстанавливаем неизвестные целевые метки.
    for col in NUM:  # Перебираем числовые признаки.
        df[col] = pd.to_numeric(df[col], errors='coerce')  # Преобразуем в числовой тип.
        df[col] = df[col].fillna(df[col].median())  # Заполняем пропуски медианой.
    for col in CAT:  # Перебираем категориальные признаки.
        df[col] = df[col].fillna('Unknown')  # Выделяем неизвестную категорию отдельно.
    assert df['risk'].isin([1, 2]).all()  # Контролируем допустимые исходные метки.
    df['risk'] = df['risk'].map({1: 'good', 2: 'bad'})  # Расшифровываем классы UCI.
    df['purpose'] = df['purpose'].map(PURPOSE).fillna('Неизвестно')  # Расшифровываем цели кредита.
    assert not df.isna().any().any()  # Проверяем отсутствие пропусков после обработки.
    return df  # Возвращаем очищенный набор данных.

def analyze(df):  # Расчет описательных статистик и группировок.
    stats = df[NUM].describe().T  # Среднее, стандартное отклонение, квартили, минимум и максимум.
    stats.to_csv(OUT / 'statistics.csv', encoding='utf-8-sig')  # Сохраняем статистики.
    print('\nЧисловые статистики:\n', stats.round(2))  # Выводим статистики в терминал.
    frequencies = []  # Создаем список таблиц частот.
    for col in CAT + ['risk']:  # Анализируем все категории и целевой класс.
        counts = df[col].value_counts().rename('count').rename_axis('category').reset_index()  # Считаем частоты.
        counts['share_pct'] = counts['count'] / len(df) * 100  # Рассчитываем доли в процентах.
        counts.insert(0, 'feature', col)  # Добавляем имя признака.
        frequencies.append(counts)  # Сохраняем результат очередного признака.
    pd.concat(frequencies, ignore_index=True).to_csv(OUT / 'frequencies.csv', index=False, encoding='utf-8-sig')  # Объединяем частоты.
    encoded = pd.get_dummies(df.drop(columns='risk'), columns=CAT, dtype=int)  # Кодируем категории без искусственного порядка.
    encoded['risk_bad'] = df['risk'].eq('bad').astype(int)  # Целевой класс: 1 — плохой, 0 — хороший.
    encoded.to_csv(OUT / 'encoded.csv', index=False, encoding='utf-8-sig')  # Сохраняем числовой набор.
    corr = encoded[NUM + ['risk_bad']].corr()  # Корреляции Пирсона числовых признаков и бинарной цели.
    corr.to_csv(OUT / 'correlation.csv')  # Сохраняем матрицу корреляций.
    groups = df.groupby('risk').agg(count=('credit_amount', 'size'), mean_amount=('credit_amount', 'mean'), median_amount=('credit_amount', 'median'), mean_duration=('duration', 'mean'), mean_age=('age', 'mean'))  # Сравниваем классы риска.
    purposes = df.assign(bad=df['risk'].eq('bad')).groupby('purpose').agg(count=('credit_amount', 'size'), mean_amount=('credit_amount', 'mean'), bad_share=('bad', 'mean')).sort_values('count', ascending=False)  # Группируем по целям.
    groups.to_csv(OUT / 'by_risk.csv')  # Сохраняем группировку по риску.
    purposes.to_csv(OUT / 'by_purpose.csv', encoding='utf-8-sig')  # Сохраняем группировку по цели.
    print('\nПо риску:\n', groups.round(2), '\nПо целям:\n', purposes.round(2))  # Выводим группировки.
    return encoded, corr  # Возвращаем кодированную таблицу и корреляции.

def save_plot(name):  # Общая функция сохранения графиков.
    plt.tight_layout()  # Устраняем наложения подписей.
    plt.savefig(OUT / name, dpi=240, bbox_inches='tight')  # Сохраняем изображение высокого разрешения.
    plt.close()  # Освобождаем ресурсы фигуры.

def visualize(df, corr):  # Строим графики разных типов.
    sns.set_theme(style='whitegrid', font='DejaVu Sans', font_scale=1.15)  # Настраиваем читаемые подписи и общий стиль.
    palette = {'good': '#287B85', 'bad': '#C65D43'}  # Единые цвета классов на всех графиках.
    labels = {'credit_amount':'Сумма кредита, DM','duration':'Срок кредита, мес.','age':'Возраст, лет','installment_rate':'Доля платежа','residence_since':'Срок проживания','existing_credits':'Число кредитов','dependents':'Иждивенцы','risk_bad':'Плохой риск'}  # Названия осей.
    for col, name in [('credit_amount','01_amount'),('duration','02_duration'),('age','03_age')]:  # Строим три отдельные крупные гистограммы.
        fig, ax = plt.subplots(figsize=(8.5, 4.8))  # Отдельная фигура для каждого показателя.
        sns.histplot(data=df, x=col, bins=24, color='#287B85', edgecolor='white', ax=ax)  # Показываем форму распределения.
        ax.axvline(df[col].median(), color='#C65D43', linestyle='--', linewidth=2, label=f'Медиана: {df[col].median():.1f}')  # Отмечаем медиану.
        ax.axvline(df[col].mean(), color='#253D60', linewidth=2, label=f'Среднее: {df[col].mean():.1f}')  # Отмечаем среднее.
        ax.set(xlabel=labels[col], ylabel='Количество наблюдений')  # Указываем единицы измерения.
        ax.legend(frameon=True)  # Добавляем легенду.
        save_plot(f'{name}.png')  # Сохраняем график.
    fig, axes = plt.subplots(2, 2, figsize=(8.5, 6.5))  # Сетка для четырех дискретных признаков.
    for col, ax in zip(NUM[2:4] + NUM[5:], axes.flat):  # Выбираем дискретные числовые признаки.
        counts = df[col].value_counts().sort_index()  # Подсчитываем каждое значение.
        bars = ax.bar(counts.index, counts.values, color='#287B85', width=.65)  # Показываем отдельные частоты.
        ax.bar_label(bars, padding=2, fontsize=10)  # Подписываем абсолютные частоты.
        ax.set(xlabel=labels[col], ylabel='Число', xticks=counts.index, ylim=(0, counts.max()*1.2))  # Настраиваем оси.
    save_plot('04_discrete.png')  # Сохраняем панель распределений.
    fig, ax = plt.subplots(figsize=(8.5, 4.8))  # Создаем график классов.
    counts = df['risk'].value_counts().reindex(['good','bad'])  # Считаем частоты классов.
    bars = ax.bar(counts.index, counts.values, color=[palette[k] for k in counts.index], width=.55)  # Строим столбцы.
    ax.bar_label(bars, labels=[f'{v} ({v/len(df):.0%})' for v in counts], padding=5)  # Подписываем число и долю.
    ax.set(ylabel='Количество наблюдений', xlabel='Класс кредитного риска', ylim=(0, 800))  # Настраиваем шкалу.
    save_plot('05_risk.png')  # Сохраняем график классов.
    fig, ax = plt.subplots(figsize=(8.5, 5.5))  # Создаем крупную диаграмму целей.
    sns.countplot(data=df, y='purpose', hue='risk', order=df['purpose'].value_counts().index, palette=palette, ax=ax)  # Сравниваем частоты с разбивкой по риску.
    ax.set(xlabel='Количество наблюдений', ylabel='')  # Подписываем ось частот.
    ax.legend(title='Риск', loc='lower right')  # Добавляем легенду.
    save_plot('06_purpose.png')  # Сохраняем диаграмму целей.
    for col, name in [('credit_amount','07_box_amount'),('duration','08_box_duration')]:  # Отдельно сравниваем суммы и сроки по классам.
        fig, ax = plt.subplots(figsize=(8.5, 5))  # Создаем крупную фигуру.
        sns.boxplot(data=df, x='risk', y=col, order=['good','bad'], hue='risk', palette=palette, legend=False, ax=ax)  # Показываем медианы, квартили и выбросы.
        ax.set(xlabel='Класс кредитного риска', ylabel=labels[col])  # Подписываем оси.
        save_plot(f'{name}.png')  # Сохраняем диаграмму размаха.
    fig, ax = plt.subplots(figsize=(8.5, 7))  # Выделяем достаточно места под подписи матрицы.
    renamed = corr.rename(index=labels, columns=labels)  # Переводим подписи признаков.
    sns.heatmap(renamed, annot=True, fmt='.2f', cmap='vlag', center=0, vmin=-1, vmax=1, square=True, annot_kws={'size':11}, ax=ax)  # Строим корреляционную матрицу.
    ax.tick_params(axis='x', rotation=40, labelsize=10)  # Поворачиваем горизонтальные подписи.
    ax.tick_params(axis='y', rotation=0, labelsize=10)  # Оставляем вертикальные подписи горизонтальными.
    plt.setp(ax.get_xticklabels(), ha='right')  # Выравниваем подписи по краям ячеек.
    save_plot('09_correlation.png')  # Сохраняем тепловую карту.
    fig, ax = plt.subplots(figsize=(8.5, 5))  # Создаем диаграмму рассеяния.
    sns.scatterplot(data=df, x='duration', y='credit_amount', hue='risk', palette=palette, alpha=.55, s=26, ax=ax)  # Показываем отдельные наблюдения.
    ax.set(xlabel=labels['duration'], ylabel=labels['credit_amount'])  # Подписываем оси.
    ax.legend(title='Риск')  # Добавляем легенду.
    save_plot('10_scatter.png')  # Сохраняем график взаимосвязи.
    fig, ax = plt.subplots(figsize=(8.5, 4.8))  # Создаем дополнительную диаграмму долей риска.
    grouped = df.assign(bad=df['risk'].eq('bad')).groupby('purpose').agg(n=('bad','size'), share=('bad','mean'))  # Считаем размер и долю bad.
    grouped = grouped[grouped['n'] >= 30].sort_values('share')  # Оставляем группы с 30 и более наблюдениями.
    bars = ax.barh(grouped.index, grouped['share']*100, color='#C65D43')  # Строим горизонтальные столбцы.
    ax.bar_label(bars, labels=[f'{s:.1%} (n={n})' for s,n in zip(grouped['share'],grouped['n'])], padding=4, fontsize=10)  # Подписываем долю и размер группы.
    ax.axvline(df['risk'].eq('bad').mean()*100, linestyle='--', color='#253D60', label='Вся выборка: 30%')  # Отмечаем общий уровень риска.
    ax.set(xlabel='Доля класса bad, %', xlim=(0, 60))  # Настраиваем ось процентов.
    ax.legend(loc='lower right')  # Добавляем легенду.
    save_plot('11_risk_by_purpose.png')  # Сохраняем график долей.

def database(df, encoded):  # Создание базы и выполнение SQL-запросов.
    queries = {  # Словарь имен и текстов запросов.
        'selection': 'SELECT age, purpose, credit_amount, duration, risk FROM credits WHERE risk = ? AND credit_amount > ? ORDER BY credit_amount DESC LIMIT 10',  # Фильтр и сортировка.
        'purpose': 'SELECT purpose, COUNT(*) AS n, ROUND(AVG(credit_amount), 2) AS avg_amount FROM credits GROUP BY purpose ORDER BY n DESC',  # Агрегация по целям.
        'risk': 'SELECT risk, COUNT(*) AS n, ROUND(AVG(duration), 2) AS avg_duration, ROUND(AVG(credit_amount), 2) AS avg_amount FROM credits GROUP BY risk',  # Сравнение классов.
        'having': "SELECT purpose, COUNT(*) AS n, ROUND(100.0 * AVG(CASE WHEN risk='bad' THEN 1 ELSE 0 END), 2) AS bad_pct FROM credits GROUP BY purpose HAVING COUNT(*) >= 30 ORDER BY bad_pct DESC",  # Доля плохих кредитов в крупных группах.
    }  # Завершаем словарь запросов.
    with sqlite3.connect(OUT / 'german_credit.sqlite') as conn:  # Открываем соединение с базой.
        df.to_sql('credits', conn, if_exists='replace', index=False)  # Создаем и заполняем очищенную таблицу.
        encoded.to_sql('credits_encoded', conn, if_exists='replace', index=False)  # Сохраняем кодированную таблицу.
        for name, sql in queries.items():  # Выполняем каждый запрос.
            result = pd.read_sql_query(sql, conn, params=('bad', 5000) if name == 'selection' else None)  # Передаем параметры отдельно от SQL.
            result.to_csv(OUT / f'sql_{name}.csv', index=False, encoding='utf-8-sig')  # Сохраняем результаты запроса.
            print(f'\nSQL {name}:\n{result.to_string(index=False)}')  # Выводим результат.
        assert conn.execute('SELECT COUNT(*) FROM credits').fetchone()[0] == len(df)  # Проверяем полноту записи.
    (OUT / 'queries.sql').write_text(';\n\n'.join(sql.replace('risk = ? AND credit_amount > ?', "risk = 'bad' AND credit_amount > 5000") for sql in queries.values()) + ';\n', encoding='utf-8')  # Сохраняем исполняемые SQL-запросы.

def main():  # Главная функция программы.
    OUT.mkdir(exist_ok=True)  # Создаем папку результатов.
    df = load_data()  # Загружаем и очищаем данные.
    df.to_csv(OUT / 'cleaned.csv', index=False, encoding='utf-8-sig')  # Экспортируем очищенный набор.
    encoded, corr = analyze(df)  # Выполняем статистический анализ.
    visualize(df, corr)  # Строим графики.
    database(df, encoded)  # Создаем SQLite и выполняем запросы.
    print(f'\nГотово: {OUT}')  # Сообщаем местоположение результатов.

if __name__ == '__main__':  # Запускаем только при прямом выполнении файла.
    main()  # Выполняем все этапы работы.
