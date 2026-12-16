"""
DECIDE Web - Simulator Keputusan Mahasiswa (versi web / Streamlit)

Konversi dari aplikasi desktop Tkinter `decide.py` menjadi aplikasi web
yang dapat dibuka lewat tautan (link) di browser.

Menjalankan lokal:
    python -m streamlit run decide_web.py

Deploy link publik (gratis): Streamlit Community Cloud
(lihat README_decide_web.md).
"""

import calendar
import hashlib
import os
import sqlite3
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st


# ==================================================
# KONFIGURASI (sama dengan decide.py)
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "decide.db")

C = {
    "bg": "#FFF8E8",
    "white": "#FFFFFF",
    "ink": "#121212",
    "muted": "#5C5C66",
    "lavender": "#B9A8FF",
    "yellow": "#FFD84A",
    "mint": "#7EE0B2",
    "pink": "#FF8FA9",
    "blue": "#6EC3FF",
    "blue2": "#DCEBFF",
    "orange": "#FFA94D",
    "red": "#FF5E5E",
    "green": "#2FB67C",
    "light": "#EFE7D2",
}

FONT = "Arial"
INK = C["ink"]

MONTHS = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
          "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
WEEKDAYS = ["Sn", "Sl", "Rb", "Km", "Jm", "Sb", "Mg"]

CAT_REC = "Sangat direkomendasikan"
CAT_MID = "Perlu pertimbangan"
CAT_LOW = "Perlu persiapan"
CAT_COLOR = {CAT_REC: C["mint"], CAT_MID: C["yellow"], CAT_LOW: C["pink"]}
CAT_ORDER = [CAT_REC, CAT_MID, CAT_LOW]

MENUS = [
    ("overview", "Dashboard"),
    ("simulation", "Simulasi"),
    ("students", "Data Mahasiswa"),
    ("history", "Riwayat"),
    ("reports", "Laporan"),
    ("settings", "Pengaturan"),
]
NAV_KEYS = [key for key, _ in MENUS]
NAV_LABELS = [label for _, label in MENUS]
LABEL_BY_KEY = dict(MENUS)


# ==================================================
# FUNGSI BANTU
# ==================================================

def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def categorize(score):
    if score >= 75:
        return CAT_REC
    if score >= 55:
        return CAT_MID
    return CAT_LOW


def fmt_dt(value):
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y %H:%M")
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).strftime("%d-%m-%Y %H:%M")
        except ValueError:
            return value
    return str(value)


def to_int(value, name):
    try:
        number = int(str(value).strip())
    except (ValueError, TypeError):
        raise ValueError(name + " harus berupa angka bulat.")
    if number < 0:
        raise ValueError(name + " tidak boleh negatif.")
    return number


# ==================================================
# LAYER DATABASE (SQLite - pengganti MySQL agar bisa lewat link)
# ==================================================

class SQLiteDatabase:
    """Akses data ke SQLite. Antarmuka menyerupai MySQLDatabase di decide.py."""

    mode = "SQLite"

    def __init__(self, path=DB_PATH):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        self._seed()

    def _create_tables(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL,
                nim TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL,
                nim TEXT NOT NULL UNIQUE,
                prodi TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS simulations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL,
                nim TEXT NOT NULL,
                minat TEXT,
                organisasi TEXT NOT NULL,
                waktu INTEGER NOT NULL,
                beban TEXT NOT NULL,
                jam INTEGER NOT NULL,
                score INTEGER NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        self.conn.commit()

    def _seed(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) AS n FROM users")
        if cur.fetchone()["n"] == 0:
            cur.execute(
                "INSERT INTO users (nama, nim, email, password) VALUES (?, ?, ?, ?)",
                ("Demo", "000000", "demo@decide.com", hash_password("demo123")),
            )
            self.conn.commit()

    # ---- users ----
    def register_user(self, nama, nim, email, password):
        try:
            self.conn.execute(
                "INSERT INTO users (nama, nim, email, password) VALUES (?, ?, ?, ?)",
                (nama, nim, email, hash_password(password)),
            )
            self.conn.commit()
            return True, "Registrasi berhasil."
        except sqlite3.IntegrityError:
            return False, "Email sudah terdaftar."

    def login(self, email, password):
        cur = self.conn.execute(
            "SELECT id, nama, nim, email FROM users WHERE email = ? AND password = ?",
            (email, hash_password(password)),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    # ---- students (CRUD) ----
    def list_students(self):
        rows = self.conn.execute(
            "SELECT id, nama, nim, prodi FROM students ORDER BY nama COLLATE NOCASE"
        ).fetchall()
        return [dict(r) for r in rows]

    def add_student(self, nama, nim, prodi):
        try:
            self.conn.execute(
                "INSERT INTO students (nama, nim, prodi) VALUES (?, ?, ?)",
                (nama, nim, prodi),
            )
            self.conn.commit()
            return True, "Data mahasiswa ditambahkan."
        except sqlite3.IntegrityError:
            return False, "NIM sudah terdaftar."

    def update_student(self, sid, nama, nim, prodi):
        try:
            self.conn.execute(
                "UPDATE students SET nama = ?, nim = ?, prodi = ? WHERE id = ?",
                (nama, nim, prodi, sid),
            )
            self.conn.commit()
            return True, "Data mahasiswa diperbarui."
        except sqlite3.IntegrityError:
            return False, "NIM sudah dipakai mahasiswa lain."

    def delete_student(self, sid):
        self.conn.execute("DELETE FROM students WHERE id = ?", (sid,))
        self.conn.commit()

    # ---- simulations ----
    def list_simulations(self):
        rows = self.conn.execute(
            "SELECT * FROM simulations ORDER BY id"
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            if isinstance(item["created_at"], str):
                try:
                    item["created_at"] = datetime.fromisoformat(item["created_at"])
                except ValueError:
                    pass
            result.append(item)
        return result

    def add_simulation(self, record):
        created = record["created_at"]
        created = created.isoformat() if isinstance(created, datetime) else str(created)
        cur = self.conn.execute(
            "INSERT INTO simulations (nama, nim, minat, organisasi, waktu, beban, "
            "jam, score, result, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (record["nama"], record["nim"], record["minat"], record["organisasi"],
             record["waktu"], record["beban"], record["jam"], record["score"],
             record["result"], created),
        )
        self.conn.commit()
        return cur.lastrowid

    def delete_simulation(self, sid):
        self.conn.execute("DELETE FROM simulations WHERE id = ?", (sid,))
        self.conn.commit()

    def count_low(self):
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM simulations WHERE score < 55"
        ).fetchone()
        return row["n"]


@st.cache_resource
def get_db():
    return SQLiteDatabase()


# ==================================================
# GAYA (CSS neo-brutalism)
# ==================================================

NB_CSS = """
.stApp { background: var(--bg); }
html, body, [class*="css"] { font-family: Arial, Helvetica, sans-serif; }

section[data-testid="stSidebar"] {
    background: var(--light);
    border-right: 3px solid var(--ink);
}
section[data-testid="stSidebar"] * { color: var(--ink); }

h1, h2, h3, h4 { color: var(--ink); font-weight: 800; }

/* Tombol */
.stButton > button,
[data-testid="stFormSubmitButton"] > button,
.stDownloadButton > button {
    background: var(--yellow);
    color: var(--ink);
    border: 2px solid var(--ink);
    border-radius: 0;
    box-shadow: 4px 4px 0 var(--ink);
    font-weight: 700;
    padding: 0.5rem 1rem;
    transition: transform .04s ease, box-shadow .04s ease;
}
.stButton > button:hover,
[data-testid="stFormSubmitButton"] > button:hover,
.stDownloadButton > button:hover {
    background: #FFE07A; color: var(--ink); border-color: var(--ink);
    transform: translate(1px, 1px);
    box-shadow: 3px 3px 0 var(--ink);
}
.stButton > button:active,
[data-testid="stFormSubmitButton"] > button:active,
.stDownloadButton > button:active {
    box-shadow: 0 0 0 var(--ink);
    transform: translate(4px, 4px);
}

/* Input */
.stTextInput input, .stNumberInput input, .stTextArea textarea {
    border: 2px solid var(--ink) !important;
    border-radius: 0 !important;
    background: var(--white) !important;
    color: var(--ink) !important;
}
div[data-baseweb="select"] > div {
    border: 2px solid var(--ink) !important;
    border-radius: 0 !important;
    background: var(--white) !important;
}
div[data-baseweb="select"] * { color: var(--ink) !important; }

/* Kartu untuk st.container(border=True) */
div[data-testid="stVerticalBlockBorderWrapper"] {
    border: 2px solid var(--ink) !important;
    box-shadow: 5px 5px 0 var(--ink) !important;
    border-radius: 0 !important;
    background: var(--white);
}

/* Tabel */
[data-testid="stDataFrame"], [data-testid="stTable"] { border: 2px solid var(--ink); }

/* Widget neo-brutalism */
.nb-logo { display: flex; align-items: center; gap: 10px; }
.nb-logo .word { font-weight: 800; font-size: 1.35rem; letter-spacing: .18em; color: var(--ink); }

.nb-stat { border: 2px solid var(--ink); box-shadow: 5px 5px 0 var(--ink);
    padding: 14px 16px; margin: 0 7px 16px 2px; min-height: 120px; }
.nb-stat .icon { display:flex; align-items:center; justify-content:center;
    width:34px; height:34px; line-height:1; background: var(--white);
    border:2px solid var(--ink); font-weight:800; font-size:1.05rem;
    margin-bottom:8px; }
.nb-stat .title { font-weight:700; font-size:.82rem; }
.nb-stat .value { font-weight:800; font-size:1.7rem; }
.nb-stat .detail { font-size:.78rem; opacity:.82; }

.nb-card { background: var(--white); border:2px solid var(--ink);
    box-shadow:5px 5px 0 var(--ink); padding:16px 18px; margin-bottom:14px; }

.nb-badge { display:inline-block; padding:2px 8px; border:1px solid var(--ink);
    font-weight:700; font-size:.76rem; margin:2px 4px 2px 0; }

.nb-eyebrow { font-weight:700; font-size:.74rem; letter-spacing:.14em;
    text-transform:uppercase; color: var(--muted); }
.nb-h1 { font-weight:800; font-size:1.7rem; color: var(--ink); margin:2px 0; }
.nb-sub { color: var(--muted); font-size:.9rem; }

.nb-hbar-wrap { margin:8px 0; }
.nb-hbar-top { display:flex; justify-content:space-between; font-weight:700; font-size:.82rem; }
.nb-hbar { height:20px; border:2px solid var(--ink); background: var(--white); margin-top:4px; }
.nb-hbar > span { display:block; height:100%; }

.nb-cal table { border-collapse:separate; border-spacing:3px 3px;
    table-layout:fixed; width:100%; }
.nb-cal th { font-weight:700; color: var(--muted); padding:0 0 2px; font-size:.68rem;
    letter-spacing:.08em; text-transform:uppercase; }
.nb-cal td { box-sizing:border-box; text-align:center; vertical-align:middle;
    padding:0; height:30px; font-size:.82rem; font-variant-numeric:tabular-nums;
    border:1px solid rgba(18,18,18,.12); }
.nb-cal td.blank { border-color: transparent; }
.nb-cal td.today { background: var(--yellow); border:2px solid var(--ink); font-weight:800; }
.nb-cal td.marked { background: var(--pink); border:2px solid var(--ink); font-weight:800; }

/* Tombol navigasi bulan: kotak 34x34 dengan panah tepat di tengah */
.st-key-cal_prev button, .st-key-cal_next button {
    width:34px !important; height:34px; min-height:34px; padding:0 !important;
    margin:0 auto; display:flex; align-items:center; justify-content:center;
    box-shadow:3px 3px 0 var(--ink);
}
.st-key-cal_prev button p, .st-key-cal_next button p {
    margin:0; width:100%; text-align:center; line-height:1; font-size:1.05rem;
}

/* ============ TEMA-PROOF: teks selalu terbaca di Light maupun Dark ============ */
[data-testid="stAppViewContainer"] { color-scheme: light; }

header[data-testid="stHeader"] { background: var(--bg); }
header[data-testid="stHeader"] *,
header[data-testid="stHeader"] svg { color: var(--ink) !important; fill: var(--ink) !important; }
[data-testid="stToolbar"] { color: var(--ink) !important; }

/* Label widget bawaan (EMAIL, PASSWORD, NAMA LENGKAP, dst) */
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
label[data-testid="stWidgetLabel"] { color: var(--ink) !important; font-weight: 700; }

/* Teks isi halaman (termasuk judul di dalam markdown) */
[data-testid="stMarkdownContainer"] { color: var(--ink) !important; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] a,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6,
[data-testid="stMarkdownContainer"] th,
[data-testid="stMarkdownContainer"] td,
[data-testid="stMarkdownContainer"] label { color: var(--ink) !important; }

/* Teks kecil / caption bawaan Streamlit */
[data-testid="stCaptionContainer"] { color: var(--muted) !important; }
[data-testid="stCaptionContainer"] p,
[data-testid="stCaptionContainer"] span { color: var(--muted) !important; }

/* Popover sidebar (Notifikasi) & panelnya */
[data-testid="stPopoverButton"] {
    background: var(--white) !important;
    border: 2px solid var(--ink) !important;
    border-radius: 0 !important;
    box-shadow: 3px 3px 0 var(--ink) !important;
    font-weight: 700;
}
[data-testid="stPopoverButton"] * { color: var(--ink) !important; fill: var(--ink) !important; }
[data-testid="stPopoverBody"] {
    background: var(--white) !important;
    border: 2px solid var(--ink) !important;
    border-radius: 0 !important;
}
[data-testid="stPopoverBody"] * { color: var(--ink) !important; }

/* Sidebar selalu gelap di atas latar terang */
section[data-testid="stSidebar"] * { color: var(--ink) !important; }

/* Komponen neo-brutalism kita */
.nb-h1, .nb-logo .word, .nb-stat *, .nb-card *,
.nb-badge, .nb-hbar-wrap *, .nb-cal td { color: var(--ink) !important; }
.nb-stat .detail { opacity: 1; }
.nb-eyebrow, .nb-sub, .nb-cal th,
.nb-card .nb-eyebrow, .nb-card .nb-sub { color: var(--muted) !important; }

/* Kartu stat: bayangan tebal tidak terpotong kolom */
[data-testid="stColumn"], [data-testid="column"] { overflow: visible !important; }

/* Progress bar terlihat jelas di latar krem (lapis dasar putih, isian ink) */
[data-testid="stProgress"] [data-baseweb="progress-bar"] > div,
[data-testid="stProgress"] div[role="progressbar"] > div {
    background: var(--white) !important;
    border: 2px solid var(--ink) !important;
}
[data-testid="stProgress"] [data-baseweb="progress-bar"] > div > div,
[data-testid="stProgress"] div[role="progressbar"] > div > div {
    background: var(--white) !important;
    overflow: hidden !important;
}
[data-testid="stProgress"] [data-baseweb="progress-bar"] > div > div > div,
[data-testid="stProgress"] div[role="progressbar"] > div > div > div,
[data-testid="stProgress"] [data-baseweb="progress-bar"] > div > div > * {
    background: var(--ink) !important;
}
"""


def inject_css():
    root = (
        f":root{{--bg:{C['bg']};--white:{C['white']};--ink:{INK};"
        f"--muted:{C['muted']};--lavender:{C['lavender']};--yellow:{C['yellow']};"
        f"--mint:{C['mint']};--pink:{C['pink']};--blue:{C['blue']};"
        f"--light:{C['light']};}}"
    )
    st.markdown("<style>" + root + NB_CSS + "</style>", unsafe_allow_html=True)


# ==================================================
# HELPER TAMPILAN (HTML neo-brutalism)
# ==================================================

def logo_html(size=34, icon_only=False, center=False):
    word = "" if icon_only else '<span class="word">DECIDE</span>'
    justify = "justify-content:center;" if center else ""
    return (
        f'<div class="nb-logo" style="{justify}">'
        f'<svg width="{size}" height="{size}" viewBox="0 0 34 34">'
        f'<rect x="1.5" y="1.5" width="31" height="31" fill="{C["yellow"]}" '
        f'stroke="{INK}" stroke-width="3"/>'
        f'<line x1="17" y1="27" x2="17" y2="17" stroke="{INK}" stroke-width="3"/>'
        f'<line x1="17" y1="17" x2="8" y2="8" stroke="{INK}" stroke-width="3"/>'
        f'<line x1="17" y1="17" x2="26" y2="8" stroke="{INK}" stroke-width="3"/>'
        f'</svg>{word}</div>'
    )


def stat_card(color, icon, title, value, detail):
    return (
        f'<div class="nb-stat" style="background:{color};">'
        f'<div class="icon">{icon}</div>'
        f'<div class="title">{title}</div>'
        f'<div class="value">{value}</div>'
        f'<div class="detail">{detail}</div>'
        f'</div>'
    )


def badge(text, color):
    return f'<span class="nb-badge" style="background:{color};">{text}</span>'


def page_header(eyebrow, title, subtitle):
    st.markdown(
        f'<div class="nb-eyebrow">{eyebrow}</div>'
        f'<div class="nb-h1">{title}</div>'
        f'<div class="nb-sub">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def hbar(label, percent, color):
    percent = max(0, min(100, int(round(percent))))
    st.markdown(
        f'<div class="nb-hbar-wrap">'
        f'<div class="nb-hbar-top"><span>{label}</span><span>{percent}%</span></div>'
        f'<div class="nb-hbar"><span style="width:{percent}%;background:{color};"></span></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def profile_html(user):
    nama = (user or {}).get("nama") or "Mahasiswa"
    initial = nama[:1].upper()
    return (
        f'<div style="display:flex;align-items:center;gap:10px;">'
        f'<div style="width:38px;height:38px;border-radius:50%;'
        f'background:{C["lavender"]};border:2px solid {INK};display:flex;'
        f'align-items:center;justify-content:center;font-weight:800;">{initial}</div>'
        f'<div><div style="font-weight:700;">{nama}</div>'
        f'<div style="font-size:.76rem;color:{C["muted"]};">Mahasiswa</div></div>'
        f'</div>'
    )


# ==================================================
# STATE & NAVIGASI
# ==================================================

def init_state():
    ss = st.session_state
    ss.setdefault("user", None)
    ss.setdefault("auth_page", "welcome")
    ss.setdefault("menu", "overview")
    ss.setdefault("nav", NAV_LABELS[0])
    # Titipan navigasi dari tombol: dipasang ke `nav` di show_app SEBELUM
    # radio sidebar dibuat (lihat komentar di go()).
    ss.setdefault("pending_nav", None)
    ss.setdefault("result", None)
    today = date.today()
    ss.setdefault("cal_year", today.year)
    ss.setdefault("cal_month", today.month)


def go(page_key):
    """Pindah halaman dashboard (dipakai tombol & radio sidebar).

    JANGAN menulis `st.session_state.nav` di sini: widget sidebar
    (`st.radio(..., key="nav")`) sudah dibuat lebih dulu pada run ini, dan
    Streamlit menolak penulisan session_state milik widget setelah widgetnya
    dibuat (`StreamlitWidgetAlreadyInstantiatedError` pada Streamlit baru,
    pesan lama "... cannot be modified after the widget ... is instantiated"
    pada versi lama) sehingga halaman jadi eror.
    Nilainya dititipkan ke `pending_nav`, lalu dipasang di `show_app`
    SEBELUM radio dibuat.
    """
    st.session_state.menu = page_key
    st.session_state.pending_nav = LABEL_BY_KEY[page_key]
    st.rerun()


# ==================================================
# GRAFIK & KALENDER
# ==================================================

def line_chart(values):
    if not values:
        st.markdown(
            f"<div style='text-align:center;color:{C['muted']};"
            f"padding:48px 0;font-weight:700;'>Belum ada data simulasi</div>",
            unsafe_allow_html=True,
        )
        return
    df = pd.DataFrame({"ke": list(range(1, len(values) + 1)), "skor": values})
    base = alt.Chart(df).encode(
        x=alt.X("ke:O", axis=alt.Axis(title="#", labelColor=INK, titleColor=INK)),
        y=alt.Y("skor:Q", scale=alt.Scale(domain=[0, 100]),
                axis=alt.Axis(title="skor", labelColor=INK, titleColor=INK)),
    )
    line = base.mark_line(color=INK, strokeWidth=3)
    pts = base.mark_point(filled=True, color=C["yellow"], size=90,
                          stroke=INK, strokeWidth=2)
    chart = (
        (line + pts)
        .properties(height=220, background=C["white"])
        .configure(background=C["white"])
        .configure_view(fill=C["white"], strokeWidth=0)
        .configure_axis(grid=True, gridColor="#CFC8B8", domainColor=INK)
    )
    st.altair_chart(chart, use_container_width=True, theme=None)


def donut_chart(rec, mid, low, total):
    if total == 0:
        st.markdown(
            f"<div style='text-align:center;color:{C['muted']};"
            f"padding:48px 0;font-weight:700;'>Belum ada data simulasi</div>",
            unsafe_allow_html=True,
        )
        return
    df = pd.DataFrame({
        "Kategori": ["Rekomendasi", "Pertimbangan", "Persiapan"],
        "Jumlah": [rec, mid, low],
    })
    chart = alt.Chart(df).mark_arc(
        innerRadius=58, outerRadius=88, stroke=INK, strokeWidth=2
    ).encode(
        theta=alt.Theta("Jumlah:Q", stack=True),
        color=alt.Color(
            "Kategori:N",
            scale=alt.Scale(
                domain=["Rekomendasi", "Pertimbangan", "Persiapan"],
                range=[C["mint"], C["yellow"], C["pink"]],
            ),
            legend=alt.Legend(title=None, labelColor=INK),
        ),
        tooltip=["Kategori", "Jumlah"],
    ).properties(height=240, background=C["white"]).configure(
        background=C["white"])
    st.altair_chart(chart, use_container_width=True, theme=None)
    st.markdown(
        f"<div style='text-align:center;font-weight:800;font-size:1.4rem;'>"
        f"{total} simulasi</div>",
        unsafe_allow_html=True,
    )


def render_calendar(sims):
    marked = {}
    for s in sims:
        d = s["created_at"]
        if isinstance(d, datetime):
            marked[(d.year, d.month, d.day)] = True

    head, nav = st.columns([3, 1], vertical_alignment="center")
    with head:
        st.markdown(
            f"<div style='font-weight:800;margin-top:4px;'>"
            f"{MONTHS[st.session_state.cal_month]} {st.session_state.cal_year}</div>",
            unsafe_allow_html=True,
        )
    with nav:
        nb1, nb2 = st.columns(2)
        if nb1.button("<", key="cal_prev", use_container_width=True):
            m, y = st.session_state.cal_month - 1, st.session_state.cal_year
            if m < 1:
                m, y = 12, y - 1
            st.session_state.cal_month, st.session_state.cal_year = m, y
            st.rerun()
        if nb2.button(">", key="cal_next", use_container_width=True):
            m, y = st.session_state.cal_month + 1, st.session_state.cal_year
            if m > 12:
                m, y = 1, y + 1
            st.session_state.cal_month, st.session_state.cal_year = m, y
            st.rerun()

    weeks = calendar.monthcalendar(st.session_state.cal_year,
                                   st.session_state.cal_month)
    today = date.today()
    html = ['<div class="nb-cal"><table><tr>']
    html += [f"<th>{w}</th>" for w in WEEKDAYS]
    html.append("</tr>")
    for week in weeks:
        html.append("<tr>")
        for day in week:
            if day == 0:
                html.append('<td class="blank"></td>')
                continue
            is_today = (day, st.session_state.cal_month,
                        st.session_state.cal_year) == (today.day, today.month,
                                                       today.year)
            has_sim = (st.session_state.cal_year, st.session_state.cal_month,
                       day) in marked
            cls = "today" if is_today else "marked" if has_sim else "cell"
            html.append(f'<td class="{cls}">{day}</td>')
        html.append("</tr>")
    html.append("</table></div>")
    st.markdown("".join(html), unsafe_allow_html=True)


# ==================================================
# AUTENTIKASI (Welcome / Login / Register)
# ==================================================

def show_welcome():
    st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown(
            f'<div class="nb-card" style="text-align:center;padding:38px 28px;">'
            f"{logo_html(64, center=True)}"
            f'<div class="nb-eyebrow" style="margin-top:12px;">'
            f"Simulator Keputusan Mahasiswa</div>"
            f'<div style="font-weight:800;font-size:1.85rem;color:{INK};'
            f'margin-top:14px;line-height:1.15;">Every choice creates<br>'
            f"a different path.</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("MULAI SIMULASI   →", use_container_width=True):
            st.session_state.auth_page = "login"
            st.rerun()
    st.markdown(
        f"<div style='text-align:center;color:{C['muted']};font-weight:700;"
        f"font-size:.78rem;letter-spacing:.1em;'>"
        f"DECIDE  |  STUDENT DECISION SIMULATOR</div>",
        unsafe_allow_html=True,
    )


def show_login(db):
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.markdown(f'<div class="nb-card">{logo_html(36, center=True)}</div>',
                    unsafe_allow_html=True)
        with st.form("login_form"):
            st.markdown(
                '<div class="nb-eyebrow">Welcome back</div>'
                '<div class="nb-h1">Masuk ke DECIDE</div>',
                unsafe_allow_html=True,
            )
            email = st.text_input("EMAIL")
            password = st.text_input("PASSWORD", type="password")
            submitted = st.form_submit_button("LOGIN   →",
                                              use_container_width=True)
        if submitted:
            if not email.strip() or not password:
                st.error("Email dan password wajib diisi.")
            else:
                user = db.login(email.strip().lower(), password)
                if not user:
                    st.error("Email atau password salah.")
                else:
                    st.session_state.user = user
                    st.session_state.menu = "overview"
                    # Titip ke pending_nav (jangan tulis `nav` langsung): nilai
                    # widget `key="nav"` baru boleh dipasang di show_app
                    # sebelum radio sidebar dibuat.
                    st.session_state.pending_nav = NAV_LABELS[0]
                    st.rerun()
        if st.button("Belum punya akun? Daftar sekarang",
                     use_container_width=True):
            st.session_state.auth_page = "register"
            st.rerun()
        st.caption("Akun demo: demo@decide.com / demo123")


def show_register(db):
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.markdown(
            f'<div class="nb-card" style="text-align:center;">'
            f"{logo_html(34, center=True)}</div>",
            unsafe_allow_html=True,
        )
        with st.form("register_form"):
            st.markdown('<div class="nb-h1">Buat akun baru</div>',
                        unsafe_allow_html=True)
            nama = st.text_input("NAMA LENGKAP")
            nim = st.text_input("NIM")
            email = st.text_input("EMAIL")
            password = st.text_input("PASSWORD", type="password")
            submitted = st.form_submit_button("BUAT AKUN",
                                              use_container_width=True)
        if submitted:
            if not all([nama.strip(), nim.strip(), email.strip(), password]):
                st.warning("Lengkapi semua data.")
            elif "@" not in email:
                st.warning("Format email tidak valid.")
            elif len(password) < 6:
                st.warning("Password minimal 6 karakter.")
            else:
                ok, msg = db.register_user(nama.strip(), nim.strip(),
                                           email.strip().lower(), password)
                # Wajib ditulis sebagai if/else (bukan ternary "A if ok else B"),
                # karena magic Streamlit membungkus setiap expression-statement
                # non-pemanggilan dengan __streamlitmagic__.transparent_write():
                # nilai balik st.success()/st.warning() adalah objek
                # DeltaGenerator, dan st.write(DeltaGenerator) otomatis memanggil
                # st.help() (elements/write.py) sehingga panel dokumentasi
                # "Creator of Delta protobuf messages" ikut tampil di aplikasi.
                if ok:
                    st.success(msg + " Silakan login.")
                else:
                    st.warning(msg)
        if st.button("← Kembali ke login", use_container_width=True):
            st.session_state.auth_page = "login"
            st.rerun()


# ==================================================
# DASHBOARD (shell + sidebar)
# ==================================================

def show_app(db):
    user = st.session_state.user
    # Sinkronkan pilihan radio sidebar dengan navigasi lewat tombol.
    # WAJIB dipasang SEBELUM widget `key="nav"` dibuat (lihat go()): menulis
    # nilai widget setelah widgetnya instan akan memunculkan
    # StreamlitWidgetAlreadyInstantiatedError di Streamlit versi baru.
    pending = st.session_state.pending_nav
    if pending is not None:
        st.session_state.nav = pending
        st.session_state.pending_nav = None
    with st.sidebar:
        st.markdown(logo_html(30), unsafe_allow_html=True)
        st.markdown("---")
        choice = st.radio("NAVIGASI", NAV_LABELS, key="nav")
        st.session_state.menu = NAV_KEYS[NAV_LABELS.index(choice)]

        st.text_input("Cari nama / NIM", key="search",
                      placeholder="Tekan Enter untuk cari")

        low = db.count_low()
        with st.popover(f"⚑  Notifikasi ({low})", use_container_width=True):
            low_sims = [s for s in db.list_simulations() if s["score"] < 55]
            if not low_sims:
                st.write("Tidak ada simulasi yang perlu persiapan.")
            else:
                st.write("Skor di bawah 55:")
                for s in low_sims[-8:]:
                    st.write(f"{s['nama']} — {s['organisasi']} ({s['score']})")

        st.markdown("---")
        st.markdown(profile_html(user), unsafe_allow_html=True)
        if st.button("Keluar", use_container_width=True):
            st.session_state.user = None
            st.session_state.auth_page = "welcome"
            st.rerun()

    dispatch(db)


def dispatch(db):
    pages = {
        "overview": page_overview,
        "simulation": page_simulation,
        "students": page_students,
        "history": page_history,
        "reports": page_reports,
        "settings": page_settings,
    }
    pages.get(st.session_state.menu, page_overview)(db)


# ==================================================
# HALAMAN: OVERVIEW (Dashboard)
# ==================================================

def page_overview(db):
    sims = db.list_simulations()
    total = len(sims)
    avg = round(sum(s["score"] for s in sims) / total) if total else 0
    rec = sum(1 for s in sims if s["score"] >= 75)
    mid = sum(1 for s in sims if 55 <= s["score"] < 75)
    low = sum(1 for s in sims if s["score"] < 55)
    n_students = len(db.list_students())
    first = (st.session_state.user.get("nama") or "Mahasiswa").split()[0]

    head, action = st.columns([3, 1])
    with head:
        st.markdown(
            f'<div class="nb-h1">Selamat datang, {first}!</div>'
            f'<div class="nb-sub">Berikut ringkasan keputusan dan '
            f"kesiapanmu hari ini.</div>",
            unsafe_allow_html=True,
        )
    with action:
        if st.button("+   Simulasi Baru", use_container_width=True):
            go("simulation")

    cols = st.columns(4)
    stats = [
        ("Total Simulasi", str(total), "semua aktivitas", C["lavender"], "▤"),
        ("Rata-rata Skor", f"{avg}%", "skor kesiapan", C["mint"], "◎"),
        ("Direkomendasikan", str(rec), "skor minimal 75", C["yellow"], "✓"),
        ("Perlu Persiapan", str(low), "skor di bawah 55", C["pink"], "⚑"),
    ]
    for col, (title, value, detail, color, icon) in zip(cols, stats):
        with col:
            st.markdown(stat_card(color, icon, title, value, detail),
                        unsafe_allow_html=True)

    left, right = st.columns([2, 1])
    with left:
        with st.container(border=True):
            st.markdown(f"**Simulasi Terbaru**  ·  {n_students} mahasiswa terdaftar")
            filt = st.radio(
                "Filter", ["Semua", "Direkomendasikan", "Pertimbangan", "Persiapan"],
                horizontal=True, label_visibility="collapsed",
            )
            rules = {
                "Semua": lambda s: True,
                "Direkomendasikan": lambda s: s["score"] >= 75,
                "Pertimbangan": lambda s: 55 <= s["score"] < 75,
                "Persiapan": lambda s: s["score"] < 55,
            }
            rows = [s for s in reversed(sims) if rules[filt](s)][:4]
            if not rows:
                st.write("Belum ada simulasi. Klik 'Simulasi Baru' untuk mulai.")
            for s in rows:
                color = CAT_COLOR[categorize(s["score"])]
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:10px;'
                    f'border-top:1px solid #E3DCC8;padding:8px 0;">'
                    f'<span style="width:14px;height:14px;background:{color};'
                    f'border:2px solid {INK};display:inline-block;"></span>'
                    f'<b style="flex:1;">{s["nama"]}</b>'
                    f'{badge(s["organisasi"], C["blue2"])}'
                    f'<span style="color:{C["muted"]};font-size:.82rem;">'
                    f'{fmt_dt(s["created_at"])}</span>'
                    f'{badge(str(s["score"]) + "  |  " + categorize(s["score"]), color)}'
                    f"</div>",
                    unsafe_allow_html=True,
                )

        c1, c2 = st.columns([3, 2])
        with c1:
            with st.container(border=True):
                st.markdown("**Aktivitas Skor**")
                st.caption("7 simulasi terakhir")
                line_chart([s["score"] for s in sims[-7:]])
        with c2:
            with st.container(border=True):
                st.markdown("**Distribusi Hasil**")
                donut_chart(rec, mid, low, total)

    with right:
        with st.container(border=True):
            render_calendar(sims)
        with st.container(border=True):
            st.markdown(f"**Kesiapan Rata-rata**  ·  {avg}%")
            st.progress(min(100, max(0, avg)) / 100)
            st.caption(f"{rec} dari {total} simulasi direkomendasikan")
        with st.container(border=True):
            st.markdown("**Aksi Cepat**")
            if st.button("Mulai simulasi keputusan", use_container_width=True):
                go("simulation")
            if st.button("Kelola data mahasiswa", use_container_width=True):
                go("students")
            if st.button("Lihat riwayat simulasi", use_container_width=True):
                go("history")


# ==================================================
# HALAMAN: SIMULASI
# ==================================================

def page_simulation(db):
    page_header("Decision Lab", "Simulator Keputusan",
                "Analisis kesiapanmu sebelum bergabung dalam organisasi kampus.")

    left, right = st.columns([3, 2])
    with left:
        with st.container(border=True):
            st.markdown('<div class="nb-eyebrow">01 | Informasi Mahasiswa</div>',
                        unsafe_allow_html=True)
            with st.form("sim_form"):
                c1, c2 = st.columns(2)
                nama = c1.text_input("NAMA MAHASISWA")
                nim = c2.text_input("NIM")
                minat = c1.text_input("MINAT ORGANISASI")
                organisasi = c2.text_input("NAMA ORGANISASI")
                st.markdown(
                    '<div class="nb-eyebrow" style="margin-top:10px;">'
                    "02 | Penilaian Kesiapan</div>",
                    unsafe_allow_html=True,
                )
                c3, c4, c5 = st.columns(3)
                waktu = c3.number_input("WAKTU LUANG / MINGGU (JAM)",
                                        min_value=0, step=1, value=0)
                beban = c4.selectbox("BEBAN AKADEMIK",
                                     ["Ringan", "Sedang", "Berat"])
                jam = c5.number_input("JAM ORGANISASI / MINGGU",
                                      min_value=0, step=1, value=0)
                submitted = st.form_submit_button("ANALISIS KEPUTUSAN   →",
                                                  use_container_width=True)
            if submitted:
                try:
                    nama = nama.strip()
                    nim = nim.strip()
                    minat = minat.strip()
                    organisasi = organisasi.strip()
                    if not all([nama, nim, minat, organisasi]):
                        raise ValueError(
                            "Semua informasi mahasiswa harus diisi."
                        )
                    waktu = to_int(waktu, "Waktu luang")
                    jam = to_int(jam, "Jam kegiatan organisasi")
                    score = (
                        min(waktu * 3, 30)
                        + {"Ringan": 30, "Sedang": 20, "Berat": 10}[beban]
                        + max(0, 25 - jam)
                        + 15
                    )
                    score = min(100, max(0, score))
                    record = {
                        "nama": nama, "nim": nim, "minat": minat,
                        "organisasi": organisasi, "waktu": waktu,
                        "beban": beban, "jam": jam, "score": score,
                        "result": categorize(score),
                        "created_at": datetime.now().replace(microsecond=0),
                    }
                    db.add_simulation(record)
                    st.session_state.result = record
                    st.rerun()
                except ValueError as error:
                    st.warning(str(error))

    with right:
        with st.container(border=True):
            st.markdown("**CARA MEMBACA SKOR**")
            st.markdown("**Komponen penilaian**")
            for text in ["• Waktu luang (maks. 30 poin)",
                         "• Beban akademik (10 - 30 poin)",
                         "• Jam organisasi (makin kecil makin baik)",
                         "• Nilai dasar 15 poin"]:
                st.write(text)
            st.markdown("---")
            for label, color in [
                ("75 - 100   Sangat direkomendasikan", C["mint"]),
                ("55 - 74   Perlu pertimbangan", C["yellow"]),
                ("0 - 54   Perlu persiapan", C["pink"]),
            ]:
                st.markdown(badge(label, color) + "<br>", unsafe_allow_html=True)
            st.caption("Hasil simulasi adalah alat bantu, bukan penilaian "
                       "mutlak kemampuan.")

    if st.session_state.result:
        show_result(st.session_state.result)


def show_result(record):
    score = record["score"]
    cat = categorize(score)
    color = CAT_COLOR[cat]
    advice = {
        CAT_REC: "Waktu dan beban akademikmu mendukung. Kamu siap bergabung, "
                 "tetap jaga keseimbangan.",
        CAT_MID: "Kamu bisa bergabung, tetapi atur jadwal dengan hati-hati dan "
                 "pertimbangkan peran yang lebih ringan.",
        CAT_LOW: "Beban saat ini cukup berat. Pertimbangkan menunda atau "
                 "mengurangi jam kegiatan organisasi.",
    }[cat]

    st.markdown("---")
    with st.container(border=True):
        st.markdown(
            f'<div class="nb-eyebrow">Your decision result</div>'
            f'<div class="nb-h1">{record["nama"]}</div>'
            f'<div class="nb-sub">{record["organisasi"]}</div>'
            f'<div style="font-weight:800;font-size:2.6rem;color:{INK};'
            f'margin:10px 0 4px;">{score}/100</div>'
            f'<div class="nb-hbar"><span style="width:{score}%;'
            f'background:{color};"></span></div>'
            f'<div style="margin-top:12px;">{badge(cat.upper(), color)}</div>'
            f'<div style="margin-top:10px;">{advice}</div>'
            f'<div class="nb-sub" style="margin-top:10px;">Hasil ini merupakan '
            f"alat bantu pertimbangan, bukan keputusan mutlak mengenai "
            f"kemampuan mahasiswa.</div>",
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        if b1.button("LIHAT RIWAYAT", use_container_width=True):
            st.session_state.result = None
            go("history")
        if b2.button("SELESAI", use_container_width=True):
            st.session_state.result = None
            st.rerun()


# ==================================================
# HALAMAN: DATA MAHASISWA (CRUD)
# ==================================================

def page_students(db):
    page_header("Database Management", "Data Mahasiswa",
                f"Tambah, lihat, edit, dan hapus data mahasiswa "
                f"(tersimpan di {db.mode}).")

    left, right = st.columns([1, 2])
    with left:
        with st.container(border=True):
            st.markdown("**Tambah Mahasiswa**")
            with st.form("add_student", clear_on_submit=True):
                nama = st.text_input("NAMA")
                nim = st.text_input("NIM")
                prodi = st.text_input("PROGRAM STUDI")
                add_ok = st.form_submit_button("+ TAMBAH",
                                               use_container_width=True)
            if add_ok:
                if not all([nama.strip(), nim.strip(), prodi.strip()]):
                    st.warning("Lengkapi semua kolom.")
                else:
                    good, msg = db.add_student(nama.strip(), nim.strip(),
                                               prodi.strip())
                    if good:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.warning(msg)

    with right:
        students = db.list_students()
        q = st.session_state.get("search", "").strip().lower()
        shown = [s for s in students
                 if not q or q in (s["nama"] + s["nim"] + s["prodi"]).lower()]
        with st.container(border=True):
            st.markdown(f"**Daftar Mahasiswa** ({len(shown)} dari {len(students)})")
            if shown:
                df = pd.DataFrame(shown)[["nama", "nim", "prodi"]].rename(
                    columns={"nama": "Nama Mahasiswa", "nim": "NIM",
                             "prodi": "Program Studi"})
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("Belum ada data mahasiswa.")

        if students:
            with st.container(border=True):
                st.markdown("**Edit / Hapus**")
                options = {f"{s['nama']} — {s['nim']}": s for s in students}
                pick = st.selectbox("Pilih mahasiswa", list(options.keys()))
                sel = options[pick]
                with st.form("edit_student"):
                    e_nama = st.text_input("NAMA", value=sel["nama"])
                    e_nim = st.text_input("NIM", value=sel["nim"])
                    e_prodi = st.text_input("PROGRAM STUDI", value=sel["prodi"])
                    edit_ok = st.form_submit_button("SIMPAN PERUBAHAN",
                                                    use_container_width=True)
                if edit_ok:
                    if not all([e_nama.strip(), e_nim.strip(), e_prodi.strip()]):
                        st.warning("Lengkapi semua kolom.")
                    else:
                        good, msg = db.update_student(
                            sel["id"], e_nama.strip(), e_nim.strip(),
                            e_prodi.strip())
                        if good:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.warning(msg)
                if st.button("HAPUS MAHASISWA INI", use_container_width=True):
                    db.delete_student(sel["id"])
                    st.success("Data mahasiswa dihapus.")
                    st.rerun()


# ==================================================
# HALAMAN: RIWAYAT
# ==================================================

def page_history(db):
    page_header("Simulation Records", "Riwayat Simulasi",
                "Semua hasil simulasi yang dilakukan.")

    sims = list(reversed(db.list_simulations()))
    q = st.session_state.get("search", "").strip().lower()
    rows = [s for s in sims
            if not q or q in (s["nama"] + s["nim"] + s["organisasi"]).lower()]

    df = pd.DataFrame([{
        "id": s["id"], "Mahasiswa": s["nama"], "NIM": s["nim"],
        "Organisasi": s["organisasi"], "Skor": s["score"],
        "Rekomendasi": s["result"], "Tanggal": fmt_dt(s["created_at"]),
    } for s in rows])

    head, tools = st.columns([3, 1])
    with tools:
        if not df.empty:
            csv = df.drop(columns=["id"]).to_csv(index=False).encode("utf-8-sig")
            st.download_button("EKSPOR CSV", csv, "riwayat_decide.csv",
                               "text/csv", use_container_width=True)

    with st.container(border=True):
        if df.empty:
            st.info("Belum ada data simulasi.")
        else:
            st.dataframe(df.drop(columns=["id"]), use_container_width=True,
                         hide_index=True)

    if not df.empty:
        with st.container(border=True):
            st.markdown("**Hapus Riwayat**")
            opts = {f"#{s['id']} · {s['nama']} · {s['organisasi']} ({s['score']})":
                    s["id"] for s in rows}
            pick = st.selectbox("Pilih riwayat", list(opts.keys()))
            if st.button("HAPUS TERPILIH", use_container_width=True):
                db.delete_simulation(opts[pick])
                st.success("Riwayat simulasi dihapus.")
                st.rerun()


# ==================================================
# HALAMAN: LAPORAN
# ==================================================

def page_reports(db):
    sims = db.list_simulations()
    total = len(sims)
    avg = round(sum(s["score"] for s in sims) / total) if total else 0
    best = max((s["score"] for s in sims), default=0)
    rec = sum(1 for s in sims if s["score"] >= 75)

    page_header("Analytics", "Laporan Simulasi",
                "Ringkasan hasil analisis keputusan mahasiswa.")

    cols = st.columns(4)
    cards = [
        ("TOTAL SIMULASI", str(total), "semua data", C["lavender"], ""),
        ("RATA-RATA SKOR", f"{avg}%", "skor kesiapan", C["yellow"], ""),
        ("SKOR TERTINGGI", str(best), "pernah dicapai", C["pink"], ""),
        ("DIREKOMENDASIKAN", str(rec), "skor minimal 75", C["mint"], ""),
    ]
    for col, (title, value, detail, color, icon) in zip(cols, cards):
        with col:
            st.markdown(stat_card(color, icon, title, value, detail),
                        unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("**Distribusi Rekomendasi**")
            for cat in CAT_ORDER:
                n = sum(1 for s in sims if categorize(s["score"]) == cat)
                pct = round(n * 100 / total) if total else 0
                hbar(f"{cat} ({n})", pct, CAT_COLOR[cat])
    with c2:
        with st.container(border=True):
            st.markdown("**Rata-rata Skor per Organisasi**")
            groups = {}
            for s in sims:
                groups.setdefault(s["organisasi"], []).append(s["score"])
            if not groups:
                st.write("Belum ada data simulasi.")
            ranked = sorted(groups.items(),
                            key=lambda kv: -sum(kv[1]) / len(kv[1]))[:6]
            for name, scores in ranked:
                mean = round(sum(scores) / len(scores))
                hbar(f"{name} ({len(scores)} sim.)", mean, C["lavender"])


# ==================================================
# HALAMAN: PENGATURAN
# ==================================================

def page_settings(db):
    page_header("Preferences", "Pengaturan",
                "Informasi aplikasi dan penyimpanan data DECIDE.")

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown(logo_html(46, center=True), unsafe_allow_html=True)
            st.markdown(
                "<div style='text-align:center;margin-top:10px;'>"
                "Simulator Keputusan Mahasiswa<br>"
                "<b>Every choice creates a different path.</b><br>"
                "<span class='nb-sub'>Version 2.0 · Streamlit Web App</span><br>"
                f"<span class='nb-sub'>Login sebagai: "
                f"{st.session_state.user.get('email') or '-'}</span>"
                "</div>",
                unsafe_allow_html=True,
            )
    with c2:
        with st.container(border=True):
            st.markdown("**Penyimpanan Data**")
            st.markdown(f"Mode: **{db.mode}**")
            st.write("Berkas: `decide.db` (SQLite, folder aplikasi)")
            st.caption(
                "Data tersimpan pada berkas SQLite. Saat dideploy ke "
                "Streamlit Community Cloud, berkas ini bersifat sementara "
                "(ephemeral) — data bisa ter-reset saat redeploy/restart. "
                "Untuk penyimpanan permanen gunakan basis data eksternal "
                "(mis. Postgres/Supabase)."
            )


# ==================================================
# ENTRY POINT
# ==================================================

def main():
    st.set_page_config(
        page_title="DECIDE | Simulator Keputusan Mahasiswa",
        page_icon="🟨",
        layout="wide",
    )
    inject_css()
    init_state()
    db = get_db()

    if st.session_state.user is None:
        page = st.session_state.auth_page
        if page == "login":
            show_login(db)
        elif page == "register":
            show_register(db)
        else:
            show_welcome()
    else:
        show_app(db)


if __name__ == "__main__":
    main()









