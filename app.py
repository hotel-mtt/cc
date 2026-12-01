# =============================================================================
#  Mitra CC Reporter  v7  — Claude-only · Mobile First
#  Dual Input Mode: Expedia/TAAP  OR  Non-Expedia (Payment Receipt)
# =============================================================================
#  Perubahan utama v7:
#   • Fix error 404 "model claude-sonnet-4-5 was not found" → model baru +
#     fallback otomatis + bisa di-override lewat secrets [anthropic] model
#   • OpenAI dihapus — hanya Claude (Anthropic)
#   • CSS sekarang benar-benar menempel ke widget (st.container(key=...)),
#     bottom-nav fixed, login card, dsb.
#   • Bug fix: zona waktu WIB, kolom Room Nights dashboard tidak sinkron,
#     prefill Non-Expedia tidak muncul, deteksi duplikat salah karena field
#     kosong, escape HTML, form reset, cache Google Sheets.
# =============================================================================
import base64, hashlib, hmac, html, io, json, re, time, warnings
from datetime import datetime, date
from zoneinfo import ZoneInfo

import streamlit as st
import gspread
from google.oauth2.service_account import Credentials
from PIL import Image

try:
    import pypdfium2 as _pdfium
    _PDF_OK = True
except ImportError:
    _PDF_OK = False

try:
    from streamlit_cookies_controller import CookieController
    _COOKIE_OK = True
except ImportError:
    _COOKIE_OK = False

st.set_page_config(page_title="Mitra CC Reporter", page_icon="💳",
                   layout="centered", initial_sidebar_state="collapsed")

# ─── Konstanta ────────────────────────────────────────────────────────────────
APP_VERSION  = "v7"
TZ           = ZoneInfo("Asia/Jakarta")
COOKIE_NAME  = "cc_report_auth"
# Urutan model yang dicoba. Model pertama yang tersedia akan dipakai & diingat.
# Override di secrets:  [anthropic]  model = "claude-xxx"
MODEL_CANDIDATES = ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"]
MAX_PDF_PAGES = 6
LOGO_B64 = "iVBORw0KGgoAAAANSUhEUgAAAFAAAABQCAIAAAABc2X6AAABCGlDQ1BJQ0MgUHJvZmlsZQAAeJxjYGA8wQAELAYMDLl5JUVB7k4KEZFRCuwPGBiBEAwSk4sLGHADoKpv1yBqL+viUYcLcKakFicD6Q9ArFIEtBxopAiQLZIOYWuA2EkQtg2IXV5SUAJkB4DYRSFBzkB2CpCtkY7ETkJiJxcUgdT3ANk2uTmlyQh3M/Ck5oUGA2kOIJZhKGYIYnBncAL5H6IkfxEDg8VXBgbmCQixpJkMDNtbGRgkbiHEVBYwMPC3MDBsO48QQ4RJQWJRIliIBYiZ0tIYGD4tZ2DgjWRgEL7AwMAVDQsIHG5TALvNnSEfCNMZchhSgSKeDHkMyQx6QJYRgwGDIYMZAKbWPz9HbOBQAAAPqElEQVR42uWce3BdxXnAv293zzn3rWs9rQeWbOMHrmIwfhDz9sSkvGIgbkILHWgBkyEzJk7STmlxMoTUMMOkTTNtSkJITUpDw8NN68KkBRssxyaZUMVg60oELFl+COutK+le6d5zdvfrH+dKvpIl3XPtK1zUM2dGo6OjPfvb77G737e7CGMXY0xrDQDV1dV33333LbfcsmLFimg0yhhDRPgkXESktY7H483Nza+++uoLL7zQ0dGRjQbZtABgGMb27du7urpoTlydnZ2PPvqoYRjjgBNoKysrDxw44L4qpVRKaa0/iZxaa6WUlNL99cCBA5WVlWeYXY0tKytrbm4mItu2P6GcU5Lbtk1EsVistLQUERljwDlHxD179ri0NOcuF+qNN95ARM45AMCWLVvmKm028wMPPAAAGAwGm5qaamtriWiCZc+hS2uNiMePH6+vr2e33XZbXV3dHKZ1/RQR1dXVbdq0SWzevNmVe+5eDkATAQBmPcmUODs9NQEQ6azvZDEgy6qIpy6aiDZv3ozt7e2uPs9cZ03EZnyBCAoLrYg4wgxUBBqBeQdGxPb2dkylUpZl5bABAobQn7L3neprGxwZdqSjCQF8nBVZxrJ5weuqS3yC52yUPAQLxADTBG2Dzf3J/xm2+x2dAgDBTMGs8sDiFSXXG8yXFzMApFIpdA06p2wPftT/17/5sHvURgAc+wcCIgICuDgaePLKSxYVBRQRPz9mGpPpi119b3c8Fxl9RVMKYPyLmbfmB5dsXvJ4VWg5AaFn3SaiHMAubdvgyJ++8a4kCAh2trEjwpAtKwLWP26orwn5z4dZAzCAtJZfamlr6n75DmsX8ggAn2TGCDgqh0Jm6YMrdxZZFe4Tj8AsZ3sDwMsffpRwVFBwqUnR5FtqipiiZ8Te1hDrGklzRO3BBU5JiwC2Vne+d+TnHx25LdDAeUgRaJKaVPatSPqNosH06X0nn0VAyudzOYA5IgG09CcsziTp6V6TmoIGP5VIbWuI9Y7aLH9mGlOo+5ve3d0b/3TghA8GbeIIU5ejtLR46Gj8VymZYMgIqADAbhm20kmpcnojRRQ2RNvQyMMNTfkyk2tdAFtih3d1dZaZPh/1Yw4GYshTMpFw+iZ2kecnYVfIBvOkNpIoYorWwZFtDbH+lFdmGvMUW1uaXjj9UblpOlojUJ7KAQUDJknpIQeZpzq49vxBPLmtITaQdnIyu7Qc8S8+aHn21Mly05SZsQ15Y83bWzAvnu2j1mHvJUpNRZZ4fyC5raEpnovZdemPt37wvePt47T5hjkKDMwM1tsx0nsqaVh8erc1BXNLf3JbQ2wGZkkkEP+mvfXJttayibQ4K+rsWcKA0PZO38iQww302KAuc3N/YltDbHAqZpf26ZPHv3H0g1LTPKtFvDs8youceSmScXRGZFNDp5NWnOfPvH8ys0v7k45Tf/67lmLD1HROHXc2KBZQwkBKE5gsMWA3NXQppVmezLG+xLb9sUE7w+zSvtx5euv7TUVC0LnTnotuM09OgQA0GBYb7E7FftkNRIxBXsxNfYmvNsSGbAcRBeJrPd0PNh8OcoHnYobnNzfO2WzkMiOQBsPH+ztGmg92ozsD9swctcSRvsRX9sccR+8f6Lv3yLsWYxxRw8d9CW9uIUNGmgwf6zmefF/0XHJluZJeKyw1RSzxfk/y3gPvNpqDACCQzdhF4wUDpomCJA2GxU63DnOBS68oU472amIKRBD36F7moI/znAOSC6HS03yfCEyLdfxuqLWxT5gspzETACdMCXUsPGoIJuAcp1MfEzCBO8mfKGcCw2InYvG2Q/2GNROzS5sW+kRRSjFCggvG6r0fns57GxZrPzzQfnhgBmZG4HB9IjLqMM0uNG2+Kk1TMrcd6j8Ri0/JjACawYlIyuaaE3qnxQsLTDP20sJkRxv7TrUMGhY7u6Id4dSoUN5p0Y17EOGFlHBOX2+wD97p7To6LMeCS67pxi05ZEqRj2wJQAHV+XxydpgLA8wZakdd7BhfWFrZl3IEQ7fqQ5bMaywlELvt9DcWXXxPVXXccfgshPcLmV7hgm2tr7u5tqw/5RgMJSOba/QsJ4HYbdsPL6j7eu38hFL5JTPwQgDbUhPA41cuu666eCDlcAbacz0MxG7bvq+65jvL692O8P+0DWc3NEd84srl6yqi8bQ0vEnJpf3D+ZXfX1GvSCPgBfbS6O0lrQkAtAaf4E9dc8makqJESnKGOWl7bHtTecWP6i8FyHdggtN2JESg9blKGD2Bux9lCJooZIi/vXbFumh00HHE9AIzEHsdZ2NJ6U8+dalAJABWkD5Ya0CEqSaxhVTp8Zk8Q1REIVM8u2pljeVLKjUls4Gsz3HWR6M/XbnKx3juPIjHSylgjKRUJ0+dbRysgA5QZ7UmR1RElZbvpytXBTgfktLAzIIv184NxG4nfWk4/OKll4eFKEzmkQikAs6dxkPxDTcNrLlq+GuPkONk6zbzwIvuaCLf6rjMl0eKdq9ac3Eg0GWnE1KmtU5rPSidbtu+obj03y5bU2KY50GbqRsgZKgET734yuDn/kDFmpHx9L/8TPf0AmPjzAIK5rXOsiIizrkiWhUp2rd2/c6Ok6/39XakUwJxkT9wR8X8O+dXgYdU+7T+FrnUtiYFACAVCIO0Tn7z26m/+z6GQlAUocEhsXY1qygHIhhb0CFgli73A0Rca81YSIittQu31i5MacUAzbHPE0D+tOhmz0aceMgsNZkftEZhyGPtiYf/TO7dh6UloDVognTa9+B9yDkoBe6CpUJ2S1ktT1IOf/2R9N63ABE4Z4gkpdSagHyMm4xpIjVxuYgXy2LIGXICNSIHbTVSX7Lx/kuenuevBsZG//WlwRtulfsPYFlpxmnF4+IzG3x3bAKtx2lnRcIIoD5sTf1oZ3rn86mNG3xb7rM2bkAhBABoTaTBXRGXoxDm4rkRCE1KaluSDUQhs2R59Jo15bcvLF4HAPJo68jjT9o/343BIBYVgZSACFJiMBh6ake29XoFPhfzUhKDQTQN57/3OK+/Obp6lfnFz1u33sSrq3DcnSoN6DqdKUZWUqeTThwANCmOwsfDJf7qCv/FiyKrF5esj1gVACA7O1PP/FP6x/9M/QM4bx5oDUoBAHBOff3BH3xPLF+arcyeJZwnMWnNly3ly5aqw0ewuBiklIfelb/+zehT3zWuXm/e9FnjqvX8ohoQfJKHyywEIg0I832LP12+udhXEzHLiv0XlQTror7q8YrYhw+nX9plv/IfdLIDIxGcF82gAoBhUGeX9dAW/71/DFJN+IpLM8MaD7cCKUet+Oprx7oTPmPaUCNnOJq0b1xb84u/2qClYoLbb+0fuv2LGAiAYWScpG1TMgmasKyU168w1q0Ra1eL5ctYdSUaRm6v39fvNDfbB38lGw6oQ4dhOIHhEFgWKHVmOGUY1N1j3Hpj5IXnEBmwybpDRGJW/LPW5oZrQ889k/jyNkgkMRIGxwHOMRoFAEil5C/flm/uAyEwGmVVlaz2Il67gNVUs/IyLCpCn0VS6mRCDwzozi59/KQ+dly3n6DuHkinwTQxEIDSYlAapMwauBnU3SM2bgjvfAZdNZ5KkKKAXhqzmZXy3bGJ1y4Yfugr+kgMS4oBcdzGMBzKDHQdR394VDW3OFIBETAExjN/0jqj6oyBIdC0MBiEcDjzXKoJTYyoO7vMOzZFfvw0BvygNUzjF0WBHfQZLeeglHH5ZdE9rya/9UR65/OgFEYimbHu+FSGMfD7MRDIjOVc5STK/Dr+0L1d1MnTUQGjozSa8n9ta3DHY4g4A22BJw+TfQHnoDULh8PfeTKy+2VxzVUUH6ShIUAEITL65mIoBVKBlKAUKAVag5r40BX1pDGlEKCJenqxrCz0/LOhJ76FboEz9nlslgR8RtmIQCnzqvXR/3wl/LPnxPXXUjpNvX2QTgNjIARw7mnC7/ZhnIMQGRfY2wuc+7Y+FN33X77bPwdKZQb+MweSZj3y7dZSa0C0br7RuvlGp/FQete/23ve0q1tkEqBEGhZZ8jPrrGrz0qB45Btg3TAMNmiWvOWG617/shcsjRjJpx7ipydZ1w6v6G1UsCYsXqVsXoVffMvnUPvOQfelu/8Vh1tpe4eSiRBOqD1hO8hADIwDAwFcX4FX7yQX/YpY/0684p1LBgCAFAaGHqk9S7hAmVI3GppDUTo85nrrzDXXwEANDKqTp/Wp7t0Tw/19NLwsE6lCDSaFoZDWFLM5lfwqipRVYV+/3hhvYljh3peu3z+phL/Au9LTMXHBnv2RAo0AWlgDAN+sXgRLF6U81+T6f7eZNvJRFPbUOPJRFPSiV9acfNYLQsETLOUrUUEjhmvOd7xABBpBOxMftg10iqYaavRETk47PQO2T1xu3PQ7ko6/Y5OcxQG9weNojO1xEKq9Ow7NsSs8Sxvir/5i2PfDZrFWks3jsmQMRQcDYP5TB4gd98dqbyzQl5Cc2507uPMdHJmBYxoQBRlI9HYinTKnzNPCdMsWfMMrXxmdXSuqhVw6SECABiCmYID5V51XsD28I6B+cZjZuYlAoOzkrAJWs9QMgKgpvKIBQAFWYnkxjq8jWYxr0l7jqGl0gQAl9XNA6lnypkgEMHVy8sLJWiBpvdAV+FUemxGec91C0FMv4oD0bZ1WXnw9rU1bjDg/IGLfTWYQ/tQk/KLopBZkpdi59rzwFBpWr+07E8+s3h0YNQ0JgdVGSJnKBPpb9+5siRsKU3nmT9AZACwKLo26psvdZohm6ZiIiWHlxVfbfGgJg2FAnaRNNE/3Ld24xUXJXpHlCbB0b05Q1uqZP/Iw1+o/9INS5Sm8xcvAhJpv4h8tnZrSiWllgyFG8HMukXCHigLLLy+5n4Cyit1nnuj1nhwy5b6sZfe++HrR/sHRsczhReVBx/ZXP/l31+qibBwOxCJNCL7bdfu14///bDdN3nfErIF4ZWfX/JYqb82741aXrbiQdbWwtMDow2xrqNdw4KxFTWR636voihgFmoT3sSeSSOwYbv3aPzXw3aP1DaRZigM7isPLFoy70oEzIsW3K14Hjdbut5XT6W0BdHkGeQ8Q1+dn2wR29vbWWNjo7td3kvIgTMkIqlJKpKKlCYimCVaV3XdtMNZt4Y8ZesebNDY2Mh27dqFmIf1IaJgZ5zWbJ/wMZ5SmnizfPMDLuOuXbswGAzGYrEFCxb8f9kSn0wmd+zYgYhKKZijl1IKEXfs2JFMJjPHWuzdu3duH2uxZ8+ezLEW4weXtLS0zNWDS5qbm8vKynA8Tev+qKqqOnjw4Nw/mmYsrjY3Dx/avn37pMOHshNgmTOYampq7rrrrrl6vNT/AgHg96zADI9eAAAAAElFTkSuQmCC"
LOGO_IMG = f"data:image/png;base64,{LOGO_B64}"

ISSUERS = ["", "Ade Puspitasari", "Farras Mahmud", "Meijika",
           "Muhammad Geraldi Jagaddhita", "Nur Anissa Firda Aulia", "Riega Wisudhantara",
           "Rifyal Tumber", "Selvy Anggraini", "Shaiful Baldy", "Veronica Novi Heri",
           "Rida Manora Nasution"]
SUPPLIERS = ["Direct To Hotel", "Direct To Supplier"]

COLS = ["Timestamp Input", "Supplier", "Booking ID", "Booking Date", "Issued Date",
        "Hotel", "Check-in", "Room x Night", "Room Nights", "Total (Rp)", "Check-out", "Guest Name",
        "Kartu Kredit", "Issuer", "PIC", "No. BC", "Nama Kegiatan", "Catatan"]
ROW_KEYS = ["timestamp_input", "supplier", "booking_id", "booked_on", "issued_on", "hotel",
            "checkin", "qty", "room_nights", "room", "checkout", "name", "card", "issuer", "pic",
            "no_bc", "nama_kegiatan", "notes"]

esc = lambda v: html.escape(str(v if v is not None else ""))


# ─── Secrets helper ───────────────────────────────────────────────────────────
def _secret(section, key, default=""):
    try:
        v = st.secrets[section][key]
        if v and "GANTI" not in str(v) and "PASTE" not in str(v):
            return v
    except Exception:
        pass
    return default


# ═══════════════════════════════════════════════════════════════════════════════
#  AUTH
# ═══════════════════════════════════════════════════════════════════════════════
def _get_password():           return _secret("auth", "password")
def _get_dashboard_password(): return _secret("auth", "dashboard_password") or _get_password()

def _ttl_hours():
    try:    return float(_secret("auth", "session_ttl_hours", 8) or 8)
    except Exception: return 8.0

def _safe_eq(a, b):
    return hmac.compare_digest(hashlib.sha256(a.encode()).digest(),
                               hashlib.sha256(b.encode()).digest())

def _check_pw(c):      p = _get_password();           return bool(p) and _safe_eq(c or "", p)
def _check_dash_pw(c): p = _get_dashboard_password(); return bool(p) and _safe_eq(c or "", p)

def _make_token():
    pw, ts = _get_password(), str(int(time.time()))
    return f"{ts}:{hmac.new(pw.encode(), (pw + ts).encode(), hashlib.sha256).hexdigest()}"

def _verify_token(token):
    if not token or ":" not in str(token): return False
    try:
        ts_str, sig = str(token).split(":", 1)
        if time.time() - int(ts_str) > _ttl_hours() * 3600: return False
        pw = _get_password()
        exp = hmac.new(pw.encode(), (pw + ts_str).encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, exp)
    except Exception:
        return False

# CookieController adalah komponen → dibuat sekali per run (bukan disimpan di session_state)
_cookies = None
if _COOKIE_OK:
    try: _cookies = CookieController(key="cc_cookie_ctrl")
    except Exception: _cookies = None

def _cookie_get(name):
    try: return _cookies.get(name) if _cookies else None
    except Exception: return None

def _cookie_set(name, val, max_age):
    try:
        if _cookies: _cookies.set(name, val, max_age=max_age)
    except Exception: pass

def _cookie_remove(name):
    try:
        if _cookies: _cookies.remove(name)
    except Exception: pass


# ─── CSS login ────────────────────────────────────────────────────────────────
_BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html,body,[data-testid="stAppViewContainer"]{font-family:'Inter',system-ui,sans-serif}
[data-testid="stAppViewContainer"] *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded){font-family:'Inter',system-ui,sans-serif}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],#MainMenu,footer,
header[data-testid="stHeader"],[data-testid="stDecoration"],[data-testid="stToolbar"]{display:none !important}
*{-webkit-tap-highlight-color:transparent}
"""

def _login_css():
    st.markdown(f"""<style>{_BASE_CSS}
[data-testid="stAppViewContainer"]{{background:linear-gradient(160deg,#dce8f5 0%,#edf2f7 60%,#e8edf4 100%)}}
.block-container{{max-width:440px !important;padding-top:max(32px,9vh) !important}}
.st-key-login_card{{background:rgba(255,255,255,.88);border:1px solid #fff;border-radius:22px;
  padding:30px 26px 22px;box-shadow:0 10px 40px rgba(80,120,170,.20),0 2px 6px rgba(0,0,0,.05)}}
.st-key-login_card .stTextInput input{{height:48px;font-size:16px;border-radius:12px}}
.st-key-login_card [data-testid="stFormSubmitButton"] button{{height:48px;border-radius:12px;
  background:#191d3a;border:none;color:#fff;font-weight:700}}
.st-key-login_card [data-testid="stFormSubmitButton"] button:hover{{background:#2a3060;color:#fff}}
.lg-logo{{width:58px;height:58px;border-radius:16px;margin:0 auto 14px;background:#fff;padding:4px;
  box-shadow:0 2px 10px rgba(0,0,0,.08);border:1px solid rgba(0,0,0,.06)}}
.lg-logo img{{width:100%;height:100%;object-fit:contain;border-radius:11px}}
.lg-title{{text-align:center;font-size:21px;font-weight:800;color:#111827;letter-spacing:-.3px}}
.lg-sub{{text-align:center;font-size:13px;color:#6b7280;margin:4px 0 18px}}
.lg-foot{{text-align:center;font-size:11px;color:#9ca3af;margin-top:6px}}
</style>""", unsafe_allow_html=True)


def _app_login_wall():
    if not st.session_state.get("_auth_ok"):
        tok = _cookie_get(COOKIE_NAME)
        if tok and _verify_token(tok):
            st.session_state["_auth_ok"] = True
            st.session_state["_auth_login_time"] = time.time()

    if st.session_state.get("_auth_ok"):
        if time.time() - st.session_state.get("_auth_login_time", 0) < _ttl_hours() * 3600:
            return True
        st.session_state["_auth_ok"] = False
        _cookie_remove(COOKIE_NAME)

    _login_css()
    with st.container(key="login_card"):
        st.markdown(f"""<div class="lg-logo"><img src="{LOGO_IMG}" alt="Mitra"></div>
<div class="lg-title">Welcome Back</div>
<div class="lg-sub">Masuk ke CC Reporting · Mitra Tours &amp; Travel</div>""", unsafe_allow_html=True)
        if not _get_password():
            st.error("Password aplikasi belum diatur di secrets `[auth] password`.")
        with st.form("login_form", border=False):
            pw = st.text_input("Password", type="password", placeholder="Password",
                               label_visibility="collapsed")
            ok = st.form_submit_button("Sign in", width="stretch")
        if ok:
            if _check_pw(pw):
                st.session_state.update(_auth_ok=True, _auth_login_time=time.time())
                _cookie_set(COOKIE_NAME, _make_token(), int(_ttl_hours() * 3600))
                st.rerun()
            else:
                st.error("Password salah. Coba lagi.")
        st.markdown(f'<div class="lg-foot">Sesi aktif {int(_ttl_hours())} jam</div>', unsafe_allow_html=True)
    st.stop()


def _dashboard_login_wall():
    if st.session_state.get("_dash_auth_ok"):
        return True
    with st.container(key="dash_login"):
        st.markdown("""<div style="text-align:center;font-size:28px;margin-bottom:4px">🔒</div>
<div style="text-align:center;font-size:17px;font-weight:800;color:#191d3a">Dashboard</div>
<div style="text-align:center;font-size:12px;color:#9e9e9e;margin:2px 0 14px">
Akses dashboard terpisah dari login utama</div>""", unsafe_allow_html=True)
        with st.form("dash_login_form", border=False):
            pw = st.text_input("Password dashboard", type="password",
                               placeholder="Password dashboard", label_visibility="collapsed")
            ok = st.form_submit_button("Masuk ke Dashboard", type="primary", width="stretch")
        if ok:
            if _check_dash_pw(pw):
                st.session_state["_dash_auth_ok"] = True
                st.rerun()
            st.error("Password salah. Coba lagi.")
    return False


_app_login_wall()


# ═══════════════════════════════════════════════════════════════════════════════
#  GLOBAL CSS (setelah login)
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(f"""<style>{_BASE_CSS}
:root{{--navy:#191d3a;--blue:#1668e3;--muted:#8a8fa3;--line:#e6e8ee;--bg:#f2f3f7}}
[data-testid="stAppViewContainer"]{{background:var(--bg)}}
html,[data-testid="stMain"]{{scroll-padding-bottom:110px}}
.block-container{{max-width:520px !important;
  padding:12px max(12px,env(safe-area-inset-left)) calc(110px + env(safe-area-inset-bottom)) !important}}

/* inputs */
.stTextInput input,.stNumberInput input,[data-testid="stDateInput"] input{{
  font-size:16px !important;border-radius:12px !important;min-height:46px}}
[data-testid="stSelectbox"] div[data-baseweb="select"]>div{{border-radius:12px !important;min-height:46px}}
label[data-testid="stWidgetLabel"] p{{font-size:12px !important;font-weight:600 !important;color:var(--navy) !important}}
.stButton button,[data-testid="stFormSubmitButton"] button{{border-radius:12px;min-height:46px;font-weight:600}}
.stButton button[kind="primary"],[data-testid="stFormSubmitButton"] button[kind="primary"]{{
  background:var(--blue);border-color:var(--blue);color:#fff;
  box-shadow:0 4px 14px rgba(22,104,227,.28);transition:background .15s,box-shadow .15s,transform .05s}}
.stButton button[kind="primary"] *,[data-testid="stFormSubmitButton"] button[kind="primary"] *{{color:inherit !important}}
.stButton button[kind="primary"]:hover,[data-testid="stFormSubmitButton"] button[kind="primary"]:hover{{
  background:#1255c0;border-color:#1255c0;color:#fff}}
.stButton button[kind="primary"]:active{{transform:scale(.99)}}
.stButton button[kind="primary"]:focus:not(:active){{color:#fff;border-color:#1255c0}}
/* tombol disabled: abu-abu jelas, bukan biru pudar */
.stButton button:disabled,.stButton button[disabled],
[data-testid="stFormSubmitButton"] button:disabled{{
  background:#e6e8ee !important;border:1px dashed #c9cdd8 !important;color:#8a8fa3 !important;
  box-shadow:none !important;cursor:not-allowed !important;opacity:1 !important}}
.stButton button:disabled *{{color:#8a8fa3 !important}}
/* tombol sekunder & tertiary */
.stButton button[kind="secondary"]{{background:#fff;border:1px solid var(--line);color:var(--navy)}}
.stButton button[kind="secondary"]:hover{{border-color:#b6cdf0;color:var(--blue);background:#f7faff}}
.stButton button[kind="tertiary"]{{color:var(--muted)}}
.stButton button[kind="tertiary"]:hover{{color:var(--navy)}}
/* petunjuk field yang belum diisi */
.need{{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:5px;margin:-4px 0 6px;
  font-size:11px;color:var(--muted)}}
.need span{{background:#fff4e5;color:#b45309;border:1px solid #fcd9a8;border-radius:20px;padding:2px 9px;font-weight:600}}
[data-testid="stVerticalBlockBorderWrapper"]{{border-radius:16px}}
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]){{background:#fff}}

/* header */
.app-header{{background:var(--navy);border-radius:18px;padding:12px 14px;display:flex;align-items:center;
  gap:11px;margin-bottom:12px;box-shadow:0 6px 18px rgba(25,29,58,.18)}}
.ah-logo{{width:42px;height:42px;border-radius:12px;background:#fff;padding:3px;flex-shrink:0}}
.ah-logo img{{width:100%;height:100%;object-fit:contain;border-radius:9px}}
.ah-title{{font-size:16px;font-weight:800;color:#fff;line-height:1.2}}
.ah-sub{{font-size:11px;color:#a5a9c0;margin-top:1px}}
.ah-badge{{margin-left:auto;font-size:10px;font-weight:700;padding:4px 10px;border-radius:20px;white-space:nowrap;
  background:#241634;color:#d8b4fe;border:1px solid #6b21a8;display:flex;align-items:center;gap:5px}}
.ah-badge::before{{content:'';width:6px;height:6px;border-radius:50%;background:#4ade80}}

/* bottom nav */
.st-key-bottom_nav{{position:fixed;left:0;right:0;bottom:0;z-index:1000;background:rgba(255,255,255,.97);
  backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-top:1px solid var(--line);
  box-shadow:0 -6px 24px rgba(0,0,0,.06);padding:6px 8px calc(6px + env(safe-area-inset-bottom))}}
.st-key-bottom_nav [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap !important;gap:4px !important;
  max-width:520px;margin:0 auto}}
.st-key-bottom_nav [data-testid="stColumn"],.st-key-bottom_nav [data-testid="column"]{{
  min-width:0 !important;flex:1 1 0 !important;width:auto !important}}
.st-key-bottom_nav button{{min-height:52px !important;border-radius:12px !important;padding:2px !important;
  border:none !important;box-shadow:none !important}}
.st-key-bottom_nav button p{{font-size:11px !important;font-weight:600 !important}}
.st-key-bottom_nav button[kind="tertiary"]{{color:var(--muted) !important}}
.st-key-bottom_nav button[kind="primary"]{{background:#eef2fb !important;color:var(--navy) !important}}

/* mode toggle */
.st-key-mode_toggle{{background:#e4e6ec;border-radius:14px;padding:4px}}
.st-key-mode_toggle [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap !important;gap:4px !important}}
.st-key-mode_toggle [data-testid="stColumn"],.st-key-mode_toggle [data-testid="column"]{{min-width:0 !important;flex:1 1 0 !important}}
.st-key-mode_toggle button{{min-height:40px !important;border:none !important;box-shadow:none !important}}
.st-key-mode_toggle button[kind="tertiary"]{{color:var(--muted) !important}}
.st-key-mode_toggle button[kind="primary"]{{background:#fff !important;color:var(--navy) !important;
  box-shadow:0 1px 4px rgba(0,0,0,.12) !important}}

/* dashboard login */
.st-key-dash_login{{background:#fff;border:1px solid var(--line);border-radius:18px;padding:22px 20px;
  max-width:340px;margin:24px auto 0;box-shadow:0 6px 20px rgba(0,0,0,.06)}}

/* file uploader */
[data-testid="stFileUploaderDropzone"]{{border:1.5px dashed #b8cde0;background:#f5f8fc;border-radius:14px}}

/* generic */
.sec-lbl{{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;color:var(--muted);margin:2px 0 8px}}
.card-ttl{{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px}}
.card-ttl b{{font-size:14px;color:var(--navy)}}
.card-ttl span{{font-size:11px;color:var(--muted)}}
.pill{{font-size:10px;font-weight:700;padding:3px 9px;border-radius:20px;white-space:nowrap}}
.pill-blue{{color:#1e3a6e;background:#e8f0fe;border:1px solid #b6cdf0}}
.pill-yellow{{color:#7a5c00;background:#fef9c3;border:1px solid #fcd34d}}
.pill-violet{{color:#6b21a8;background:#faf5ff;border:1px solid #e9d5ff}}

.stat-row{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:12px}}
.stat{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px}}
.stat-v{{font-size:18px;font-weight:800;color:var(--navy);line-height:1.15;word-break:break-word}}
.stat-l{{font-size:10px;color:var(--muted);margin-top:3px;font-weight:600;text-transform:uppercase;letter-spacing:.3px}}

.res-sum{{display:grid;grid-template-columns:repeat(4,1fr);text-align:center;gap:4px;margin:4px 0 10px}}
.res-sum b{{display:block;font-size:22px;color:var(--navy)}}
.res-sum span{{font-size:10px;color:var(--muted)}}
.g{{color:#1e9e5a !important}}.r{{color:#e53935 !important}}.y{{color:#d97706 !important}}

.fi{{background:#fff;border:1.5px solid var(--line);border-radius:14px;padding:11px 12px;margin-bottom:8px}}
.fi.ok{{border-color:#86efac;background:#f5fdf8}}.fi.err{{border-color:#fca5a5;background:#fff6f6}}
.fi.skip{{border-color:#fcd34d;background:#fffdf0}}
.fi-top{{display:flex;align-items:center;gap:8px}}
.fi-name{{flex:1;min-width:0;font-size:12px;font-weight:600;color:var(--navy);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.fi-grid{{display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;margin-top:8px;padding-top:8px;border-top:1px solid #eef0f4}}
.fi-k{{font-size:9px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.3px}}
.fi-v{{font-size:12px;color:var(--navy);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.fi-note{{margin-top:7px;font-size:11px;padding:5px 9px;border-radius:8px}}

.list-row{{display:flex;align-items:center;gap:10px;padding:10px 12px;background:#fff;border-radius:12px;
  border:1px solid var(--line);margin-bottom:6px}}
.list-ic{{width:36px;height:36px;border-radius:10px;background:#f2f4f8;display:flex;align-items:center;
  justify-content:center;flex-shrink:0;font-size:16px}}
.list-main{{flex:1;min-width:0}}
.list-t{{font-size:13px;font-weight:600;color:var(--navy);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.list-s{{font-size:10px;color:var(--muted);margin-top:1px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.list-r{{text-align:right;flex-shrink:0}}
.list-amt{{font-size:12px;font-weight:700;color:var(--navy)}}
.list-ts{{font-size:9px;color:#b0b4c2;margin-top:1px}}

.footer{{margin-top:28px;padding:14px 0 6px;border-top:1px solid #dde0e7;display:flex;align-items:center;
  justify-content:space-between;gap:10px;flex-wrap:wrap}}
.footer img{{width:24px;height:24px;border-radius:6px;object-fit:contain;background:#fff}}
.footer a{{font-size:10px;font-weight:500;color:#616161;border:1px solid #e0e0e0;padding:4px 10px;
  border-radius:20px;background:#fff;text-decoration:none}}


/* baris yang TIDAK boleh menumpuk di mobile: container key "row_*" */
[class*="st-key-row_"] [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap !important;gap:6px !important}}
[class*="st-key-row_"] [data-testid="stColumn"],[class*="st-key-row_"] [data-testid="column"]{{
  min-width:0 !important;width:auto !important;flex:1 1 0 !important}}
[class*="st-key-row_"] [data-testid="stColumn"]:not(:first-child){{flex:0 0 48px !important}}
.st-key-row_log [data-testid="stColumn"]:not(:first-child){{flex:0 0 92px !important}}
[class*="st-key-row_"] button{{min-height:44px !important;padding:0 !important}}
.cc-row{{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #f1f2f5}}
@media (min-width:480px){{.stat-row{{grid-template-columns:repeat(4,1fr)}}}}
</style>""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  CLAUDE API  (satu-satunya provider)
# ═══════════════════════════════════════════════════════════════════════════════
def get_claude_key():
    return _secret("anthropic", "api_key") or st.session_state.get("claude_key_manual", "")

def _model_candidates():
    out = []
    for m in [st.session_state.get("_model_override"), _secret("anthropic", "model"),
              st.session_state.get("_working_model"), *MODEL_CANDIDATES]:
        if m and m not in out: out.append(m)
    return out

def active_model():
    return st.session_state.get("_working_model") or _model_candidates()[0]

def claude_call(system, messages, max_tokens=1000):
    """Panggil Claude. Jika model tidak ditemukan (404 / retired), otomatis coba model berikutnya."""
    import anthropic
    key = get_claude_key()
    if not key:
        raise ValueError("Anthropic API key belum diisi — buka tab Settings.")
    client = anthropic.Anthropic(api_key=key, max_retries=2, timeout=120)
    tried, last = [], None
    for model in _model_candidates():
        tried.append(model)
        try:
            resp = client.messages.create(model=model, max_tokens=max_tokens,
                                          system=system, messages=messages)
            st.session_state["_working_model"] = model
            return "".join(getattr(b, "text", "") for b in resp.content).strip()
        except anthropic.NotFoundError as e:
            last = e
            continue
        except anthropic.AuthenticationError:
            raise ValueError("API key Anthropic tidak valid / kadaluarsa. Periksa di Settings.")
        except anthropic.RateLimitError:
            raise ValueError("Batas pemakaian API tercapai. Coba lagi sebentar lagi.")
    raise RuntimeError(f"Model tidak tersedia ({', '.join(tried)}). "
                       f"Atur model yang valid di secrets [anthropic] model. Detail: {str(last)[:120]}")

def _extract_json(raw):
    m = re.search(r"\{[\s\S]*\}", raw or "")
    if not m: raise ValueError("Respons AI bukan JSON yang valid.")
    return json.loads(m.group())

def _img_blocks(images, text):
    c = [{"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}}
         for b64, mime in (images or [])]
    c.append({"type": "text", "text": text})
    return c


# ─── Prompts ──────────────────────────────────────────────────────────────────
_SYS = """You are a corporate hotel expense AI parser for credit card reporting.
Parse any document: Expedia TAAP receipt, Mitra Tours itinerary, hotel invoice.
Return ONLY a valid JSON object — no markdown, no explanation.
Keys: supplier, booking_id, booked_on (YYYY-MM-DD), issued_on (YYYY-MM-DD),
hotel, checkin (YYYY-MM-DD), checkout (YYYY-MM-DD),
qty (ALWAYS format as "N room x N nights", e.g. "1 room x 6 nights"),
room (integer total IDR, strip Rp/commas), name (primary guest),
card (e.g. "Visa •••• 0191"), notes (room type, tax, etc.)

Rules:
1. ALL dates MUST be converted to YYYY-MM-DD without exception.
   - "Booking Date" / "Booked On" / "Order Date"  -> booked_on
   - "Issued Date" / "Issue Date" / "Invoice Date" -> issued_on
   - "Check-in" / "Check In" / "Arrival"           -> checkin
   - "Check-out" / "Check Out" / "Departure"        -> checkout
   - Handle ANY format: DD/MM/YYYY, MM/DD/YYYY, DD MMM YYYY, MMM DD YYYY, YYYY-MM-DD
2. qty field: ALWAYS use "N room x N nights" format.
   - If only nights/malam mentioned: "6 malam" -> "1 room x 6 nights"
   - NEVER leave qty empty if checkin+checkout are present; compute nights = checkout - checkin.
3. room field — THE AMOUNT ACTUALLY CHARGED TO THE CREDIT CARD:
   On Expedia TAAP receipts, the card brand and masked number
   (e.g. "MasterCard •••• 4467", "AmericanExpress •••• 4205", "Visa •••• 0191")
   always appears on the line DIRECTLY BELOW the charged amount.
   RULE: find the card info line, then use the IDR amount on the line immediately above it.
   - Example A: "Subtotal paid to Expedia  IDR 18,502,321" then "AmericanExpress •••• 4205" -> room = 18502321
   - Example B: "Total  IDR 21,866,052" then "MasterCard •••• 4467" -> room = 21866052
   - NEVER use "Due at property", "Subtotal due at property", or any EUR/non-IDR amount.
   - NEVER include amounts labelled as local tax, resort fee, or property fees.
4. card field: brand and masked number from the line directly below the charged amount,
   formatted "Brand •••• last4".
5. Amounts -> plain integer (strip Rp, IDR, commas, dots, decimal portion).
6. Missing -> "" strings, 0 integers.
7. Ambiguous dates (01/02/03) -> prefer DD/MM/YYYY for Indonesian docs."""

_SYS_NONEXP = """You are a payment receipt parser. Extract ONLY these 4 fields.
Return ONLY a valid JSON object — no markdown, no explanation.
Keys:
- timestamp_input : string — Date/Time exactly as shown (e.g. "15/05/2026 16:18:34")
- booking_id      : string — Invoice Number / Reference Number / Transaction ID
- room            : integer — Amount charged, strip IDR/Rp/,/. -> plain integer only
- card            : string — Card Number as shown (e.g. "521558******4467")
Missing -> "" for strings, 0 for integers."""

def ai_parse(text, images):
    prompt = (text + "\n\n" if text else "") + "Extract all structured data."
    return _extract_json(claude_call(_SYS, [{"role": "user", "content": _img_blocks(images, prompt)}], 1000))

def ai_parse_receipt(images):
    return _extract_json(claude_call(_SYS_NONEXP, [{"role": "user", "content":
        _img_blocks(images, "Extract the 4 fields from this payment receipt.")}], 400))


# ═══════════════════════════════════════════════════════════════════════════════
#  GOOGLE SHEETS
# ═══════════════════════════════════════════════════════════════════════════════
def sheet_id():
    return _secret("google_sheets", "sheet_id") or st.session_state.get("sheet_id", "")

@st.cache_resource(ttl=600, show_spinner=False)
def _ws(sid):
    creds = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"])
    s = gspread.authorize(creds).open_by_key(sid).sheet1
    first = s.row_values(1)
    if not first or first[0] != COLS[0]:
        s.insert_row(COLS, 1)
    return s

def ws():
    sid = sheet_id()
    if not sid: raise ValueError("Sheet ID belum dikonfigurasi.")
    return _ws(sid)

@st.cache_data(ttl=60, show_spinner=False)
def _load_rows_cached(sid):
    return _ws(sid).get_all_records()

def load_rows():  return _load_rows_cached(sheet_id())

def save_row(d):
    ws().append_row([d.get(k, "") for k in ROW_KEYS], value_input_option="USER_ENTERED")
    _load_rows_cached.clear()


# ═══════════════════════════════════════════════════════════════════════════════
#  UTILITIES
# ═══════════════════════════════════════════════════════════════════════════════
def now():    return datetime.now(TZ)
def now_ts(): return now().strftime("%d/%m/%Y %H:%M")

def fmt(v):
    try:    return "Rp {:,}".format(int(float(v or 0))).replace(",", ".")
    except Exception: return str(v) if v else "—"

def to_int(v):
    """'18,502,321' / 'IDR 18.502.321,00' / 18502321.0 -> 18502321"""
    if isinstance(v, (int, float)): return int(v)
    s = str(v or "").strip()
    s = re.sub(r"[.,]\d{1,2}$", "", s)          # buang desimal (,00 / .00)
    d = re.sub(r"[^\d]", "", s)
    return int(d) if d else 0

def _ns(v): return str(v or "").strip().lower()

def _parse_room_nights(qty_str):
    s = str(qty_str or "").strip().lower()
    if not s: return 0
    m = re.search(r'(\d+)\s*(?:rooms?|kamar)?\s*[x×]\s*(\d+)', s)
    if m: return int(m.group(1)) * int(m.group(2))
    m = re.search(r'(\d+)', s)
    return int(m.group(1)) if m else 0

def _safe_rn(v):
    s = str(v).strip()
    if s in ("", "nan", "None", "NaT"): return 0
    try: return int(float(s))
    except Exception:
        d = re.sub(r"[^\d]", "", s); return int(d) if d else 0

def check_duplicate(new, rows):
    bid = _ns(new.get("booking_id"))
    for r in rows:
        if bid and bid == _ns(r.get("Booking ID")):
            return True, "Booking ID sudah terdaftar"
        pairs = [(_ns(new.get("hotel")), _ns(r.get("Hotel"))),
                 (_ns(new.get("checkin")), _ns(r.get("Check-in"))),
                 (_ns(new.get("name")), _ns(r.get("Guest Name"))),
                 (str(to_int(new.get("room")) or ""), str(to_int(r.get("Total (Rp)")) or ""))]
        # hanya hitung field yang terisi (field kosong tidak dianggap "sama")
        if sum(1 for a, b in pairs if a and a == b) >= 3:
            return True, "Kemungkinan duplikat (kesamaan tinggi)"
    return False, ""

def notice(kind, msg):
    {"ok": st.success, "err": st.error, "warn": st.warning}.get(kind, st.info)(msg)

# ─── File helpers ─────────────────────────────────────────────────────────────
def to_b64(img, max_side=2000):
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode(), "image/jpeg"

def pdf_images(data):
    if not _PDF_OK: raise RuntimeError("pypdfium2 belum terinstall")
    doc = _pdfium.PdfDocument(data)
    return [doc[i].render(scale=2.0).to_pil() for i in range(min(len(doc), MAX_PDF_PAGES))]

def pdf_text(data):
    if not _PDF_OK or not data: return ""
    try:
        doc, parts = _pdfium.PdfDocument(data), []
        for i in range(len(doc)):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parts.append(doc[i].get_textpage().get_text_bounded())
        return "\n".join(parts).strip()
    except Exception:
        return ""

def file_to_images(uf):
    raw = uf.getvalue()
    if uf.name.lower().endswith(".pdf"):
        return [to_b64(p) for p in pdf_images(raw)], pdf_text(raw)
    return [to_b64(Image.open(io.BytesIO(raw)))], ""

# ─── Card normalizer ──────────────────────────────────────────────────────────
_BIN_MAP = {"521558": ("MasterCard", "4467"), "489594": ("Visa", "0191")}
_BRAND_ALIAS = {"mastercard": "MasterCard", "master card": "MasterCard", "visa": "Visa",
                "americanexpress": "AmericanExpress", "american express": "AmericanExpress",
                "amex": "AmericanExpress"}

def normalize_card(raw):
    if not raw: return ""
    v = str(raw).strip()
    if v.lower() in ("nan", "none"): return ""
    low = re.sub(r"\s+", " ", v.lower())
    m = re.match(r'^(mastercard|master card|visa|americanexpress|american express|amex)'
                 r'\s*[\.\*•\-x ]+\s*(\d{4})$', low)
    if m:
        brand = _BRAND_ALIAS.get(m.group(1), m.group(1).title())
        return f"{brand} •••• {m.group(2)}"
    digits = re.sub(r"[^\d]", "", v)
    if len(digits) >= 6 and digits[:6] in _BIN_MAP:
        b, l4 = _BIN_MAP[digits[:6]]
        return f"{b} •••• {l4}"
    return v


# ═══════════════════════════════════════════════════════════════════════════════
#  SESSION STATE
# ═══════════════════════════════════════════════════════════════════════════════
NE_DEFAULTS = {
    "ne_ts": "", "ne_booking_id": "", "ne_amount": 0, "ne_card": "",
    "ne_supplier": SUPPLIERS[0], "ne_hotel": "", "ne_name": "", "ne_qty": "",
    "ne_checkin": None, "ne_checkout": None, "ne_booked_on": None, "ne_issued_on": None,
    "ne_extra_notes": "", "ne_force": False,
    "_ne_file_key": "", "_ne_parse_status": "", "_ne_parse_err": "",
}
_DEF = {
    "tab": "input", "input_mode": "expedia", "bulk_results": [],
    "claude_key_manual": "", "sheet_id": "1nvgMCmo1EJtbCAt0db_OizvPYDvaEzphKhwzBJ-3X_g",
    "last_issuer": "", "last_pic": "", "last_no_bc": "", "last_nama_kegiatan": "",
    "bulk_uf_n": 0, "ne_uf_n": 0, "_dash_auth_ok": False, "dash_chat_history": [],
    "_ne_reset_pending": False, **NE_DEFAULTS,
}
for _k, _v in _DEF.items():
    if _k not in st.session_state: st.session_state[_k] = _v

# ─── Callbacks ────────────────────────────────────────────────────────────────
def _set_tab(t): st.session_state["tab"] = t

def _persist(widget_key, store_key):
    st.session_state[store_key] = (st.session_state.get(widget_key) or "").strip()

def _reset_ne():
    for k, v in NE_DEFAULTS.items(): st.session_state[k] = v
    st.session_state["ne_uf_n"] += 1

def _set_mode(m):
    st.session_state["input_mode"] = m
    st.session_state["bulk_results"] = []
    if m == "nonexpedia": _reset_ne()

def _clear_bulk():
    st.session_state["bulk_results"] = []
    st.session_state["bulk_uf_n"] += 1

def _logout():
    st.session_state.update(_auth_ok=False, _auth_login_time=0, _dash_auth_ok=False)
    _cookie_remove(COOKIE_NAME)

def _need_hint(items):
    st.markdown('<div class="need">Lengkapi:' + "".join(f"<span>{esc(i)}</span>" for i in items) + "</div>",
                unsafe_allow_html=True)

def _render_footer():
    st.markdown(f"""<div class="footer">
  <div style="display:flex;align-items:center;gap:8px"><img src="{LOGO_IMG}" alt="Mitra">
    <div><div style="font-size:11px;font-weight:600;color:#191d3a">Intelligent Automation Scanner</div>
    <div style="font-size:9px;color:#aaa">{APP_VERSION} · Mitra Tours &amp; Travel</div></div></div>
  <a href="https://www.linkedin.com/in/rifyalt" target="_blank">Rifyal Tumber</a></div>""",
                unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  HEADER + BOTTOM NAV
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(f"""<div class="app-header">
  <div class="ah-logo"><img src="{LOGO_IMG}" alt="Mitra"></div>
  <div><div class="ah-title">CC Reporting</div><div class="ah-sub">Mitra Tours &amp; Travel</div></div>
  <span class="ah-badge">Claude</span>
</div>""", unsafe_allow_html=True)

_TABS = [("input", "Input", ":material/add_circle:"), ("dashboard", "Dashboard", ":material/insights:"),
         ("log", "Aktivitas", ":material/history:"), ("settings", "Settings", ":material/settings:")]
with st.container(key="bottom_nav"):
    for _c, (_tk, _tl, _ti) in zip(st.columns(4), _TABS):
        _c.button(_tl, icon=_ti, key=f"nb_{_tk}", width="stretch", on_click=_set_tab, args=(_tk,),
                  type="primary" if st.session_state["tab"] == _tk else "tertiary")


# ═══════════════════════════════════════════════════════════════════════════════
#  TAB — INPUT
# ═══════════════════════════════════════════════════════════════════════════════
def _render_results(results):
    ok = sum(r["status"] == "success" for r in results)
    er = sum(r["status"] == "error" for r in results)
    sk = sum(r["status"] == "skipped" for r in results)
    with st.container(border=True):
        st.markdown('<div class="sec-lbl">Hasil Proses</div>'
                    f'<div class="res-sum"><div><b>{len(results)}</b><span>Total</span></div>'
                    f'<div><b class="g">{ok}</b><span>Tersimpan</span></div>'
                    f'<div><b class="r">{er}</b><span>Gagal</span></div>'
                    f'<div><b class="y">{sk}</b><span>Duplikat</span></div></div>', unsafe_allow_html=True)
        st.progress(ok / len(results) if results else 0.0, text=f"{int(ok / len(results) * 100) if results else 0}% tersimpan")
    for r in results:
        s, p = r["status"], r.get("parsed") or {}
        cls = {"success": "ok", "error": "err", "skipped": "skip"}[s]
        badge = {"success": ('pill" style="background:#dcfce7;color:#166534', "✓ Tersimpan"),
                 "error":   ('pill" style="background:#ffe4e6;color:#9f1239', "✕ Gagal"),
                 "skipped": ('pill pill-yellow', "⚠ Duplikat")}[s]
        body = ""
        if p and s in ("success", "skipped"):
            kv = ([("Hotel", p.get("hotel")), ("Total", fmt(p.get("room", 0))), ("Tamu", p.get("name")),
                   ("Kartu", p.get("card")), ("Booking", p.get("booking_id")), ("Waktu", p.get("timestamp_input"))]
                  if r.get("mode") == "nonexpedia" else
                  [("Hotel", p.get("hotel")), ("Total", fmt(p.get("room", 0))), ("Tamu", p.get("name")),
                   ("Booking", p.get("booking_id")), ("Check-in", p.get("checkin")), ("Kartu", normalize_card(p.get("card")))])
            body = '<div class="fi-grid">' + "".join(
                f'<div><div class="fi-k">{esc(k)}</div><div class="fi-v">{esc(v or "—")}</div></div>' for k, v in kv) + "</div>"
            if s == "skipped":
                body += f'<div class="fi-note" style="background:#fef9c3;color:#7a5c00">⚠ {esc(r.get("err"))}</div>'
        elif r.get("err"):
            body = f'<div class="fi-note" style="background:#ffe4e6;color:#9f1239">{esc(r["err"])}</div>'
        st.markdown(f'<div class="fi {cls}"><div class="fi-top"><span>📄</span>'
                    f'<div class="fi-name">{esc(r["file"])}</div><span class="{badge[0]}">{badge[1]}</span></div>{body}</div>',
                    unsafe_allow_html=True)
    if sheet_id() and ok:
        st.link_button(f"Buka Google Sheets ({ok} baris tersimpan)", icon=":material/table_view:",
                       url=f"https://docs.google.com/spreadsheets/d/{sheet_id()}", width="stretch")


if st.session_state["tab"] == "input":
    if not get_claude_key():
        notice("err", "Anthropic API key belum diisi — buka tab **Settings**.")
        _render_footer(); st.stop()
    if not _PDF_OK:
        notice("warn", "pypdfium2 belum terinstall — upload PDF dinonaktifkan.")

    _mode = st.session_state["input_mode"]
    with st.container(key="mode_toggle"):
        _a, _b = st.columns(2)
        _a.button("Expedia / TAAP", icon=":material/flight:", key="mode_expedia", width="stretch",
                  on_click=_set_mode, args=("expedia",), type="primary" if _mode == "expedia" else "tertiary")
        _b.button("Non-Expedia", icon=":material/receipt_long:", key="mode_nonexp", width="stretch",
                  on_click=_set_mode, args=("nonexpedia",), type="primary" if _mode == "nonexpedia" else "tertiary")

    # ── Issuer & PIC ──
    with st.container(border=True):
        st.markdown('<div class="sec-lbl">Issuer &amp; PIC</div>', unsafe_allow_html=True)
        _li = st.session_state.get("last_issuer", "")
        _ca, _cb = st.columns(2)
        bulk_issuer = _ca.selectbox("Issuer *", ISSUERS, index=ISSUERS.index(_li) if _li in ISSUERS else 0,
                                    format_func=lambda x: "— Pilih —" if x == "" else x, key="bulk_issuer")
        bulk_pic = _cb.text_input("PIC *", value=st.session_state.get("last_pic", ""),
                                  placeholder="Nama PIC", key="bulk_pic")
        _cc, _cd = st.columns(2)
        bulk_no_bc = _cc.text_input("No. BC", value=st.session_state.get("last_no_bc", ""),
                                    placeholder="Nomor BC", key="bulk_no_bc")
        bulk_keg = _cd.text_input("Nama Kegiatan", value=st.session_state.get("last_nama_kegiatan", ""),
                                  placeholder="Kegiatan", key="bulk_nama_kegiatan")

    def _remember_meta():
        st.session_state.update(last_issuer=bulk_issuer, last_pic=bulk_pic.strip(),
                                last_no_bc=bulk_no_bc.strip(), last_nama_kegiatan=bulk_keg.strip())

    # ══════════════════════════════════════════════════════════════════════════
    #  MODE A — EXPEDIA
    # ══════════════════════════════════════════════════════════════════════════
    if _mode == "expedia":
        with st.container(border=True):
            st.markdown('<div class="card-ttl"><b>✈ Expedia TAAP / Itinerary</b>'
                        '<span class="pill pill-blue">Bulk · AI</span></div>'
                        '<div style="font-size:11px;color:#8a8fa3;margin-bottom:6px">'
                        'Upload satu atau banyak file — semua field dibaca otomatis oleh Claude.</div>',
                        unsafe_allow_html=True)
            _ftypes = ["jpg", "jpeg", "png", "webp"] + (["pdf"] if _PDF_OK else [])
            bulk_files = st.file_uploader("Upload file", type=_ftypes, accept_multiple_files=True,
                                          label_visibility="collapsed",
                                          key=f"bulk_uf_{st.session_state['bulk_uf_n']}")
            _n = len(bulk_files or [])
            skip_dup = st.toggle("Lewati duplikat", value=True, key="bulk_skip_dup")

        _missing = [m for m, ok in [("file", _n), ("Issuer", bulk_issuer), ("PIC", bulk_pic.strip())] if not ok]
        _run = st.button(f"Proses & Simpan {_n} file" if _n else "Proses & Simpan", type="primary",
                         icon=":material/auto_awesome:", width="stretch", disabled=bool(_missing), key="bulk_run")
        if _missing:
            _need_hint(_missing)
        if st.session_state["bulk_results"]:
            st.button("Bersihkan hasil", type="tertiary", icon=":material/close:", width="stretch",
                      on_click=_clear_bulk, key="bulk_clear")

        if _run:
            _remember_meta()
            try: _existing = list(load_rows())
            except Exception: _existing = []
            _all, _bar = [], st.progress(0.0, text="Memulai…")
            for i, uf in enumerate(bulk_files):
                _bar.progress(i / _n, text=f"{i + 1}/{_n} · {uf.name}")
                res = {"file": uf.name, "status": "error", "parsed": {}, "err": "", "mode": "expedia"}
                try:
                    imgs, txt = file_to_images(uf)
                    p = ai_parse(("EXTRACTED PDF TEXT (authoritative):\n" + txt) if txt else "", imgs)
                    p["timestamp_input"] = now_ts()
                    p["room"] = to_int(p.get("room", 0))
                    dup, why = check_duplicate(p, _existing)
                    if dup and skip_dup:
                        res.update(status="skipped", parsed=p, err=why)
                    else:
                        rn = _parse_room_nights(p.get("qty", ""))
                        save_row({**{k: p.get(k, "") for k in ROW_KEYS},
                                  "room_nights": rn or "", "card": normalize_card(p.get("card", "")),
                                  "issuer": bulk_issuer, "pic": bulk_pic.strip(),
                                  "no_bc": bulk_no_bc.strip(), "nama_kegiatan": bulk_keg.strip()})
                        res.update(status="success", parsed=p)
                        _existing.append({"Booking ID": p.get("booking_id", ""), "Hotel": p.get("hotel", ""),
                                          "Check-in": p.get("checkin", ""), "Guest Name": p.get("name", ""),
                                          "Total (Rp)": p.get("room", 0)})
                except Exception as exc:
                    res["err"] = str(exc)[:200]
                _all.append(res)
            _bar.empty()
            st.session_state["bulk_results"] = _all
            st.session_state["bulk_uf_n"] += 1   # kosongkan uploader agar tidak terkirim dua kali
            st.rerun()

    # ══════════════════════════════════════════════════════════════════════════
    #  MODE B — NON-EXPEDIA
    # ══════════════════════════════════════════════════════════════════════════
    else:
        if st.session_state.pop("_ne_reset_pending", False):
            _reset_ne()

        with st.container(border=True):
            st.markdown('<div class="card-ttl"><b>🧾 Payment Receipt</b>'
                        '<span class="pill pill-yellow">AI + Manual</span></div>'
                        '<div style="font-size:11px;color:#8a8fa3;margin-bottom:6px">'
                        'Claude membaca waktu, invoice, nominal &amp; kartu. Sisanya isi manual.</div>',
                        unsafe_allow_html=True)
            ne_file = st.file_uploader("Upload receipt", type=["jpg", "jpeg", "png", "webp"],
                                       label_visibility="collapsed", key=f"ne_uf_{st.session_state['ne_uf_n']}")

        if ne_file:
            _fk = f"{ne_file.name}:{ne_file.size}"
            if _fk != st.session_state["_ne_file_key"]:
                with st.spinner("Claude membaca receipt…"):
                    try:
                        imgs, _ = file_to_images(ne_file)
                        f = ai_parse_receipt(imgs)
                        # set state SEBELUM widget dibuat → field langsung terisi
                        st.session_state["ne_ts"] = str(f.get("timestamp_input", "") or "").strip()
                        st.session_state["ne_booking_id"] = str(f.get("booking_id", "") or "").strip()
                        st.session_state["ne_amount"] = to_int(f.get("room", 0))
                        st.session_state["ne_card"] = normalize_card(str(f.get("card", "") or "").strip())
                        st.session_state["_ne_parse_status"] = "ok"
                    except Exception as exc:
                        st.session_state["_ne_parse_status"] = "err"
                        st.session_state["_ne_parse_err"] = str(exc)[:200]
                st.session_state["_ne_file_key"] = _fk
            if st.session_state["_ne_parse_status"] == "ok":
                notice("ok", "Receipt terbaca — periksa field hasil AI di bawah.")
            elif st.session_state["_ne_parse_status"] == "err":
                notice("warn", f"AI gagal membaca receipt, silakan isi manual. ({st.session_state['_ne_parse_err']})")

        with st.container(border=True):
            st.markdown('<div class="card-ttl"><b>Hasil AI</b><span class="pill pill-violet">bisa diedit</span></div>',
                        unsafe_allow_html=True)
            _a1, _a2 = st.columns(2)
            _a1.text_input("Waktu transaksi", placeholder="dd/mm/yyyy hh:mm", key="ne_ts")
            _a2.text_input("Booking ID / Invoice", placeholder="Dari receipt", key="ne_booking_id")
            _a3, _a4 = st.columns(2)
            _a3.number_input("Total (Rp)", min_value=0, step=1000, key="ne_amount")
            _a4.text_input("Kartu Kredit", placeholder="MasterCard •••• 4467", key="ne_card")
            if st.session_state["ne_amount"]:
                st.caption(f"= {fmt(st.session_state['ne_amount'])}")

        with st.container(border=True):
            st.markdown('<div class="sec-lbl">Data Booking — isian manual</div>', unsafe_allow_html=True)
            _n1, _n2 = st.columns(2)
            _n1.selectbox("Supplier *", SUPPLIERS, key="ne_supplier")
            _n2.text_input("Hotel *", placeholder="Nama hotel", key="ne_hotel")
            st.text_input("Guest Name *", placeholder="Nama tamu", key="ne_name")
            _n5, _n6 = st.columns(2)
            _n5.date_input("Check-in", format="DD/MM/YYYY", key="ne_checkin")
            _n6.date_input("Check-out", format="DD/MM/YYYY", key="ne_checkout")
            _ci, _co = st.session_state["ne_checkin"], st.session_state["ne_checkout"]
            _auto_qty = ""
            if isinstance(_ci, date) and isinstance(_co, date) and _co > _ci:
                _auto_qty = f"1 room x {(_co - _ci).days} nights"
            _n7, _n8 = st.columns(2)
            _n7.text_input("Room × Night", placeholder=_auto_qty or "1 room x 2 nights", key="ne_qty")
            _n8.date_input("Booking Date", format="DD/MM/YYYY", key="ne_booked_on")
            _n9, _n10 = st.columns(2)
            _n9.date_input("Issued Date", format="DD/MM/YYYY", key="ne_issued_on")
            _n10.text_input("Catatan", placeholder="Opsional", key="ne_extra_notes")
            if _auto_qty and not st.session_state["ne_qty"].strip():
                st.caption(f"Room × Night otomatis: **{_auto_qty}**")
            if isinstance(_ci, date) and isinstance(_co, date) and _co <= _ci:
                st.warning("Tanggal check-out harus setelah check-in.")

        _S = st.session_state
        _missing = [m for m, ok in [("upload receipt", ne_file), ("Issuer", bulk_issuer),
                                    ("PIC", bulk_pic.strip()), ("Hotel", _S["ne_hotel"].strip()),
                                    ("Guest Name", _S["ne_name"].strip())] if not ok]
        st.toggle("Simpan meski terdeteksi duplikat", key="ne_force")
        _ne_run = st.button("Simpan ke Google Sheets", type="primary", icon=":material/save:",
                            width="stretch", disabled=bool(_missing), key="ne_run")
        if _missing:
            _need_hint(_missing)
        st.button("Reset form", type="tertiary", icon=":material/restart_alt:", width="stretch",
                  on_click=lambda: (_reset_ne(), st.session_state.update(bulk_results=[])), key="ne_clear")

        if _ne_run and not _missing:
            _remember_meta()
            _d = lambda v: v.strftime("%Y-%m-%d") if isinstance(v, date) else ""
            res = {"file": ne_file.name, "status": "error", "parsed": {}, "err": "", "mode": "nonexpedia"}
            try:
                bid = _S["ne_booking_id"].strip()
                qty = _S["ne_qty"].strip() or _auto_qty
                notes = " · ".join(x for x in [bid, _S["ne_extra_notes"].strip()] if x)
                row = {"timestamp_input": _S["ne_ts"].strip() or now_ts(), "supplier": _S["ne_supplier"],
                       "booking_id": bid, "booked_on": _d(_S["ne_booked_on"]), "issued_on": _d(_S["ne_issued_on"]),
                       "hotel": _S["ne_hotel"].strip(), "checkin": _d(_ci), "checkout": _d(_co),
                       "qty": qty, "room_nights": _parse_room_nights(qty) or "",
                       "room": int(_S["ne_amount"] or 0), "name": _S["ne_name"].strip(),
                       "card": normalize_card(_S["ne_card"]), "issuer": bulk_issuer, "pic": bulk_pic.strip(),
                       "no_bc": bulk_no_bc.strip(), "nama_kegiatan": bulk_keg.strip(), "notes": notes}
                try: _existing = load_rows()
                except Exception: _existing = []
                dup, why = check_duplicate(row, _existing)
                if dup and not _S["ne_force"]:
                    res.update(status="skipped", parsed=row,
                               err=why + " — aktifkan 'Simpan meski terdeteksi duplikat' untuk tetap menyimpan.")
                else:
                    save_row(row)
                    res.update(status="success", parsed=row)
                    st.session_state["_ne_reset_pending"] = True
            except Exception as exc:
                res["err"] = str(exc)[:200]
            st.session_state["bulk_results"] = [res]
            st.rerun()

    if st.session_state["bulk_results"]:
        _render_results(st.session_state["bulk_results"])
    _render_footer()


# ═══════════════════════════════════════════════════════════════════════════════
#  TAB — DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
def _build_data_context(df):
    import pandas as pd
    S = {"total_transaksi": len(df),
         "total_pengeluaran_rp": int(df["Total (Rp)"].sum()),
         "rata_rata_rp": int(df["Total (Rp)"].mean()) if len(df) else 0}

    def grp(col, top=None):
        if col not in df.columns: return None
        d = df[df[col].astype(str).str.strip().isin(["", "nan", "None"]) == False]
        g = d.groupby(col)["Total (Rp)"].agg(["sum", "count"]).sort_values("sum", ascending=False)
        if top: g = g.head(top)
        return {str(k): {"total_rp": int(r["sum"]), "jumlah": int(r["count"])} for k, r in g.iterrows()} or None

    for key, col, top in [("top_hotel", "Hotel", 10), ("per_issuer", "Issuer", None),
                          ("per_kartu_kredit", "Kartu Kredit", None), ("per_supplier", "Supplier", None),
                          ("per_pic", "PIC", None), ("per_nama_kegiatan", "Nama Kegiatan", 15)]:
        v = grp(col, top)
        if v: S[key] = v

    cols5 = [c for c in ["Hotel", "Guest Name", "Total (Rp)", "Check-in", "Room Nights", "Issuer", "Booking Date"] if c in df.columns]
    S["transaksi_terbesar"] = df.nlargest(5, "Total (Rp)")[cols5].fillna("").astype(str).to_dict(orient="records")

    if "Room Nights" in df.columns:
        rn = df["Room Nights"]
        S["total_room_nights"] = int(rn.sum())
        S["rata_rata_room_nights"] = round(float(rn[rn > 0].mean()), 1) if (rn > 0).any() else 0
        S["jumlah_baris_room_nights"] = int((rn > 0).sum())

    monthly, ranges = {}, {}
    for col, key in {"Check-in": "checkin", "Booking Date": "booking_date", "Issued Date": "issued_date"}.items():
        if col not in df.columns: continue
        raw = df[col].astype(str).str.strip()
        iso = raw.str.match(r"^\d{4}-\d{2}-\d{2}")
        dts = pd.Series(pd.NaT, index=df.index)
        dts[iso] = pd.to_datetime(raw[iso].str[:10], format="%Y-%m-%d", errors="coerce")
        dts[~iso] = pd.to_datetime(raw[~iso], dayfirst=True, errors="coerce")
        valid = dts.dropna()
        if valid.empty: continue
        ranges[key] = {"terlama": valid.min().strftime("%d/%m/%Y"),
                       "terbaru": valid.max().strftime("%d/%m/%Y"), "jumlah_valid": int(len(valid))}
        j = df.loc[valid.index].assign(_b=valid.dt.to_period("M").astype(str))
        g = j.groupby("_b")["Total (Rp)"].agg(["sum", "count"])
        monthly[key] = {k: {"jumlah": int(r["count"]), "total_rp": int(r["sum"])} for k, r in g.iterrows()}
    if monthly: S["pengeluaran_per_bulan"] = monthly
    if ranges:  S["rentang_tanggal"] = ranges
    S["tanggal_hari_ini"] = now().strftime("%d/%m/%Y")
    return json.dumps(S, ensure_ascii=False)


def _queue_quick_q():
    q = st.session_state.get("dash_quick")
    if q: st.session_state["_dash_pending_q"] = q
    st.session_state["dash_quick"] = None


if st.session_state["tab"] == "dashboard":
    import pandas as pd
    if not _dashboard_login_wall():
        _render_footer(); st.stop()

    with st.container(key="row_dash_head"):
        _h1, _h2, _h3 = st.columns([4, 1, 1], vertical_alignment="center")
    _h1.markdown('<div style="font-size:18px;font-weight:800;color:#191d3a">Dashboard</div>', unsafe_allow_html=True)
    if _h2.button("", icon=":material/refresh:", key="dash_ref", help="Muat ulang data", width="stretch"):
        _load_rows_cached.clear(); st.rerun()
    _h3.button("", icon=":material/lock:", key="dash_lock", help="Kunci dashboard", width="stretch",
               on_click=lambda: st.session_state.update(_dash_auth_ok=False))

    try:
        with st.spinner("Memuat data…"):
            rows = load_rows()
    except Exception as e:
        notice("err", f"Gagal memuat Google Sheets: {e}")
        rows = None

    if rows is not None and not rows:
        notice("info", "Belum ada transaksi.")
    elif rows:
        df = pd.DataFrame(rows)
        df["Total (Rp)"] = pd.to_numeric(df.get("Total (Rp)", 0), errors="coerce").fillna(0)
        _rn_col = next((c for c in ["Room Nights", "Total Room Nights"] if c in df.columns), None)
        if _rn_col: df["Room Nights"] = df[_rn_col].apply(_safe_rn)
        if "Kartu Kredit" in df.columns:
            df["Kartu Kredit"] = df["Kartu Kredit"].astype(str).apply(normalize_card)

        tn, tr = len(df), df["Total (Rp)"].sum()
        tdc = int(df["Timestamp Input"].astype(str).str.startswith(now().strftime("%d/%m/%Y")).sum()) \
            if "Timestamp Input" in df.columns else 0
        st.markdown(f"""<div class="stat-row">
  <div class="stat"><div class="stat-v">{tn}</div><div class="stat-l">Transaksi</div></div>
  <div class="stat"><div class="stat-v" style="font-size:14px">{fmt(tr)}</div><div class="stat-l">Total</div></div>
  <div class="stat"><div class="stat-v" style="font-size:14px">{fmt(tr / tn if tn else 0)}</div><div class="stat-l">Rata-rata</div></div>
  <div class="stat"><div class="stat-v">{tdc}</div><div class="stat-l">Hari ini</div></div></div>""",
                    unsafe_allow_html=True)

        if "Kartu Kredit" in df.columns:
            _cc = df[df["Kartu Kredit"].str.strip() != ""]
            if not _cc.empty:
                with st.container(border=True):
                    st.markdown('<div class="sec-lbl">Per Kartu Kredit</div>', unsafe_allow_html=True)
                    _g = _cc.groupby("Kartu Kredit")["Total (Rp)"].agg(["sum", "count"]).sort_values("sum", ascending=False)
                    _tot = _g["sum"].sum() or 1
                    _rows_html = ""
                    for _lbl, _r in _g.iterrows():
                        _pct = _r["sum"] / _tot * 100
                        _rows_html += (f'<div class="cc-row"><div style="flex:1;min-width:0">'
                            f'<div style="font-size:13px;font-weight:600;color:#191d3a">{esc(_lbl)}</div>'
                            f'<div style="height:5px;background:#eef0f4;border-radius:9px;margin-top:6px;overflow:hidden">'
                            f'<div style="height:100%;width:{_pct:.1f}%;background:#1668e3;border-radius:9px"></div></div></div>'
                            f'<div style="text-align:right;flex-shrink:0"><div style="font-size:13px;font-weight:700;color:#191d3a">{fmt(_r["sum"])}</div>'
                            f'<div style="font-size:10px;color:#8a8fa3">{int(_r["count"])} trx · {_pct:.0f}%</div></div></div>')
                    st.markdown(_rows_html, unsafe_allow_html=True)

        st.markdown('<div class="sec-lbl" style="margin-top:6px">Data Transaksi</div>', unsafe_allow_html=True)
        _disp = df.iloc[::-1].reset_index(drop=True).copy()
        _cfg = {"Total (Rp)": st.column_config.NumberColumn("Total (Rp)", format="localized")}
        for c in ["Booking ID", "Timestamp Input", "Booking Date", "Issued Date", "Check-in", "Check-out", "Room x Night"]:
            if c in _disp.columns:
                _disp[c] = _disp[c].astype(str).replace({"nan": "", "NaT": ""})
                _cfg[c] = st.column_config.TextColumn(c)
        if "Room Nights" in _disp.columns:
            _cfg["Room Nights"] = st.column_config.NumberColumn("Room Nights", format="%d malam")
        st.dataframe(_disp, width="stretch", height=280, column_config=_cfg, hide_index=True)

        # ── Chat analisa ──
        st.markdown('<div class="sec-lbl" style="margin-top:14px">Analisa dengan Claude</div>', unsafe_allow_html=True)
        _hist = st.session_state["dash_chat_history"]
        _box = st.container(height=360 if _hist else 120, border=True)
        with _box:
            if not _hist:
                st.caption("Tanya Claude tentang data transaksi ini. Contoh: *Hotel mana yang paling besar pengeluarannya?*")
            for m in _hist:
                with st.chat_message(m["role"], avatar=":material/person:" if m["role"] == "user" else ":material/auto_awesome:"):
                    if m.get("error"): st.error(m["content"])
                    else: st.markdown(m["content"])

        st.pills("Pertanyaan cepat", ["Ringkasan pengeluaran", "Hotel dengan biaya terbesar",
                                      "Issuer paling aktif", "Kartu paling sering dipakai",
                                      "Supplier dominan", "Tren pengeluaran per bulan"],
                 key="dash_quick", on_change=_queue_quick_q, label_visibility="collapsed")

        with st.container(key="row_chat"), st.form("chat_form", clear_on_submit=True, border=False):
            _fa, _fb = st.columns([5, 1], vertical_alignment="bottom")
            _user_q = _fa.text_input("Pertanyaan", placeholder="Tanya sesuatu tentang data…",
                                     label_visibility="collapsed")
            _sent = _fb.form_submit_button("", icon=":material/send:", type="primary", width="stretch")
        if _hist:
            st.button("Hapus percakapan", type="tertiary", icon=":material/delete:", key="dash_clear_chat",
                      on_click=lambda: st.session_state.update(dash_chat_history=[]))

        _q = st.session_state.pop("_dash_pending_q", None) or (_user_q.strip() if _sent and _user_q.strip() else None)
        if _q:
            _hist.append({"role": "user", "content": _q})
            _sys = f"""Kamu adalah analis keuangan perjalanan bisnis untuk Mitra Tours & Travel.
Data ringkasan transaksi kartu kredit hotel (JSON):

{_build_data_context(df)}

Jawab dalam Bahasa Indonesia, singkat, padat, mudah dipahami. Boleh pakai poin/markdown.
Format Rupiah: Rp 1.500.000 (titik pemisah ribuan).
Room Nights: total_room_nights = total malam; rata_rata_room_nights = rata-rata per booking yang ada datanya;
jumlah_baris_room_nights = jumlah booking yang tercatat room nights-nya.
Jika data tidak cukup untuk menjawab, katakan dengan jelas."""
            _msgs = [{"role": m["role"], "content": m["content"]} for m in _hist[-12:] if not m.get("error")]
            while _msgs and _msgs[0]["role"] != "user": _msgs.pop(0)
            with st.spinner("Claude sedang menganalisa…"):
                try:
                    _hist.append({"role": "assistant", "content": claude_call(_sys, _msgs, 1200)})
                except Exception as exc:
                    _hist.append({"role": "assistant", "content": f"Gagal: {str(exc)[:200]}", "error": True})
            st.rerun()
    _render_footer()


# ═══════════════════════════════════════════════════════════════════════════════
#  TAB — AKTIVITAS
# ═══════════════════════════════════════════════════════════════════════════════
if st.session_state["tab"] == "log":
    import pandas as pd
    try:
        with st.spinner("Memuat data…"):
            rows = load_rows()
        if not rows:
            notice("info", "Belum ada data transaksi.")
        else:
            dfl = pd.DataFrame(rows)
            dfl["_ts"] = pd.to_datetime(dfl["Timestamp Input"].astype(str), dayfirst=True, errors="coerce", format="mixed") \
                if "Timestamp Input" in dfl.columns else pd.NaT
            dfl = dfl.sort_values("_ts", ascending=False, na_position="last").reset_index(drop=True)
            with st.container(key="row_log"):
                _qa, _qb = st.columns([3, 1], vertical_alignment="bottom")
            _search = _qa.text_input("Cari", placeholder="Cari hotel, booking ID, tamu, issuer…",
                                     label_visibility="collapsed", key="log_search")
            _limit = _qb.selectbox("Tampil", [10, 25, 50], label_visibility="collapsed", key="log_limit")
            if _search.strip():
                _s = _search.strip().lower()
                _mask = dfl.astype(str).apply(lambda r: _s in " ".join(r).lower(), axis=1)
                dfl = dfl[_mask]
            st.markdown(f'<div class="sec-lbl">Aktivitas terbaru · {min(_limit, len(dfl))} dari {len(dfl)}</div>',
                        unsafe_allow_html=True)
            _h = ""
            for _, r in dfl.head(_limit).iterrows():
                _h += (f'<div class="list-row"><div class="list-ic">🏨</div><div class="list-main">'
                       f'<div class="list-t">{esc(r.get("Hotel") or "—")}</div>'
                       f'<div class="list-s">{esc(r.get("Booking ID") or "—")} · {esc(r.get("Guest Name") or "—")} · {esc(r.get("Issuer") or "—")}</div></div>'
                       f'<div class="list-r"><div class="list-amt">{fmt(r.get("Total (Rp)", 0))}</div>'
                       f'<div class="list-ts">{esc(r.get("Timestamp Input") or "")}</div></div></div>')
            st.markdown(_h or "", unsafe_allow_html=True)
            if not _h: st.caption("Tidak ada hasil.")
    except Exception as e:
        notice("err", f"Gagal memuat data: {e}")
    _render_footer()


# ═══════════════════════════════════════════════════════════════════════════════
#  TAB — SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════
if st.session_state["tab"] == "settings":
    with st.container(border=True):
        st.markdown('<div class="sec-lbl">AI · Claude (Anthropic)</div>', unsafe_allow_html=True)
        _key_from_secrets = bool(_secret("anthropic", "api_key"))
        if _key_from_secrets:
            st.success("API key terbaca dari secrets.", icon=":material/key:")
        else:
            st.text_input("Anthropic API key", type="password", placeholder="sk-ant-api03-…",
                          value=st.session_state["claude_key_manual"], key="w_claude_key",
                          on_change=_persist, args=("w_claude_key", "claude_key_manual"),
                          help="Disarankan simpan di secrets [anthropic] api_key")
        st.markdown(f"Model aktif: `{active_model()}`")
        st.text_input("Override model (opsional)", key="w_model_override",
                      value=st.session_state.get("_model_override", ""),
                      on_change=_persist, args=("w_model_override", "_model_override"),
                      placeholder="kosongkan untuk otomatis",
                      help="Isi jika ingin memaksa model tertentu. Bila model tidak tersedia, "
                           "aplikasi otomatis mencoba: " + ", ".join(MODEL_CANDIDATES))
        if st.button("Tes koneksi Claude", icon=":material/bolt:", width="stretch", key="test_claude"):
            with st.spinner("Menghubungi Claude…"):
                try:
                    _r = claude_call("Jawab satu kata saja.", [{"role": "user", "content": "Balas: OK"}], 10)
                    st.success(f"Terhubung · model `{active_model()}` · respons: {_r}")
                except Exception as exc:
                    st.error(str(exc))

    with st.container(border=True):
        st.markdown('<div class="sec-lbl">Status Sistem</div>', unsafe_allow_html=True)
        _sh_ok = bool(_secret("google_sheets", "sheet_id")) and bool(_secret("gcp_service_account", "client_email"))
        if _sh_ok:
            st.success("Google Sheets terhubung", icon=":material/table_view:")
        else:
            st.warning("Google Sheets belum dikonfigurasi di `.streamlit/secrets.toml`", icon=":material/table_view:")
            st.text_input("Sheet ID", value=st.session_state["sheet_id"], key="w_sheet_id",
                          on_change=_persist, args=("w_sheet_id", "sheet_id"), placeholder="1nvgMCmo…")
        if _PDF_OK: st.success("PDF upload aktif (pypdfium2)", icon=":material/picture_as_pdf:")
        else:       st.error("PDF nonaktif — `pip install pypdfium2`", icon=":material/picture_as_pdf:")

    with st.container(border=True):
        st.markdown('<div class="sec-lbl">Sesi</div>', unsafe_allow_html=True)
        st.caption(f"App-level login · sesi {int(_ttl_hours())} jam · cookie persisten")
        st.button("Logout", icon=":material/logout:", width="stretch", on_click=_logout, key="_auth_logout_btn")

    with st.container(border=True):
        st.markdown(f"""<div class="sec-lbl">Tentang</div>
<div style="font-size:14px;font-weight:800;color:#191d3a;margin-bottom:8px">AI Intelligent Automation Scanner {APP_VERSION}</div>
<div style="font-size:12px;color:#616161;line-height:1.7">
<b>Input</b> · Expedia/TAAP: PDF·JPG·PNG bulk | Non-Expedia: JPG·PNG + manual<br>
<b>Output</b> · Google Sheets — {len(COLS)} kolom<br>
<b>AI</b> · Claude (Anthropic) · <code>{esc(active_model())}</code></div>""", unsafe_allow_html=True)
    _render_footer()
