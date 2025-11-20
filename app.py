# app.py
import sqlite3
from datetime import date, datetime, timezone, timedelta

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

DB_PATH = "tracker.db"

USERS = ["Cem Bilen", "Kübra Acar", "Doğa Sili"]
BRANDS = [
    "LTB", "Tivibu", "Fuzul Ev/Oto", "Levi's", "Dockers",
    "Toyzz Shop", "Tommy Hilfiger", "Calvin Klein", "Lufian",
    "Daikin", "Enplus", "Yükselen Koleji", "Genpa",
]

STATUSES = ["Planned", "In Progress", "Waiting", "Not Completed", "Done"]
CHANNELS = ["Mail", "Meet", "Telefon", "Yüz yüze", "Internal", "Yok"]

MONTHS_TR = [
    ("Ocak", 1), ("Şubat", 2), ("Mart", 3), ("Nisan", 4),
    ("Mayıs", 5), ("Haziran", 6), ("Temmuz", 7), ("Ağustos", 8),
    ("Eylül", 9), ("Ekim", 10), ("Kasım", 11), ("Aralık", 12),
]
MONTH_NUM_TO_NAME = {num: name for name, num in MONTHS_TR}

# İstanbul saati (UTC+3)
IST_TZ = timezone(timedelta(hours=3))


def get_istanbul_time_str():
    now = datetime.now(IST_TZ)
    return now.strftime("%H:%M:%S")


# ------- TEMA TANIMLARI (5 tema) --------
THEMES = {
    "dark": {
        "label": "Gece – Koyu Mavi",
        "bg": "#020617",
        "text": "#e5e7eb",
        "primary": "#2563eb",
        "secondary": "#4b5563",
        "card": "#020617",
    },
    "light": {
        "label": "Gündüz – Açık",
        "bg": "#f9fafb",
        "text": "#111827",
        "primary": "#2563eb",
        "secondary": "#e5e7eb",
        "card": "#ffffff",
    },
    "blue": {
        "label": "Mavi Dashboard",
        "bg": "#0b1120",
        "text": "#e5e7eb",
        "primary": "#38bdf8",
        "secondary": "#1e293b",
        "card": "#020617",
    },
    "purple": {
        "label": "Mor Neon",
        "bg": "#050114",
        "text": "#f9fafb",
        "primary": "#a855f7",
        "secondary": "#312e81",
        "card": "#0b021f",
    },
    "green": {
        "label": "Yeşil Minimal",
        "bg": "#0b1410",
        "text": "#e5f4eb",
        "primary": "#22c55e",
        "secondary": "#14532d",
        "card": "#020c09",
    },
}


# ------------ CSS / TEMA ------------

def inject_css(theme_dict):
    bg = theme_dict["bg"]
    text = theme_dict["text"]
    primary = theme_dict["primary"]
    secondary = theme_dict["secondary"]
    card = theme_dict["card"]

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg};
            color: {text};
        }}

        .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 3rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }}

        h1, h2, h3 {{
            font-weight: 600;
        }}

        .stButton>button {{
            border-radius: 999px;
            padding: 0.35rem 1.3rem;
            border: 1px solid {primary};
            background-color: {primary};
            color: white;
        }}
        .stButton>button:hover {{
            filter: brightness(1.08);
        }}

        div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {{
            background-color: {card};
            border-radius: 12px;
            padding: 0.35rem;
            border: 1px solid {secondary};
        }}

        section[data-testid="stSidebar"] {{
            background-color: {secondary};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ------------ DB HELPERS ------------

def get_conn():
    return sqlite3.connect(DB_PATH)


def ensure_column_exists(c, table_name, column_name, column_def):
    c.execute(f"PRAGMA table_info({table_name})")
    cols = [row[1] for row in c.fetchall()]
    if column_name not in cols:
        c.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_db():
    conn = get_conn()
    c = conn.cursor()

    # Tasks
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT NOT NULL,
            brand TEXT NOT NULL,
            task_title TEXT NOT NULL,
            task_detail TEXT,
            status TEXT NOT NULL,
            deadline DATE,
            internal_deadline DATE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    ensure_column_exists(c, "tasks", "extra_text", "TEXT")
    ensure_column_exists(c, "tasks", "link_url", "TEXT")

    # Monthly summaries
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS monthly_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT NOT NULL,
            brand TEXT NOT NULL,
            month_label TEXT NOT NULL,
            note1 TEXT,
            note2 TEXT,
            note3 TEXT,
            note4 TEXT
        )
        """
    )

    # Weekly status
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS weekly_status (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand TEXT NOT NULL,
            week_label TEXT NOT NULL,
            last_week_tasks TEXT,
            communication_channel TEXT,
            communication_date DATE,
            this_week_tasks TEXT
        )
        """
    )

    # Users
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL
        )
        """
    )

    # Settings
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )

    # Custom pages (sandbox modlar)
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            page_key TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            content TEXT
        )
        """
    )

    conn.commit()

    # Varsayılan kullanıcılar
    c.execute("SELECT COUNT(*) FROM users")
    count = c.fetchone()[0]
    if count == 0:
        default_users = [
            ("cem_user",   "cem-9482",   "Cem Bilen",  "member"),
            ("kubra_user", "kb-5271",    "Kübra Acar", "member"),
            ("doga_user",  "dg-6314",    "Doğa Sili",  "member"),
            ("teamlead",   "tl-9045",    "Team Lead",  "admin"),
        ]
        c.executemany(
            "INSERT INTO users (username, password, full_name, role) VALUES (?,?,?,?)",
            default_users,
        )
        conn.commit()

    conn.close()


def fetch_all(query, params=None):
    conn = get_conn()
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute(query, params or [])
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_setting(key, default=None):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = c.fetchone()
    conn.close()
    if row:
        return row[0]
    return default


def set_setting(key, value):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit()
    conn.close()


# ----- Kullanıcıya özel ayarlar (tema / default sayfa / filtreler) -----

def get_user_theme(username: str) -> str:
    return get_setting(f"user:{username}:theme", "dark")


def set_user_theme(username: str, theme_name: str):
    set_setting(f"user:{username}:theme", theme_name)


def get_user_default_page(username: str) -> str:
    return get_setting(f"user:{username}:default_page", "Günlük Taskler")


def set_user_default_page(username: str, page_label: str):
    set_setting(f"user:{username}:default_page", page_label)


def get_user_task_filters(username: str):
    owner = get_setting(f"user:{username}:tasks_owner_filter", None)
    brand = get_setting(f"user:{username}:tasks_brand_filter", None)
    status = get_setting(f"user:{username}:tasks_status_filter", None)
    return owner, brand, status


def set_user_task_filters(username: str, owner: str, brand: str, status: str):
    set_setting(f"user:{username}:tasks_owner_filter", owner)
    set_setting(f"user:{username}:tasks_brand_filter", brand)
    set_setting(f"user:{username}:tasks_status_filter", status)


# ------------ AUTH ------------

def login_screen():
    st.title("CRO Team Tracker - Giriş")

    username = st.text_input("Kullanıcı Adı")
    password = st.text_input("Şifre", type="password")

    if st.button("Giriş Yap"):
        conn = get_conn()
        c = conn.cursor()
        c.execute(
            "SELECT username, full_name, role FROM users WHERE username=? AND password=?",
            (username, password),
        )
        row = c.fetchone()
        conn.close()

        if row:
            st.session_state["user"] = {
                "username": row[0],
                "full_name": row[1],
                "role": row[2],
            }
            st.success("Giriş başarılı")
            if hasattr(st, "experimental_rerun"):
                st.experimental_rerun()
            else:
                st.rerun()
        else:
            st.error("Kullanıcı adı veya şifre hatalı")


# ------------ UI: GÜNLÜK TASKLER ------------

STATUS_ICONS = {
    "Done": "🟢 Done",
    "In Progress": "🟡 In Progress",
    "Waiting": "🟠 Waiting",
    "Not Completed": "🔴 Not Completed",
    "Planned": "🔵 Planned",
}


def page_daily_tasks(current_owner_name, role, username):
    st.header("Günlük Taskler")

    extra_label = get_setting("tasks_extra_label", "")

    st.subheader("Yeni Task Ekle")

    col1, col2 = st.columns(2)
    with col1:
        if role == "member" and current_owner_name in USERS:
            owner = st.selectbox(
                "Sorumlu",
                USERS,
                index=USERS.index(current_owner_name),
                disabled=True,
            )
        else:
            owner = st.selectbox("Sorumlu", USERS)

        brand = st.selectbox("Marka", BRANDS)
        task_title = st.text_input("Task Başlığı")
        status = st.selectbox("Durum", STATUSES, index=0)
        deadline = st.date_input("Deadline (opsiyonel)", value=None)

    with col2:
        internal_deadline = st.date_input("Internal Deadline (opsiyonel)", value=None)
        task_detail = st.text_area("Detay / Notlar", height=120)
        link_url = st.text_input("İlgili link (opsiyonel)", "")
        if extra_label:
            extra_text = st.text_input(extra_label, "")
        else:
            extra_text = None

    if st.button("Task Kaydet", type="primary"):
        if not task_title:
            st.error("Task başlığını yazmalısın.")
        else:
            conn = get_conn()
            c = conn.cursor()
            c.execute(
                """
                INSERT INTO tasks
                (owner, brand, task_title, task_detail, status,
                 deadline, internal_deadline, extra_text, link_url)
                VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    owner,
                    brand,
                    task_title,
                    task_detail,
                    status,
                    str(deadline) if isinstance(deadline, date) else None,
                    str(internal_deadline) if isinstance(internal_deadline, date) else None,
                    extra_text,
                    link_url or None,
                ),
            )
            conn.commit()
            conn.close()
            st.success("Task kaydedildi ✔")

    # -------- MINI DASHBOARD / KPI --------
    st.markdown("---")
    st.subheader("Task Özeti")

    all_rows = fetch_all("SELECT * FROM tasks ORDER BY id DESC")
    df_metrics = None
    critical_df = None

    if all_rows:
        df_all = pd.DataFrame(all_rows)
        df_all["deadline_date"] = pd.to_datetime(df_all["deadline"], errors="coerce").dt.date
        df_all["updated_at_dt"] = pd.to_datetime(df_all["updated_at"], errors="coerce")

        if role == "member" and current_owner_name:
            df_metrics = df_all[df_all["owner"] == current_owner_name].copy()
        else:
            df_metrics = df_all.copy()

        today = date.today()
        week_end = today + timedelta(days=7)

        open_mask = df_metrics["status"] != "Done"
        deadlines = df_metrics["deadline_date"]

        overdue_mask = open_mask & deadlines.notna() & (deadlines < today)
        this_week_mask = open_mask & deadlines.notna() & (deadlines >= today) & (deadlines <= week_end)

        total_open = int(open_mask.sum())
        total_overdue = int(overdue_mask.sum())
        total_week = int(this_week_mask.sum())

        done_week_mask = (df_metrics["status"] == "Done") & df_metrics["updated_at_dt"].notna() & (
            df_metrics["updated_at_dt"].dt.date >= today - timedelta(days=7)
        )
        done_week = int(done_week_mask.sum())

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Açık Task", total_open)
        with c2:
            st.metric("Gecikmiş", total_overdue)
        with c3:
            st.metric("Bu Hafta Deadline", total_week)
        with c4:
            st.metric("Son 7 Günde Done", done_week)

        # Kritik tasklar (overdue + önümüzdeki 7 gün)
        critical_mask = open_mask & deadlines.notna() & (
            (deadlines < today) | ((deadlines >= today) & (deadlines <= week_end))
        )
        critical_df = df_metrics[critical_mask].copy()
        if not critical_df.empty:
            critical_df = critical_df.sort_values("deadline_date")

    else:
        st.info("Henüz task yok, özet gösterilemiyor.")

    # -------- LİSTE / KRİTİK TABLAR --------
    st.markdown("---")
    st.subheader("Task Listesi")

    tab_list, tab_critical = st.tabs(["Liste", "Kritik Tasklar"])

    # --- TAB 1: LİSTE ---
    with tab_list:
        # Kullanıcıya özel default filtreler
        saved_owner, saved_brand, saved_status = get_user_task_filters(username)

        owner_options = ["Hepsi"] + USERS
        brand_options = ["Hepsi"] + BRANDS
        status_options = ["Hepsi"] + STATUSES

        # varsayılan owner
        if saved_owner in owner_options:
            default_owner_filter = saved_owner
        elif role == "member" and current_owner_name in USERS:
            default_owner_filter = current_owner_name
        else:
            default_owner_filter = "Hepsi"

        if saved_brand in brand_options:
            default_brand_filter = saved_brand
        else:
            default_brand_filter = "Hepsi"

        if saved_status in status_options:
            default_status_filter = saved_status
        else:
            default_status_filter = "Hepsi"

        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            f_owner = st.selectbox(
                "Çalışan filtresi", owner_options,
                index=owner_options.index(default_owner_filter),
            )
        with fc2:
            f_brand = st.selectbox(
                "Marka filtresi", brand_options,
                index=brand_options.index(default_brand_filter),
            )
        with fc3:
            f_status = st.selectbox(
                "Durum filtresi", status_options,
                index=status_options.index(default_status_filter),
            )

        # Gelişmiş filtreler (tarih + arama)
        with st.expander("Gelişmiş Filtreler", expanded=False):
            gf1, gf2 = st.columns(2)
            with gf1:
                deadline_from = st.date_input("Deadline başlangıç", value=None, key="dl_from")
            with gf2:
                deadline_to = st.date_input("Deadline bitiş", value=None, key="dl_to")
            search_text = st.text_input("Arama (başlık / detay / marka / ekstra)", key="task_search")

        # SQL query
        query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        if f_owner != "Hepsi":
            query += " AND owner=?"
            params.append(f_owner)
        if f_brand != "Hepsi":
            query += " AND brand=?"
            params.append(f_brand)
        if f_status != "Hepsi":
            query += " AND status=?"
            params.append(f_status)
        if deadline_from:
            query += " AND deadline >= ?"
            params.append(str(deadline_from))
        if deadline_to:
            query += " AND deadline <= ?"
            params.append(str(deadline_to))
        if search_text:
            like = f"%{search_text}%"
            query += " AND (task_title LIKE ? OR task_detail LIKE ? OR brand LIKE ? OR extra_text LIKE ?)"
            params.extend([like, like, like, like])

        query += " ORDER BY deadline IS NULL, deadline ASC, id DESC"
        rows = fetch_all(query, params)

        if rows:
            original_status = {r["id"]: r["status"] for r in rows}
            df = pd.DataFrame(rows)

            today = date.today()
            df["deadline_date"] = pd.to_datetime(df["deadline"], errors="coerce").dt.date

            def overdue_symbol(row):
                d = row.get("deadline_date")
                s = row.get("status")
                if d and s != "Done" and d < today:
                    return "🔴"
                return ""

            df["⏰"] = df.apply(overdue_symbol, axis=1)
            df["Durum"] = df["status"].map(STATUS_ICONS).fillna(df["status"])

            # Link sütunu
            def link_icon(url):
                if isinstance(url, str) and url.strip():
                    return "🔗"
                return ""

            df["Link"] = df["link_url"].apply(link_icon)

            col_order = [
                "⏰", "Durum", "id", "owner", "brand",
                "task_title", "deadline", "internal_deadline",
                "Link", "extra_text", "task_detail",
            ]
            df = df[[c for c in col_order if c in df.columns]]

            # status kolonunu edit edilebilir tut
            df["status"] = [original_status[row_id] for row_id in df["id"]]

            col_config = {
                "⏰": st.column_config.Column(" ", width="small", disabled=True),
                "Durum": st.column_config.Column("Durum (Görünüm)", disabled=True, width="medium"),
                "Link": st.column_config.Column("🔗", width="small", disabled=True),
                "status": st.column_config.SelectboxColumn("Durum", options=STATUSES),
            }

            edited_df = st.data_editor(
                df,
                hide_index=True,
                column_config=col_config,
                disabled=[c for c in df.columns if c not in ["status"]],
                use_container_width=True,
            )

            # CSV export
            csv_data = edited_df.drop(columns=["status"], errors="ignore").to_csv(index=False).encode("utf-8")
            st.download_button(
                "CSV Olarak İndir",
                data=csv_data,
                file_name="tasks_filtered.csv",
                mime="text/csv",
            )

            save_col, delete_col = st.columns([2, 1])
            with save_col:
                if st.button("Durum Değişikliklerini Kaydet"):
                    conn = get_conn()
                    c = conn.cursor()
                    changes = 0
                    for _, row in edited_df.iterrows():
                        task_id = int(row["id"])
                        new_status = row["status"]
                        if original_status.get(task_id) != new_status:
                            c.execute(
                                "UPDATE tasks SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                                (new_status, task_id),
                            )
                            changes += 1
                    conn.commit()
                    conn.close()
                    if changes:
                        st.success(f"{changes} satır güncellendi.")
                    else:
                        st.info("Herhangi bir değişiklik yapılmadı.")

            # Admin silme
            if role == "admin":
                with delete_col:
                    st.markdown("**Admin için Silme**")
                    del_id = st.number_input("ID", min_value=1, step=1, key="delete_task_id")
                    if st.button("Task Sil", key="btn_delete_task"):
                        conn = get_conn()
                        c = conn.cursor()
                        c.execute("DELETE FROM tasks WHERE id=?", (int(del_id),))
                        conn.commit()
                        conn.close()
                        st.success(f"ID={int(del_id)} task silindi.")
        else:
            st.info("Filtreye uygun kayıt yok.")

    # --- TAB 2: KRİTİK TASKLAR ---
    with tab_critical:
        st.caption("Gecikmiş veya önümüzdeki 7 gün içinde deadline'ı olan açık tasklar.")
        if critical_df is not None and not critical_df.empty:
            show_cols = [
                "owner", "brand", "task_title",
                "status", "deadline_date", "internal_deadline",
            ]
            crit_view = critical_df[[c for c in show_cols if c in critical_df.columns]].rename(
                columns={"deadline_date": "deadline"}
            )
            st.dataframe(crit_view, use_container_width=True)
        else:
            st.info("Şu anda kritik task yok (güzel haber!).")


# ------------ UI: AYLIK MARKA ÖZETİ ------------

def page_monthly_summary(current_owner_name, role):
    st.header("Aylık Marka Özeti")

    st.subheader("Yeni / Güncel Özet")

    col_top1, col_top2 = st.columns(2)
    with col_top1:
        if role == "member" and current_owner_name in USERS:
            owner = st.selectbox(
                "Kişi",
                USERS,
                index=USERS.index(current_owner_name),
                disabled=True,
            )
        else:
            owner = st.selectbox("Kişi", USERS)

        brand = st.selectbox("Marka", BRANDS)

    with col_top2:
        picked_date = st.date_input("Ay seç (tarih)", value=date.today())
        year = picked_date.year
        month_num = picked_date.month
        month_name = MONTH_NUM_TO_NAME[month_num]
        month_label = f"{year}-{month_num:02d} {month_name}"
        st.write(f"Seçilen Ay: **{month_label}**")

    st.caption("1–4 maddelik özetleri ayrı ayrı gir; aşağıda 1 / 2 / 3 / 4 sütunlarında göreceksin.")

    col_notes1, col_notes2 = st.columns(2)
    with col_notes1:
        note1 = st.text_input("1.", "")
        note2 = st.text_input("2.", "")
    with col_notes2:
        note3 = st.text_input("3.", "")
        note4 = st.text_input("4.", "")

    if st.button("Aylık Özeti Kaydet / Güncelle", type="primary"):
        conn = get_conn()
        c = conn.cursor()
        c.execute(
            "SELECT id FROM monthly_summaries WHERE owner=? AND brand=? AND month_label=?",
            (owner, brand, month_label),
        )
        row = c.fetchone()
        if row:
            c.execute(
                """
                UPDATE monthly_summaries
                SET note1=?, note2=?, note3=?, note4=?
                WHERE id=?
                """,
                (note1, note2, note3, note4, row[0]),
            )
        else:
            c.execute(
                """
                INSERT INTO monthly_summaries
                (owner, brand, month_label, note1, note2, note3, note4)
                VALUES (?,?,?,?,?,?,?)
                """,
                (owner, brand, month_label, note1, note2, note3, note4),
            )
        conn.commit()
        conn.close()
        st.success("Aylık özet kaydedildi ✔")

    st.markdown("---")
    st.subheader("Kayıtlı Aylık Özetler")

    f_owner = st.selectbox("Kişi filtresi", ["Hepsi"] + USERS, key="ms_owner")
    f_brand = st.selectbox("Marka filtresi", ["Hepsi"] + BRANDS, key="ms_brand")

    query = "SELECT * FROM monthly_summaries WHERE 1=1"
    params = []
    if f_owner != "Hepsi":
        query += " AND owner=?"
        params.append(f_owner)
    if f_brand != "Hepsi":
        query += " AND brand=?"
        params.append(f_brand)

    query += " ORDER BY month_label ASC, owner ASC, brand ASC"
    rows = fetch_all(query, params)

    if rows:
        df = pd.DataFrame(rows)
        cols = ["owner", "brand", "month_label", "note1", "note2", "note3", "note4"]
        df = df[[c for c in cols if c in df.columns]]
        df = df.rename(columns={
            "owner": "Kişi",
            "brand": "Marka",
            "month_label": "Ay",
            "note1": "1",
            "note2": "2",
            "note3": "3",
            "note4": "4",
        })
        st.dataframe(df, use_container_width=True)
    else:
        st.info("Kayıt yok.")


# ------------ UI: HAFTALIK MARKA İLETİŞİM ------------

def page_weekly_status():
    st.header("Haftalık Marka İletişim / Durum")

    st.subheader("Yeni Hafta Kaydı")

    col1, col2 = st.columns(2)
    with col1:
        brand = st.selectbox("Marka", BRANDS, key="ws_brand")
        week_label = st.text_input("Hafta etiketi (örn: 2025-11 W3)")
        communication_channel = st.selectbox("Communication Channel", CHANNELS, index=0)
        communication_date = st.date_input("Communication Date With Brand (opsiyonel)", value=None)

    with col2:
        last_week_tasks = st.text_area("Last Week Tasks", height=120)
        this_week_tasks = st.text_area("This Week Tasks", height=120)

    if st.button("Hafta Bilgisini Kaydet / Güncelle", type="primary"):
        if not week_label:
            st.error("Hafta etiketini yazmalısın.")
        else:
            conn = get_conn()
            c = conn.cursor()
            c.execute(
                "SELECT id FROM weekly_status WHERE brand=? AND week_label=?",
                (brand, week_label),
            )
            row = c.fetchone()
            if row:
                c.execute(
                    """
                    UPDATE weekly_status
                    SET last_week_tasks=?, communication_channel=?,
                        communication_date=?, this_week_tasks=?
                    WHERE id=?
                    """,
                    (
                        last_week_tasks,
                        communication_channel,
                        str(communication_date) if isinstance(communication_date, date) else None,
                        this_week_tasks,
                        row[0],
                    ),
                )
            else:
                c.execute(
                    """
                    INSERT INTO weekly_status
                    (brand, week_label, last_week_tasks,
                     communication_channel, communication_date, this_week_tasks)
                    VALUES (?,?,?,?,?,?)
                    """,
                    (
                        brand,
                        week_label,
                        last_week_tasks,
                        communication_channel,
                        str(communication_date) if isinstance(communication_date, date) else None,
                        this_week_tasks,
                    ),
                )
            conn.commit()
            conn.close()
            st.success("Haftalık durum kaydedildi ✔")

    st.markdown("---")
    st.subheader("Kayıtlı Haftalık Durumlar")

    f_brand = st.selectbox("Marka filtresi", ["Hepsi"] + BRANDS, key="ws_brand_filter")
    query = "SELECT * FROM weekly_status"
    params = []
    if f_brand != "Hepsi":
        query += " WHERE brand=?"
        params.append(f_brand)
    query += " ORDER BY week_label ASC, brand ASC"
    rows = fetch_all(query, params)

    if rows:
        st.dataframe(rows, use_container_width=True)
    else:
        st.info("Kayıt yok.")


# ------------ UI: CUSTOM MODLAR ------------

def page_custom(page_key, role):
    rows = fetch_all("SELECT * FROM custom_pages WHERE page_key=?", (page_key,))
    if not rows:
        st.error("Bu mod bulunamadı.")
        return
    cp = rows[0]
    st.header(cp["title"])
    if cp["content"]:
        st.markdown(cp["content"])
    else:
        st.info("Bu mod için içerik tanımlanmamış.")
    if role == "admin":
        st.info("İçeriği Admin Paneli → Ek Modlar bölümünden düzenleyebilirsiniz.")


# ------------ UI: ADMIN PANEL ------------

def page_admin():
    st.header("Admin Paneli")

    st.subheader("Kullanıcılar")
    users = fetch_all("SELECT id, username, full_name, role FROM users ORDER BY id")
    if users:
        st.dataframe(users, use_container_width=True)
    else:
        st.info("Kullanıcı yok.")

    st.markdown("---")
    st.subheader("Kayıt Silme")

    table = st.selectbox("Tablo", ["tasks", "monthly_summaries", "weekly_status"])
    data = fetch_all(f"SELECT * FROM {table} ORDER BY id DESC")
    if data:
        st.dataframe(data, use_container_width=True, height=300)
        del_id = st.number_input("Silinecek ID", min_value=1, step=1, key="admin_del_id")
        if st.button("Seçilen Kaydı Sil", key="admin_del_btn"):
            conn = get_conn()
            c = conn.cursor()
            c.execute(f"DELETE FROM {table} WHERE id=?", (int(del_id),))
            conn.commit()
            conn.close()
            st.success(f"{table} tablosundan id={int(del_id)} silindi.")
    else:
        st.info("Bu tabloda kayıt yok.")

    st.markdown("---")
    st.subheader("Task Ekstra Alan Ayarı")

    current_label = get_setting("tasks_extra_label", "")
    st.write(f"Şu anki etiket: **{current_label or '(tanımlı değil)'}**")
    new_label = st.text_input(
        "Yeni etiket (boş bırakırsan kapatır)",
        value=current_label or "",
        key="extra_label",
    )
    if st.button("Ekstra Alan Etiketini Kaydet", key="extra_label_btn"):
        set_setting("tasks_extra_label", new_label)
        st.success("Ayar güncellendi (Günlük Taskler sayfasını yenile).")

    st.markdown("---")
    st.subheader("Ek Modlar (Sandbox)")

    custom_pages = fetch_all("SELECT id, page_key, title FROM custom_pages ORDER BY id")
    if custom_pages:
        st.dataframe(custom_pages, use_container_width=True)
    else:
        st.info("Henüz ek mod yok.")

    st.write("Yeni mod ekleyebilir ya da var olanı güncelleyebilirsin.")

    with st.form("custom_page_form"):
        page_key = st.text_input("Mod anahtarı (ingilizce, boşluksuz)", "dashboard2")
        title = st.text_input("Görünen başlık", "Yeni Mod")
        content = st.text_area("İçerik (Markdown)", height=200)
        submitted = st.form_submit_button("Kaydet / Güncelle")
        if submitted:
            conn = get_conn()
            c = conn.cursor()
            c.execute(
                """
                INSERT INTO custom_pages (page_key, title, content)
                VALUES (?,?,?)
                ON CONFLICT(page_key) DO UPDATE SET
                    title=excluded.title,
                    content=excluded.content
                """,
                (page_key, title, content),
            )
            conn.commit()
            conn.close()
            st.success("Mod kaydedildi / güncellendi.")

    del_key = st.text_input("Silmek için mod anahtarı", "")
    if st.button("Seçilen Modu Sil"):
        conn = get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM custom_pages WHERE page_key=?", (del_key,))
        conn.commit()
        conn.close()
        st.success(f"{del_key} anahtarına sahip mod silindi.")


# ------------ UI: AYARLAR (TEMA / DEFAULTLAR) ------------

def page_settings(user):
    st.header("Ayarlar")

    username = user["username"]
    role = user["role"]

    # Tema seçimi
    theme_keys = list(THEMES.keys())
    labels = [THEMES[k]["label"] for k in theme_keys]
    current_theme = get_user_theme(username)
    try:
        current_index = theme_keys.index(current_theme)
    except ValueError:
        current_index = 0

    sel_label = st.selectbox("Tema seç", labels, index=current_index)
    sel_key = theme_keys[labels.index(sel_label)]

    if st.button("Temayı Kaydet"):
        set_user_theme(username, sel_key)
        st.success("Tema kaydedildi, sayfa yenileniyor...")
        if hasattr(st, "experimental_rerun"):
            st.experimental_rerun()
        else:
            st.rerun()

    st.markdown("---")
    st.subheader("Varsayılan Açılış Sayfası")

    # Aynı mantıkla sayfaları oluşturmak için basit liste
    pages_base = ["Günlük Taskler", "Aylık Marka Özeti", "Haftalık Marka İletişim"]
    if role == "admin":
        pages_base.append("Admin Paneli")

    custom_meta = fetch_all("SELECT page_key, title FROM custom_pages ORDER BY title")
    extra_page_labels = [f"Ek Mod: {cp['title']}" for cp in custom_meta]

    pages_for_settings = pages_base + extra_page_labels + ["Ayarlar"]

    default_page = get_user_default_page(username)
    if default_page not in pages_for_settings:
        default_page = "Günlük Taskler"

    sel_default_page = st.selectbox(
        "Varsayılan sayfa",
        pages_for_settings,
        index=pages_for_settings.index(default_page),
    )

    st.markdown("---")
    st.subheader("Günlük Taskler Varsayılan Filtreleri")

    owner_options = ["Hepsi"] + USERS
    brand_options = ["Hepsi"] + BRANDS
    status_options = ["Hepsi"] + STATUSES

    saved_owner, saved_brand, saved_status = get_user_task_filters(username)

    if saved_owner in owner_options:
        owner_default = saved_owner
    elif role == "member" and user["full_name"] in USERS:
        owner_default = user["full_name"]
    else:
        owner_default = "Hepsi"

    if saved_brand in brand_options:
        brand_default = saved_brand
    else:
        brand_default = "Hepsi"

    if saved_status in status_options:
        status_default = saved_status
    else:
        status_default = "Hepsi"

    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        sel_owner = st.selectbox("Sorumlu filtresi", owner_options, index=owner_options.index(owner_default))
    with col_f2:
        sel_brand = st.selectbox("Marka filtresi", brand_options, index=brand_options.index(brand_default))
    with col_f3:
        sel_status = st.selectbox("Durum filtresi", status_options, index=status_options.index(status_default))

    if st.button("Ayarları Kaydet"):
        set_user_default_page(username, sel_default_page)
        set_user_task_filters(username, sel_owner, sel_brand, sel_status)
        st.success("Ayarlar kaydedildi.")


# ------------ MAIN ------------

def main():
    st.set_page_config(page_title="CRO Team Tracker", layout="wide")
    init_db()

    # Saat için otomatik refresh (1 saniyede bir)
    st_autorefresh(interval=1000, key="istanbul_clock_refresh")

    # Login öncesi default tema
    inject_css(THEMES["dark"])

    # Login
    if "user" not in st.session_state:
        login_screen()
        return

    user = st.session_state["user"]

    # Kullanıcıya özel tema uygula
    user_theme_name = get_user_theme(user["username"])
    theme_dict = THEMES.get(user_theme_name, THEMES["dark"])
    inject_css(theme_dict)

    # Sidebar
    st.sidebar.title("CRO Team Tracker")
    st.sidebar.write(f"👤 {user['full_name']} ({user['role']})")
    st.sidebar.markdown(
        f"🕒 İstanbul saati:\n\n**{get_istanbul_time_str()}**"
    )
    if st.sidebar.button("Çıkış Yap"):
        st.session_state.clear()
        if hasattr(st, "experimental_rerun"):
            st.experimental_rerun()
        else:
            st.rerun()

    current_owner = user["full_name"] if user["full_name"] in USERS else None
    role = user["role"]

    # Ek modları oku
    custom_meta = fetch_all("SELECT page_key, title FROM custom_pages ORDER BY title")
    extra_page_labels = {f"Ek Mod: {cp['title']}": cp["page_key"] for cp in custom_meta}

    pages = ["Günlük Taskler", "Aylık Marka Özeti", "Haftalık Marka İletişim"]
    if role == "admin":
        pages.append("Admin Paneli")
    pages.extend(extra_page_labels.keys())
    pages.append("Ayarlar")

    # Kullanıcı varsayılan sayfası
    default_page = get_user_default_page(user["username"])
    if default_page not in pages:
        default_page = "Günlük Taskler"
    default_index = pages.index(default_page)

    page = st.sidebar.radio("Mod", pages, index=default_index)

    if page == "Günlük Taskler":
        page_daily_tasks(current_owner, role, user["username"])
    elif page == "Aylık Marka Özeti":
        page_monthly_summary(current_owner, role)
    elif page == "Haftalık Marka İletişim":
        page_weekly_status()
    elif page == "Admin Paneli" and role == "admin":
        page_admin()
    elif page == "Ayarlar":
        page_settings(user)
    elif page in extra_page_labels:
        page_custom(extra_page_labels[page], role)


if __name__ == "__main__":
    main()
