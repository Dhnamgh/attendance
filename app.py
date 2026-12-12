import streamlit as st
import pandas as pd
import re
import csv
from datetime import datetime, timedelta, timezone
import math
import io
import time
import requests
import msal
import plotly.express as px
from streamlit_js_eval import get_geolocation
import firebase_admin
from firebase_admin import credentials, db
import sys
import os
import secrets
import unicodedata
import string
import smtplib
from email.message import EmailMessage
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import Color
# ============================== 1. CẤU HÌNH GIAO DIỆN ==============================
st.set_page_config(
    page_title="APP ĐIỂM DANH",
    page_icon="📍",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# =============================== 2. CSS GIAO DIỆN ===============================
st.markdown("""
<style>
    div[data-testid="stDecoration"], 
    header, 
    [data-testid="stHeader"],
    [data-testid="stSidebar"], 
    [data-testid="stSidebarNav"], 
    #MainMenu, 
    .stAppDeployButton, 
    [data-testid="stStatusWidget"],
    footer, 
    div[data-testid="stFooter"], 
    [data-testid="stViewerBadge"], 
    .stAppViewerBadge { 
        display: none !important; 
        height: 0 !important;
        visibility: hidden !important;
    }

    .block-container {
        padding-top: 0.8rem !important;
        padding-bottom: 3rem !important;
    }
    @media (max-width: 768px) {
        .block-container {
            padding-left: 0.5rem !important;
            padding-right: 0.5rem !important;
            padding-top: 0.5rem !important;
        }
    }

    label, p, span, div[data-baseweb="input"], input {
        color: #262730 !important;
        opacity: 1 !important;
        -webkit-text-fill-color: #262730 !important;
    }
    input:disabled, 
    div[data-baseweb="input"]:has(input:disabled) {
        background-color: #F0F2F6 !important;
        color: #262730 !important;
        -webkit-text-fill-color: #262730 !important;
        opacity: 1 !important;
    }

    .app-title-custom {
        font-size: 18px !important;
        font-weight: 700 !important;
        color: #1f2937 !important;
        margin: 0px 0 12px 0 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.5px;
        text-align: center;
        border-bottom: 2px solid #1877F2;
        padding-bottom: 6px;
    }

    button[data-testid="baseButton-primary"] {
        background-color: #E41E3F !important;
        border: none !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 700 !important;
        font-size: 16px !important;
        letter-spacing: 0.5px !important;
    }
    button[data-testid="baseButton-primary"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    button[data-testid="baseButton-primary"]:hover {
        background-color: #C21332 !important;
    }
</style>

<div class="app-title-custom">📍 HỆ THỐNG ĐIỂM DANH TRỰC TUYẾN</div>
""", unsafe_allow_html=True)

# ================= CẤU HÌNH VỊ TRÍ & THỜI GIAN =================
MAX_ALLOWED_RADIUS = 150.0 

CAMPUSES = {
    "CS1": {
        "name": "Cơ sở 1", 
        "address": "217 Hồng Bàng, P. Chợ Lớn, TP.HCM", 
        "lat": 10.754535, 
        "lng": 106.663351
    },
    "CS2": {
        "name": "Cơ sở 2", 
        "address": "201 Nguyễn Chí Thanh, P. Chợ Lớn, TP.HCM", 
        "lat": 10.757973, 
        "lng": 106.661271
    },
    "CS3": {
        "name": "Cơ sở 3", 
        "address": "41 Đinh Tiên Hoàng, P. Sài Gòn, TP.HCM", 
        "lat": 10.785324, 
        "lng": 106.702328
    }
}

LESSON_TIMES_THEORY = {
    1:  {"start": (7, 0),   "end": (7, 50)},
    2:  {"start": (7, 50),  "end": (8, 40)},
    3:  {"start": (8, 50),  "end": (9, 40)},
    4:  {"start": (9, 40),  "end": (10, 30)},
    5:  {"start": (10, 30), "end": (11, 20)},
    6:  {"start": (13, 0),  "end": (13, 50)},
    7:  {"start": (13, 50), "end": (14, 40)},
    8:  {"start": (14, 50), "end": (15, 40)},
    9:  {"start": (15, 40), "end": (16, 30)},
    10: {"start": (16, 30), "end": (17, 20)}
}

LESSON_TIMES_PRACTICE = {
    1:  {"start": (7, 30),  "end": (8, 20)},
    2:  {"start": (8, 20),  "end": (9, 10)},
    3:  {"start": (9, 10),  "end": (10, 0)},
    4:  {"start": (10, 0),  "end": (10, 50)},
    5:  {"start": (10, 50), "end": (11, 40)},
    6:  {"start": (13, 30), "end": (14, 20)},
    7:  {"start": (14, 20), "end": (15, 10)},
    8:  {"start": (15, 10), "end": (16, 0)},
    9:  {"start": (16, 0),  "end": (16, 50)},
    10: {"start": (16, 50), "end": (17, 40)}
}

def get_vietnam_now():
    return datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=7)))

def shorten_unit_name(name):
    if not name or pd.isna(name): return "Chưa xác định"
    s = str(name).strip()
    if "Hành chính tổ chức" in s or "Hành chính Tổ chức" in s or "HCTC" in s or "Văn phòng khoa" in s or "Văn phòng Khoa" in s:
        return "Tổ HCTC-VPK"
    s = s.replace("Bộ môn", "BM.").replace("Bộ Môn", "BM.")
    s = s.replace("Giáo dục thể chất", "GDTC").replace("Giáo Dục Thể Chất", "GDTC")
    s = s.replace("Lý luận chính trị", "LLCT").replace("Lý Luận Chính Trị", "LLCT")
    return s

# ================= 2. KẾT NỐI FIREBASE & MICROSOFT GRAPH =================
@st.cache_resource
def init_firebase():
    if not firebase_admin._apps:
        try:
            fb_sec = dict(st.secrets["firebase"])
            db_url = fb_sec.get("databaseURL")
            cert_dict = {k: v for k, v in fb_sec.items() if k != "databaseURL"}
            if "private_key" in cert_dict:
                cert_dict["private_key"] = cert_dict["private_key"].replace("\\n", "\n")
            cred = credentials.Certificate(cert_dict)
            firebase_admin.initialize_app(cred, {'databaseURL': db_url})
        except Exception as e:
            st.error(f"Lỗi khởi tạo Firebase SDK: {str(e)}")

init_firebase()

def clean_dict_for_firebase(d):
    cleaned = {}
    forbidden_chars = [".", "#", "$", "[", "]"]
    for k, v in d.items():
        clean_k = str(k)
        for char in forbidden_chars:
            clean_k = clean_k.replace(char, "-")
        if pd.isna(v) or v is None:
            cleaned[clean_k] = ""
        elif isinstance(v, (float, int)):
            if math.isnan(v) or math.isinf(v):
                cleaned[clean_k] = 0.0
            else:
                cleaned[clean_k] = v
        else:
            cleaned[clean_k] = str(v)
    return cleaned

def save_to_firebase(node_name, record_dict):
    try:
        cleaned_data = clean_dict_for_firebase(record_dict)
        ref = db.reference(node_name)
        ref.push(cleaned_data)
        return True, None
    except Exception as e:
        return False, str(e)

def read_from_firebase(node_name):
    try:
        ref = db.reference(node_name)
        data = ref.get()
        if data:
            if isinstance(data, dict):
                return pd.DataFrame(list(data.values()))
            elif isinstance(data, list):
                return pd.DataFrame([x for x in data if x is not None])
        return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def get_user_records_from_firebase(node_name, user_id):
    try:
        ref = db.reference(node_name)
        snapshot = ref.order_by_child("Mã Số").equal_to(str(user_id)).get()
        if snapshot:
            if isinstance(snapshot, dict):
                return list(snapshot.values())
            elif isinstance(snapshot, list):
                return [x for x in snapshot if x is not None]
        return []
    except Exception:
        return []

def get_azure_token():
    try:
        azure_sec = st.secrets["azure"]
        tenant_id = azure_sec.get("tenant_id") or azure_sec.get("TENANT_ID")
        client_id = azure_sec.get("client_id") or azure_sec.get("CLIENT_ID")
        client_secret = azure_sec.get("client_secret") or azure_sec.get("CLIENT_SECRET")
        authority = f"https://login.microsoftonline.com/{tenant_id}"
        app = msal.ConfidentialClientApplication(client_id, authority=authority, client_credential=client_secret)
        scopes = ["https://graph.microsoft.com/.default"]
        result = app.acquire_token_for_client(scopes=scopes)
        return result.get("access_token")
    except Exception:
        return None

def build_graph_url(file_path):
    if "onedrive" in st.secrets and "drive_id" in st.secrets["onedrive"]:
        drive_id = st.secrets["onedrive"]["drive_id"]
        return f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root:/{file_path}:"
    elif "USER_EMAIL" in st.secrets["azure"] or "user_email" in st.secrets["azure"]:
        user_email = st.secrets["azure"].get("USER_EMAIL") or st.secrets["azure"].get("user_email")
        return f"https://graph.microsoft.com/v1.0/users/{user_email}/drive/root:/{file_path}:"
    else:
        return f"https://graph.microsoft.com/v1.0/me/drive/root:/{file_path}:"

@st.cache_data(ttl=300, show_spinner=False)
def read_excel_from_onedrive(file_path, sheet_name=None):
    token = get_azure_token()
    if not token: return pd.DataFrame()
    try:
        url = f"{build_graph_url(file_path)}/content"
        response = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=15)
        if response.status_code == 200:
            excel_bytes = io.BytesIO(response.content)
            df = pd.read_excel(excel_bytes, sheet_name=sheet_name if sheet_name else 0, dtype=str, engine="openpyxl")
            df.columns = [str(c).strip().replace('\xa0', '') for c in df.columns]
            return df
        return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def upload_file_to_onedrive(folder_path, file_name, file_bytes):
    token = get_azure_token()
    if not token: return False
    try:
        full_path = f"{folder_path}/{file_name}"
        content_url = f"{build_graph_url(full_path)}/content"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream"
        }
        res = requests.put(content_url, headers=headers, data=file_bytes)
        return res.status_code in [200, 201]
    except Exception:
        return False

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

import qrcode

def generate_qr_image(url_text):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(url_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
# ================= 3. ĐỊNH NGHĨA 6 TABS =================
tabs = st.tabs(["Điểm danh", "Báo nghỉ phép", "Xem điểm", "Dashboard", "Create QR code", "Bảo mật PDF"])

if "early_leave_pending" not in st.session_state:
    st.session_state["early_leave_pending"] = False
if "early_leave_mins" not in st.session_state:
    st.session_state["early_leave_mins"] = 0
if "early_leave_data" not in st.session_state:
    st.session_state["early_leave_data"] = {}

# ----------------- TAB 1: ĐIỂM DANH -----------------
with tabs[0]:
    now_vn = get_vietnam_now()
    is_out_of_hours = (now_vn.hour >= 18) or (now_vn.hour < 6)

    schedule_ref = LESSON_TIMES_THEORY
    valid_start_lessons = []
    for t in range(1, 11):
        t_end_h, t_end_m = schedule_ref[t]["end"]
        t_end_dt = now_vn.replace(hour=t_end_h, minute=t_end_m, second=0, microsecond=0)
        if now_vn <= t_end_dt or (t >= 6 and now_vn.hour < 12):
            valid_start_lessons.append(t)
    
    if not valid_start_lessons:
        valid_start_lessons = list(range(1, 11))

    c_col1, c_col2 = st.columns(2)

    with c_col1:
        user_role = st.radio("Chọn đối tượng:", ["Sinh viên", "Giảng viên", "Viên chức"], index=0, horizontal=True)
        
        input_id = st.text_input(
            "Mã số (MSSV / Mã CBVC):", 
            max_chars=9, 
            placeholder="Nhập mã số và nhấn Enter...", 
            key="input_id_field"
        ).strip()

        fetched_name, fetched_unit, fetched_sub, fetched_class, fetched_course = "", "", "", "", ""
        if len(input_id) >= 6:
            clean_id = input_id
            if user_role == "Sinh viên":
                target_df = read_excel_from_onedrive("OGSM/ATTENDANCE/DATA/SV/K26.xlsx")
                if not target_df.empty:
                    col_mssv = target_df.columns[0]
                    col_name = target_df.columns[1] if len(target_df.columns) > 1 else target_df.columns[0]
                    col_class = target_df.columns[2] if len(target_df.columns) > 2 else ""
                    col_unit = target_df.columns[3] if len(target_df.columns) > 3 else ""
                    col_sub = target_df.columns[4] if len(target_df.columns) > 4 else ""
                    col_course = target_df.columns[5] if len(target_df.columns) > 5 else ""

                    target_df["CLEAN_ID"] = target_df[col_mssv].astype(str).str.strip().str.replace('\xa0', '').str.replace('.0', '', regex=False)
                    match = target_df[(target_df["CLEAN_ID"] == clean_id) | (target_df["CLEAN_ID"] == clean_id.zfill(9))]
                    if not match.empty:
                        fetched_name = match.iloc[0][col_name]
                        fetched_class = match.iloc[0][col_class] if col_class else ""
                        fetched_unit = match.iloc[0][col_unit] if col_unit else ""
                        fetched_sub = match.iloc[0][col_sub] if col_sub else ""
                        fetched_course = match.iloc[0][col_course] if col_course else ""
            else:
                target_df = read_excel_from_onedrive("OGSM/ATTENDANCE/DATA/CBVC.xlsx", sheet_name="Nhansu")
                if not target_df.empty:
                    col_msvc = target_df.columns[0]
                    col_name = target_df.columns[1] if len(target_df.columns) > 1 else target_df.columns[0]
                    col_unit = target_df.columns[2] if len(target_df.columns) > 2 else ""
                    col_sub = target_df.columns[3] if len(target_df.columns) > 3 else ""

                    target_df["CLEAN_ID"] = target_df[col_msvc].astype(str).str.strip().str.replace('\xa0', '').str.replace('.0', '', regex=False)
                    match = target_df[(target_df["CLEAN_ID"] == clean_id) | (target_df["CLEAN_ID"] == clean_id.zfill(8))]
                    if not match.empty:
                        fetched_name = match.iloc[0][col_name]
                        fetched_unit = match.iloc[0][col_unit] if col_unit else ""
                        fetched_sub = match.iloc[0][col_sub] if col_sub else ""

        st.text_input("Họ và tên:", value=fetched_name if fetched_name else ("Mã số chưa chính xác" if len(input_id) >= 6 else ""), disabled=True)
        if user_role == "Sinh viên":
            st.text_input("Lớp:", value=fetched_class, disabled=True)
            st.text_input("Tên học phần:", value=fetched_course, disabled=True)
        st.text_input("Đơn vị (Trường / Khoa):", value=fetched_unit, disabled=True)
        st.text_input("Bộ môn:", value=fetched_sub, disabled=True)

        study_type = st.radio("Hình thức học (GV / SV):", ["Lý thuyết", "Thực hành"], horizontal=True)
        c_t1, c_t2 = st.columns(2)
        with c_t1:
            start_lesson = st.selectbox("Từ tiết (GV / SV):", valid_start_lessons, index=0)
        with c_t2:
            if start_lesson <= 5:
                dyn_end_lessons = [t for t in range(start_lesson, 6)]
            else:
                dyn_end_lessons = [t for t in range(start_lesson, 11)]
            end_lesson = st.selectbox("Đến tiết (GV / SV):", dyn_end_lessons, index=len(dyn_end_lessons)-1)

        default_vc_idx = 0 if now_vn.hour < 12 else 1
        vc_shift = st.selectbox("Ca làm việc (Viên chức):", ["Ca Sáng (07:00 - 11:00)", "Ca Chiều (13:00 - 17:00)"], index=default_vc_idx)

    with c_col2:
        st.markdown("**Xác thực Tự động (GPS)**")
        location = get_geolocation()
        user_lat, user_lng = None, None
        if location and 'coords' in location:
            user_lat, user_lng = location['coords']['latitude'], location['coords']['longitude']
            st.caption(f"GPS: `{user_lat:.5f}, {user_lng:.5f}`")
        else:
            st.warning("⚠️ Đang chờ GPS... Bấm 'CHO PHÉP' (Allow) vị trí trên trình duyệt!")

        action_type = st.radio("Thao tác ca làm việc:", ["Vào ca (Check-in)", "Ra ca (Check-out)"], horizontal=True)
        selected_campus_option = st.selectbox(
            "Cơ sở điểm danh:", 
            ["Cơ sở 1 (217 Hồng Bàng)", "Cơ sở 2 (201 Nguyễn Chí Thanh)", "Cơ sở 3 (41 Đinh Tiên Hoàng)"]
        )

        final_campus_key = "CS1"
        if "Cơ sở 2" in selected_campus_option: final_campus_key = "CS2"
        elif "Cơ sở 3" in selected_campus_option: final_campus_key = "CS3"

        detected_campus_info = CAMPUSES[final_campus_key]
        curr_dist = calculate_distance(user_lat, user_lng, detected_campus_info["lat"], detected_campus_info["lng"]) if (user_lat and user_lng) else 9999.0

        if user_lat and user_lng:
            if curr_dist <= MAX_ALLOWED_RADIUS:
                st.success(f"✅ Vị trí GPS hợp lệ: **{detected_campus_info['name']}** (Cách ~{int(curr_dist)}m)")
            else:
                st.error(f"❌ Ngoài phạm vi cho phép: Cách {detected_campus_info['name']} {int(curr_dist)}m (> 150m)!")

        st.write("")
        st.write("")
        btn_confirm = st.button("📍 XÁC NHẬN ĐIỂM DANH", use_container_width=True, type="primary")

    if st.session_state["early_leave_pending"]:
        st.warning(f"⚠️ CẢNH BÁO: Bạn đang thực hiện Ra ca sớm **{st.session_state['early_leave_mins']} phút** so với giờ quy định!")
        st.write("Bạn có chắc chắn muốn xác nhận Ra ca sớm không?")
        
        c_confirm1, c_confirm2 = st.columns(2)
        with c_confirm1:
            if st.button("CÓ, XÁC NHẬN RA CA SỚM", key="btn_yes_early", use_container_width=True):
                rec = st.session_state["early_leave_data"]
                node = "LichSu_SV" if rec["Đối Tượng"] == "Sinh viên" else ("LichSu_GV" if rec["Đối Tượng"] == "Giảng viên" else "LichSu_VC")
                save_to_firebase(node, rec)
                st.success(f"✅ ĐÃ GHI NHẬN RA CA SỚM THÀNH CÔNG cho {rec['Đối Tượng']} {rec['Họ Và Tên']} (Sớm {st.session_state['early_leave_mins']} phút)!")
                st.session_state["early_leave_pending"] = False
                st.session_state["early_leave_mins"] = 0
                st.session_state["early_leave_data"] = {}

        with c_confirm2:
            if st.button("KHÔNG, TIẾP TỤC Ở LẠI", key="btn_no_early", use_container_width=True):
                st.session_state["early_leave_pending"] = False
                st.session_state["early_leave_mins"] = 0
                st.session_state["early_leave_data"] = {}
                st.info("Đã hủy thao tác Ra ca sớm.")

    elif btn_confirm:
        clean_id = input_id.strip()
        if is_out_of_hours:
            st.error("Hệ thống đã đóng. Hiện tại nằm ngoài khung giờ làm việc / học tập quy định (06:00 - 18:00)!")
        elif len(clean_id) < 6 or not fetched_name:
            st.error("Vui lòng nhập Mã số hợp lệ và nhấn Enter để xác thực thông tin trước khi điểm danh!")
        elif user_lat is None or user_lng is None:
            st.warning("⚠️ Chưa nhận diện được GPS! Vui lòng bật vị trí trên điện thoại, chọn 'Cho phép' và bấm lại.")
        elif curr_dist > MAX_ALLOWED_RADIUS:
            st.error(f"Điểm danh thất bại: Bạn đang cách {detected_campus_info['name']} {int(curr_dist)}m (Vượt quá bán kính 150m cho phép)!")
        else:
            target_node = "LichSu_SV" if user_role == "Sinh viên" else ("LichSu_GV" if user_role == "Giảng viên" else "LichSu_VC")
            sub_display = f"{fetched_sub} ({fetched_class})" if user_role == "Sinh viên" and fetched_class else fetched_sub

            user_records = get_user_records_from_firebase(target_node, clean_id)
            last_action, last_time_str = None, ""
            if user_records:
                last_record = user_records[-1]
                last_action = str(last_record.get("Thao Tác", "")).strip()
                last_time_str = str(last_record.get("Thời Gian", ""))

            if user_role in ["Sinh viên", "Giảng viên"]:
                sched = LESSON_TIMES_PRACTICE if study_type == "Thực hành" else LESSON_TIMES_THEORY
                s_h, s_m = sched[start_lesson]["start"]
                e_h, e_m = sched[end_lesson]["end"]
                sched_start = now_vn.replace(hour=s_h, minute=s_m, second=0, microsecond=0)
                sched_end_base = now_vn.replace(hour=e_h, minute=e_m, second=0, microsecond=0)
            else:
                if "Sáng" in vc_shift:
                    sched_start = now_vn.replace(hour=7, minute=0, second=0, microsecond=0)
                    sched_end_base = now_vn.replace(hour=11, minute=0, second=0, microsecond=0)
                else:
                    sched_start = now_vn.replace(hour=13, minute=0, second=0, microsecond=0)
                    sched_end_base = now_vn.replace(hour=17, minute=0, second=0, microsecond=0)

            late_mins_raw = int((now_vn - sched_start).total_seconds() / 60)
            late_actual = late_mins_raw if late_mins_raw > 5 else 0
            
            if user_role in ["Giảng viên", "Viên chức"]:
                sched_end = sched_end_base + timedelta(minutes=late_actual)
            else:
                sched_end = sched_end_base

            can_proceed = True

            if action_type == "Vào ca (Check-in)" and last_action == "Vào ca (Check-in)":
                try:
                    last_time_dt = datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=7)))
                    is_prev = (last_time_dt.hour < 12 and now_vn.hour >= 12) or (last_time_dt.date() < now_vn.date())
                    if is_prev:
                        base_end_h = 11 if last_time_dt.hour < 12 else 17
                        auto_out_dt = last_time_dt.replace(hour=base_end_h, minute=0, second=0, microsecond=0)
                        auto_rec = {
                            "Mã Số": clean_id,
                            "Họ Và Tên": str(fetched_name),
                            "Đối Tượng": user_role,
                            "Đơn Vị": str(fetched_unit),
                            "Bộ Môn - Lớp": str(shorten_unit_name(sub_display)),
                            "Cơ Sở": "Không xác định (Tự động)",
                            "Thời Gian": auto_out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                            "Thao Tác": "Ra ca (Check-out)",
                            "Khoảng Cách (m)": 0.0,
                            "Địa Chỉ IP": "N/A (Tự động)",
                            "Trạng Thái": "Chưa Ra ca (Tự động đóng)",
                            "Số Phút Trễ": 0,
                            "Số Phút Về Sớm": 0,
                            "Ghi Chú": "Vi phạm quy định: Không thực hiện Ra ca. Hệ thống tự động đóng ca."
                        }
                        save_to_firebase(target_node, auto_rec)
                        st.warning("Cảnh báo: Bạn đã không thực hiện 'Ra ca' cho ca trước! Hệ thống đã ghi nhận trạng thái 'Chưa Ra ca (Tự động đóng)' để mở ca mới.")
                        last_action = "Ra ca (Check-out)"
                except Exception:
                    pass

            if can_proceed:
                if action_type == "Ra ca (Check-out)":
                    if last_action != "Vào ca (Check-in)":
                        st.error("Bạn chưa thực hiện Vào ca (Check-in) cho ca học / làm việc này!")
                        can_proceed = False
                    elif now_vn < sched_end:
                        early_mins = int((sched_end - now_vn).total_seconds() / 60)
                        st.session_state["early_leave_pending"] = True
                        st.session_state["early_leave_mins"] = early_mins
                        st.session_state["early_leave_data"] = {
                            "Mã Số": clean_id,
                            "Họ Và Tên": str(fetched_name),
                            "Đối Tượng": user_role,
                            "Đơn Vị": str(fetched_unit),
                            "Bộ Môn - Lớp": str(shorten_unit_name(sub_display)),
                            "Cơ Sở": detected_campus_info['name'],
                            "Thời Gian": now_vn.strftime("%Y-%m-%d %H:%M:%S"),
                            "Thao Tác": "Ra ca (Check-out)",
                            "Khoảng Cách (m)": round(curr_dist, 1),
                            "Địa Chỉ IP": "N/A",
                            "Trạng Thái": f"Về sớm ({early_mins} phút)",
                            "Số Phút Trễ": 0,
                            "Số Phút Về Sớm": early_mins,
                            "Ghi Chú": f"Xác nhận Ra ca sớm {early_mins} phút."
                        }
                        can_proceed = False
                        st.rerun()

                elif action_type == "Vào ca (Check-in)":
                    if last_action == "Vào ca (Check-in)":
                        st.warning(f"Bạn đã Vào ca trước đó lúc `{last_time_str}`. Vui lòng thực hiện 'Ra ca (Check-out)' trước khi bắt đầu ca tiếp theo!")
                        can_proceed = False

            if can_proceed:
                status = "Đúng giờ"
                note_text = ""

                if action_type == "Vào ca (Check-in)":
                    if late_actual > 0:
                        status = "Vào trễ" if user_role == "Sinh viên" else "Đi trễ (Có bù giờ)"
                        note_text = f"Vào trễ {late_actual} phút lúc {now_vn.strftime('%H:%M')}"
                    else:
                        note_text = f"Đúng giờ ({sched_start.strftime('%H:%M')} - {sched_end_base.strftime('%H:%M')})"
                else:
                    note_text = f"Hoàn thành ca lúc {now_vn.strftime('%H:%M')}"

                record_data = {
                    "Mã Số": clean_id,
                    "Họ Và Tên": str(fetched_name),
                    "Đối Tượng": user_role,
                    "Đơn Vị": str(fetched_unit),
                    "Bộ Môn - Lớp": str(shorten_unit_name(sub_display)),
                    "Cơ Sở": detected_campus_info['name'],
                    "Thời Gian": now_vn.strftime("%Y-%m-%d %H:%M:%S"),
                    "Thao Tác": action_type,
                    "Khoảng Cách (m)": round(curr_dist, 1),
                    "Địa Chỉ IP": "N/A",
                    "Trạng Thái": status,
                    "Số Phút Trễ": late_actual if action_type == "Vào ca (Check-in)" else 0,
                    "Số Phút Về Sớm": 0,
                    "Ghi Chú": note_text
                }
                
                ok, err = save_to_firebase(target_node, record_data)
                if ok:
                    st.balloons()
                    st.success(f"🎉 GHI NHẬN THÀNH CÔNG: {user_role} {fetched_name} - Trạng thái: {status} ({now_vn.strftime('%H:%M:%S')})!")
                else:
                    st.error(f"Lỗi gửi dữ liệu: {err}")

# ----------------- TAB 2: BÁO NGHỈ PHÉP -----------------
with tabs[1]:
    mc_user_role = st.radio("Chọn đối tượng nộp đơn:", ["Sinh viên", "Giảng viên", "Viên chức"], index=0, horizontal=True, key="mc_role_radio")
    mc_id = st.text_input("Nhập Mã số (tối đa 9 chữ số):", max_chars=9, placeholder="Nhập MSSV hoặc Mã CBVC và nhấn Enter...", key="mc_id_input").strip()
    
    mc_fetched_name = ""
    mc_fetched_unit = ""
    
    if len(mc_id) >= 6:
        if mc_user_role in ["Giảng viên", "Viên chức"]:
            cbvc_df = read_excel_from_onedrive("OGSM/ATTENDANCE/DATA/CBVC.xlsx", sheet_name="Nhansu")
            if not cbvc_df.empty:
                col_msvc = cbvc_df.columns[0]
                col_name = cbvc_df.columns[1] if len(cbvc_df.columns) > 1 else cbvc_df.columns[0]
                col_unit = cbvc_df.columns[2] if len(cbvc_df.columns) > 2 else ""
                
                raw_col = cbvc_df[col_msvc].astype(str).str.split('.').str[0].str.strip().str.replace('\xa0', '')
                cbvc_df["CLEAN_ID"] = raw_col
                match = cbvc_df[(cbvc_df["CLEAN_ID"] == mc_id) | (cbvc_df["CLEAN_ID"] == mc_id.zfill(8))]
                if not match.empty:
                    mc_fetched_name = str(match.iloc[0][col_name]).strip()
                    mc_fetched_unit = str(match.iloc[0][col_unit]).strip() if col_unit else ""
        else:
            sv_df = read_excel_from_onedrive("OGSM/ATTENDANCE/DATA/SV/K26.xlsx")
            if not sv_df.empty:
                col_mssv = sv_df.columns[0]
                col_name = sv_df.columns[1] if len(sv_df.columns) > 1 else sv_df.columns[0]
                col_class = sv_df.columns[2] if len(sv_df.columns) > 2 else ""
                col_unit = sv_df.columns[3] if len(sv_df.columns) > 3 else ""
                
                raw_col = sv_df[col_mssv].astype(str).str.split('.').str[0].str.strip().str.replace('\xa0', '')
                sv_df["CLEAN_ID"] = raw_col
                match = sv_df[(sv_df["CLEAN_ID"] == mc_id) | (sv_df["CLEAN_ID"] == mc_id.zfill(9))]
                if not match.empty:
                    mc_fetched_name = str(match.iloc[0][col_name]).strip()
                    unit_raw = str(match.iloc[0][col_unit]).strip() if col_unit else ""
                    class_raw = str(match.iloc[0][col_class]).strip() if col_class else ""
                    mc_fetched_unit = f"{unit_raw} - Lớp {class_raw}" if class_raw else unit_raw

    col_mc1, col_mc2 = st.columns(2)
    with col_mc1:
        st.text_input("Họ và tên người nộp:", value=mc_fetched_name, disabled=True)
    with col_mc2:
        st.text_input("Đơn vị / Lớp:", value=mc_fetched_unit, disabled=True)

    with st.form("form_minh_chung_detail"):
        mc_type = st.selectbox("Loại yêu cầu:", ["Nghỉ phép Buổi Sáng", "Nghỉ phép Buổi Chiều", "Nghỉ phép Cả Ngày", "Minh chứng Đi trễ > 30 phút"])
        mc_reason = st.text_area("Lý do chi tiết:")
        mc_file = st.file_uploader("Tải lên file đi kèm (Ảnh / PDF):", type=["png", "jpg", "jpeg", "pdf"])
        
        btn_submit = st.form_submit_button("GỬI YÊU CẦU MINH CHỨNG")
        
        if btn_submit:
            if len(mc_id) < 6 or not mc_fetched_name:
                st.error("Mã số chưa chính xác hoặc không có trong danh sách dữ liệu trên OneDrive!")
            elif not mc_reason:
                st.error("Vui lòng nhập lý do chi tiết!")
            else:
                file_saved_name = "Không có file"
                if mc_file is not None:
                    file_ext = mc_file.name.split(".")[-1]
                    timestamp_str = now_vn.strftime("%Y%m%d_%H%M%S")
                    file_saved_name = f"{mc_id}_{timestamp_str}.{file_ext}"
                    upload_file_to_onedrive("OGSM/ATTENDANCE/DATA/MINHCHUNG_FILES", file_saved_name, mc_file.getvalue())

                mc_record = {
                    "Mã Số": mc_id,
                    "Họ Và Tên": str(mc_fetched_name),
                    "Đối Tượng": mc_user_role,
                    "Đơn Vị": str(mc_fetched_unit),
                    "Loại Yêu Cầu": mc_type,
                    "Lý Do": mc_reason,
                    "File Minh Chứng": file_saved_name,
                    "Thời Gian Gửi": now_vn.strftime("%Y-%m-%d %H:%M:%S"),
                    "Trạng Thái Duyệt": "Chờ duyệt"
                }
                saved_mc, err_mc = save_to_firebase("MinhChung_NghiPhep", mc_record)
                if saved_mc:
                    st.success(f"Yêu cầu xin nghỉ / minh chứng của {mc_user_role} {mc_fetched_name} ({mc_id}) đã được ghi nhận thành công!")
                else:
                    st.error(f"Lỗi gửi đơn lên Firebase: {err_mc}")

# ----------------- TAB 3: XEM ĐIỂM (3 CỘT ĐIỂM KHÔNG CÓ EMOJI) -----------------
with tabs[2]:
    st.markdown("### 🎓 TRA CỨU ĐIỂM HỌC TẬP CÁ NHÂN")
    st.caption("🔒 *Thông tin điểm được bảo mật. Sinh viên nhập MSSV và nhấn Enter để xem điểm cá nhân.*")

    col_grade_in, col_grade_btn = st.columns([3, 1])
    with col_grade_in:
        grade_mssv_input = st.text_input(
            "Nhập Mã số sinh viên (MSSV) của bạn:", 
            max_chars=9, 
            placeholder="Nhập MSSV rồi nhấn Enter...", 
            key="grade_mssv_input"
        ).strip()
    with col_grade_btn:
        st.write("")
        st.write("")
        if st.button("🔄 Tải lại dữ liệu"):
            st.cache_data.clear()
            st.rerun()

    if grade_mssv_input:
        if len(grade_mssv_input) < 6:
            st.warning("⚠️ Vui lòng nhập đúng và đủ Mã số sinh viên!")
        else:
            target_df = read_excel_from_onedrive("OGSM/ATTENDANCE/DATA/SV/K26.xlsx")
            
            if target_df.empty:
                st.error("Không thể kết nối đến cơ sở dữ liệu điểm trên OneDrive. Vui lòng thử lại sau!")
            else:
                col_mssv = target_df.columns[0]
                target_df["CLEAN_ID"] = target_df[col_mssv].astype(str).str.strip().str.replace('\xa0', '').str.replace('.0', '', regex=False)
                
                match_student = target_df[(target_df["CLEAN_ID"] == grade_mssv_input) | (target_df["CLEAN_ID"] == grade_mssv_input.zfill(9))]
                
                if match_student.empty:
                    st.error(f"❌ Không tìm thấy thông tin của sinh viên có MSSV: **{grade_mssv_input}** trong danh sách!")
                else:
                    row = match_student.iloc[0]
                    name_val = row[target_df.columns[1]] if len(target_df.columns) > 1 else ""
                    class_val = row[target_df.columns[2]] if len(target_df.columns) > 2 else ""
                    unit_val = row[target_df.columns[3]] if len(target_df.columns) > 3 else ""
                    sub_val = row[target_df.columns[4]] if len(target_df.columns) > 4 else ""
                    course_val = row[target_df.columns[5]] if len(target_df.columns) > 5 else ""
                    
                    # Quét tìm cột theo tên hoặc theo vị trí Cột G (index 6), Cột H (index 7), Cột I (index 8)
                    col_tx, col_gk, col_ck = None, None, None
                    for c in target_df.columns:
                        c_upper = str(c).upper()
                        if "THƯỜNG XUYÊN" in c_upper or "TX" in c_upper or "THƯỜNG KỲ" in c_upper:
                            col_tx = c
                        elif "GIỮA KỲ" in c_upper or "GK" in c_upper:
                            col_gk = c
                        elif "CUỐI KỲ" in c_upper or "CK" in c_upper:
                            col_ck = c
                    
                    val_tx = row[col_tx] if col_tx else (row.iloc[6] if len(row) > 6 else "Chưa có")
                    val_gk = row[col_gk] if col_gk else (row.iloc[7] if len(row) > 7 else "Chưa có")
                    val_ck = row[col_ck] if col_ck else (row.iloc[8] if len(row) > 8 else "Chưa có")
                    
                    # Xử lý chuỗi rỗng / NaN thành 'Chưa có'
                    val_tx_str = "Chưa có" if (pd.isna(val_tx) or str(val_tx).strip() in ["", "nan", "None", "NaN"]) else str(val_tx).strip()
                    val_gk_str = "Chưa có" if (pd.isna(val_gk) or str(val_gk).strip() in ["", "nan", "None", "NaN"]) else str(val_gk).strip()
                    val_ck_str = "Chưa có" if (pd.isna(val_ck) or str(val_ck).strip() in ["", "nan", "None", "NaN"]) else str(val_ck).strip()

                    st.success(f"Họ và tên: **{name_val}** (MSSV: `{grade_mssv_input}`) - Lớp: **{class_val}**")
                    
                    c_info1, c_info2 = st.columns(2)
                    with c_info1:
                        st.info(f"📚 **Học phần:** {course_val if course_val else 'Toán thống kê'}")
                    with c_info2:
                        st.info(f"🏛️ **Bộ môn / Khoa/Trường:** {sub_val} - {unit_val}")

                    st.markdown("---")
                    
                    # Hiển thị 3 cột điểm 
                    m_col1, m_col2, m_col3 = st.columns(3)
                    with m_col1:
                        st.metric(label="Điểm thường xuyên (20%)", value=val_tx_str)
                    with m_col2:
                        st.metric(label="Điểm giữa kỳ (25%)", value=val_gk_str)
                    with m_col3:
                        st.metric(label="Điểm cuối kỳ (55%)", value=val_ck_str)

# ----------------- TAB 4: DASHBOARD (ADMIN) -----------------
with tabs[3]:
    st.subheader("🔒 BÁO CÁO & THỐNG KÊ QUẢN TRỊ")
    
    admin_pass = str(st.secrets["admin"]["password"]).strip()
    input_pass = st.text_input("Nhập mật khẩu Quản trị viên để truy cập:", type="password", key="db_pass_input")
    
    if input_pass != admin_pass:
        if input_pass:
            st.error("Mật khẩu không chính xác! Vui lòng liên hệ Ban quản trị.")
        else:
            st.info("Vui lòng nhập mật khẩu Quản trị viên để xem biểu đồ, báo cáo và xuất file Excel.")
    else:
        st.success("Đã xác thực quyền Quản trị viên!")
        st.markdown("---")

        st.markdown("### ☁️ ĐỒNG BỘ DỮ LIỆU SANG ONEDRIVE")
        st.caption("Nhấn nút này để gom toàn bộ dữ liệu điểm danh từ Firebase ghi đè vào các file Excel trên OneDrive.")
        
        if st.button("🔄 ĐỒNG BỘ TẤT CẢ DỮ LIỆU SANG ONEDRIVE (XLSX)", type="primary", use_container_width=True):
            with st.spinner("Đang trích xuất dữ liệu từ Firebase và ghi vào OneDrive..."):
                sync_tasks = [
                    ("Sinh viên", "LichSu_SV", "LichSu_SV.xlsx"),
                    ("Giảng viên", "LichSu_GV", "LichSu_GV.xlsx"),
                    ("Viên chức", "LichSu_VC", "LichSu_VC.xlsx"),
                    ("Nghỉ phép", "MinhChung_NghiPhep", "MinhChung_NghiPhep.xlsx")
                ]
                success_count = 0
                for role_label, node, fname in sync_tasks:
                    df_sync = read_from_firebase(node)
                    if not df_sync.empty:
                        buf = io.BytesIO()
                        with pd.ExcelWriter(buf, engine='openpyxl') as writer:
                            df_sync.to_excel(writer, sheet_name='Sheet1', index=False)
                        uploaded = upload_file_to_onedrive("OGSM/ATTENDANCE/DATA", fname, buf.getvalue())
                        if uploaded:
                            success_count += 1
                
                if success_count > 0:
                    st.success(f"✅ Đã đồng bộ thành công {success_count} file dữ liệu sang thư mục OneDrive (OGSM/ATTENDANCE/DATA)!")
                else:
                    st.warning("Chưa có dữ liệu mới để đồng bộ hoặc kiểm tra lại quyền kết nối Microsoft Graph.")
        st.markdown("---")
        
        view_mode = st.radio("Chọn loại báo cáo:", [
            "Nhật ký điểm danh chi tiết & Biểu đồ", 
            "Báo cáo Thống kê Thi đua / Đèn Rèn luyện (Theo Tháng)", 
            "Danh sách đơn minh chứng / nghỉ phép"
        ], index=0, horizontal=True, key="db_view_mode")
        
        if view_mode == "Nhật ký điểm danh chi tiết & Biểu đồ":
            selected_report_role = st.selectbox("Chọn nhóm dữ liệu xem báo cáo:", ["Sinh viên", "Giảng viên", "Viên chức"], key="report_role_select")
            node_map_report = {"Giảng viên": "LichSu_GV", "Viên chức": "LichSu_VC", "Sinh viên": "LichSu_SV"}
            history_df = read_from_firebase(node_map_report[selected_report_role])
            
            if history_df.empty:
                st.info(f"Chưa có dữ liệu điểm danh trên Firebase cho nhóm **{selected_report_role}**.")
            else:
                unit_col = "Bộ Môn - Lớp" if "Bộ Môn - Lớp" in history_df.columns else ("Bộ Môn / Lớp" if "Bộ Môn / Lớp" in history_df.columns else ("Đơn Vị" if "Đơn Vị" in history_df.columns else history_df.columns[3]))
                history_df[unit_col] = history_df[unit_col].apply(shorten_unit_name)

                available_units = ["Tất cả (Toàn Khoa / Toàn Trường)"] + sorted([str(u) for u in history_df[unit_col].dropna().unique() if str(u).strip() != ""])
                
                c_f1, c_f2 = st.columns(2)
                with c_f1:
                    selected_unit_filter = st.selectbox("📌 Lọc dữ liệu theo Bộ môn / Lớp / Đơn vị:", available_units, index=0, key="dashboard_unit_filter")
                with c_f2:
                    selected_action_filter = st.selectbox("🔄 Lọc theo Thao tác:", ["Tất cả (Vào ca & Ra ca)", "Vào ca (Check-in)", "Ra ca (Check-out)"], index=0, key="dashboard_action_filter")

                filtered_df = history_df.copy()
                if selected_unit_filter != "Tất cả (Toàn Khoa / Toàn Trường)":
                    filtered_df = filtered_df[filtered_df[unit_col] == selected_unit_filter]
                if selected_action_filter != "Tất cả (Vào ca & Ra ca)":
                    filtered_df = filtered_df[filtered_df["Thao Tác"] == selected_action_filter]

                total_records = len(filtered_df)
                checkin_count = len(filtered_df[filtered_df["Thao Tác"] == "Vào ca (Check-in)"]) if "Thao Tác" in filtered_df.columns else 0
                checkout_count = len(filtered_df[filtered_df["Thao Tác"] == "Ra ca (Check-out)"]) if "Thao Tác" in filtered_df.columns else 0
                on_time_count = len(filtered_df[filtered_df["Trạng Thái"] == "Đúng giờ"]) if "Trạng Thái" in filtered_df.columns else 0
                early_leave_count = len(filtered_df[filtered_df["Trạng Thái"].str.contains("Về sớm", na=False)]) if "Trạng Thái" in filtered_df.columns else 0
                late_count = len(filtered_df[filtered_df["Trạng Thái"].str.contains("trễ|Trễ", na=False)]) if "Trạng Thái" in filtered_df.columns else 0
                
                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Tổng lượt ghi nhận", total_records)
                m2.metric("Lượt Vào ca", checkin_count)
                m3.metric("Lượt Ra ca", checkout_count)
                m4.metric("Lượt Đi trễ", late_count)
                m5.metric("Lượt Về sớm", early_leave_count)
                
                st.markdown("---")
                col_chart1, col_chart2 = st.columns(2)
                with col_chart1:
                    st.markdown("**Biểu đồ Tỷ lệ Trạng thái**")
                    if "Trạng Thái" in filtered_df.columns and not filtered_df.empty:
                        status_counts = filtered_df["Trạng Thái"].value_counts().reset_index()
                        status_counts.columns = ["Trạng Thái", "Số Lượng"]
                        fig_pie = px.pie(status_counts, values="Số Lượng", names="Trạng Thái", hole=0.4, color_discrete_sequence=["#1877F2", "#E41E3F", "#FF9900", "#6c757d", "#17a2b8"])
                        fig_pie.update_layout(margin=dict(t=10, b=10, l=10, r=10))
                        st.plotly_chart(fig_pie, use_container_width=True)

                with col_chart2:
                    st.markdown("**Biểu đồ Phân bố theo Đơn vị / Lớp**")
                    if not filtered_df.empty and "Thao Tác" in filtered_df.columns:
                        action_unit_counts = filtered_df.groupby([unit_col, "Thao Tác"]).size().reset_index(name="Số Lượt")
                        fig_bar = px.bar(action_unit_counts, x=unit_col, y="Số Lượt", color="Thao Tác", barmode="group", text_auto=True, color_discrete_map={"Vào ca (Check-in)": "#1877F2", "Ra ca (Check-out)": "#28a745"})
                        fig_bar.update_layout(margin=dict(t=10, b=10, l=10, r=10))
                        st.plotly_chart(fig_bar, use_container_width=True)

                st.dataframe(filtered_df, use_container_width=True)
                
                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    filtered_df.to_excel(writer, sheet_name='Sheet1', index=False)
                st.download_button(
                    label="XUẤT BÁO CÁO EXCEL ĐÃ LỌC (.XLSX)",
                    data=buffer.getvalue(),
                    file_name=f"Bao_Cao_{selected_report_role}_{now_vn.strftime('%Y%m%d_%H%M')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

        elif view_mode == "Báo cáo Thống kê Thi đua / Đèn Rèn luyện (Theo Tháng)":
            selected_report_role = st.selectbox("Chọn đối tượng:", ["Sinh viên", "Giảng viên", "Viên chức"], key="stat_role_select")
            node_map_report = {"Giảng viên": "LichSu_GV", "Viên chức": "LichSu_VC", "Sinh viên": "LichSu_SV"}
            history_df = read_from_firebase(node_map_report[selected_report_role])
            
            if history_df.empty:
                st.info("Chưa có dữ liệu điểm danh trên Firebase.")
            else:
                history_df["THỜI GIAN DT"] = pd.to_datetime(history_df["Thời Gian"], errors='coerce')
                history_df["THÁNG_NĂM"] = history_df["THỜI GIAN DT"].dt.strftime("%m/%Y")
                available_months = sorted(history_df["THÁNG_NĂM"].dropna().unique(), reverse=True)
                selected_month = st.selectbox("Chọn Tháng/Năm xem báo cáo thi đua:", available_months if available_months else [now_vn.strftime("%m/%Y")])
                
                df_month = history_df[history_df["THÁNG_NĂM"] == selected_month].copy()
                if df_month.empty:
                    st.info(f"Không có dữ liệu điểm danh trong tháng {selected_month}.")
                else:
                    if "Số Phút Trễ" not in df_month.columns: df_month["Số Phút Trễ"] = 0
                    if "Số Phút Về Sớm" not in df_month.columns: df_month["Số Phút Về Sớm"] = 0
                    df_month["Số Phút Trễ"] = pd.to_numeric(df_month["Số Phút Trễ"], errors='coerce').fillna(0)
                    df_month["Số Phút Về Sớm"] = pd.to_numeric(df_month["Số Phút Về Sớm"], errors='coerce').fillna(0)

                    summary_list = []
                    grouped = df_month.groupby("Mã Số")
                    for ms, group in grouped:
                        name = group["Họ Và Tên"].iloc[0] if "Họ Và Tên" in group.columns else ""
                        unit = group["Đơn Vị"].iloc[0] if "Đơn Vị" in group.columns else ""
                        sub_class = group["Bộ Môn - Lớp"].iloc[0] if "Bộ Môn - Lớp" in group.columns else (group["Bộ Môn / Lớp"].iloc[0] if "Bộ Môn / Lớp" in group.columns else "")
                        
                        summary_list.append({
                            "Mã Số": ms,
                            "Họ Và Tên": name,
                            "Đơn Vị": unit,
                            "Bộ Môn - Lớp": shorten_unit_name(sub_class),
                            "Tháng": selected_month,
                            "Tổng Lượt": len(group),
                            "Đúng Giờ": len(group[group["Trạng Thái"] == "Đúng giờ"]),
                            "Đi Trễ": len(group[group["Trạng Thái"].str.contains("trễ|Trễ", na=False)]),
                            "Tổng Phút Trễ": int(group["Số Phút Trễ"].sum()),
                            "Về Sớm": len(group[group["Trạng Thái"].str.contains("Về sớm", na=False)]),
                            "Tổng Phút Về Sớm": int(group["Số Phút Về Sớm"].sum())
                        })
                    
                    sum_df = pd.DataFrame(summary_list)
                    st.markdown(f"### 📊 BẢNG THỐNG KÊ THI ĐUA - THÁNG {selected_month}")
                    st.dataframe(sum_df, use_container_width=True)

        else:
            mc_df = read_from_firebase("MinhChung_NghiPhep")
            if mc_df.empty:
                st.info("Chưa có đơn xin nghỉ phép / minh chứng nào được gửi.")
            else:
                st.metric("Tổng số đơn đã gửi", len(mc_df))
                st.dataframe(mc_df, use_container_width=True)
                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    mc_df.to_excel(writer, sheet_name='MinhChung', index=False)
                st.download_button(label="XUẤT BÁO CÁO MINH CHỨNG (.XLSX)", data=buffer.getvalue(), file_name=f"Bao_Cao_Minh_Chung_{now_vn.strftime('%Y%m%d_%H%M')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
# ----------------- TAB 5: CREATE QR CODE -----------------
with tabs[4]:
    st.subheader("📲 CREATE QR CODE")
    
    col_qr1, col_qr2 = st.columns([3, 2])
    
    with col_qr1:
        qr_url_input = st.text_input(
            "Nhập địa chỉ URL của tài liệu / thư mục cần tạo:", 
            placeholder="https://...",
            key="qr_url_input"
        ).strip()
        
        btn_create_qr = st.button("Create", key="btn_create_qr", use_container_width=True)

    with col_qr2:
        if btn_create_qr:
            if qr_url_input.startswith("http://") or qr_url_input.startswith("https://"):
                st.session_state["generated_qr_bytes"] = generate_qr_image(qr_url_input)
            else:
                st.session_state["generated_qr_bytes"] = None
                st.error("Vui lòng nhập đường dẫn URL hợp lệ (bắt đầu bằng http:// hoặc https://)")

        if st.session_state.get("generated_qr_bytes"):
            st.image(st.session_state["generated_qr_bytes"], width=250)
            st.download_button(
                label="Tải về (Download QR)",
                data=st.session_state["generated_qr_bytes"],
                file_name="QR_Code.png",
                mime="image/png",
                use_container_width=True
            )

# ----------------- HÀM HỖ TRỢ ONEDRIVE & ĐÓNG DẤU BẢN QUYỀN PDF -----------------
def _find_secret_value(possible_keys):
    possible_lower = [k.lower() for k in possible_keys]
    # 1. Tìm ở cấp ngoài cùng của Secrets
    for k, v in st.secrets.items():
        if k.lower() in possible_lower and isinstance(v, str) and v.strip():
            return v.strip()
    # 2. Tìm bên trong các nhóm [azure], [onedrive], [microsoft], [msal]...
    for section_name, section_val in st.secrets.items():
        if hasattr(section_val, "items"):
            for k, v in section_val.items():
                if k.lower() in possible_lower and isinstance(v, str) and v.strip():
                    return v.strip()
    return ""

def _get_graph_token_tab6():
    for fn_name in ["get_azure_token", "get_access_token", "get_onedrive_token", "get_token"]:
        if fn_name in globals() and callable(globals()[fn_name]):
            return globals()[fn_name]()

    client_id = _find_secret_value(["CLIENT_ID", "AZURE_CLIENT_ID", "APP_ID"])
    client_secret = _find_secret_value(["CLIENT_SECRET", "AZURE_CLIENT_SECRET", "SECRET_VALUE"])
    tenant_id = _find_secret_value(["TENANT_ID", "AZURE_TENANT_ID"])

    app_msal = msal.ConfidentialClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant_id}",
        client_credential=client_secret,
    )
    result = app_msal.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        raise RuntimeError(f"Lỗi lấy token Microsoft: {result.get('error_description', result)}")
    return result["access_token"]

def _get_onedrive_base_url():
    # 1. Tìm trực tiếp trong các biến đã khai báo sẵn ở phần đầu file app.py
    for var_name, val in globals().items():
        if isinstance(val, str):
            if "graph.microsoft.com/v1.0/users/" in val:
                return val.split("/drive")[0] + "/drive"
            if "@" in val and any(k in var_name.lower() for k in ["user", "email", "onedrive", "owner", "target"]):
                if "sender" not in var_name.lower():
                    return f"https://graph.microsoft.com/v1.0/users/{val.strip()}/drive"

    # 2. Tìm trong toàn bộ các mục của Secrets (bỏ qua mục [admin] và SENDER_EMAIL)
    user_email = _find_secret_value([
        "ONEDRIVE_USER_EMAIL", "USER_EMAIL", "TARGET_USER_EMAIL",
        "ONEDRIVE_EMAIL", "MS_USER_EMAIL", "OWNER_EMAIL", "UPN", "USER_ID"
    ])
    if not user_email:
        for sec_name, sec_val in st.secrets.items():
            if sec_name.lower() == "admin":
                continue
            if isinstance(sec_val, str) and "@" in sec_val and "sender" not in sec_name.lower():
                user_email = sec_val.strip()
                break
            if hasattr(sec_val, "items"):
                for k, v in sec_val.items():
                    if isinstance(v, str) and "@" in v and "sender" not in k.lower():
                        user_email = v.strip()
                        break
            if user_email:
                break

    if user_email:
        return f"https://graph.microsoft.com/v1.0/users/{user_email}/drive"
    raise RuntimeError("Không tìm thấy email tài khoản OneDrive trong app.py hoặc Secrets.")

@st.cache_data(ttl=300, show_spinner=False)
def list_onedrive_pdfs(folder_path="OGSM/TAILIEU_BAN"):
    try:
        token = _get_graph_token_tab6()
        headers = {"Authorization": f"Bearer {token}"}
        base_url = _get_onedrive_base_url()
        url = f"{base_url}/root:/{folder_path}:/children"

        res = requests.get(url, headers=headers, timeout=15)
        if res.status_code != 200:
            st.warning(f"Không đọc được thư mục `{folder_path}` (Mã {res.status_code}): {res.text[:250]}")
            return []

        items = res.json().get("value", [])
        pdf_files = []
        for item in items:
            name = item.get("name", "")
            if name.lower().endswith(".pdf") and "file" in item:
                pdf_files.append({
                    "name": name,
                    "id": item.get("id"),
                    "download_url": item.get("@microsoft.graph.downloadUrl", "")
                })
        return pdf_files
    except Exception as e:
        st.error(f"Lỗi kết nối OneDrive: {e}")
        return []

def download_onedrive_pdf_bytes(file_info):
    if file_info.get("download_url"):
        res = requests.get(file_info["download_url"], timeout=30)
        if res.status_code == 200:
            return res.content

    token = _get_graph_token_tab6()
    headers = {"Authorization": f"Bearer {token}"}
    base_url = _get_onedrive_base_url()
    url = f"{base_url}/items/{file_info['id']}/content"

    res = requests.get(url, headers=headers, timeout=30)
    res.raise_for_status()
    return res.content

def register_vietnamese_font():
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf"
    ]
    for path in font_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("CustomVNFont", path))
                return "CustomVNFont"
            except Exception:
                pass
    return "Helvetica"

def create_watermark_page(width, height, watermark_text):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))
    font_name = register_vietnamese_font()

    # Chỉ in dòng bản quyền ở chân trang
    c.saveState()
    c.setFont(font_name, 9)
    c.setFillColor(Color(0.3, 0.3, 0.3, alpha=0.7))
    c.drawCentredString(width / 2, 18, watermark_text)
    c.restoreState()

    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]

def generate_random_6char_password():
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(6))

def _remove_vn_accents(text):
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )

def protect_pdf_for_buyer(pdf_bytes, buyer_info, user_password):
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter()
    clean_buyer_info = _remove_vn_accents(buyer_info)
    watermark_text = f"Licensed exclusively to: {clean_buyer_info}"

    for page in reader.pages:
        w = float(page.mediabox.width)
        h = float(page.mediabox.height)
        wm_page = create_watermark_page(w, h, watermark_text)
        added_page = writer.add_page(page)
        added_page.merge_page(wm_page)

    owner_pwd = secrets.token_hex(16)
    writer.encrypt(
        user_password=user_password,
        owner_password=owner_pwd,
        permissions_flag=0
    )

    out_buf = io.BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()

def send_pdf_via_email(to_email, buyer_name, doc_title, pdf_bytes, pdf_filename, password):
    sender_email = _find_secret_value(["SENDER_EMAIL"])
    sender_app_pwd = _find_secret_value(["SENDER_APP_PASSWORD"])
    if not sender_email or not sender_app_pwd:
        return False, "Chưa cấu hình SENDER_EMAIL và SENDER_APP_PASSWORD trong Secrets."

    msg = EmailMessage()
    msg["Subject"] = f"[Tài liệu bản quyền] {doc_title}"
    msg["From"] = sender_email
    msg["To"] = to_email

    body = (
        f"Chào {buyer_name},\n\n"
        f"Cảm ơn bạn đã đăng ký tài liệu: {doc_title}.\n"
        f"Hệ thống gửi kèm bản PDF đã kích hoạt bản quyền cá nhân của bạn trong email này.\n\n"
        f"- Mật khẩu mở file PDF: {password}\n"
        f"- Lưu ý: Tài liệu được gắn thông tin bản quyền cá nhân trên từng trang, vui lòng không chia sẻ công khai.\n\n"
        f"Trân trọng!"
    )
    msg.set_content(body)
    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=pdf_filename)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender_email, sender_app_pwd)
            smtp.send_message(msg)
        return True, "Đã gửi email thành công!"
    except Exception as e:
        return False, f"Lỗi gửi email: {e}"

def _parse_buyer_text(raw_text):
    if not raw_text or not raw_text.strip():
        return "", "", ""

    text = raw_text.strip()

    # 1. Lấy khóa Gemini API từ Secrets
    gemini_key = (
        st.secrets.get("gemini", {}).get("api_key")
        or st.secrets.get("gemini", {}).get("GEMINI_API_KEY")
        or st.secrets.get("GEMINI_API_KEY")
        or st.secrets.get("GOOGLE_API_KEY")
    )

    if gemini_key:
        prompt = (
            "Trích xuất thông tin người nhận tài liệu từ tin nhắn sau và CHỈ trả về JSON đúng 3 khóa "
            '{"name": "", "phone": "", "email": ""}.\n'
            "Quy tắc:\n"
            "- name: Họ và tên đầy đủ của người nhận (viết hoa chữ cái đầu mỗi từ, bỏ danh xưng BS/ThS/TS/anh/chị/em, bỏ toàn bộ lời chào, câu đùa hay địa chỉ). Nếu không có tên, để rỗng.\n"
            "- phone: Số điện thoại Việt Nam chuẩn dạng 0xxxxxxxxx (bỏ dấu chấm/cách/gạch ngang, đổi +84 thành 0).\n"
            "- email: Địa chỉ email hợp lệ (nếu có).\n\n"
            f"Tin nhắn khách hàng:\n{text}"
        )

        # Tự động chọn endpoint phù hợp với loại khóa (Vertex Express AQ.* hoặc AI Studio AIza*)
        if str(gemini_key).startswith("AQ."):
            urls = [
                f"https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash-lite:generateContent?key={gemini_key}",
                f"https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash:generateContent?key={gemini_key}",
            ]
        else:
            urls = [
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={gemini_key}",
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={gemini_key}",
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}",
            ]

        for url in urls:
            try:
                res = requests.post(
                    url,
                    json={
                        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"}
                    },
                    timeout=10,
                )
                if res.status_code == 200:
                    import json
                    data = json.loads(res.json()["candidates"][0]["content"]["parts"][0]["text"])
                    ai_name = str(data.get("name", "")).strip()
                    ai_phone = re.sub(r"\D", "", str(data.get("phone", "")))
                    if ai_phone.startswith("84") and len(ai_phone) >= 11:
                        ai_phone = "0" + ai_phone[2:]
                    ai_email = str(data.get("email", "")).strip()
                    return ai_name, ai_phone, ai_email
            except Exception:
                continue

    # 2. Dự phòng tối giản khi lỗi mạng/API (chỉ lấy SĐT và Email, tuyệt đối không đoán mò tên)
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    email = email_match.group(0).strip() if email_match else ""

    phone_match = re.search(r"(?:\+?84|0)(?:[\s.\-]*\d){8,10}\b", text)
    phone = ""
    if phone_match:
        digits = re.sub(r"\D", "", phone_match.group(0))
        if digits.startswith("84") and len(digits) >= 11:
            digits = "0" + digits[2:]
        phone = digits

    return "", phone, email

    # 3. Tầng 2: Chỉ gọi Gemini Flash-Lite khi câu văn nói mơ hồ / không tách chắc chắn được tên
    gemini_key = (
        st.secrets.get("GEMINI_API_KEY")
        or st.secrets.get("GOOGLE_API_KEY")
        or st.secrets.get("gemini", {}).get("GEMINI_API_KEY")
    )
    if gemini_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={gemini_key}"
            prompt = (
                "Trích xuất thông tin người nhận tài liệu từ tin nhắn sau và CHỈ trả về JSON đúng 3 khóa "
                '{"name": "", "phone": "", "email": ""}. '
                "Bỏ qua mọi lời chào, khen ngợi, câu đùa; viết hoa chữ cái đầu họ tên người Việt; "
                "chuẩn hóa SĐT dạng 0xxxxxxxxx.\n\n"
                f"Tin nhắn: {text}"
            )
            res = requests.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"}
                },
                timeout=8,
            )
            if res.status_code == 200:
                import json
                data = json.loads(res.json()["candidates"][0]["content"]["parts"][0]["text"])
                ai_name = str(data.get("name", "")).strip()
                ai_phone = re.sub(r"\D", "", str(data.get("phone", "")))
                if ai_phone.startswith("84") and len(ai_phone) >= 11:
                    ai_phone = "0" + ai_phone[2:]
                ai_email = str(data.get("email", "")).strip()
                return ai_name or name, ai_phone or phone, ai_email or email
        except Exception:
            pass

    return name, phone, email
# ----------------- TAB 6: CẤP BẢN QUYỀN & XUẤT FILE PDF -----------------
def _get_vn_now():
    return datetime.now(timezone(timedelta(hours=7)))

def _get_folder_id_tab6(folder_path="OGSM"):
    token = _get_graph_token_tab6()
    headers = {"Authorization": f"Bearer {token}"}
    base_url = _get_onedrive_base_url()
    res = requests.get(f"{base_url}/root:/{folder_path}", headers=headers, timeout=15)
    res.raise_for_status()
    return res.json()["id"], token, base_url

def append_license_log_onedrive(doc_title, buyer_name, buyer_phone, buyer_email, action_type, folder_path="OGSM"):
    log_filename = "log_cap_ban_quyen.csv"
    folder_id, token, base_url = _get_folder_id_tab6(folder_path)
    headers = {"Authorization": f"Bearer {token}"}
    file_url = f"{base_url}/items/{folder_id}:/{log_filename}:/content"

    existing_text = ""
    res_get = requests.get(file_url, headers=headers, timeout=15)
    if res_get.status_code == 200:
        existing_text = res_get.content.decode("utf-8-sig")

    now_vn = _get_vn_now()
    out_buf = io.StringIO()
    writer = csv.writer(out_buf)
    if not existing_text.strip():
        writer.writerow(["Thoi_gian", "Thang", "Tieu_de", "Ho_ten", "SDT", "Email", "Hinh_thuc"])

    writer.writerow([
        now_vn.strftime("%Y-%m-%d %H:%M:%S"),
        now_vn.strftime("%Y-%m"),
        doc_title,
        buyer_name,
        buyer_phone,
        buyer_email,
        action_type
    ])

    new_content = (existing_text.rstrip("\r\n") + "\n" + out_buf.getvalue().strip("\r\n") + "\n").lstrip("\n")
    put_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "text/csv; charset=utf-8"
    }
    res_put = requests.put(file_url, headers=put_headers, data=new_content.encode("utf-8-sig"), timeout=15)
    res_put.raise_for_status()

@st.cache_data(ttl=120, show_spinner=False)
def read_license_logs_onedrive(folder_path="OGSM"):
    try:
        log_filename = "log_cap_ban_quyen.csv"
        folder_id, token, base_url = _get_folder_id_tab6(folder_path)
        headers = {"Authorization": f"Bearer {token}"}
        file_url = f"{base_url}/items/{folder_id}:/{log_filename}:/content"

        res = requests.get(file_url, headers=headers, timeout=15)
        if res.status_code != 200:
            return []

        text = res.content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return list(reader)
    except Exception:
        return []

def _parse_buyer_text(raw_text):
    if not raw_text or not raw_text.strip():
        return "", "", ""

    text = raw_text.strip()

    # 1. Trích xuất Email
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    email = email_match.group(0).strip() if email_match else ""
    if email:
        text = text.replace(email, " , ")

    # 2. Trích xuất Số điện thoại Việt Nam
    phone_matches = list(re.finditer(r"(?:\+?84|0)(?:[\s.\-]*\d){8,10}\b", text))
    phone = ""
    if phone_matches:
        chosen_match = phone_matches[0]
        for m in phone_matches:
            d = re.sub(r"\D", "", m.group(0))
            if d.startswith("84") and len(d) >= 11:
                d = "0" + d[2:]
            if len(d) == 10 and d[:2] in ("03", "05", "07", "08", "09"):
                chosen_match = m
                break

        raw_phone = chosen_match.group(0)
        digits = re.sub(r"\D", "", raw_phone)
        if digits.startswith("84") and len(digits) >= 11:
            digits = "0" + digits[2:]
        phone = digits

        for m in reversed(phone_matches):
            text = text[:m.start()] + " , " + text[m.end():]

    # 3. Trích xuất Họ tên
    name = ""
    # Ưu tiên 1: Có nhãn rõ ràng (Họ tên:, Tên:, Người nhận:...)
    labeled_match = re.search(
        r"(?im)^[\s\-•*+]*(?:họ\s*(?:và\s*)?tên|tên\s*(?:khách(?:\s*hàng)?|người\s*nhận|đầy\s*đủ)?|người\s*nhận)\s*[:\-–]\s*([^\n\r,;|]+)",
        text,
    )
    if labeled_match:
        cand = labeled_match.group(1).strip(" :;-–|/.\t\r\n")
        if not re.search(r"\d", cand) and len(cand) >= 2:
            name = re.sub(r"\s+", " ", cand)

    # Ưu tiên 2: Mẫu câu tự giới thiệu trong văn nói ("em là ...", "mình tên là ...", "tôi là ...")
    if not name:
        intro_match = re.search(
            r"(?i)\b(?:em|mình|tôi|anh|chị|tên(?:\s+của)?\s+(?:em|mình|tôi|anh|chị))\s+(?:tên\s+là|tên|là)\s+([a-zA-ZÀ-ỹ]+(?:\s+[a-zA-ZÀ-ỹ]+){1,4})(?=\s*(?:[,.;|\n\r\-]|$))",
            text,
        )
        if intro_match:
            cand = intro_match.group(1).strip()
            cand = re.split(r"(?i)\b(?:sđt|sdt|đt|số|email|gmail|zalo|địa\s*chỉ)\b", cand)[0].strip()
            words = cand.split()
            if 2 <= len(words) <= 5 and not re.search(r"\d", cand):
                cap_words = sum(1 for w in words if w[0].isupper())
                formatted = cand.title() if cap_words == 0 else cand
                name = re.sub(r"\s+", " ", formatted).strip()

    # Ưu tiên 3: Tách cụm và chấm điểm
    if not name:
        cleaned = re.sub(
            r"(?i)\b(cho\s+(?:em|mình|tôi|anh|chị)\s+(?:mua|đăng\s*ký|xin|nhận)\s*(?:sách|tài\s*liệu|ebook|file)?|thông\s*tin(?:\s*của\s*(?:em|mình|tôi|anh|chị))?\s*(?:là|gồm)?|em\s*gửi(?:\s*thông\s*tin)?|dạ|ạ|xin\s*chào|chào\s*(?:thầy|cô|anh|chị|ad|shop)|họ\s*(?:và\s*)?tên|tên|số\s*điện\s*thoại|điện\s*thoại|sđt|sdt|đt|phone|tel|e-?mail|gmail|địa\s*chỉ|address|zalo)\b\s*[:\-–]?",
            " , ",
            text,
        )
        cleaned = re.sub(r"(?m)^[\s\-•*+]+", "", cleaned)
        candidates = [seg.strip(" :;-–|/.\t\r\n") for seg in re.split(r"[\n\r,;|/]+|\s+-\s+", cleaned)]

        addr_pattern = re.compile(
            r"(?i)^(?:số|ngõ|ngách|hẻm|đường|phố|phường|p\.|xã|thị\s*trấn|tt\.|quận|q\.|huyện|thị\s*xã|tx\.|thành\s*phố|tp\.?|tỉnh|khu\s*phố|kp\.|ấp|thôn|tổ|bệnh\s*viện|bv|trường|đại\s*học|đh|khoa)\b"
        )
        prefix_pattern = re.compile(
            r"(?i)^(?:(?:em|anh|chị|mình|tôi)\s+là\s+|(?:em|anh|chị|mình|tôi|bạn|bs\.?|ths\.?|ts\.?|pgs\.?|gs\.?|ds\.?|đd\.?|cn\.?)\s+)"
        )

        best_score = -999
        for raw_seg in candidates:
            seg = prefix_pattern.sub("", raw_seg).strip(" :;-–|/.\t\r\n")
            if len(seg) < 2 or re.search(r"\d", seg) or not re.search(r"[a-zA-ZÀ-ỹ]", seg):
                continue
            if addr_pattern.search(seg):
                continue

            words = seg.split()
            if not (2 <= len(words) <= 6):
                continue

            score = 0
            cap_words = sum(1 for w in words if w[0].isupper())
            if cap_words == len(words):
                score += 10
            elif cap_words >= 2:
                score += 5
            elif cap_words == 0 and len(words) in (2, 3, 4):
                score += 3

            if 2 <= len(words) <= 4:
                score += 4

            if re.search(r"(?i)\b(của|là|em|anh|chị|mình|tôi|gửi|nhận|đăng\s*ký|mua|sách|tài\s*liệu|pdf|file|nhờ|giúp|với|nhé|nha)\b", seg):
                score -= 12

            if score > best_score:
                best_score = score
                formatted = seg.title() if cap_words == 0 else seg
                name = re.sub(r"\s+", " ", formatted).strip()

    return name, phone, email

with tabs[5]:
    if "tab6_unlocked" not in st.session_state:
        st.session_state["tab6_unlocked"] = False

    expected_admin_pwd = (
        st.secrets.get("admin", {}).get("ADMIN_PASSWORD")
        or st.secrets.get("ADMIN_PASSWORD")
    )

    if not st.session_state["tab6_unlocked"]:
        _, col_center, _ = st.columns([1.3, 2, 1.3])
        with col_center:
            st.subheader("🔐 CẤP BẢN QUYỀN & XUẤT FILE PDF")
            if not expected_admin_pwd:
                st.error("Chưa tìm thấy khóa ADMIN_PASSWORD trong mục Secrets của Streamlit Cloud.")
            else:
                with st.form("form_unlock_tab6"):
                    admin_pwd_input = st.text_input(
                        "Mật khẩu quản trị:",
                        type="password",
                        placeholder="Nhập mật khẩu rồi nhấn Enter..."
                    )
                    btn_unlock = st.form_submit_button("🔓 Mở khóa chức năng", type="primary", use_container_width=True)

                    if btn_unlock:
                        if admin_pwd_input == expected_admin_pwd:
                            st.session_state["tab6_unlocked"] = True
                            st.rerun()
                        else:
                            st.error("Mật khẩu quản trị không đúng!")
    else:
        _, col_main, _ = st.columns([0.8, 3.4, 0.8])
        with col_main:
            st.subheader("🔐 CẤP BẢN QUYỀN & XUẤT FILE PDF")

            with st.expander("ℹ️ Hướng dẫn quy trình & cơ chế bảo mật", expanded=False):
                st.markdown("""
                * **Nguồn tài liệu:** Đặt file `.pdf` gốc trong thư mục `OGSM/TAILIEU_BAN` trên OneDrive và bấm **Làm mới**.
                * **Cơ chế bảo vệ:** Tự động chèn dòng bản quyền cá nhân ở chân mỗi trang, khóa sao chép/chỉnh sửa và đặt mật khẩu mở file.
                * **Dán nhanh thông tin:** Dán nguyên tin nhắn của khách vào ô **Dán nhanh** để hệ thống tự tách Họ tên, SĐT và Email.
                """)

            col_top1, col_top2 = st.columns([4, 1])
            with col_top1:
                pdf_list = list_onedrive_pdfs("OGSM/TAILIEU_BAN")
                pdf_names = [f["name"] for f in pdf_list]
                selected_pdf_name = st.selectbox(
                    "1. Chọn tài liệu PDF gốc từ OneDrive (thư mục OGSM/TAILIEU_BAN):",
                    options=pdf_names if pdf_names else ["(Chưa tìm thấy file PDF trong thư mục OGSM/TAILIEU_BAN)"]
                )
            with col_top2:
                st.write("")
                st.write("")
                if st.button("🔄 Làm mới", use_container_width=True, help="Cập nhật lại danh sách file mới tải lên OneDrive"):
                    list_onedrive_pdfs.clear()
                    st.rerun()

            def _on_quick_paste_change():
                p_name, p_phone, p_email = _parse_buyer_text(st.session_state.get("tab6_quick_paste", ""))
                if p_name:
                    st.session_state["tab6_buyer_name"] = p_name
                if p_phone:
                    st.session_state["tab6_buyer_phone"] = p_phone
                if p_email:
                    st.session_state["tab6_buyer_email"] = p_email

            st.text_area(
                "⚡ Dán nhanh tin nhắn khách hàng (tự động tách Họ tên, SĐT, Email):",
                key="tab6_quick_paste",
                height=78,
                placeholder="Dán nguyên đoạn tin nhắn của khách vào đây rồi nhấn Ctrl+Enter hoặc chạm ra ngoài...",
                on_change=_on_quick_paste_change,
            )

            col_b1, col_b2, col_b3 = st.columns(3)
            with col_b1:
                buyer_name = st.text_input("2. Họ tên người nhận:", key="tab6_buyer_name", placeholder="Nguyễn Văn A").strip()
            with col_b2:
                buyer_phone = st.text_input("3. Số điện thoại:", key="tab6_buyer_phone", placeholder="0901234567").strip()
            with col_b3:
                buyer_email = st.text_input("4. Email người nhận:", key="tab6_buyer_email", placeholder="nguoinhan@gmail.com").strip()

            pwd_mode = st.radio(
                "5. Mật khẩu mở file PDF:",
                ["Dùng chính Số điện thoại người nhận (Khuyên dùng)", "Tạo ngẫu nhiên 6 ký tự"],
                horizontal=True
            )

            col_btn1, col_btn2 = st.columns(2)
            with col_btn1:
                btn_generate_only = st.button("⚙️ TẠO FILE PDF ĐỂ TẢI VỀ", use_container_width=True)
            with col_btn2:
                btn_generate_and_email = st.button("📧 TẠO & GỬI THẲNG QUA EMAIL", type="primary", use_container_width=True)

            if btn_generate_only or btn_generate_and_email:
                if not pdf_names or selected_pdf_name not in pdf_names:
                    st.error("Chưa có file PDF hợp lệ trong thư mục OneDrive!")
                elif not buyer_name or not buyer_phone:
                    st.error("Vui lòng nhập ít nhất Họ tên và Số điện thoại người nhận!")
                elif btn_generate_and_email and not buyer_email:
                    st.error("Vui lòng nhập Email người nhận để hệ thống gửi mail!")
                else:
                    with st.spinner("Đang tải file từ OneDrive, đóng dấu bản quyền và mã hóa..."):
                        file_info = next(f for f in pdf_list if f["name"] == selected_pdf_name)
                        raw_bytes = download_onedrive_pdf_bytes(file_info)

                        contact_str = f"{buyer_phone} - {buyer_email}" if buyer_email else buyer_phone
                        buyer_label = f"{buyer_name} ({contact_str})"
                        chosen_pwd = buyer_phone if "Số điện thoại" in pwd_mode else generate_random_6char_password()

                        protected_bytes = protect_pdf_for_buyer(raw_bytes, buyer_label, chosen_pwd)
                        out_filename = f"BanQuyen_{selected_pdf_name}"

                        st.session_state["ready_pdf_bytes"] = protected_bytes
                        st.session_state["ready_pdf_name"] = out_filename
                        st.session_state["ready_pdf_buyer"] = buyer_label

                        action_label = "Gửi Email" if btn_generate_and_email else "Tải về"
                        try:
                            append_license_log_onedrive(
                                selected_pdf_name, buyer_name, buyer_phone, buyer_email, action_label, folder_path="OGSM"
                            )
                            read_license_logs_onedrive.clear()
                        except Exception as log_err:
                            st.warning(f"Đã xuất PDF nhưng chưa ghi được nhật ký thống kê: {log_err}")

                        if btn_generate_and_email:
                            ok, msg = send_pdf_via_email(
                                buyer_email, buyer_name, selected_pdf_name, protected_bytes, out_filename, chosen_pwd
                            )
                            if ok:
                                st.success(msg)
                            else:
                                st.warning(f"Đã tạo xong file PDF nhưng chưa gửi được email: {msg}")

            if st.session_state.get("ready_pdf_bytes"):
                st.markdown("---")
                st.success(f"Đã đóng dấu bản quyền cho: **{st.session_state['ready_pdf_buyer']}**")
                st.download_button(
                    label="⬇️ TẢI FILE PDF ĐÃ ĐÓNG DẤU",
                    data=st.session_state["ready_pdf_bytes"],
                    file_name=st.session_state["ready_pdf_name"],
                    mime="application/pdf",
                    use_container_width=True
                )

            st.markdown("---")
            with st.expander("📊 Thống kê số lượng bản quyền đã xuất theo tháng & tiêu đề", expanded=False):
                col_stat_btn, _ = st.columns([1.2, 3.8])
                with col_stat_btn:
                    if st.button("🔄 Cập nhật số liệu", key="btn_refresh_log_tab6", use_container_width=True):
                        read_license_logs_onedrive.clear()
                        st.rerun()

                logs = read_license_logs_onedrive("OGSM")
                if not logs:
                    st.info("Chưa có dữ liệu thống kê (hệ thống sẽ tự động ghi lại từ lần xuất file tiếp theo).")
                else:
                    all_titles = sorted(list({row.get("Tieu_de", "") for row in logs if row.get("Tieu_de")}))
                    filter_title = st.selectbox(
                        "Lọc theo tiêu đề tài liệu:",
                        options=["Tất cả tiêu đề"] + all_titles,
                        key="filter_stat_title_tab6"
                    )

                    filtered_logs = logs if filter_title == "Tất cả tiêu đề" else [
                        r for r in logs if r.get("Tieu_de") == filter_title
                    ]

                    summary_counts = {}
                    for r in filtered_logs:
                        key = (r.get("Thang", "N/A"), r.get("Tieu_de", "N/A"))
                        summary_counts[key] = summary_counts.get(key, 0) + 1

                    summary_rows = [
                        {"Tháng": k[0], "Tiêu đề tài liệu": k[1], "Số bản đã xuất": v}
                        for k, v in sorted(summary_counts.items(), key=lambda x: (x[0][0], x[0][1]), reverse=True)
                    ]

                    st.metric("Tổng số bản đã xuất (theo bộ lọc)", len(filtered_logs))
                    st.dataframe(summary_rows, use_container_width=True, hide_index=True)

                    with st.expander("Xem chi tiết từng lượt cấp bản quyền"):
                        st.dataframe(list(reversed(filtered_logs)), use_container_width=True, hide_index=True)
