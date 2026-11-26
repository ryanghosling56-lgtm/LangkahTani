"""
LangkahTani - Email Service
Uses Resend API for sending OTP verification emails.
"""
import httpx
import secrets
import time
from ..config import get_settings

# In-memory OTP store (email -> {code, expires_at})
otp_store: dict[str, dict] = {}

OTP_EXPIRY_SECONDS = 300  # 5 minutes
MAX_OTP_ATTEMPTS = 5  # batas tebak kode sebelum OTP hangus
RESEND_URL = "https://api.resend.com/emails"


def generate_otp() -> str:
    """Generate a 6-digit OTP code.

    [T25 §9] secrets.randbelow = CSPRNG (bandit B311): random.randint bisa
    diprediksi dari output yang diamati; OTP adalah kredensial keamanan.
    Rentang identik (100000-999999) — perilaku & format tidak berubah.
    """
    return str(100000 + secrets.randbelow(900000))


def store_otp(email: str, code: str) -> None:
    """Store OTP with expiry."""
    otp_store[email.lower()] = {
        "code": code,
        "expires_at": time.time() + OTP_EXPIRY_SECONDS,
        "attempts": 0,
    }


def verify_otp(email: str, code: str, consume: bool = True) -> bool:
    """
    Verify OTP code. Returns True if valid.

    consume=True (default): kode benar -> OTP dihapus (sekali pakai).
    Dipakai untuk reset password (verifikasi final).

    consume=False: pre-check saja — kode BENAR tidak dihapus (dipakai langkah
    'cek kode' sebelum reset; konsumsi final terjadi di reset-password).
    Upaya salah selalu dihitung; mencapai MAX_OTP_ATTEMPTS -> OTP hangus.
    """
    email_lower = email.lower()
    stored = otp_store.get(email_lower)
    if not stored:
        return False
    if time.time() > stored["expires_at"]:
        del otp_store[email_lower]
        return False
    if stored.get("attempts", 0) >= MAX_OTP_ATTEMPTS:
        del otp_store[email_lower]
        return False
    if stored["code"] != code:
        stored["attempts"] = stored.get("attempts", 0) + 1
        if stored["attempts"] >= MAX_OTP_ATTEMPTS:
            del otp_store[email_lower]
        return False
    if consume:
        del otp_store[email_lower]
    return True


def parse_resend_error(response) -> str:
    """
    Extract a clean, user-friendly message from a Resend error response.
    Falls back to the raw body if the JSON can't be parsed.
    """
    try:
        data = response.json()
        message = data.get("message") or data.get("error") or ""
        if message:
            return f"Gagal mengirim email: {message}"
    except Exception:
        pass

    # Resend kadang mengirim detail error sebagai string JSON (mis. dari domain resend.dev)
    raw = response.text
    if raw.startswith("{"):
        try:
            import json
            data = json.loads(raw)
            message = data.get("message") or raw
            return f"Gagal mengirim email: {message}"
        except Exception:
            pass

    return f"Gagal mengirim email: {raw}"


async def send_otp_email(to_email: str, otp_code: str) -> dict:
    """
    Send OTP email via Resend API.
    
    Args:
        to_email: Recipient email address
        otp_code: 6-digit OTP code
        
    Returns:
        dict with success status and message
    """
    settings = get_settings()
    api_key = getattr(settings, "RESEND_API_KEY", "")
    
    if not api_key:
        return {
            "success": False,
            "message": "RESEND_API_KEY belum dikonfigurasi di backend/.env"
        }
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
    </head>
    <body style="margin:0;padding:0;background-color:#f8faf8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
        <div style="max-width:480px;margin:40px auto;background:white;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,0.08);">
            <!-- Header -->
            <div style="background:linear-gradient(135deg,#16a34a,#15803d);padding:32px 24px;text-align:center;">
                <div style="width:48px;height:48px;background:rgba(255,255,255,0.2);border-radius:12px;display:inline-flex;align-items:center;justify-content:center;margin-bottom:12px;">
                    <span style="font-size:24px;">🌱</span>
                </div>
                <h1 style="color:white;font-size:20px;font-weight:700;margin:0;">LangkahTani</h1>
            </div>
            
            <!-- Body -->
            <div style="padding:32px 24px;">
                <h2 style="color:#1a1a1a;font-size:18px;font-weight:700;margin:0 0 8px 0;">Reset Password</h2>
                <p style="color:#666;font-size:14px;line-height:1.6;margin:0 0 24px 0;">
                    Kami menerima permintaan untuk mereset password akun Anda. Gunakan kode OTP di bawah ini:
                </p>
                
                <!-- OTP Code -->
                <div style="background:#f0fdf4;border:2px solid #bbf7d0;border-radius:12px;padding:20px;text-align:center;margin-bottom:24px;">
                    <p style="color:#666;font-size:12px;text-transform:uppercase;letter-spacing:2px;margin:0 0 8px 0;">Kode Verifikasi</p>
                    <p style="color:#16a34a;font-size:36px;font-weight:800;letter-spacing:8px;margin:0;font-family:monospace;">{otp_code}</p>
                </div>
                
                <p style="color:#999;font-size:12px;line-height:1.5;margin:0;">
                    Kode ini berlaku selama <strong>5 menit</strong>. Jika Anda tidak meminta reset password, abaikan email ini.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="padding:16px 24px;background:#f8faf8;border-top:1px solid #e5e7eb;">
                <p style="color:#999;font-size:11px;text-align:center;margin:0;">
                    © 2026 LangkahTani — Pendamping Bertani Modern
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    
    from_email = getattr(settings, "RESEND_FROM_EMAIL", "") or "LangkahTani <onboarding@resend.dev>"

    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": f"Kode Reset Password LangkahTani: {otp_code}",
        "html": html_content,
    }
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(RESEND_URL, headers=headers, json=payload)
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "message": f"Kode OTP berhasil dikirim ke {to_email}"
                }
            else:
                return {
                    "success": False,
                    "message": parse_resend_error(response)
                }
    except httpx.TimeoutException:
        return {
            "success": False,
            "message": "Timeout: Gagal menghubungi server email"
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Error: {str(e)}"
        }
