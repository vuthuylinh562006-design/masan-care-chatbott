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
    "Xin chào! Mình là Masan Consumer AI, trợ lý AI chăm sóc khách hàng phiên bản học tập. "
    "Mình hỗ trợ bạn về thông tin sản phẩm, điểm bán, giao hàng, đổi trả và chất lượng sản phẩm. "
    "Bạn cần mình hỗ trợ gì hôm nay?"
)

CAU_HOI_GOI_Y = [
    "Masan Consumer có những sản phẩm nào?",
    "Mình có thể mua sản phẩm ở đâu?",
    "Phí giao hàng được tính như thế nào?",
    "Sản phẩm bị lỗi thì phải làm sao?",
    "Mua hàng có được tích điểm WinX không?",
]
GOI_Y_O_NHAP = "Nhập câu hỏi của bạn..."
HOTLINE = "1800 6068"
MAU_CHU_DAO = "#005BAA"  # màu thương hiệu, mã hex; chữ trên bóng chat tự đổi trắng/đen cho dễ đọc
LOGO = "logo.png"  # tệp ảnh vuông cùng thư mục; nếu không có, ảnh đại diện là chữ cái đầu của công ty
BAT_NOEL_MAC_DINH = True  # True nếu muốn bật sẵn nền Noel ngay từ đầu
HIEN_LOI_CHI_TIET = True  # True để hiện lỗi API ngay trên giao diện khi kiểm thử
# =====================================================================================

MODEL_MAC_DINH = "gemini-2.5-flash"
MODEL_DU_PHONG = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
SO_TIN_TOI_DA = 40  # giới hạn mỗi lượt truy cập, tránh một người dùng hết hạn mức miễn phí
GIO_VN = timezone(timedelta(hours=7))  # máy chủ Streamlit chạy giờ UTC
THU_MUC = Path(__file__).parent

TU_KHOA_NOEL = (
    "noel", "giáng sinh", "giang sinh", "xmas", "christmas",
    "ông già noel", "ong gia noel", "cây thông", "quà noel", "tuyết rơi", "mùa đông",
)
LENH_TAT_NOEL = ("tắt noel", "tat noel", "tắt giáng sinh", "tat giang sinh", "off xmas")

st.set_page_config(page_title=f"{TEN_BOT} · {TEN_CONG_TY}", page_icon="💬", layout="centered")


def mau_chu_tren(mau_nen):
    """Trả về chữ trắng hoặc gần đen, bên nào tương phản hơn với màu nền."""
    r, g, b = (int(mau_nen.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    sang = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    l = 0.2126 * sang[0] + 0.7152 * sang[1] + 0.0722 * sang[2]
    return "#ffffff" if (1.05 / (l + 0.05)) >= ((l + 0.05) / 0.05) else "#111214"


def co_chu_de_noel(van_ban: str) -> bool:
    s = (van_ban or "").lower()
    return any(k in s for k in TU_KHOA_NOEL)


def la_lenh_tat_noel(van_ban: str) -> bool:
    s = (van_ban or "").strip().lower()
    return any(k in s for k in LENH_TAT_NOEL)


assert mau_chu_tren("#0F6E5C") == "#ffffff" and mau_chu_tren("#F5C542") == "#111214"

if not re.fullmatch(r"#[0-9A-Fa-f]{6}", MAU_CHU_DAO):
    MAU_CHU_DAO = "#0F6E5C"
CO_LOGO = bool(LOGO) and (THU_MUC / LOGO).is_file()
CHU_DAI_DIEN = html.escape(TEN_CONG_TY.strip()[:1].upper() or "?")
MAU_CHU = mau_chu_tren(MAU_CHU_DAO)

if "che_do_noel" not in st.session_state:
    st.session_state.che_do_noel = BAT_NOEL_MAC_DINH

noel = st.session_state.che_do_noel
nhan_hien_tai = "#b91c1c" if noel else MAU_CHU_DAO
chu_tren_nhan_hien_tai = mau_chu_tren(nhan_hien_tai)

st.markdown(f"""
<style>
:root {{
  --nhan: {nhan_hien_tai}; --chu-tren-nhan: {chu_tren_nhan_hien_tai};
  --nen: {"#0f2438" if noel else "#f4f4f5"};
  --the: {"#16324a" if noel else "#ffffff"};
  --bong-bot: {"#1e415e" if noel else "#ececee"};
  --duong: {"rgba(255,255,255,.14)" if noel else "rgba(17,18,20,.08)"};
  --chu: {"#f8fafc" if noel else "#17181a"};
  --chu-phu: {"#cbd5e1" if noel else "#55575d"};
  --chu-mo: {"#94a3b8" if noel else "#74767c"};
  --cong: cubic-bezier(.22,1,.36,1);
}}
.stApp {{
  background: {"radial-gradient(circle at 50% -10%, #1d4ed822 0%, transparent 45%), linear-gradient(180deg, #0b1d2e 0%, #122c42 60%, #173b36 100%)" if noel else "var(--nen)"};
}}
header[data-testid="stHeader"] {{ display: none; }}
.block-container {{ padding: 0 16px 24px; max-width: 760px; position: relative; z-index: 2; }}

.dau-chat {{ position: sticky; top: 0; z-index: 10; display: flex; align-items: center; gap: 12px;
  margin: 0 -16px 8px; padding: 12px 16px; background: var(--the); border-bottom: 1px solid var(--duong);
  {"box-shadow: 0 4px 20px rgba(0,0,0,.28);" if noel else ""} }}
.dai-dien {{ width: 40px; height: 40px; border-radius: 50%; flex: none; display: grid; place-items: center;
  background: var(--nhan); color: var(--chu-tren-nhan); font-weight: 600; font-size: 17px; overflow: hidden; }}
.dai-dien img {{ width: 100%; height: 100%; object-fit: cover; }}
.dau-chat .chu {{ min-width: 0; }}
.dau-chat .ten, .dau-chat .trang-thai {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.dau-chat .ten {{ font-size: 16px; font-weight: 600; color: var(--chu); line-height: 20px; }}
.dau-chat .trang-thai {{ font-size: 13px; color: var(--chu-mo); line-height: 18px; display: block; }}
.dau-chat .cham {{ display: inline-block; margin-right: 6px; vertical-align: 1px; width: 8px; height: 8px; border-radius: 50%; background: {"#facc15" if noel else "#16a34a"}; }}
.dau-chat .goi {{ margin-left: auto; flex: none; white-space: nowrap; font-size: 13px; color: var(--chu-phu); text-decoration: none;
  padding: 6px 12px; border: 1px solid var(--duong); border-radius: 8px; transition: background-color .15s var(--cong); }}
.dau-chat .goi:hover {{ background: rgba(255,255,255,.08); }}
.ngay {{ text-align: center; font-size: 12px; color: var(--chu-mo); margin: 8px 0 12px; }}

[data-testid="stChatMessage"] {{ background: transparent !important; padding: 2px 0; gap: 8px; align-items: flex-end; }}
[data-testid="stChatMessageContent"] {{ max-width: 78%; flex: 0 1 auto; margin: 0 !important; padding: 8px 14px; border-radius: 18px;
  background: var(--bong-bot); color: var(--chu); border: 1px solid var(--duong); }}
[data-testid="stChatMessageContent"] p {{ font-size: 15px; line-height: 22px; margin: 0 0 6px; }}
[data-testid="stChatMessageContent"] p:last-child {{ margin-bottom: 0; }}
[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{ flex-direction: row-reverse; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  background: var(--nhan); color: var(--chu-tren-nhan); border-color: transparent; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] * {{
  color: var(--chu-tren-nhan); }}
[data-testid="stChatMessageAvatarUser"] {{ display: none; }}
[data-testid="stChatMessageAvatarAssistant"], [data-testid="stChatMessageAvatarCustom"] {{
  width: 28px; height: 28px; min-width: 28px; border-radius: 50%; background: var(--nhan); color: var(--chu-tren-nhan); }}
[data-testid="stChatMessageAvatarCustom"] img {{ border-radius: 50%; }}
.meta {{ display: flex; align-items: center; gap: 6px; margin-top: 4px; font-size: 12px; line-height: 16px; color: var(--chu-mo); }}
.nguon {{ font-size: 12px; padding: 1px 8px; border-radius: 6px; background: var(--the);
  border: 1px solid var(--duong); color: var(--chu-phu); font-variant-numeric: tabular-nums; }}

.st-key-goi-y {{ padding-left: 36px; gap: 8px; }}
.st-key-goi-y button {{ border-radius: 18px; min-height: 36px; padding: 6px 14px; background: var(--the);
  border: 1px solid var(--nhan); color: var(--chu); font-size: 14px;
  transition: background-color .15s var(--cong), transform .15s var(--cong); }}
.st-key-goi-y button:hover {{ background: color-mix(in srgb, var(--nhan) 22%, var(--the)); border-color: var(--nhan); color: var(--chu); }}
.st-key-goi-y button:active {{ transform: scale(.98); }}
.st-key-goi-y button p {{ font-size: 14px; }}

.st-key-nut-noel button {{
  border-radius: 999px; border: 1px solid var(--duong); background: var(--the);
  color: var(--chu); font-size: 12px; padding: 2px 10px; min-height: 30px;
}}

[data-testid="stBottom"] > div {{ background: {"#0c1f30" if noel else "var(--nen)"}; }}
[data-testid="stChatInput"] > div {{ border-radius: 22px; background: var(--the); border: 1px solid var(--duong); }}
[data-testid="stChatInput"]:focus-within > div {{ border-color: var(--nhan); }}
[data-testid="stChatInputSubmitButton"] {{ background: var(--nhan) !important; color: var(--chu-tren-nhan) !important; border-radius: 50%; }}
.chu-thich {{ text-align: center; font-size: 12px; line-height: 16px; color: var(--chu-mo); margin-top: 16px; }}

/* Hiệu ứng tuyết rơi Noel */
.tuyet-lop {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.bong-tuyet {{ position: absolute; top: -12px; color: rgba(255, 255, 255, .82); animation: roi linear infinite; user-select: none; }}
@keyframes roi {{
  0% {{ transform: translate3d(0, -10vh, 0) rotate(0deg); opacity: 0; }}
  12% {{ opacity: .9; }}
  100% {{ transform: translate3d(28px, 108vh, 0) rotate(360deg); opacity: .25; }}
}}

/* Hiệu ứng nền ông già Noel */
.santa-nen {{
  position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden;
}}
.santa-bay {{
  position: fixed;
  bottom: 18px;
  left: -180px;
  display: flex;
  align-items: center;
  gap: 8px;
  opacity: .34;
  filter: drop-shadow(0 6px 14px rgba(0, 0, 0, .35));
  animation: santa-luot 22s linear infinite;
  user-select: none;
}}
.santa-svg {{ width: 112px; height: auto; }}
.santa-nho {{
  position: fixed;
  top: 14%;
  right: 4%;
  font-size: 64px;
  opacity: .14;
  transform: rotate(-10deg);
  animation: santa-nhap-nho 4.5s ease-in-out infinite;
  user-select: none;
}}
@keyframes santa-luot {{
  0% {{ transform: translate3d(-160px, 0, 0) rotate(-3deg); }}
  50% {{ transform: translate3d(55vw, -36px, 0) rotate(2deg); }}
  100% {{ transform: translate3d(118vw, 6px, 0) rotate(-2deg); }}
}}
@keyframes santa-nhap-nho {{
  0%, 100% {{ transform: translateY(0) rotate(-10deg); }}
  50% {{ transform: translateY(-10px) rotate(-6deg); }}
}}
</style>
""", unsafe_allow_html=True)

if noel:
    bong_tuyet = "".join(
        f'<span class="bong-tuyet" style="left:{(i * 7 + 3) % 98}%;'
        f'font-size:{11 + (i % 4) * 5}px;'
        f'animation-duration:{7 + (i % 6) * 2}s;'
        f'animation-delay:-{(i * 1.3) % 9:.1f}s;">{"✦" if i % 9 == 0 else "❄"}</span>'
        for i in range(28)
    )
    santa_svg = """
    <svg class="santa-svg" viewBox="0 0 160 90" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <path d="M18 68H126C136
