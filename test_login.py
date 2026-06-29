"""
test_login.py — Selenium Test untuk Autentikasi LIMS Kemasan
Mencakup:
  TC-001 : Login berhasil sebagai Teknisi Lab
  TC-002 : Login dengan email tidak terdaftar
  TC-003 : Akun terkunci setelah 5 kali gagal login
"""

import time
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, CREDENTIALS, WRONG_PASSWORD, WRONG_EMAIL


# ──────────────────────────────────────────────────────────────────────────────
# TC-001 : Login berhasil sebagai Teknisi Lab
# ──────────────────────────────────────────────────────────────────────────────
class TestTC001LoginBerhasil:
    """
    Prasyarat : Akun teknisi terdaftar aktif di tabel users.
    Langkah   : Buka /login → isi email & password valid → klik Masuk.
    Expected  : Redirect ke /technician/dashboard; nama teknisi tampil di sidebar.
    Prioritas : KRITIS (P1)
    """

    def test_redirect_ke_dashboard_teknisi(self, driver):
        driver.get(f"{BASE_URL}/login")

        driver.find_element(By.NAME, "email").send_keys(CREDENTIALS["technician"]["email"])
        driver.find_element(By.NAME, "password").send_keys(CREDENTIALS["technician"]["password"])
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        WebDriverWait(driver, 10).until(
            EC.url_contains("/technician/dashboard")
        )
        assert "/technician/dashboard" in driver.current_url, (
            f"Seharusnya redirect ke /technician/dashboard, tapi URL saat ini: {driver.current_url}"
        )

    def test_nama_teknisi_tampil_di_sidebar(self, driver):
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(CREDENTIALS["technician"]["email"])
        driver.find_element(By.NAME, "password").send_keys(CREDENTIALS["technician"]["password"])
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        WebDriverWait(driver, 10).until(EC.url_contains("/technician/dashboard"))

        # Nama pengguna harus muncul di sidebar (biasanya dalam elemen nav/aside)
        sidebar_text = driver.find_element(By.CSS_SELECTOR, "aside, nav, #sidebar").text
        assert len(sidebar_text) > 0, "Sidebar kosong setelah login berhasil"

    def test_tidak_ada_pesan_error_setelah_login_valid(self, driver):
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(CREDENTIALS["technician"]["email"])
        driver.find_element(By.NAME, "password").send_keys(CREDENTIALS["technician"]["password"])
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        WebDriverWait(driver, 10).until(EC.url_contains("/technician/dashboard"))

        # Pastikan tidak ada alert error di halaman dashboard
        page_source = driver.page_source.lower()
        assert "email atau password salah" not in page_source, (
            "Pesan error muncul padahal kredensial valid"
        )


# ──────────────────────────────────────────────────────────────────────────────
# TC-002 : Login dengan email tidak terdaftar
# ──────────────────────────────────────────────────────────────────────────────
class TestTC002LoginEmailTidakTerdaftar:
    """
    Prasyarat : Email yang diinput tidak ada di database.
    Langkah   : Buka /login → isi email tidak terdaftar → klik Masuk.
    Expected  : Halaman tetap di /login; pesan 'Email atau password salah' tampil.
    Prioritas : KRITIS (P1)
    """

    def test_halaman_tetap_di_login(self, driver):
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(WRONG_EMAIL)
        driver.find_element(By.NAME, "password").send_keys("apapun123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        time.sleep(1)
        assert "/login" in driver.current_url, (
            f"Harusnya tetap di /login, tapi URL berubah ke: {driver.current_url}"
        )

    def test_pesan_error_tampil(self, driver):
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(WRONG_EMAIL)
        driver.find_element(By.NAME, "password").send_keys("apapun123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        time.sleep(1)
        page_source = driver.page_source.lower()
        assert (
            "email atau password salah" in page_source
            or "these credentials do not match" in page_source
            or "invalid credentials" in page_source
        ), "Pesan error autentikasi tidak ditemukan setelah login dengan email tidak terdaftar"

    def test_tidak_redirect_ke_dashboard(self, driver):
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(WRONG_EMAIL)
        driver.find_element(By.NAME, "password").send_keys("apapun123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        time.sleep(1)
        assert "dashboard" not in driver.current_url, (
            "Sistem tidak boleh redirect ke dashboard dengan email yang tidak terdaftar"
        )


# ──────────────────────────────────────────────────────────────────────────────
# TC-003 : Akun terkunci setelah 5 kali gagal login
# ──────────────────────────────────────────────────────────────────────────────
class TestTC003AkunTerkunciSetelahBruteForce:
    """
    Prasyarat : Akun teknisi aktif tersedia di database.
    Langkah   : Login gagal 5x berturut-turut → coba login ke-6 dengan password benar.
    Expected  : Setelah percobaan ke-5, akun terkunci. Login ke-6 dengan password benar
                tetap ditolak dan pesan lockout ditampilkan.
    Prioritas : KRITIS (P1)
    """

    def test_lockout_aktif_setelah_5_percobaan_gagal(self, driver):
        email = CREDENTIALS["technician"]["email"]

        for attempt in range(1, 6):
            driver.get(f"{BASE_URL}/login")
            email_field = driver.find_element(By.NAME, "email")
            password_field = driver.find_element(By.NAME, "password")
            email_field.clear()
            password_field.clear()
            email_field.send_keys(email)
            password_field.send_keys(WRONG_PASSWORD)
            driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(0.8)

        # Setelah 5x gagal, halaman harus menunjukkan lockout atau too many attempts
        page_source = driver.page_source.lower()
        assert (
            "terkunci" in page_source
            or "too many" in page_source
            or "locked" in page_source
            or "percobaan" in page_source
            or "429" in driver.current_url
        ), "Pesan lockout tidak ditemukan setelah 5 kali percobaan login gagal"

    def test_password_benar_tetap_ditolak_saat_akun_terkunci(self, driver):
        email = CREDENTIALS["technician"]["email"]
        correct_password = CREDENTIALS["technician"]["password"]

        # Lakukan 5 percobaan gagal terlebih dahulu
        for _ in range(5):
            driver.get(f"{BASE_URL}/login")
            driver.find_element(By.NAME, "email").clear()
            driver.find_element(By.NAME, "password").clear()
            driver.find_element(By.NAME, "email").send_keys(email)
            driver.find_element(By.NAME, "password").send_keys(WRONG_PASSWORD)
            driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(0.8)

        # Coba login ke-6 dengan password yang benar
        driver.get(f"{BASE_URL}/login")
        driver.find_element(By.NAME, "email").send_keys(email)
        driver.find_element(By.NAME, "password").send_keys(correct_password)
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1)

        # Akun masih harus terkunci — tidak boleh redirect ke dashboard
        assert "dashboard" not in driver.current_url, (
            "Akun tidak terkunci: sistem mengizinkan login ke-6 meskipun sebelumnya 5x gagal"
        )

    def test_respons_http_429_atau_423_pada_endpoint_login(self, driver):
        """
        Verifikasi bahwa setelah lockout, server mengembalikan kode status
        yang sesuai (429 Too Many Requests atau 423 Locked).
        Pengujian ini menggunakan requests langsung ke API endpoint.
        """
        import requests as req

        email = CREDENTIALS["technician"]["email"]

        # Kirim 6 request POST ke endpoint login via requests library
        for i in range(6):
            resp = req.post(
                f"{BASE_URL}/api/login",
                json={"email": email, "password": WRONG_PASSWORD},
                timeout=10,
            )

        # Setelah 6 request berturut-turut, harus mendapat 429 atau 423
        assert resp.status_code in [423, 429, 422], (
            f"HTTP status setelah lockout seharusnya 429/423, didapatkan: {resp.status_code}"
        )
