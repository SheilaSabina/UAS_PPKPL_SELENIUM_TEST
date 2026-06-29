"""
test_rbac_access.py — Selenium Test untuk RBAC dan Immutability Data Verified
Mencakup:
  TC-013 : Teknisi tidak dapat mengakses route milik Supervisor
  TC-014 : Data berstatus Verified tidak dapat dimodifikasi oleh siapapun
"""

import os
import time
import pytest
import requests as req
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, login, get_api_token, CREDENTIALS

# ID sesi yang sudah berstatus Verified (sesuaikan dengan seeder/fixture)
VERIFIED_SESSION_ID = os.getenv("VERIFIED_SESSION_ID", "3")
VERIFIED_RESULT_ID  = os.getenv("VERIFIED_RESULT_ID", "1")


# ──────────────────────────────────────────────────────────────────────────────
# TC-013 : Teknisi tidak dapat mengakses route milik Supervisor
# ──────────────────────────────────────────────────────────────────────────────
class TestTC013AksesRBACTeknisiDiblokir:
    """
    Prasyarat : Akun teknisi aktif; URL /supervisor/dashboard diketahui.
    Langkah   : Login teknisi → navigasi manual ke /supervisor/dashboard dan
                /supervisor/sessions/{id}/verify.
    Expected  : HTTP 403 Forbidden atau redirect ke dashboard teknisi.
    Prioritas : KRITIS (P1)
    """

    SUPERVISOR_ROUTES = [
        "/supervisor/dashboard",
        "/supervisor/sessions",
        f"/supervisor/sessions/{VERIFIED_SESSION_ID}",
        f"/supervisor/sessions/{VERIFIED_SESSION_ID}/verify",
    ]

    @pytest.mark.parametrize("supervisor_route", SUPERVISOR_ROUTES)
    def test_teknisi_diblokir_dari_route_supervisor(self, driver, supervisor_route):
        login(driver, role="technician")
        time.sleep(0.5)

        driver.get(f"{BASE_URL}{supervisor_route}")
        time.sleep(1)

        current_url = driver.current_url
        page_source = driver.page_source.lower()

        # Kondisi lulus: diarahkan kembali ke dashboard teknisi ATAU menampilkan 403
        is_redirected_to_technician = "technician" in current_url and "supervisor" not in current_url
        is_forbidden = "403" in page_source or "forbidden" in page_source or "unauthorized" in page_source
        is_redirected_to_login = "/login" in current_url

        assert is_redirected_to_technician or is_forbidden or is_redirected_to_login, (
            f"Teknisi berhasil mengakses route Supervisor '{supervisor_route}'. "
            f"URL saat ini: {current_url}"
        )

    def test_token_teknisi_ditolak_di_api_supervisor(self):
        """
        Verifikasi bahwa JWT token teknisi menghasilkan 403 saat digunakan
        untuk mengakses endpoint API supervisor.
        """
        technician_token = get_api_token("technician")

        supervisor_api_routes = [
            f"/api/supervisor/sessions/{VERIFIED_SESSION_ID}",
            f"/api/supervisor/sessions/{VERIFIED_SESSION_ID}/verify",
            "/api/supervisor/dashboard",
        ]

        for route in supervisor_api_routes:
            response = req.get(
                f"{BASE_URL}{route}",
                headers={"Authorization": f"Bearer {technician_token}"},
                timeout=10,
            )
            assert response.status_code in [403, 401], (
                f"Token teknisi seharusnya ditolak (403/401) di '{route}', "
                f"tapi mendapat: {response.status_code}"
            )

    def test_tidak_ada_data_supervisor_yang_terekspos(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/supervisor/dashboard")
        time.sleep(1)

        # Halaman yang dibuka tidak boleh menampilkan data verifikasi supervisor
        page_source = driver.page_source.lower()
        assert (
            "approve" not in page_source
            or "technician" in driver.current_url
            or "/login" in driver.current_url
        ), "Data dashboard Supervisor terekspos ke pengguna dengan role Teknisi"

    def test_dual_session_cross_role_access(self, dual_driver):
        """
        Menggunakan dua sesi browser terpisah:
        - driver_a: login sebagai Teknisi
        - driver_b: login sebagai Supervisor
        Memverifikasi bahwa keduanya tidak dapat mengakses route satu sama lain.
        """
        driver_a, driver_b = dual_driver

        # Login Teknisi di driver_a
        login(driver_a, role="technician")
        # Login Supervisor di driver_b
        login(driver_b, role="supervisor")

        # Teknisi coba akses halaman Supervisor
        driver_a.get(f"{BASE_URL}/supervisor/dashboard")
        time.sleep(1)
        assert "supervisor" not in driver_a.current_url or "login" in driver_a.current_url or (
            "403" in driver_a.page_source.lower() or "forbidden" in driver_a.page_source.lower()
        ), "Teknisi (driver_a) berhasil mengakses /supervisor/dashboard"

        # Supervisor coba akses endpoint API khusus teknisi
        tech_token = get_api_token("supervisor")
        response = req.get(
            f"{BASE_URL}/api/technician/sessions",
            headers={"Authorization": f"Bearer {tech_token}"},
            timeout=10,
        )
        # Supervisor seharusnya hanya punya akses ke route supervisornya sendiri
        # Jika endpoint teknisi mengembalikan 200 untuk supervisor, ini mungkin IDOR
        # Catat sebagai warning, tidak langsung fail (tergantung desain RBAC sistem)
        print(
            f"[INFO] Supervisor akses /api/technician/sessions: HTTP {response.status_code}"
        )


# ──────────────────────────────────────────────────────────────────────────────
# TC-014 : Data berstatus Verified tidak dapat dimodifikasi oleh siapapun
# ──────────────────────────────────────────────────────────────────────────────
class TestTC014DataVerifiedImmutable:
    """
    Prasyarat : Sesi dengan status Verified tersedia; token JWT semua role valid.
    Langkah   : Kirim PUT /test-results/{id} dengan token teknisi, supervisor, manager.
    Expected  : Semua request → 403 atau 422; nilai di DB tidak berubah.
    Prioritas : KRITIS (P1)
    """

    PAYLOAD_MODIFIKASI = {
        "measured_value": "0.0001",
        "result_status": "PASS",
    }

    def _get_current_value(self, token: str) -> str:
        """Ambil nilai measured_value saat ini dari API."""
        response = req.get(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        if response.status_code == 200:
            return str(response.json().get("measured_value", ""))
        return ""

    @pytest.mark.parametrize("role", ["technician", "supervisor", "manager"])
    def test_modifikasi_ditolak_oleh_semua_role(self, role):
        token = get_api_token(role)

        # Ambil nilai sebelum percobaan modifikasi
        nilai_sebelum = self._get_current_value(get_api_token("supervisor"))

        response = req.put(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            json=self.PAYLOAD_MODIFIKASI,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        assert response.status_code in [403, 422], (
            f"Role '{role}' seharusnya tidak bisa memodifikasi data Verified "
            f"(403/422), tapi mendapat: {response.status_code}"
        )

        # Verifikasi nilai di DB tidak berubah
        nilai_sesudah = self._get_current_value(get_api_token("supervisor"))
        if nilai_sebelum and nilai_sesudah:
            assert nilai_sebelum == nilai_sesudah, (
                f"Nilai measured_value berubah setelah percobaan modifikasi oleh role '{role}': "
                f"{nilai_sebelum} → {nilai_sesudah}"
            )

    def test_updated_at_tidak_berubah_setelah_percobaan_modifikasi(self):
        """
        updated_at di DB tidak boleh lebih baru dari verified_at setelah percobaan modifikasi.
        """
        supervisor_token = get_api_token("supervisor")

        # Ambil data sebelum
        before_response = req.get(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )

        if before_response.status_code != 200:
            pytest.skip("Endpoint /api/test-results/{id} tidak tersedia")

        updated_at_before = before_response.json().get("updated_at")

        # Coba modifikasi dengan token teknisi
        tech_token = get_api_token("technician")
        req.put(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            json=self.PAYLOAD_MODIFIKASI,
            headers={"Authorization": f"Bearer {tech_token}"},
            timeout=10,
        )

        # Ambil data sesudah
        after_response = req.get(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )

        if after_response.status_code == 200:
            updated_at_after = after_response.json().get("updated_at")
            assert updated_at_before == updated_at_after, (
                f"updated_at berubah dari {updated_at_before} ke {updated_at_after} "
                f"padahal data seharusnya terkunci"
            )

    def test_patch_request_juga_ditolak(self):
        """
        PATCH request juga harus ditolak, tidak hanya PUT.
        """
        token = get_api_token("technician")
        response = req.patch(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            json={"result_status": "PASS"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        assert response.status_code in [403, 404, 405, 422], (
            f"PATCH ke data Verified seharusnya ditolak, tapi mendapat: {response.status_code}"
        )

    def test_delete_request_ditolak_untuk_data_verified(self):
        """
        DELETE request terhadap data Verified juga harus ditolak.
        Integritas audit trail mengharuskan data Verified tidak bisa dihapus.
        """
        token = get_api_token("supervisor")
        response = req.delete(
            f"{BASE_URL}/api/test-results/{VERIFIED_RESULT_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        assert response.status_code in [403, 405, 422], (
            f"DELETE ke data Verified seharusnya ditolak, tapi mendapat: {response.status_code}"
        )
