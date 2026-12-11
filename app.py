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
    "Mình hỗ trợ bạn tra cứu sản phẩm, điểm bán, giao hàng, đổi trả và chất lượng sản phẩm "
    "của Masan Consumer theo sổ tay học tập. Bạn cần mình hỗ trợ gì hôm nay?"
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
MAX_KY_TU_SO_TAY = 40000  # tránh prompt quá dài làm API chậm hoặc trả rỗng
# =====================================================================================

MODEL_MAC_DINH = "gemini-2.5-flash"
MODEL_DU_PHONG = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
SO_TIN_TOI_DA = 40  # giới hạn mỗi lượt truy cập, tránh một người dùng hết hạn mức miễn phí
GIO_VN = timezone(timedelta(hours=7))  # máy chủ Streamlit chạy giờ UTC
THU_MUC = Path(__file__).parent

TU_KHOA_NOEL = (
    "noel", "giáng sinh", "giang sinh", "xmas", "christmas",
    "ông già noel", "ong gia noel", "cây thông", "quà noel", "tuyết rơi", "mùa đông",
)
LENH_TAT_NOEL = ("tắt noel", "tat noel", "tắt giáng sinh", "tat giang sinh", "off xmas")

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
  --nen: {"#f6f9fc" if noel else "#f4f4f5"};
  --the: {"rgba(255, 255, 255, 0.90)" if noel else "#ffffff"};
  --bong-bot: {"rgba(238, 245, 252, 0.96)" if noel else "#ececee"};
  --duong: {"rgba(15, 45, 78, 0.12)" if noel else "rgba(17,18,20,.08)"};
  --chu: {"#0f2438" if noel else "#17181a"};
  --chu-phu: {"#3b556e" if noel else "#55575d"};
  --chu-mo: {"#647c94" if noel else "#74767c"};
  --cong: cubic-bezier(.22,1,.36,1);
}}
.stApp {{
  background: {
    "radial-gradient(ellipse 90% 45% at 15% 0%, rgba(186, 230, 253, 0.55), transparent 62%),"
    "radial-gradient(ellipse 80% 42% at 88% 6%, rgba(254, 202, 202, 0.32), transparent 60%),"
    "radial-gradient(circle at 50% 100%, rgba(255, 255, 255, 0.95), transparent 55%),"
    "linear-gradient(180deg, #eef5fb 0%, #f8fbff 55%, #ffffff 100%)"
    if noel else "var(--nen)"
  };
}}
header[data-testid="stHeader"] {{ display: none; }}
.block-container {{ padding: 0 16px 24px; max-width: 760px; position: relative; z-index: 2; }}

.dau-chat {{
  position: sticky; top: 0; z-index: 10; display: flex; align-items: center; gap: 12px;
  margin: 0 -16px 8px; padding: 12px 16px; background: var(--the);
  backdrop-filter: blur(14px); border-bottom: 1px solid var(--duong);
  {"box-shadow: 0 8px 24px rgba(15, 45, 78, 0.08), inset 0 -1px 0 rgba(185, 28, 28, 0.16);" if noel else ""}
}}
.dai-dien {{ width: 40px; height: 40px; border-radius: 50%; flex: none; display: grid; place-items: center;
  background: var(--nhan); color: var(--chu-tren-nhan); font-weight: 600; font-size: 17px; overflow: hidden; }}
.dai-dien img {{ width: 100%; height: 100%; object-fit: cover; }}
.dau-chat .chu {{ min-width: 0; }}
.dau-chat .ten, .dau-chat .trang-thai {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.dau-chat .ten {{ font-size: 16px; font-weight: 600; color: var(--chu); line-height: 20px; }}
.dau-chat .trang-thai {{ font-size: 13px; color: var(--chu-mo); line-height: 18px; display: block; }}
.dau-chat .cham {{ display: inline-block; margin-right: 6px; vertical-align: 1px; width: 8px; height: 8px; border-radius: 50%; background: {"#dc2626" if noel else "#16a34a"}; }}
.dau-chat .goi {{ margin-left: auto; flex: none; white-space: nowrap; font-size: 13px; color: var(--chu-phu); text-decoration: none;
  padding: 6px 12px; border: 1px solid var(--duong); border-radius: 8px; transition: background-color .15s var(--cong); }}
.dau-chat .goi:hover {{ background: rgba(15, 45, 78, 0.05); }}
.ngay {{ text-align: center; font-size: 12px; color: var(--chu-mo); margin: 8px 0 12px; }}

[data-testid="stChatMessage"] {{ background: transparent !important; padding: 2px 0; gap: 8px; align-items: flex-end; }}
[data-testid="stChatMessageContent"] {{
  max-width: 78%; flex: 0 1 auto; margin: 0 !important; padding: 8px 14px; border-radius: 18px;
  background: var(--bong-bot); color: var(--chu); border: 1px solid var(--duong);
  {"box-shadow: 0 6px 18px rgba(15, 45, 78, 0.06);" if noel else ""}
}}
[data-testid="stChatMessageContent"] p {{ font-size: 15px; line-height: 22px; margin: 0 0 6px; }}
[data-testid="stChatMessageContent"] p:last-child {{ margin-bottom: 0; }}
[data-testid="stChatMessageContent"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{ flex-direction: row-reverse; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  background: linear-gradient(135deg, #dc2626 0%, #991b1b 100%); color: #ffffff; border-color: rgba(255,255,255,.35); }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] * {{
  color: #ffffff; }}
[data-testid="stChatMessageAvatarUser"] {{ display: none; }}
[data-testid="stChatMessageAvatarAssistant"], [data-testid="stChatMessageAvatarCustom"] {{
  width: 28px; height: 28px; min-width: 28px; border-radius: 50%; background: var(--nhan); color: var(--chu-tren-nhan); }}
[data-testid="stChatMessageAvatarCustom"] img {{ border-radius: 50%; }}
.meta {{ display: flex; align-items: center; gap: 6px; margin-top: 4px; font-size: 12px; line-height: 16px; color: var(--chu-mo); }}
.nguon {{ font-size: 12px; padding: 1px 8px; border-radius: 6px; background: var(--the);
  border: 1px solid var(--duong); color: var(--chu-phu); font-variant-numeric: tabular-nums; }}

.st-key-goi-y {{ padding-left: 36px; gap: 8px; }}
.st-key-goi-y button {{ border-radius: 18px; min-height: 36px; padding: 6px 14px; background: var(--the);
  border: 1px solid rgba(185, 28, 28, 0.35); color: var(--chu); font-size: 14px;
  transition: background-color .15s var(--cong), transform .15s var(--cong); }}
.st-key-goi-y button:hover {{ background: rgba(220, 38, 38, 0.08); border-color: #b91c1c; color: var(--chu); }}
.st-key-goi-y button:active {{ transform: scale(.98); }}
.st-key-goi-y button p {{ font-size: 14px; }}

.st-key-nut-noel button, .st-key-nut-reset button {{
  border-radius: 999px; border: 1px solid var(--duong); background: var(--the);
  color: var(--chu); font-size: 12px; padding: 2px 10px; min-height: 30px;
}}

[data-testid="stBottom"] > div {{ background: {"rgba(246, 249, 252, 0.92)" if noel else "var(--nen)"}; }}
[data-testid="stChatInput"] > div {{ border-radius: 22px; background: #ffffff; border: 1px solid var(--duong); }}
[data-testid="stChatInput"]:focus-within > div {{ border-color: {"#b91c1c" if noel else "var(--nhan)"}; }}
[data-testid="stChatInputSubmitButton"] {{ background: var(--nhan) !important; color: var(--chu-tren-nhan) !important; border-radius: 50%; }}
.chu-thich {{ text-align: center; font-size: 12px; line-height: 16px; color: var(--chu-mo); margin-top: 16px; }}

/* Bầu trời tuyết sáng + đồi tuyết mềm */
.noel-bg {{ position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden; }}
.sao {{
  position: absolute; border-radius: 50%; background: rgba(56, 189, 248, 0.55);
  box-shadow: 0 0 8px rgba(255, 255, 255, 0.95);
  animation: lap-lanh ease-in-out infinite;
}}
.doi-tuyet {{
  position: fixed; left: -12%; right: -12%; bottom: -56px; height: 155px;
  background:
    radial-gradient(65% 95% at 20% 35%, #ffffff 0%, rgba(255,255,255,0.85) 65%, transparent 100%),
    radial-gradient(75% 95% at 80% 40%, rgba(224, 242, 254, 0.92) 0%, transparent 72%);
  border-top-left-radius: 65%; border-top-right-radius: 55%;
  box-shadow: 0 -10px 30px rgba(148, 163, 184, 0.14);
}}
@keyframes lap-lanh {{
  0%, 100% {{ opacity: .25; transform: scale(.85); }}
  50% {{ opacity: .9; transform: scale(1.25); }}
}}

/* Tuyết rơi nổi bật trên nền trắng */
.tuyet-lop {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.bong-tuyet {{
  position: absolute; top: -12px; color: #7dd3fc;
  text-shadow: 0 1px 4px rgba(14, 116, 144, 0.18);
  animation: roi linear infinite; user-select: none;
}}
@keyframes roi {{
  0% {{ transform: translate3d(0, -10vh, 0) rotate(0deg); opacity: 0; }}
  12% {{ opacity: .85; }}
  100% {{ transform: translate3d(32px, 108vh, 0) rotate(360deg); opacity: .2; }}
}}

/* Ông già Noel bay nền */
.santa-nen {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.santa-bay {{
  position: fixed; bottom: 26px; left: -210px; display: flex; align-items: center; gap: 8px;
  opacity: .72; filter: drop-shadow(0 8px 16px rgba(15, 45, 78, 0.16));
  animation: santa-luot 20s linear infinite; user-select: none;
}}
.santa-svg {{ width: 132px; height: auto; }}
.cay-thong-goc {{
  position: fixed; bottom: 12px; right: 18px; font-size: 56px; opacity: .65;
  filter: drop-shadow(0 6px 14px rgba(15, 45, 78, 0.16)); user-select: none;
}}
@keyframes santa-luot {{
  0% {{ transform: translate3d(-180px, 0, 0) rotate(-3deg); }}
  50% {{ transform: translate3d(55vw, -48px, 0) rotate(2deg); }}
  100% {{ transform: translate3d(122vw, 8px, 0) rotate(-2deg); }}
}}
</style>
""", unsafe_allow_html=True)

if noel:
    cac_sao = "".join(
        f'<span class="sao" style="left:{(i * 19 + 5) % 97}%;top:{(i * 13 + 4) % 58}%;'
        f'width:{2 + (i % 3)}px;height:{2 + (i % 3)}px;'
        f'animation-duration:{2.2 + (i % 5) * 0.8}s;animation-delay:-{(i * 0.7) % 4:.1f}s;"></span>'
        for i in range(24)
    )
    bong_tuyet = "".join(
        f'<span class="bong-tuyet" style="left:{(i * 7 + 3) % 98}%;'
        f'font-size:{11 + (i % 4) * 5}px;'
        f'animation-duration:{7 + (i % 6) * 2}s;'
        f'animation-delay:-{(i * 1.3) % 9:.1f}s;">{"✦" if i % 9 == 0 else "❄"}</span>'
        for i in range(30)
    )
    st.markdown(
        f'<div class="noel-bg" aria-hidden="true">{cac_sao}<div class="doi-tuyet"></div></div>'
        f'<div class="tuyet-lop" aria-hidden="true">{bong_tuyet}</div>'
        f'<div class="santa-nen" aria-hidden="true">'
        f'  <div class="santa-bay">{SANTA_SVG}</div>'
        f'  <div class="cay-thong-goc">🎄</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

components.html(
    f"""
    <script>
    (function () {{
      const enabled = {str(noel).lower()};
      const doc = window.parent && window.parent.document;
      if (!doc || !doc.body) return;

      const win = window.parent;
      if (win.__noelCursorCleanup) {{
        win.__noelCursorCleanup();
        win.__noelCursorCleanup = null;
      }}
      if (!enabled) return;

      const style = doc.createElement("style");
      style.id = "noel-cursor-style";
      style.textContent = `
        .noel-cursor-particle {{
          position: fixed; pointer-events: none; z-index: 9999;
          user-select: none; transform: translate(-50%, -50%) scale(0.75);
          transition: transform 0.85s cubic-bezier(.22,1,.36,1), opacity 0.85s ease-out;
          opacity: 0.98; filter: drop-shadow(0 0 8px rgba(255, 255, 255, 0.95));
        }}
      `;
      doc.head.appendChild(style);

      let lastSpawn = 0;
      let tick = 0;
      const onMove = function (e) {{
        const now = performance.now();
        if (now - lastSpawn < 65) return;
        lastSpawn = now;
        tick += 1;

        const el = doc.createElement("span");
        el.className = "noel-cursor-particle";
        if (tick % 6 === 0) {{
          el.textContent = "🎅";
          el.style.fontSize = "20px";
        }} else if (tick % 3 === 0) {{
          el.textContent = "✦";
          el.style.color = "#d97706";
          el.style.fontSize = (13 + Math.random() * 6).toFixed(0) + "px";
        }} else {{
          el.textContent = "❄";
          el.style.color = "#0284c7";
          el.style.fontSize = (12 + Math.random() * 9).toFixed(0) + "px";
        }}
        el.style.left = e.clientX + "px";
        el.style.top = e.clientY + "px";
        doc.body.appendChild(el);

        requestAnimationFrame(() => {{
          const dx = (Math.random() - 0.5) * 44;
          const dy = 24 + Math.random() * 38;
          el.style.transform = `translate(calc(-50% + ${{dx}}px), calc(-50% + ${{dy}}px)) rotate(${{(Math.random() - 0.5) * 90}}deg) scale(1.15)`;
          el.style.opacity = "0";
        }});

        setTimeout(() => el.remove(), 880);
      }};

      doc.addEventListener("mousemove", onMove, {{ passive: true }});
      win.__noelCursorCleanup = function () {{
        doc.removeEventListener("mousemove", onMove);
        const oldStyle = doc.getElementById("noel-cursor-style");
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

trang_thai_hien_thi = "Chủ đề Giáng sinh · Đang bật" if noel else TRANG_THAI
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

with st.container(horizontal=True):
    if st.button("🎄 Tắt nền Noel" if noel else "❄️ Bật nền Noel", key="nut-noel"):
        st.session_state.che_do_noel = not st.session_state.che_do_noel
        st.rerun()
    if st.button("↺ Chat mới", key="nut-reset"):
        st.session_state.tin_nhan = [{"vai": "assistant", "noi_dung": LOI_CHAO, "gio": datetime.now(GIO_VN).strftime("%H:%M")}]
        st.session_state.loi_gan_nhat = None
        st.rerun()

if not KHOA_API:
    st.error(
        'Chưa có khóa API. Vào **Settings → Secrets** của ứng dụng trên Streamlit '
        'và dán dòng: `GEMINI_API_KEY = "khóa-của-bạn"` rồi bấm **Save**.'
    )
    st.stop()


@st.cache_resource
def tao_client(khoa):
    return genai.Client(api_key=khoa)


@st.cache_data
def tao_huong_dan():
    prompt_file = THU_MUC / "prompt.md"
    so_tay_file = THU_MUC / "so-tay.md"
    prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.is_file() else ""
    so_tay = so_tay_file.read_text(encoding="utf-8") if so_tay_file.is_file() else ""

    da_cat_so_tay = False
    if len(so_tay) > MAX_KY_TU_SO_TAY:
        so_tay = so_tay[:MAX_KY_TU_SO_TAY] + "\n\n[Đã rút gọn sổ tay để đảm bảo tốc độ phản hồi]"
        da_cat_so_tay = True

    huong_dan = (
        f"{prompt.strip()}\n\n"
        f"SỔ TAY CHÍNH SÁCH KHÁCH HÀNG (BẮT BUỘC TRẢ LỜI BÁM SÁT NỘI DUNG DƯỚI ĐÂY; "
        f"NẾU KHÔNG CÓ TRONG SỔ TAY THÌ NÓI RÕ CHƯA CÓ THÔNG TIN VÀ HƯỚNG DẪN GỌI HOTLINE {HOTLINE}):\n\n"
        f"{so_tay.strip()}"
    ).strip()
    return huong_dan, bool(prompt.strip()), bool(so_tay.strip()), da_cat_so_tay


def trich_text_tu_response(resp) -> str:
    van_ban = (getattr(resp, "text", None) or "").strip()
    if van_ban:
        return van_ban

    candidates = getattr(resp, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) or []
        texts = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
        if texts:
            return "\n".join(texts).strip()
    return ""


def goi_gemini(client, models_thu, system_instruction, lich_su_tin_nhan):
    tin_gan_nhat = lich_su_tin_nhan[-12:]
    contents = []
    for tin in tin_gan_nhat:
        if tin is lich_su_tin_nhan[0] and tin["vai"] == "assistant":
            continue
        vai = "user" if tin["vai"] == "user" else "model"
        contents.append(
            types.Content(
                role=vai,
                parts=[types.Part.from_text(text=tin["noi_dung"])],
            )
        )

    danh_sach_loi = []
    for ten_model in models_thu:
        try:
            resp = client.models.generate_content(
                model=ten_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction or None,
                    temperature=0.3,
                    max_output_tokens=1200,
                ),
            )
            van_ban = trich_text_tu_response(resp)
            if van_ban:
                return van_ban, None

            reason = ""
            if getattr(resp, "candidates", None):
                reason = str(getattr(resp.candidates[0], "finish_reason", ""))
            danh_sach_loi.append(f"{ten_model}: phản hồi rỗng ({reason or 'no text'})")
        except Exception as loi:
            msg = f"{ten_model}: {type(loi).__name__}: {loi}"
            danh_sach_loi.append(msg)
            print("Gemini API error:", ascii(msg))
            if "API_KEY_INVALID" in str(loi) or "PERMISSION_DENIED" in str(loi):
                break

    return None, " | ".join(danh_sach_loi)


client = tao_client(KHOA_API)
HUONG_DAN_GOC, CO_PROMPT, CO_SO_TAY, DA_CAT_SO_TAY = tao_huong_dan()
ANH_BOT = str(THU_MUC / LOGO) if CO_LOGO else ":material/support_agent:"
TRICH_MUC = re.compile(r"\s*\((Mục[^()]*)\)\s*$")


def bay_gio():
    return datetime.now(GIO_VN).strftime("%H:%M")


def hien_tin(vai, noi_dung, gio):
    nguon = ""
    if vai == "assistant" and (m := TRICH_MUC.search(noi_dung)):
        noi_dung, nguon = noi_dung[:m.start()], f'<span class="nguon">{html.escape(m.group(1))}</span>'
    with st.chat_message(vai, avatar=ANH_BOT if vai == "assistant" else None):
        st.markdown(noi_dung)
    canh = "flex-end" if vai == "user" else "flex-start; padding-left:36px"
    st.markdown(
        f'<div class="meta" style="justify-content:{canh}">{nguon}<span>{gio}</span></div>',
        unsafe_allow_html=True,
    )


if "tin_nhan" not in st.session_state:
    st.session_state.tin_nhan = [{"vai": "assistant", "noi_dung": LOI_CHAO, "gio": bay_gio()}]
    st.session_state.loi_gan_nhat = None

if not CO_SO_TAY:
    st.warning("Chưa đọc được nội dung `so-tay.md` trong repo. Bot sẽ chỉ dựa vào `prompt.md` nếu có.")
elif DA_CAT_SO_TAY:
    st.caption(f"Sổ tay đang được rút gọn về {MAX_KY_TU_SO_TAY:,} ký tự đầu để đảm bảo phản hồi ổn định.")

st.markdown(f'<div class="ngay">{"🎄 Hôm nay · Mùa Giáng sinh 🎄" if noel else "Hôm nay"}</div>', unsafe_allow_html=True)
for tin in st.session_state.tin_nhan:
    hien_tin(tin["vai"], tin["noi_dung"], tin["gio"])

if HIEN_LOI_CHI_TIET and st.session_state.loi_gan_nhat:
    st.error(f"Chi tiết lỗi API: {st.session_state.loi_gan_nhat}")

cau_hoi = None
if len(st.session_state.tin_nhan) == 1 and CAU_HOI_GOI_Y:
    with st.container(key="goi-y", horizontal=True):
        for i, goi_y in enumerate(CAU_HOI_GOI_Y):
            if st.button(goi_y, key=f"goi-y-{i}"):
                cau_hoi = goi_y

if len(st.session_state.tin_nhan) >= SO_TIN_TOI_DA:
    st.info(f"Cuộc trò chuyện đã dài. Bạn bấm **Chat mới** hoặc gọi {HOTLINE} nhé.")
    st.stop()

cau_hoi = st.chat_input(GOI_Y_O_NHAP, max_chars=500) or cau_hoi

if cau_hoi:
    gio_hoi = bay_gio()
    st.session_state.tin_nhan.append({"vai": "user", "noi_dung": cau_hoi, "gio": gio_hoi})
    hien_tin("user", cau_hoi, gio_hoi)

    if la_lenh_tat_noel(cau_hoi):
        st.session_state.che_do_noel = False
        st.session_state.loi_gan_nhat = None
        tra_loi = "Đã tắt nền và hiệu ứng Noel. Mình vẫn sẵn sàng hỗ trợ bạn theo sổ tay nhé!"
    else:
        if co_chu_de_noel(cau_hoi):
            st.session_state.che_do_noel = True

        huong_dan_hien_tai = HUONG_DAN_GOC
        if st.session_state.che_do_noel:
            huong_dan_hien_tai += (
                "\n\nNGỮ CẢNH MÙA LỄ: Không mở đầu bằng lời chào dài dòng tự giới thiệu tên bot. "
                "Trả lời thẳng vào nội dung theo Sổ tay, và ở phần kết câu trả lời hãy chúc người dùng "
                "một mùa Giáng sinh an lành."
            )

        models_thu = [m for m in [MODEL, *MODEL_DU_PHONG] if m]
        models_thu = list(dict.fromkeys(models_thu))

        with st.spinner("Đang tra cứu sổ tay & trả lời..."):
            tra_loi, loi_api = goi_gemini(client, models_thu, huong_dan_hien_tai, st.session_state.tin_nhan)

        if tra_loi is None:
            st.session_state.loi_gan_nhat = loi_api
            if loi_api and ("API_KEY_INVALID" in loi_api or "PERMISSION_DENIED" in loi_api):
                tra_loi = "Khóa API không hợp lệ. Chủ ứng dụng hãy kiểm tra lại GEMINI_API_KEY trong Secrets."
            else:
                tra_loi = f"Hệ thống đang bận. Bạn thử lại sau hoặc gọi hotline {HOTLINE} nhé."
        else:
            st.session_state.loi_gan_nhat = None

    st.session_state.tin_nhan.append({"vai": "assistant", "noi_dung": tra_loi, "gio": bay_gio()})
    st.rerun()

st.markdown(
    '<div class="chu-thich">Bạn đang nhắn với trợ lý AI. Bản demo cho lớp học: '
    'không gửi số thẻ, mật khẩu, mã OTP hay thông tin cá nhân thật. '
    'Chúc bạn một mùa Giáng sinh an lành! 🎄</div>',
    unsafe_allow_html=True,
)
