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

SANTA_SVG = (
    '<svg class="santa-svg" viewBox="0 0 160 90" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M18 68H126C136 68 144 60 144 50" stroke="#facc15" stroke-width="4" stroke-linecap="round"/>'
    '<path d="M36 68V78M116 68V78" stroke="#facc15" stroke-width="4" stroke-linecap="round"/>'
    '<rect x="44" y="34" width="68" height="34" rx="10" fill="#dc2626"/>'
    '<rect x="73" y="34" width="10" height="34" fill="#111827"/>'
    '<rect x="74" y="46" width="8" height="10" rx="1.5" fill="#facc15"/>'
    '<circle cx="56" cy="28" r="11" fill="#fde68a"/>'
    '<path d="M45 30C45 41 67 41 67 30Z" fill="#ffffff"/>'
    '<path d="M44 23L60 8L73 25Z" fill="#dc2626"/>'
    '<circle cx="73" cy="25" r="4" fill="#ffffff"/>'
    '<rect x="118" y="42" width="16" height="14" rx="3" fill="#16a34a"/>'
    '<path d="M126 42V56M118 49H134" stroke="#facc15" stroke-width="2.5"/>'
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

.tuyet-lop {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.bong-tuyet {{ position: absolute; top: -12px; color: rgba(255, 255, 255, .82); animation: roi linear infinite; user-select: none; }}
@keyframes roi {{
  0% {{ transform: translate3d(0, -10vh, 0) rotate(0deg); opacity: 0; }}
  12% {{ opacity: .9; }}
  100% {{ transform: translate3d(28px, 108vh, 0) rotate(360deg); opacity: .25; }}
}}

.santa-nen {{ position: fixed; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
.santa-bay {{
  position: fixed; bottom: 18px; left: -180px; display: flex; align-items: center; gap: 8px;
  opacity: .34; filter: drop-shadow(0 6px 14px rgba(0, 0, 0, .35));
  animation: santa-luot 22s linear infinite; user-select: none;
}}
.santa-svg {{ width: 112px; height: auto; }}
.santa-nho {{
  position: fixed; top: 14%; right: 4%; font-size: 64px; opacity: .14;
  transform: rotate(-10deg); animation: santa-nhap-nho 4.5s ease-in-out infinite; user-select: none;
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
    st.markdown(
        f'<div class="tuyet-lop" aria-hidden="true">{bong_tuyet}</div>'
        f'<div class="santa-nen" aria-hidden="true">'
        f'  <div class="santa-nho">🎅</div>'
        f'  <div class="santa-bay">{SANTA_SVG}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    components.html(
        """
        <script>
        (function () {
          const doc = window.parent.document;
          if (!doc || !doc.body) return;
          if (window.parent.__noelSnowCursorBound) return;
          window.parent.__noelSnowCursorBound = true;

          const style = doc.createElement("style");
          style.id = "noel-cursor-style";
          style.textContent = `
            .noel-cursor-flake {
              position: fixed; pointer-events: none; z-index: 9999; color: #ffffff;
              text-shadow: 0 0 8px rgba(186, 230, 253, 0.9); user-select: none;
              transform: translate(-50%, -50%) scale(0.7);
              transition: transform 0.75s cubic-bezier(.22,1,.36,1), opacity 0.75s ease-out;
              opacity: 0.95;
            }
          `;
          doc.head.appendChild(style);

          let lastSpawn = 0;
          doc.addEventListener("mousemove", function (e) {
            const now = performance.now();
            if (now - lastSpawn < 55) return;
            lastSpawn = now;

            const flake = doc.createElement("span");
            flake.className = "noel-cursor-flake";
            flake.textContent = Math.random() < 0.2 ? "✦" : "❄";
            flake.style.left = e.clientX + "px";
            flake.style.top = e.clientY + "px";
            flake.style.fontSize = (12 + Math.random() * 10).toFixed(0) + "px";
            doc.body.appendChild(flake);

            requestAnimationFrame(() => {
              const dx = (Math.random() - 0.5) * 34;
              const dy = 26 + Math.random() * 34;
              flake.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) rotate(${Math.random() * 140}deg) scale(1.15)`;
              flake.style.opacity = "0";
            });

            setTimeout(() => flake.remove(), 780);
          }, { passive: true });
        })();
        </script>
        """,
        height=0,
    )


def doc_bi_mat(ten, mac_dinh=None):
    try:
        val = st.secrets.get(ten, mac_dinh)
        if val is not None:
            return val
    except Exception:
        pass
    return os.environ.get(ten, mac_dinh)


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

if not KHOA_API:
    st.error(
        'Chưa có khóa API. Vào **Settings → Secrets** của ứng dụng trên Streamlit '
        'và dán dòng: `GEMINI_API_KEY = "khóa-của-bạn"` rồi bấm **Save**.'
    )
    st.stop()


@st.cache_resource
def tao_client(khoa):
    return genai.Client(api_key=khoa.strip())


@st.cache_data
def tao_huong_dan():
    prompt_file = THU_MUC / "prompt.md"
    so_tay_file = THU_MUC / "so-tay.md"
    prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.is_file() else ""
    so_tay = so_tay_file.read_text(encoding="utf-8") if so_tay_file.is_file() else ""
    return f"{prompt}\n\nSỔ TAY CHÍNH SÁCH KHÁCH HÀNG\n\n{so_tay}".strip()


def goi_gemini(client, models_thu, system_instruction, lich_su_tin_nhan):
    contents = []
    for tin in lich_su_tin_nhan[1:]:
        vai = "user" if tin["vai"] == "user" else "model"
        contents.append(
            types.Content(
                role=vai,
                parts=[types.Part.from_text(text=tin["noi_dung"])],
            )
        )

    loi_cuoi = None
    for ten_model in models_thu:
        try:
            resp = client.models.generate_content(
                model=ten_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction or None,
                    temperature=0.4,
                ),
            )
            van_ban = (getattr(resp, "text", None) or "").strip()
            if van_ban:
                return van_ban, None
            loi_cuoi = f"Model {ten_model} trả về rỗng."
        except Exception as loi:
            loi_cuoi = f"{ten_model}: {type(loi).__name__}: {loi}"
            print("Gemini API error:", ascii(loi_cuoi))
            if "API_KEY_INVALID" in str(loi) or "PERMISSION_DENIED" in str(loi):
                break

    return None, loi_cuoi


client = tao_client(KHOA_API)
HUONG_DAN_GOC = tao_huong_dan()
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
    st.info(f"Cuộc trò chuyện đã dài. Bạn tải lại trang để bắt đầu lại hoặc gọi {HOTLINE} nhé.")
    st.stop()

cau_hoi = st.chat_input(GOI_Y_O_NHAP, max_chars=500) or cau_hoi

if cau_hoi:
    gio_hoi = bay_gio()
    st.session_state.tin_nhan.append({"vai": "user", "noi_dung": cau_hoi, "gio": gio_hoi})
    hien_tin("user", cau_hoi, gio_hoi)

    if la_lenh_tat_noel(cau_hoi):
        st.session_state.che_do_noel = False
        st.session_state.loi_gan_nhat = None
        tra_loi = "Đã tắt nền và hiệu ứng Noel. Mình vẫn sẵn sàng hỗ trợ bạn nhé!"
    else:
        if co_chu_de_noel(cau_hoi):
            st.session_state.che_do_noel = True

        huong_dan_hien_tai = HUONG_DAN_GOC
        if st.session_state.che_do_noel:
            huong_dan_hien_tai += (
                "\n\nNGỮ CẢNH MÙA LỄ: Người dùng đang trò chuyện trong chủ đề Giáng sinh/Noel. "
                "Hãy giữ đúng sự thật và chính sách trong Sổ tay, chỉ thêm lời chúc/không khí Noel ngắn gọn, thân thiện."
            )

        models_thu = [MODEL] + [m for m in MODEL_DU_PHONG if m != MODEL]
        with st.spinner("Đang trả lời..."):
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
    'không gửi số thẻ, mật khẩu, mã OTP hay thông tin cá nhân thật.</div>',
    unsafe_allow_html=True,
)
