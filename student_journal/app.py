"""Веб-интерфейс (Streamlit) для электронного журнала успеваемости студентов."""

from __future__ import annotations

import csv
import html
import io
from pathlib import Path

import streamlit as st

from lab.errors import LabError, ValidationError
from lab.io_utils import load_students_csv, parse_grade_token
from lab.models import Student
from lab.processing import (
    add_student,
    calculate_group_stats,
    filter_students,
    remove_student_by_id,
    sort_students,
    update_student_grades,
)

DEFAULT_CSV_PATH = Path("data/students.csv")
DEFAULT_PASSING_AVG = 60.0


def parse_grades_text(raw_text: str) -> list[int | None]:
    """Разбирает строку оценок из веб-формы (через запятую или пробел; '-' или пусто = None)."""
    cleaned = raw_text.strip()
    if not cleaned:
        return []
    parts = cleaned.split(",") if "," in cleaned else cleaned.split()
    return [parse_grade_token(part) for part in parts]


def evaluate_pass_status(student: Student, min_passing_avg: float = DEFAULT_PASSING_AVG) -> tuple[bool, str]:
    """Проверяет допуск/сдачу: все оценки сданы (нет None) и средний балл >= порога."""
    has_grades = len(student.grades) > 0
    all_submitted = has_grades and all(g is not None for g in student.grades)
    avg_ok = student.average >= min_passing_avg

    if all_submitted and avg_ok:
        return True, f"Сдал (все оценки сданы, средний {student.average:.2f} >= {min_passing_avg:g})"

    reasons: list[str] = []
    if not has_grades:
        reasons.append("нет оценок")
    elif not all_submitted:
        missing_count = sum(1 for g in student.grades if g is None)
        reasons.append(f"не сдано работ: {missing_count}")
    if not avg_ok:
        reasons.append(f"средний балл {student.average:.2f} < {min_passing_avg:g}")

    return False, "Не сдал: " + ", ".join(reasons)


def students_to_csv_bytes(students: list[Student], min_passing_avg: float = DEFAULT_PASSING_AVG) -> bytes:
    """Формирует CSV-файл в памяти (в байтах UTF-8 с BOM для корректного открытия в Excel)."""
    max_grades = max((len(s.grades) for s in students), default=0)
    header = ["id", "name", "status", "average"] + [f"grade{i}" for i in range(1, max_grades + 1)]

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    for student in students:
        passed, _ = evaluate_pass_status(student, min_passing_avg=min_passing_avg)
        status_label = "Сдал" if passed else "Не сдал"
        cells = ["" if g is None else str(g) for g in student.grades]
        cells.extend([""] * (max_grades - len(cells)))
        writer.writerow([student.student_id, student.name, status_label, f"{student.average:.2f}", *cells])

    return buffer.getvalue().encode("utf-8-sig")


def top_students_to_csv_bytes(
    students: list[Student],
    top_n: int,
    min_passing_avg: float = DEFAULT_PASSING_AVG,
) -> bytes:
    """Формирует CSV-файл ТОП-N студентов в памяти."""
    if top_n <= 0:
        raise ValidationError("Параметр N должен быть больше 0.")
    ranked = sort_students(students, by="avg")[:top_n]

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "name", "status", "average", "grades"])
    for student in ranked:
        passed, _ = evaluate_pass_status(student, min_passing_avg=min_passing_avg)
        status_label = "Сдал" if passed else "Не сдал"
        grades_str = " ".join("-" if g is None else str(g) for g in student.grades)
        writer.writerow([student.student_id, student.name, status_label, f"{student.average:.2f}", grades_str])

    return buffer.getvalue().encode("utf-8-sig")


def render_students_html_table(
    students: list[Student],
    min_passing_avg: float = DEFAULT_PASSING_AVG,
) -> str:
    """Формирует HTML-таблицу со столбцом статуса (✅ / ❌) и подсказкой title при наведении."""
    max_grades = max((len(s.grades) for s in students), default=0)
    grade_headers = "".join(f"<th>Оценка {i + 1}</th>" for i in range(max_grades))

    body_rows: list[str] = []
    for s in students:
        passed, tooltip = evaluate_pass_status(s, min_passing_avg=min_passing_avg)
        icon = "✅" if passed else "❌"
        safe_tooltip = html.escape(tooltip, quote=True)
        safe_name = html.escape(s.name)

        grade_cells: list[str] = []
        for i in range(max_grades):
            val = s.grades[i] if i < len(s.grades) else None
            cell_text = "-" if val is None else str(val)
            grade_cells.append(f"<td class='num'>{html.escape(cell_text)}</td>")

        row_html = (
            f"<tr>"
            f"<td class='num'>{s.student_id}</td>"
            f"<td>{safe_name}</td>"
            f"<td class='status-cell'><span class='status-icon' title='{safe_tooltip}'>{icon}</span></td>"
            f"<td class='num'>{s.average:.2f}</td>"
            f"{''.join(grade_cells)}"
            f"</tr>"
        )
        body_rows.append(row_html)

    return f"""
    <div class="journal-table-wrap">
        <style>
            .journal-table-wrap {{
                overflow-x: auto;
                border: 1px solid rgba(49, 51, 63, 0.16);
                border-radius: 10px;
                margin-top: 6px;
            }}
            table.journal-table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 0.95rem;
            }}
            table.journal-table th,
            table.journal-table td {{
                padding: 10px 14px;
                border-bottom: 1px solid rgba(49, 51, 63, 0.12);
                text-align: left;
            }}
            table.journal-table th {{
                background-color: rgba(240, 242, 246, 0.85);
                font-weight: 600;
            }}
            table.journal-table tr:last-child td {{
                border-bottom: none;
            }}
            table.journal-table tr:hover td {{
                background-color: rgba(240, 242, 246, 0.45);
            }}
            table.journal-table td.num,
            table.journal-table th.num {{
                text-align: right;
            }}
            table.journal-table td.status-cell,
            table.journal-table th.status-cell {{
                text-align: center;
            }}
            .status-icon {{
                cursor: help;
                font-size: 1.15rem;
                display: inline-block;
            }}
        </style>
        <table class="journal-table">
            <thead>
                <tr>
                    <th class="num">ID</th>
                    <th>ФИО</th>
                    <th class="status-cell">Статус</th>
                    <th class="num">Средний балл</th>
                    {grade_headers}
                </tr>
            </thead>
            <tbody>
                {"".join(body_rows)}
            </tbody>
        </table>
    </div>
    """


def init_state() -> None:
    """Инициализирует список студентов в сессии браузера."""
    if "students" not in st.session_state:
        if DEFAULT_CSV_PATH.exists():
            try:
                st.session_state.students = load_students_csv(DEFAULT_CSV_PATH)
            except LabError:
                st.session_state.students = []
        else:
            st.session_state.students = []


def main() -> None:
    st.set_page_config(page_title="Журнал успеваемости студентов", page_icon="🎓", layout="wide")
    init_state()

    st.title("🎓 Электронный журнал успеваемости студентов")
    st.caption("Веб-приложение на базе модульного ядра lab (models, processing, io_utils, errors)")

    # --- Блок статистики по группе ---
    stats = calculate_group_stats(st.session_state.students)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Всего студентов", stats.count)
    col2.metric("Общий средний балл", f"{stats.overall_avg:.2f}")
    col3.metric(
        "Лучший студент",
        stats.best_student.name if stats.best_student else "—",
        f"{stats.best_student.average:.2f}" if stats.best_student else None,
    )
    col4.metric(
        "Худший студент",
        stats.worst_student.name if stats.worst_student else "—",
        f"{stats.worst_student.average:.2f}" if stats.worst_student else None,
    )

    st.divider()

    # --- Фильтрация, сортировка и таблица ---
    st.subheader("📋 Список студентов")
    f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
    name_query = f_col1.text_input("Поиск по ФИО", placeholder="Например: Иванов")
    min_avg = f_col2.number_input("Мин. средний балл", min_value=0.0, max_value=100.0, value=0.0, step=5.0)
    sort_by = f_col3.selectbox(
        "Сортировка",
        options=["id", "avg", "name"],
        format_func=lambda k: {"id": "По ID", "avg": "По среднему баллу (убыв.)", "name": "По ФИО (А–Я)"}[k],
    )

    # --- Боковая панель: импорт и экспорт CSV ---
    with st.sidebar:
        st.header("📂 Работа с CSV")

        uploaded_file = st.file_uploader("Загрузить CSV со студентами", type=["csv"])
        if uploaded_file is not None:
            if st.button("Импортировать загруженный файл", use_container_width=True):
                try:
                    temp_path = Path("_uploaded_temp.csv")
                    temp_path.write_bytes(uploaded_file.getvalue())
                    st.session_state.students = load_students_csv(temp_path)
                    temp_path.unlink(missing_ok=True)
                    st.success(f"Загружено студентов: {len(st.session_state.students)}")
                except LabError as exc:
                    st.error(f"Ошибка загрузки: {exc}")

        if DEFAULT_CSV_PATH.exists():
            if st.button("Сбросить к стартовому data/students.csv", use_container_width=True):
                st.session_state.students = load_students_csv(DEFAULT_CSV_PATH)
                st.info("Загружены стартовые данные.")

        st.divider()

        st.download_button(
            label="⬇️ Скачать текущий журнал (CSV)",
            data=students_to_csv_bytes(st.session_state.students, min_passing_avg=DEFAULT_PASSING_AVG),
            file_name="students_journal.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.subheader("🏆 Экспорт ТОП-N")
        max_n = max(len(st.session_state.students), 1)
        top_n = st.number_input("Количество лучших (N)", min_value=1, max_value=max_n, value=min(3, max_n), step=1)
        st.download_button(
            label=f"⬇️ Скачать ТОП-{int(top_n)} в CSV",
            data=top_students_to_csv_bytes(
                st.session_state.students,
                int(top_n),
                min_passing_avg=DEFAULT_PASSING_AVG,
            ),
            file_name=f"top_{int(top_n)}_students.csv",
            mime="text/csv",
            use_container_width=True,
        )

    try:
        visible_students = filter_students(
            st.session_state.students,
            min_avg=min_avg if min_avg > 0 else None,
            name_query=name_query or None,
        )
        visible_students = sort_students(visible_students, by=sort_by)
    except LabError as exc:
        st.error(str(exc))
        visible_students = []

    if not visible_students:
        st.info("Нет студентов, подходящих под условия фильтрации, или список пуст.")
    else:
        st.markdown(
            render_students_html_table(visible_students, min_passing_avg=DEFAULT_PASSING_AVG),
            unsafe_allow_html=True,
        )

    st.divider()

    # --- Формы управления: добавление, обновление оценок, удаление ---
    tab_add, tab_edit, tab_delete = st.tabs(["➕ Добавить студента", "✏️ Обновить оценки", "🗑️ Удалить студента"])

    with tab_add:
        with st.form("add_student_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1, 2, 2])
            new_id = c1.number_input("ID студента", min_value=1, step=1, value=len(st.session_state.students) + 1)
            new_name = c2.text_input("ФИО студента", placeholder="Смирнов Алексей")
            new_grades_str = c3.text_input(
                "Оценки (через запятую, '-' или пусто = пропуск)",
                placeholder="85, 90, -",
            )
            submitted = st.form_submit_button("Добавить студента")
            if submitted:
                try:
                    grades = parse_grades_text(new_grades_str)
                    created = add_student(
                        st.session_state.students,
                        student_id=int(new_id),
                        name=new_name,
                        grades=grades,
                    )
                    st.success(f"Студент {created.name} (ID={created.student_id}) добавлен!")
                    st.rerun()
                except LabError as exc:
                    st.error(f"Ошибка: {exc}")

    with tab_edit:
        if not st.session_state.students:
            st.info("Сначала добавьте хотя бы одного студента.")
        else:
            with st.form("edit_grades_form"):
                student_map = {f"{s.student_id} — {s.name}": s for s in st.session_state.students}
                selected_label = st.selectbox("Выберите студента", options=list(student_map.keys()))
                target = student_map[selected_label]
                current_str = ", ".join("-" if g is None else str(g) for g in target.grades)
                updated_grades_str = st.text_input(
                    "Новый список оценок (через запятую; '-' или пусто = пропуск)",
                    value=current_str,
                )
                submitted_edit = st.form_submit_button("Сохранить новые оценки")
                if submitted_edit:
                    try:
                        parsed = parse_grades_text(updated_grades_str)
                        updated = update_student_grades(
                            st.session_state.students,
                            student_id=target.student_id,
                            new_grades=parsed,
                        )
                        st.success(f"Оценки для {updated.name} обновлены (новый средний: {updated.average:.2f}).")
                        st.rerun()
                    except LabError as exc:
                        st.error(f"Ошибка: {exc}")

    with tab_delete:
        if not st.session_state.students:
            st.info("Список студентов пуст.")
        else:
            with st.form("delete_student_form"):
                student_map = {f"{s.student_id} — {s.name}": s.student_id for s in st.session_state.students}
                del_label = st.selectbox("Кого удалить?", options=list(student_map.keys()))
                submitted_del = st.form_submit_button("Удалить выбранного студента", type="primary")
                if submitted_del:
                    try:
                        removed = remove_student_by_id(st.session_state.students, student_map[del_label])
                        st.warning(f"Студент {removed.name} (ID={removed.student_id}) удалён.")
                        st.rerun()
                    except LabError as exc:
                        st.error(f"Ошибка: {exc}")


if __name__ == "__main__":
    main()
