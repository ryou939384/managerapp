import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

DB_NAME = "workout.db"

FIXED_EXERCISES = [
    {"name": "バタフライマシン", "has_weight": True},
    {"name": "ベンチプレス", "has_weight": True},
    {"name": "シーテッドロー", "has_weight": True},
    {"name": "ラットプルダウン", "has_weight": True},
    {"name": "懸垂", "has_weight": False},
    {"name": "ダンベルカール", "has_weight": True},
    {"name": "ワンハンドダンベルロー", "has_weight": True},
    {"name": "未", "has_weight": True},
]

def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS workout_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exercise_id INTEGER NOT NULL,
                weight REAL,
                reps INTEGER,
                created_at TEXT NOT NULL,
                FOREIGN KEY (exercise_id) REFERENCES exercises (id)
            )
        """)
        for ex in FIXED_EXERCISES:
            cursor.execute("INSERT OR IGNORE INTO exercises (name) VALUES (?)", (ex["name"],))
        conn.commit()

def add_log(exercise_name, weight, reps):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO exercises (name) VALUES (?)", (exercise_name,))
        cursor.execute("SELECT id FROM exercises WHERE name = ?", (exercise_name,))
        exercise_id = cursor.fetchone()[0]
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cursor.execute(
            "INSERT INTO workout_logs (exercise_id, weight, reps, created_at) VALUES (?, ?, ?, ?)",
            (exercise_id, weight, reps, now)
        )
        conn.commit()

def delete_log(log_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM workout_logs WHERE id = ?", (log_id,))
        conn.commit()

def get_logs_by_exercise(exercise_name):
    with sqlite3.connect(DB_NAME) as conn:
        query = """
            SELECT w.id, w.created_at, w.weight, w.reps
            FROM workout_logs w
            JOIN exercises e ON w.exercise_id = e.id
            WHERE e.name = ?
            ORDER BY w.created_at ASC
        """
        df = pd.read_sql_query(query, conn, params=(exercise_name,))
    if not df.empty:
        df["created_at"] = pd.to_datetime(df["created_at"])
    return df

st.set_page_config(page_title="筋トレ管理アプリ", layout="wide")
st.markdown(
    """
    <style>
    /* PC画面向け（デフォルト） */
    div.stButton > button {
        height: 150px;
        border-radius: 12px;
    }
    div.stButton > button p {
        font-size: 24px;
        font-weight: bold;
        line-height: 1.3;
    }

    /* スマホ画面向け（画面幅 768px 以下） */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 1.5rem;
            padding-left: 1rem;
            padding-right: 1rem;
        }
        div[data-testid="stHorizontalBlock"] {
            display: grid !important;
            grid-template-columns: repeat(2, 1fr) !important;
            gap: 0.5rem !important;
        }
        div[data-testid="stColumn"] {
            width: 100% !important;
            min-width: 0 !important;
        }
        div.stButton > button {
            height: 85px;
            padding: 0.25rem;
        }
        div.stButton > button p {
            font-size: 14px;
        }
    }
    </style>
""", unsafe_allow_html=True)

init_db()

if "selected_exercise" not in st.session_state:
    st.session_state.selected_exercise = FIXED_EXERCISES[0]["name"]

st.title("筋トレ管理")

st.subheader("器具を選択")

cols = st.columns(4)
for idx, ex in enumerate(FIXED_EXERCISES):
    is_selected = st.session_state.selected_exercise == ex["name"]
    with cols[idx % 4]:
        if st.button(
            ex["name"],
            key=f"btn_{ex['name']}",
            use_container_width=True,
            type="primary" if is_selected else "secondary",
        ):
            st.session_state.selected_exercise = ex["name"]
            st.rerun()

selected_exercise = st.session_state.selected_exercise
selected_meta = next(ex for ex in FIXED_EXERCISES if ex["name"] == selected_exercise)
has_weight = selected_meta["has_weight"]

st.divider()

st.subheader(f"「{selected_exercise}」の記録を入力")

with st.form("workout_form", clear_on_submit=True):
    if has_weight:
        col1, col2 = st.columns(2)
        with col1:
            weight = st.number_input("重量 (kg)", min_value=0.0, step=2.5, value=40.0)
        with col2:
            reps = st.number_input("回数", min_value=1, step=1, value=10)
    else:
        weight = None
        reps = st.number_input("回数", min_value=1, step=1, value=10)

    submitted = st.form_submit_button("記録を保存", use_container_width=True)

    if submitted:
        add_log(selected_exercise, weight, reps)
        if has_weight:
            st.success(f"保存しました: {selected_exercise} / {weight}kg / {reps}回")
        else:
            st.success(f"保存しました: {selected_exercise} / {reps}回")
        st.rerun()

st.divider()

st.subheader(f"「{selected_exercise}」の推移と履歴")

df = get_logs_by_exercise(selected_exercise)

if df.empty:
    st.info(f"まだ「{selected_exercise}」の記録がありません。上のフォームから追加してください。")
else:
    if has_weight:
        max_weight = df["weight"].max()
        latest_weight = df["weight"].iloc[-1]
        m1, m2 = st.columns(2)
        m1.metric("最高重量 (PR)", f"{max_weight} kg")
        m2.metric("最新の重量", f"{latest_weight} kg")

        st.line_chart(df.set_index("created_at")["weight"], y_label="重量 (kg)", x_label="日時")

        st.dataframe(
            df.sort_values("created_at", ascending=False).rename(
                columns={"id": "ID", "created_at": "日時", "weight": "重量 (kg)", "reps": "回数"}
            ),
            use_container_width=True,
            hide_index=True
        )
    else:
        max_reps = int(df["reps"].max())
        latest_reps = int(df["reps"].iloc[-1])
        m1, m2 = st.columns(2)
        m1.metric("最高回数 (PR)", f"{max_reps} 回")
        m2.metric("最新の回数", f"{latest_reps} 回")

        st.line_chart(df.set_index("created_at")["reps"], y_label="回数", x_label="日時")

        st.dataframe(
            df.sort_values("created_at", ascending=False)[["id", "created_at", "reps"]].rename(
                columns={"id": "ID", "created_at": "日時", "reps": "回数"}
            ),
            use_container_width=True,
            hide_index=True
        )

    with st.expander("記録を削除する"):
        if has_weight:
            log_options = {
                row["id"]: f"ID:{row['id']} | {row['created_at'].strftime('%Y-%m-%d %H:%M')} | {row['weight']}kg / {row['reps']}回"
                for _, row in df.sort_values("created_at", ascending=False).iterrows()
            }
        else:
            log_options = {
                row["id"]: f"ID:{row['id']} | {row['created_at'].strftime('%Y-%m-%d %H:%M')} | {int(row['reps'])}回"
                for _, row in df.sort_values("created_at", ascending=False).iterrows()
            }
        target_id = st.selectbox(
            "削除する記録を選択",
            options=list(log_options.keys()),
            format_func=lambda x: log_options[x]
        )
        if st.button("選択した記録を削除", type="primary"):
            delete_log(target_id)
            st.success("記録を削除しました。")
            st.rerun()
