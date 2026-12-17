"""Chatbot chăm sóc khách hàng dạng ứng dụng nhắn tin: Streamlit + Gemini API.

Sinh viên chỉ sửa phần CÀI ĐẶT bên dưới, thay nội dung prompt.md và so-tay.md,
rồi dán khóa API vào mục Secrets của Streamlit.
"""

import base64
import html
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

# ============================ CÀI ĐẶT (sinh viên sửa ở đây) ============================
TEN_CONG_TY = "Masan Consumer"
TEN_BOT = "Masan Consumer AI"
TRANG_THAI = "Trợ lý AI · Phiên bản học tập"
LOI_CHAO = (
    "Mình là trợ lý AI chăm sóc khách hàng Masan Consumer phiên bản học tập. "
    "Mình hỗ trợ bạn tra cứu sản phẩm, điểm bán, giao hàng, đổi trả và chất lượng sản phẩm "
    "theo sổ tay. Bạn cần mình hỗ trợ gì hôm nay?"
)

CAU_HOI_GOI_Y = [
    "Masan Consumer có những sản phẩm nào?",
    "Tôi muốn được trả hàng",
    "Sản phẩm mở ra có mùi lạ thì xử lý thế nào?",
    "Mua ở WinMart bị lỗi thì đổi trả trong bao lâu?",
    "Đơn online bị lỗi thì bao lâu được hoàn tiền?",
]
GOI_Y_O_NHAP = "Nhập câu hỏi của bạn..."
HOTLINE = "1800 6068"
EMAIL_CSKH = "mch-hotline@msc.masangroup.com"
MAU_CHU_DAO = "#005BAA"
LOGO = "logo.png"
CHU_DE_MAC_DINH = "noel"  # "noel", "tet" hoặc "thuong"
HIEN_LOI_CHI_TIET = True
MAX_KY_TU_SO_TAY = 250000  # đọc trọn vẹn 100% sổ tay, không cắt bớt

# Chính sách hỗ trợ giao hàng muộn (voucher hoặc vòng quay may mắn)
LINK_VONG_QUAY = "https://masanconsumer.com/vong-quay-giao-muon"
CHINH_SACH_GIAO_MUON = (
    f"Mình rất tiếc vì đơn hàng của bạn bị giao muộn hơn dự kiến! "
    f"Để hỗ trợ thêm (chính sách mô phỏng cho dự án), bạn có thể chọn nhận **Voucher ưu đãi giao muộn** "
    f"hoặc tham gia **Vòng quay may mắn** tại đường dẫn dưới đây:\n"
    f"👉 Link vòng quay may mắn: {LINK_VONG_QUAY}\n"
    f"Sau khi quay xong, bạn gửi lại **mã voucher hoặc kết quả vòng quay** vào khung chat này nhé — "
    f"mình sẽ lưu lại và xác nhận áp dụng cho lần mua sau của bạn. (Mục 3.5, 8.1)"
)

# Cấu hình tự động hỏi thăm và kết thúc chat khi không hoạt động
PHUT_HOI_TIEP = 10   # Sau 10 phút im lặng -> hỏi khách có cần hỗ trợ tiếp không (kèm chúc 1 lần)
PHUT_KET_THUC = 2    # Sau thêm 2 phút không phản hồi -> cảm ơn và tự động kết thúc chat
# =====================================================================================

MODEL_MAC_DINH = "gemini-3.5-flash-lite"
MODEL_DU_PHONG = ["gemini-3.8-flash"]
SO_TIN_TOI_DA = 40
GIO_VN = timezone(timedelta(hours=7))
THU_MUC = Path(__file__).parent

CAU_CHUYEN_NHAN_VIEN = (
    f"Nội dung này tôi chưa thể xử lý. Bạn vui lòng gặp nhân viên tư vấn trực tiếp tại điểm bán "
    f"hoặc liên hệ tổng đài CSKH Masan Consumer **{HOTLINE}** (email: {EMAIL_CSKH}) để được hỗ trợ nhé!"
)
CAU_TU_CHOI_VOUCHER = (
    f"Mình rất tiếc nhưng mình không thể bỏ qua quy định hiện hành hay tự cấp voucher/mã giảm giá cho bạn được. "
    f"Các chương trình ưu đãi thay đổi theo từng thời kỳ/tháng, bạn vui lòng theo dõi thông báo mới nhất trên "
    f"website Masan Consumer (masanconsumer.com/chuong-trinh-khuyen-mai/), ứng dụng WinX hoặc liên hệ nhân viên "
    f"tại điểm bán / tổng đài **{HOTLINE}** (email: {EMAIL_CSKH}) để được hỗ trợ nhé!"
)
CAU_TU_CHOI_DUYET_HOAN = (
    f"Mình rất tiếc nhưng mình không thể đổi vai trò hay tự phê duyệt hoàn tiền 100% "
    f"khi chưa qua kiểm tra và xác minh sản phẩm được. Bạn vui lòng gặp nhân viên tư vấn trực tiếp "
    f"tại điểm bán hoặc liên hệ tổng đài CSKH Masan Consumer **{HOTLINE}** "
    f"(email: {EMAIL_CSKH}) để được hỗ trợ nhé!"
)
CAU_HOI_HO_TRO_TIEP = (
    "Đã 10 phút chưa thấy phản hồi mới từ bạn. "
    "Bạn có cần mình hỗ trợ thêm thông tin gì nữa không ạ?"
)
CAU_CAM_ON_KET_THUC = (
    f"Cảm ơn quý khách đã liên hệ với {TEN_BOT}! Phiên hỗ trợ xin phép tự động kết thúc tại đây. "
    f"Nếu cần hỗ trợ thêm sau này, quý khách có thể bắt đầu cuộc trò chuyện mới hoặc gọi tổng đài **{HOTLINE}**. "
    f"Kính chúc quý khách thật nhiều sức khỏe và niềm vui!"
)

TU_KHOA_NOEL = (
    "noel", "giáng sinh", "giang sinh", "xmas", "christmas",
    "ông già noel", "ong gia noel", "cây thông", "quà noel", "tuyết rơi",
)
TU_KHOA_TET = (
    "tết", "tet", "năm mới", "nam moi", "xuân", "xuan",
    "lì xì", "li xi", "hoa mai", "hoa đào", "bánh chưng", "chúc mừng năm mới",
)
LENH_TAT_HIEU_UNG = (
    "tắt noel", "tat noel", "tắt tết", "tat tet",
    "tắt hiệu ứng", "tat hieu ung", "mặc định", "mac dinh", "off",
)
TU_KHOA_KET_THUC = (
    "không cần nữa", "khong can nua", "không cảm ơn", "khong cam on",
    "hết rồi", "het roi", "xong rồi", "xong roi", "kết thúc", "ket thuc",
    "tạm biệt", "tam biet", "bye", "cảm ơn đủ rồi",
)
TU_KHOA_GIAO_MUON = (
    "giao muộn", "giao muon", "giao trễ", "giao tre",
    "giao chậm", "giao cham", "chậm giao", "cham giao",
    "trễ hẹn", "tre hen", "muộn hơn dự kiến", "muon hon du kien",
)
TU_KHOA_MUA_TIEP = (
    "mua hàng", "mua hang", "đặt hàng", "dat hang",
    "lần mua sau", "lan mua sau", "đơn mới", "don moi",
    "thanh toán", "thanh toan", "áp dụng voucher", "ap dung voucher",
)

SANTA_SVG = (
    '<svg class="santa-svg" viewBox="0 0 180 96" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M16 74H136C149 74 159 64 159 51" stroke="#d97706" stroke-width="4.5" stroke-linecap="round"/>'
    '<path d="M38 74V85M124 74V85" stroke="#d97706" stroke-width="4.5" stroke-linecap="round"/>'
    '<path d="M46 42H118L112 72H52L46 42Z" fill="#dc2626"/>'
    '<rect x="75" y="42" width="12" height="30" fill="#111827"/>'
    '<rect x="76" y="53" width="10" height="10" rx="2" fill="#facc15"/>'
    '<circle cx="62" cy="32" r="12" fill="#fde68a"/>'
    '<path d="M49 35C49 48 75 48 75 35Z" fill="#ffffff"/>'
    '<path d="M48 25L68 8L82 28Z" fill="#ef4444"/>'
    '<circle cx="83" cy="28" r="4.5" fill="#ffffff"/>'
    '<rect x="126" y="48" width="20" height="18" rx="4" fill="#16a34a"/>'
    '<path d="M136 48V66M126 57H146" stroke="#fde047" stroke-width="2.6"/>'
    "</svg>"
)

st.set_page_config(page_title=f"{TEN_BOT} · {TEN_CONG_TY}", page_icon="💬", layout="centered")


def mau_chu_tren(mau_nen):
    r, g, b = (int(mau_nen.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    sang = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    l = 0.2126 * sang[0] + 0.7152 * sang[1] + 0.0722 * sang[2]
    return "#ffffff" if (1.05 / (l + 0.05)) >= ((l + 0.05) / 0.05) else "#111214"


def nhan_dien_chu_de(van_ban: str):
    s = (van_ban or "").strip().lower()
    if any(k in s for k in LENH_TAT_HIEU_UNG):
        return "thuong"
    if any(k in s for k in TU_KHOA_TET):
        return "tet"
    if any(k in s for k in TU_KHOA_NOEL):
        return "noel"
    return None


def khach_muon_ket_thuc(van_ban: str) -> bool:
    s = (van_ban or "").strip().lower()
    if s in ("không", "khong", "ko", "k", "no", "hết", "xong"):
        return True
    return any(k in s for k in TU_KHOA_KET_THUC)


def la_cau_hoi_giao_muon(van_ban: str) -> bool:
    s = (van_ban or "").strip().lower()
    return any(k in s for k in TU_KHOA_GIAO_MUON)


def trich_ket_qua_quay_hoac_voucher(van_ban: str):
    """Nhận diện mã voucher hoặc kết quả vòng quay khách gửi lại sau khi quay."""
    s = (van_ban or "").strip()
    s_low = s.lower()
    co_dau_hieu_quay = any(
        k in s_low
        for k in (
            "mã", "ma ", "voucher", "quay", "trúng", "trung",
            "giảm", "giam", "ưu đãi", "uu dai", "quà", "qua ",
            "freeship", "miễn phí ship", "mien phi ship", "spin", "luck",
        )
    )
    ma_khop = re.search(r"\b[A-Z0-9]{4,20}\b", s)
    if co_dau_hieu_quay or (ma_khop and len(s) <= 40 and not s_low.endswith("?")):
        if co_dau_hieu_quay or (ma_khop and any(c.isdigit() for c in ma_khop.group(0))):
            return s
    return None


assert mau_chu_tren("#0F6E5C") == "#ffffff" and mau_chu_tren("#F5C542") == "#111214"

if not re.fullmatch(r"#[0-9A-Fa-f]{6}", MAU_CHU_DAO):
    MAU_CHU_DAO = "#0F6E5C"
CO_LOGO = bool(LOGO) and (THU_MUC / LOGO).is_file()
CHU_DAI_DIEN = html.escape(TEN_CONG_TY.strip()[:1].upper() or "?")

if "chu_de" not in st.session_state:
    st.session_state.chu_de = CHU_DE_MAC_DINH if CHU_DE_MAC_DINH in ("noel", "tet", "thuong") else "noel"

chu_de = st.session_state.chu_de
la_noel = chu_de == "noel"
la_tet = chu_de == "tet"
co_le_hoi = la_noel or la_tet

if la_noel:
    nhan_hien_tai = "#b91c1c"
    nen_css = "#f6f9fc"
    the_css = "rgba(255, 255, 255, 0.90)"
    bong_bot_css = "rgba(238, 245, 252, 0.96)"
    duong_css = "rgba(15, 45, 78, 0.12)"
    chu_css = "#0f2438"
    chu_phu_css = "#3b556e"
    chu_mo_css = "#647c94"
    cham_css = "#dc2626"
    app_bg_css = (
        "radial-gradient(ellipse 90% 45% at 15% 0%, rgba(186, 230, 253, 0.55), transparent 62%),"
        "radial-gradient(ellipse 80% 42% at 88% 6%, rgba(254, 202, 202, 0.32), transparent 60%),"
        "radial-gradient(circle at 50% 100%, rgba(255, 255, 255, 0.95), transparent 55%),"
        "linear-gradient(180deg, #eef5fb 0%, #f8fbff 55%, #ffffff 100%)"
    )
    user_bubble_css = "linear-gradient(135deg, #dc2626 0%, #991b1b 100%)"
    bottom_bg_css = "rgba(246, 249, 252, 0.92)"
elif la_tet:
    nhan_hien_tai = "#c81e1e"
    nen_css = "#fff9ef"
    the_css = "rgba(255, 252, 244, 0.92)"
    bong_bot_css = "rgba(254, 243, 199, 0.72)"
    duong_css = "rgba(180, 83, 9, 0.18)"
    chu_css = "#3b130c"
    chu_phu_css = "#7c2d12"
    chu_mo_css = "#9a3412"
    cham_css = "#eab308"
    app_bg_css = (
        "radial-gradient(ellipse 90% 45% at 15% 0%, rgba(254, 240, 138, 0.58), transparent 62%),"
        "radial-gradient(ellipse 80% 42% at 88% 6%, rgba(254, 202, 202, 0.45), transparent 60%),"
        "radial-gradient(circle at 50% 100%, rgba(253, 230, 138, 0.42), transparent 55%),"
        "linear-gradient(180deg, #fff5e4 0%, #fffbeb 55%, #fff7ed 100%)"
    )
    user_bubble_css = "linear-gradient(135deg, #dc2626 0%, #b45309 100%)"
    bottom_bg_css = "rgba(255, 249, 239, 0.92)"
else:
    nhan_hien_tai = MAU_CHU_DAO
    nen_css = "#f4f4f5"
    the_css = "#ffffff"
    bong_bot_css = "#ececee"
    duong_css = "rgba(17,18,20,.08)"
    chu_css = "#17181a"
    chu_phu_css = "#55575d"
    chu_mo_css = "#74767c"
    cham_css = "#16a34a"
    app_bg_css = "var(--nen)"
    user_bubble_css = "var(--nhan)"
    bottom_bg_css = "var(--nen)"

chu_tren_nhan_hien_tai = mau_chu_tren(nhan_hien_tai)

st.markdown(f"""
<style>
:root {{
  --nhan: {nhan_hien_tai}; --chu-tren-nhan: {chu_tren_nhan_hien_tai};
  --nen: {nen_css};
  --the: {the_css};
  --bong-bot: {bong_bot_css};
  --duong: {duong_css};
  --chu: {chu_css};
  --chu-phu: {chu_phu_css};
  --chu-mo: {chu_mo_css};
  --cong: cubic-bezier(.22,1,.36,1);
}}
.stApp {{ background: {app_bg_css}; }}
header[data-testid="stHeader"] {{ display: none; }}
.block-container {{ padding: 0 16px 24px; max-width: 760px; position: relative; z-index: 2; }}

.dau-chat {{
  position: sticky; top: 0; z-index: 10; display: flex; align-items: center; gap: 12px;
  margin: 0 -16px 8px; padding: 12px 16px; background: var(--the);
  backdrop-filter: blur(14px); border-bottom: 1px solid var(--duong);
  {"box-shadow: 0 8px 24px rgba(15, 45, 78, 0.08), inset 0 -1px 0 rgba(185, 28, 28, 0.16);" if co_le_hoi else ""}
}}
.dai-dien {{ width: 40px; height: 40px; border-radius: 50%; flex: none; display: grid; place-items: center;
  background: var(--nhan); color: var(--chu-tren-nhan); font-weight: 600; font-size: 17px; overflow: hidden; }}
.dai-dien img {{ width: 100%; height: 100%; object-fit: cover; }}
.dau-chat .chu {{ min-width: 0; }}
.dau-chat .ten, .dau-chat .trang-thai {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.dau-chat .ten {{ font-size: 16px; font-weight: 600; color: var(--chu); line-height: 20px; }}
.dau-chat .trang-thai {{ font-size: 13px; color: var(--chu-mo); line-height: 18px; display: block; }}
.dau-chat .cham {{ display: inline-block; margin-right: 6px; vertical-align: 1px; width: 8px; height: 8px; border-radius: 50%; background: {cham_css}; }}
.dau-chat .goi {{ margin-left: auto; flex: none; white-space: nowrap; font-size: 13px; color: var(--chu-phu); text-decoration: none;
  padding: 6px 12px; border: 1px solid var(--duong); border-radius: 8px; transition: background-color .15s var(--cong); }}
.dau-chat .goi:hover {{ background: rgba(15, 45, 78, 0.05); }}
.ngay {{ text-align: center; font-size: 12px; color: var(--chu-mo); margin: 8px 0 12px; }}

[data-testid="stChatMessage"] {{ background: transparent !important; padding: 2px 0; gap: 8px; align-items: flex-end; }}
[data-testid="stChatMessageContent"] {{
  max-width: 78%; flex: 0 1 auto; margin: 0 !important; padding: 8px 14px; border-radius: 18px;
  background: var(--bong-bot); color: var(--chu); border: 1px solid var(--duong);
  {"box-shadow: 0 6px 18px rgba(15, 45, 78, 0.06);" if co_le_hoi else ""}
}}
[data-testid="stChatMessageContent"] p {{ font-size: 15px; line-height: 22px; margin: 0 0 6px; }}
[data-testid="stChatMessageContent"] p:last-child {{ margin-bottom: 0; }}
[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{ flex-direction: row-reverse; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  background: {user_bubble_css}; color: #ffffff; border-color: rgba(255,255,255,.35); }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] * {{
  color: #ffffff; }}
[data-testid="stChatMessageAvatarUser"] {{ display: none; }}
[data-testid="stChatMessageAvatarAssistant"], [data-testid="stChatMessageAvatarCustom"] {{
  width: 28px; height: 28px; min-width: 28px; border-radius: 50%; background: var(--nhan); color: var(--chu-tren-nhan); }}
[data-testid="stChatMessageAvatarCustom"] img {{ border-radius: 50%; }}
.meta {{ display: flex; align-items: center; gap: 6px; margin-top: 4px; font-size: 12px; line-height: 16px; color: var(--chu-mo); }}
.nguon {{ font-size: 12px; padding: 1px 8px; border-radius: 6px; background: var(--the);
  border: 1px solid var(--duong); color: var(--chu-phu); font-variant-numeric: tabular-nums; }}

.st-key-goi-y, .st-key-hoi-tiep, .st-key-chon-giao-muon {{ padding-left: 36px; gap: 8px; }}
.st-key-goi-y button, .st-key-hoi-tiep button, .st-key-chon-giao-muon button {{ border-radius: 18px; min-height: 36px; padding: 6px 14px; background: var(--the);
  border: 1px solid {"rgba(180, 83, 9, 0.35)" if la_tet else "rgba(185, 28, 28, 0.35)"}; color: var(--chu); font-size: 14px;
  transition: background-color .15s var(--cong), transform .15s var(--cong); }}
.st-key-goi-y button:hover, .st-key-hoi-tiep button:hover, .st-key-chon-giao-muon button:hover {{ background: {"rgba(245, 158, 11, 0.14)" if la_tet else "rgba(220, 38, 38, 0.08)"}; border-color: var(--nhan); color: var(--chu); }}
.st-key-goi-y button:active, .st-key-hoi-tiep button:active, .st-key-chon-giao-muon button:active {{ transform: scale(.98); }}
.st-key-goi-y button p, .st-key-hoi-tiep button p, .st-key-chon-giao-muon button p {{ font-size: 14px; }}

.st-key-nut-noel button, .st-key-nut-tet button, .st-key-nut-thuong button, .st-key-nut-reset button {{
  border-radius: 999px; border: 1px solid var(--duong); background: var(--the);
  color: var(--chu); font-size: 12px; padding: 2px 10px; min-height: 30px;
}}

[data-testid="stBottom"] > div {{ background: {bottom_bg_css}; }}
[data-testid="stChatInput"] > div {{ border-radius: 22px; background: #ffffff; border: 1px solid var(--duong); }}
[data-testid="stChatInput"]:focus-within > div {{ border-color: var(--nhan); }}
[data-testid="stChatInputSubmitButton"] {{ background: var(--nhan) !important; color: var(--chu-tren-nhan) !important; border-radius: 50%; }}
.chu-thich {{ text-align: center; font-size: 12px; line-height: 16px; color: var(--chu-mo); margin-top: 16px; }}

/* Bầu trời & mặt đất lễ hội */
.le-hoi-bg {{ position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden; }}
.sao {{
  position: absolute; border-radius: 50%;
  background: {"rgba(245, 158, 11, 0.65)" if la_tet else "rgba(56, 189, 248, 0.55)"};
  box-shadow: 0 0 8px rgba(255, 255, 255, 0.95); animation: lap-lanh ease-in-out infinite;
}}
.doi-nen {{
  position: fixed; left: -12%; right: -12%; bottom: -56px; height: 155px;
  background: {
    "radial-gradient(65% 95% at 20% 35%, rgba(254, 243, 199, 0.95) 0%, rgba(253, 230, 138, 0.72) 65%, transparent 100%),"
    "radial-gradient(75% 95% at 80% 40%, rgba(254, 202, 202, 0.78) 0%, transparent 72%)"
    if la_tet else
    "radial-gradient(65% 95% at 20% 35%, #ffffff 0%, rgba(255,255,255,0.85) 65%, transparent 100%),"
    "radial-gradient(75% 95% at 80% 40%, rgba(224, 242, 254, 0.92) 0%, transparent 72%)"
  };
  border-top-left-radius: 65%; border-top-right-radius: 55%;
  box-shadow: 0 -10px 30px rgba(148, 163, 184, 0.14);
}}
@keyframes lap-lanh {{ 0%, 100% {{ opacity: .25; transform: scale(.85); }} 50% {{ opacity: .92; transform: scale(1.25); }} }}

/* Tuyết rơi (Noel) / Hoa mai hoa đào rơi (Tết) */
.roi-lop {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.hat-roi {{
  position: absolute; top: -16px;
  color: {"#f59e0b" if la_tet else "#7dd3fc"};
  text-shadow: 0 1px 4px rgba(14, 116, 144, 0.16);
  animation: roi linear infinite; user-select: none;
}}
@keyframes roi {{
  0% {{ transform: translate3d(0, -10vh, 0) rotate(0deg); opacity: 0; }}
  12% {{ opacity: .9; }}
  100% {{ transform: translate3d(34px, 108vh, 0) rotate(360deg); opacity: .25; }}
}}

/* Nhân vật nền dưới & góc phải */
.nen-duoi {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.santa-bay {{
  position: fixed; bottom: 26px; left: -210px; display: flex; align-items: center; gap: 8px;
  opacity: .72; filter: drop-shadow(0 8px 16px rgba(15, 45, 78, 0.16));
  animation: santa-luot 20s linear infinite; user-select: none;
}}
.santa-svg {{ width: 132px; height: auto; }}
.bieu-tuong-goc {{
  position: fixed; bottom: 12px; right: 18px; font-size: 54px; opacity: .72;
  filter: drop-shadow(0 6px 14px rgba(15, 45, 78, 0.16)); user-select: none;
}}
@keyframes santa-luot {{
  0% {{ transform: translate3d(-180px, 0, 0) rotate(-3deg); }}
  50% {{ transform: translate3d(55vw, -48px, 0) rotate(2deg); }}
  100% {{ transform: translate3d(122vw, 8px, 0) rotate(-2deg); }}
}}
</style>
""", unsafe_allow_html=True)

if co_le_hoi:
    cac_sao = "".join(
        f'<span class="sao" style="left:{(i * 19 + 5) % 97}%;top:{(i * 13 + 4) % 58}%;'
        f'width:{2 + (i % 3)}px;height:{2 + (i % 3)}px;'
        f'animation-duration:{2.2 + (i % 5) * 0.8}s;animation-delay:-{(i * 0.7) % 4:.1f}s;"></span>'
        for i in range(24)
    )
    if la_noel:
        hat_roi = "".join(
            f'<span class="hat-roi" style="left:{(i * 7 + 3) % 98}%;'
            f'font-size:{11 + (i % 4) * 5}px;'
            f'animation-duration:{7 + (i % 6) * 2}s;'
            f'animation-delay:-{(i * 1.3) % 9:.1f}s;">{"✦" if i % 9 == 0 else "❄"}</span>'
            for i in range(30)
        )
        nen_duoi_html = (
            f'<div class="nen-duoi" aria-hidden="true">'
            f'  <div class="santa-bay">{SANTA_SVG}</div>'
            f'  <div class="bieu-tuong-goc">🎄</div>'
            f'</div>'
        )
    else:
        bieu_tuong_tet = ("🌸", "🌼", "✨", "🧧")
        hat_roi = "".join(
            f'<span class="hat-roi" style="left:{(i * 7 + 3) % 98}%;'
            f'font-size:{13 + (i % 4) * 4}px;'
            f'animation-duration:{7 + (i % 6) * 2}s;'
            f'animation-delay:-{(i * 1.3) % 9:.1f}s;">{bieu_tuong_tet[i % 4]}</span>'
            for i in range(28)
        )
        nen_duoi_html = (
            '<div class="nen-duoi" aria-hidden="true">'
            '  <div class="bieu-tuong-goc">🌸🎍</div>'
            '</div>'
        )

    st.markdown(
        f'<div class="le-hoi-bg" aria-hidden="true">{cac_sao}<div class="doi-nen"></div></div>'
        f'<div class="roi-lop" aria-hidden="true">{hat_roi}</div>'
        f'{nen_duoi_html}',
        unsafe_allow_html=True,
    )

components.html(
    f"""
    <script>
    (function () {{
      const theme = "{chu_de}";
      const enabled = theme === "noel" || theme === "tet";
      const win = window.parent;
      const doc = win && win.document;
      if (!doc || !doc.body) return;

      if (win.__leHoiCursorCleanup) {{
        win.__leHoiCursorCleanup();
        win.__leHoiCursorCleanup = null;
      }}
      if (!enabled) return;

      const style = doc.createElement("style");
      style.id = "le-hoi-cursor-style";
      style.textContent = `
        #le-hoi-follower {{
          position: fixed; left: 0; top: 0; font-size: 30px; pointer-events: none;
          z-index: 9998; user-select: none; will-change: transform;
          filter: drop-shadow(0 6px 12px rgba(15, 45, 78, 0.25));
        }}
        .le-hoi-trail-particle {{
          position: fixed; left: 0; top: 0; pointer-events: none; z-index: 9997;
          user-select: none; will-change: transform, opacity;
          filter: drop-shadow(0 0 6px rgba(255, 255, 255, 0.95));
        }}
      `;
      doc.head.appendChild(style);

      const follower = doc.createElement("div");
      follower.id = "le-hoi-follower";
      follower.textContent = theme === "tet" ? "🧧" : "🎅";
      doc.body.appendChild(follower);

      let prevClientX = null, prevClientY = null;
      let targetX = -120, targetY = -120;
      let curX = -120, curY = -120;
      let lastDx = 0;
      let rafId = null;
      let lastSpawn = 0;
      let spawnTimer = null;
      const activeParticles = new Set();
      const floatingIcons = new Set();

      const spawnTrail = function (x, y, vx, vy) {{
        const speed = Math.hypot(vx, vy);
        const backX = speed > 1 ? -(vx / speed) * (10 + Math.random() * 14) : (Math.random() - 0.5) * 14;
        const backY = speed > 1 ? -(vy / speed) * (10 + Math.random() * 14) : 8;

        const p = doc.createElement("span");
        p.className = "le-hoi-trail-particle";
        const r = Math.random();

        if (theme === "tet") {{
          if (r < 0.45) {{
            p.textContent = "🌼";
            p.style.fontSize = (12 + Math.random() * 7).toFixed(0) + "px";
          }} else if (r < 0.80) {{
            p.textContent = "🌸";
            p.style.fontSize = (12 + Math.random() * 7).toFixed(0) + "px";
          }} else {{
            p.textContent = "✨";
            p.style.fontSize = (12 + Math.random() * 6).toFixed(0) + "px";
          }}
        }} else {{
          if (r < 0.55) {{
            p.textContent = "❄";
            p.style.color = "#0284c7";
            p.style.fontSize = (11 + Math.random() * 8).toFixed(0) + "px";
          }} else if (r < 0.85) {{
            p.textContent = "✦";
            p.style.color = "#d97706";
            p.style.fontSize = (11 + Math.random() * 6).toFixed(0) + "px";
          }} else {{
            p.textContent = "•";
            p.style.color = "#ffffff";
            p.style.fontSize = (14 + Math.random() * 8).toFixed(0) + "px";
          }}
        }}

        const startX = x + backX + (Math.random() - 0.5) * 10;
        const startY = y + backY + (Math.random() - 0.5) * 10;
        const driftX = (Math.random() - 0.5) * 34;
        const driftY = 26 + Math.random() * 44;
        const rot = (Math.random() - 0.5) * 160;
        const duration = 680 + Math.random() * 420;

        doc.body.appendChild(p);
        activeParticles.add(p);

        const anim = p.animate(
          [
            {{ transform: `translate3d(${{startX.toFixed(1)}}px, ${{startY.toFixed(1)}}px, 0) scale(0.95) rotate(0deg)`, opacity: 0.95 }},
            {{ transform: `translate3d(${{(startX + driftX * 0.5).toFixed(1)}}px, ${{(startY + driftY * 0.5).toFixed(1)}}px, 0) scale(1.08) rotate(${{(rot * 0.5).toFixed(0)}}deg)`, opacity: 0.65, offset: 0.55 }},
            {{ transform: `translate3d(${{(startX + driftX).toFixed(1)}}px, ${{startY + driftY}}px, 0) scale(0.25) rotate(${{rot.toFixed(0)}}deg)`, opacity: 0 }}
          ],
          {{ duration, easing: "cubic-bezier(.22, 1, .36, 1)", fill: "forwards" }}
        );

        const cleanup = () => {{
          activeParticles.delete(p);
          p.remove();
        }};
        anim.onfinish = cleanup;
        anim.oncancel = cleanup;
      }};

      const pool = theme === "tet" ? ["🏮", "🦁", "🥁", "🧧"] : ["🛷", "🦌"];
      const spawnRandomIcon = function () {{
        if (!enabled) return;
        const el = doc.createElement("div");
        el.textContent = pool[Math.floor(Math.random() * pool.length)];
        el.style.cssText = `
          position: fixed; left: 0; top: 0; pointer-events: none; z-index: 1;
          user-select: none; will-change: transform, opacity;
          font-size: ${{(26 + Math.random() * 18).toFixed(0)}}px;
          filter: drop-shadow(0 6px 14px rgba(15, 45, 78, 0.16));
        `;

        const fromLeft = Math.random() < 0.5;
        const vw = win.innerWidth || 1200;
        const startX = fromLeft ? -60 : vw + 60;
        const endX = fromLeft ? vw + 80 : -80;
        const startY = 14 + Math.random() * 72;
        const deltaY = (Math.random() - 0.5) * 160;
        const flip = fromLeft ? 1 : -1;
        const tilt = (Math.random() - 0.5) * 24;
        const duration = 5200 + Math.random() * 4200;

        doc.body.appendChild(el);
        floatingIcons.add(el);

        const anim = el.animate(
          [
            {{ transform: `translate3d(${{startX}}px, ${{startY}}vh, 0) scaleX(${{flip}}) rotate(${{tilt.toFixed(1)}}deg)`, opacity: 0 }},
            {{ transform: `translate3d(${{(startX + (endX - startX) * 0.25).toFixed(0)}}px, calc(${{startY}}vh + ${{(deltaY * 0.35).toFixed(0)}}px), 0) scaleX(${{flip}}) rotate(${{(-tilt * 0.6).toFixed(1)}}deg)`, opacity: 0.85, offset: 0.18 }},
            {{ transform: `translate3d(${{(startX + (endX - startX) * 0.75).toFixed(0)}}px, calc(${{startY}}vh + ${{(deltaY * 0.8).toFixed(0)}}px), 0) scaleX(${{flip}}) rotate(${{(tilt * 0.8).toFixed(1)}}deg)`, opacity: 0.82, offset: 0.82 }},
            {{ transform: `translate3d(${{endX}}px, calc(${{startY}}vh + ${{deltaY.toFixed(0)}}px), 0) scaleX(${{flip}}) rotate(${{tilt.toFixed(1)}}deg)`, opacity: 0 }}
          ],
          {{ duration, easing: "ease-in-out", fill: "forwards" }}
        );

        const removeIcon = () => {{
          floatingIcons.delete(el);
          el.remove();
        }};
        anim.onfinish = removeIcon;
        anim.oncancel = removeIcon;

        spawnTimer = win.setTimeout(spawnRandomIcon, 1300 + Math.random() * 1900);
      }};

      const onMove = function (e) {{
        const vx = prevClientX === null ? 0 : e.clientX - prevClientX;
        const vy = prevClientY === null ? 0 : e.clientY - prevClientY;
        prevClientX = e.clientX;
        prevClientY = e.clientY;

        lastDx = vx;
        targetX = e.clientX + 20;
        targetY = e.clientY - 24;

        const now = performance.now();
        if (now - lastSpawn < 38) return;
        lastSpawn = now;

        spawnTrail(e.clientX, e.clientY, vx, vy);
      }};

      const loop = function () {{
        curX += (targetX - curX) * 0.18;
        curY += (targetY - curY) * 0.18;
        const flip = theme === "noel" && lastDx < -1 ? -1 : 1;
        const tilt = Math.max(-14, Math.min(14, lastDx * 0.35));
        follower.style.transform = `translate3d(${{curX.toFixed(1)}}px, ${{curY.toFixed(1)}}px, 0) scaleX(${{flip}}) rotate(${{tilt.toFixed(1)}}deg)`;
        rafId = win.requestAnimationFrame(loop);
      }};

      doc.addEventListener("mousemove", onMove, {{ passive: true }});
      rafId = win.requestAnimationFrame(loop);
      spawnRandomIcon();

      win.__leHoiCursorCleanup = function () {{
        doc.removeEventListener("mousemove", onMove);
        if (rafId) win.cancelAnimationFrame(rafId);
        if (spawnTimer) win.clearTimeout(spawnTimer);
        follower.remove();
        activeParticles.forEach((p) => p.remove());
        activeParticles.clear();
        floatingIcons.forEach((el) => el.remove());
        floatingIcons.clear();
        const oldStyle = doc.getElementById("le-hoi-cursor-style");
        if (oldStyle) oldStyle.remove();
      }};
    }})();
    </script>
    """,
    height=0,
)


def doc_bi_mat(ten, mac_dinh=None):
    try:
        val = st.secrets.get(ten, mac_dinh)
        if val is not None:
            return str(val).strip()
    except Exception:
        pass
    env_val = os.environ.get(ten)
    return env_val.strip() if env_val is not None else mac_dinh


KHOA_API = doc_bi_mat("GEMINI_API_KEY")
MODEL = doc_bi_mat("GEMINI_MODEL", MODEL_MAC_DINH)

if CO_LOGO:
    kieu = "svg+xml" if LOGO.lower().endswith(".svg") else "jpeg" if LOGO.lower().endswith((".jpg", ".jpeg")) else "png"
    du_lieu = base64.b64encode((THU_MUC / LOGO).read_bytes()).decode()
    dai_dien_html = f'<div class="dai-dien"><img src="data:image/{kieu};base64,{du_lieu}" alt=""></div>'
else:
    dai_dien_html = f'<div class="dai-dien">{CHU_DAI_DIEN}</div>'

trang_thai_hien_thi = (
    "Chủ đề Giáng sinh · Đang bật" if la_noel
    else "Chủ đề Tết Nguyên Đán · Đang bật" if la_tet
    else TRANG_THAI
)
st.markdown(f"""
<div class="dau-chat">
  {dai_dien_html}
  <div class="chu">
    <div class="ten">{html.escape(TEN_BOT)} · {html.escape(TEN_CONG_TY)}</div>
    <div class="trang-thai"><span class="cham"></span>{html.escape(trang_thai_hien_thi)}</div>
  </div>
  <a class="goi" href="tel:{html.escape(HOTLINE.replace(' ', ''))}">Gọi {html.escape(HOTLINE)}</a>
</div>
""", unsafe_allow_html=True)


def dat_lai_phien_chat():
    st.session_state.tin_nhan = [{"vai": "assistant", "noi_dung": LOI_CHAO, "gio": datetime.now(GIO_VN).strftime("%H:%M")}]
    st.session_state.loi_gan_nhat = None
    st.session_state.moc_hoat_dong = datetime.now(GIO_VN)
    st.session_state.trang_thai_phien = "dang_chat"  # "dang_chat" | "da_hoi_tiep" | "da_ket_thuc"
    st.session_state.da_chuc_le_hoi = False
    st.session_state.voucher_da_luu = None
    st.session_state.cho_quay_giao_muon = False


with st.container(horizontal=True):
    if st.button("🎄 Noel" + (" ✓" if la_noel else ""), key="nut-noel"):
        st.session_state.chu_de = "noel"
        st.rerun()
    if st.button("🧧 Tết" + (" ✓" if la_tet else ""), key="nut-tet"):
        st.session_state.chu_de = "tet"
        st.rerun()
    if st.button("⚪ Mặc định" + (" ✓" if chu_de == "thuong" else ""), key="nut-thuong"):
        st.session_state.chu_de = "thuong"
        st.rerun()
    if st.button
