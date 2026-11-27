"""
Test Suite: Rate Limiter Client IP Extraction & Proxy Header Hardening (Finding #5 Remediation)

Verifies:
1. Request tanpa XFF -> fallback ke source IP.
2. XFF valid dari sumber yang tidak tepercaya -> XFF diabaikan, fallback ke source IP.
3. XFF spoofed / multiple IP -> ambil hop untrusted paling kanan (rightmost untrusted), abaikan hop palsu sebelumnya.
4. IPv4 valid -> diparse dan dinormalisasi dengan benar.
5. IPv6 valid -> diparse dan dinormalisasi dengan benar.
6. IP malformed -> ditolak, fallback aman ke source IP.
7. Empty header -> fallback aman ke source IP.
8. Header dengan whitespace -> distrip dan divalidasi.
9. Multiple proxy chain -> telusuri hop proxy tepercaya hingga hop klien pertama.
10. Fallback ke source IP -> jika header kosong/tidak ada/malformed/peer tidak tepercaya.
11. CF-Connecting-IP -> diprioritaskan di balik Cloudflare / Cloudflare Tunnel.
12. Default RATE_TRUST_PROXY_HEADERS adalah False (anti-spoofing default).
13. Fail-closed: `_trust_proxy()` mengembalikan False jika konfigurasi rusak.
"""
import os
import sys

# Ensure backend root on sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import get_settings
from app.services import rate_limit as rl

passed = 0
failed = 0


def check(name: str, cond: bool, detail: str = ""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}" + (f" ({detail})" if detail else ""))
    else:
        failed += 1
        print(f"  FAIL  {name}" + (f" ({detail})" if detail else ""))


print("\n--- Test Suite: Rate Limiter IP Security & Proxy Trust (Finding #5) ---")

# 1. Request tanpa XFF
res1 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd=None, real_ip=None, client_host="192.168.1.50", trust_proxy=True
)
check("1. Request tanpa XFF menggunakan source IP", res1 == "192.168.1.50", f"got {res1}")

# 2. XFF valid dari sumber yang tidak tepercaya (direct client connection)
res2 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="1.1.1.1",
    real_ip=None,
    client_host="203.0.113.195",
    trust_proxy=True,
    trusted_proxies="127.0.0.1,::1",
)
check(
    "2. XFF dari sumber tidak tepercaya diabaikan (anti-spoofing)",
    res2 == "203.0.113.195",
    f"got {res2}",
)

# 3. XFF spoofed / multiple IP (attacker prepends fake IP to XFF)
# Chain: "spoofed_ip_1, spoofed_ip_2, client_actual_ip"
res3 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="1.2.3.4, 5.6.7.8, 198.51.100.22",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check(
    "3. XFF multiple IP mengambil hop untrusted paling kanan (bukan hop pertama spoofed)",
    res3 == "198.51.100.22",
    f"got {res3}",
)

# 4. IPv4 valid
res4 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="203.0.113.50",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check("4. IPv4 valid berhasil diekstraksi dan dinormalisasi", res4 == "203.0.113.50", f"got {res4}")

# 5. IPv6 valid
res5 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="2001:db8:85a3::8a2e:370:7334",
    real_ip=None,
    client_host="::1",
    trust_proxy=True,
    trusted_proxies="::1",
)
check(
    "5. IPv6 valid berhasil diekstraksi dan dinormalisasi",
    res5 == "2001:db8:85a3::8a2e:370:7334",
    f"got {res5}",
)

# 6. IP malformed
res6_a = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="999.999.999.999",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
res6_b = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="attacker'; DROP TABLE users;--",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check("6a. IP malformed numerik di luar range ditolak -> fallback ke source", res6_a == "127.0.0.1", f"got {res6_a}")
check("6b. IP malformed string/injeksi ditolak -> fallback ke source", res6_b == "127.0.0.1", f"got {res6_b}")

# 7. Empty header
res7 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="",
    real_ip="",
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check("7. Header kosong fallback ke source IP", res7 == "127.0.0.1", f"got {res7}")

# 8. Header dengan whitespace
res8 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="   203.0.113.77   ",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check(
    "8. Header dengan whitespace berhasil dibersihkan",
    res8 == "203.0.113.77",
    f"got {res8}",
)

# 9. Multiple proxy chain (Client -> Proxy1 (10.0.0.1) -> Proxy2 (127.0.0.1) -> Backend)
res9 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="198.51.100.99, 10.0.0.1",
    real_ip=None,
    client_host="127.0.0.1",
    trust_proxy=True,
    trusted_proxies="127.0.0.1, 10.0.0.0/8",
)
check(
    "9. Multiple proxy chain menelusuri hop tepercaya hingga klien untrusted",
    res9 == "198.51.100.99",
    f"got {res9}",
)

# 10. Fallback ke source IP (saat tidak ada proxy tepercaya atau client_host None)
res10_a = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd=None, real_ip=None, client_host=None, trust_proxy=False
)
res10_b = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="1.2.3.4", real_ip=None, client_host=None, trust_proxy=False
)
check("10a. Request tanpa client_host mengembalikan 'unknown'", res10_a == "unknown", f"got {res10_a}")
check("10b. Request dengan XFF tapi trust_proxy=False dan client_host=None mengembalikan 'unknown'", res10_b == "unknown", f"got {res10_b}")

# 11. CF-Connecting-IP diprioritaskan
res11 = rl.SlidingWindowLimiter.client_ip_from_headers(
    fwd="1.1.1.1, 2.2.2.2",
    real_ip="10.0.0.5",
    client_host="127.0.0.1",
    cf_connecting_ip="198.51.100.123",
    trust_proxy=True,
    trusted_proxies="127.0.0.1",
)
check(
    "11. CF-Connecting-IP diprioritaskan di atas XFF dan X-Real-IP dari trusted peer",
    res11 == "198.51.100.123",
    f"got {res11}",
)

# 12. Default RATE_TRUST_PROXY_HEADERS adalah False
check(
    "12. RATE_TRUST_PROXY_HEADERS default adalah False di Settings",
    get_settings().RATE_TRUST_PROXY_HEADERS is False,
)

# 13. Fail-closed pada _trust_proxy()
orig_settings = rl.get_settings
try:
    rl.get_settings = lambda: (_ for _ in ()).throw(RuntimeError("Config error"))
    check("13. _trust_proxy() fail-closed (mengembalikan False) bila konfigurasi gagal", rl._trust_proxy() is False)
finally:
    rl.get_settings = orig_settings

print(f"\n==================================================")
print(f"  {passed} passed / {failed} failed")
if failed > 0:
    sys.exit(1)
print("  All Rate Limiter IP Security tests passed.\n")
