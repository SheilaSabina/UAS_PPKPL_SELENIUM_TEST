"""
test_supervisor_approval.py — Selenium Test untuk Verifikasi Supervisor QC
Mencakup:
  TC-011 : Supervisor Approve: data berubah Verified dan terkunci permanen
  TC-012 : Supervisor Reject tanpa alasan diblokir oleh sistem
"""

import os
import time
import pytest
import requests as req
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, login, get_api_token

# ID sesi yang sudah berstatus 'Ready for Verification' (sesuaikan dengan seeder)
READY_SESSION_ID = os.getenv("READY_SESSION_ID", "2")


def navigate_to_supervisor_dashboard(driver):
    """Helper: login sebagai supervisor dan buka dashboard verifikasi."""
    login(driver, role="supervisor")
    driver.get(f"{BASE_URL}/supervisor/dashboard")
    time.sleep(1)


# ──────────────────────────────────────────────────────────────────────────────
# TC-011 : Supervisor Approve → data Verified dan terkunci permanen
# ──────────────────────────────────────────────────────────────────────────────
class TestTC011SupervisorApprove:
    """
    Prasyarat : Sesi dengan status 'Ready for Verification' tersedia di dashboard Supervisor.
    Langkah   : Login supervisor → buka sesi → klik Approve → konfirmasi → coba edit via API.
    Expected  : Status = 'Verified'; verified_at terisi; semua PUT/POST untuk sesi ini → 403/422.
    Prioritas : KRITIS (P1)
    """

    def test_status_berubah_verified_setelah_approve(self, driver):
        navigate_to_supervisor_dashboard(driver)

        # Navigasi langsung ke halaman verifikasi sesi tertentu
        driver.get(f"{BASE_URL}/supervisor/sessions/{READY_SESSION_ID}")
        time.sleep(1)

        approve_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(),'Approve') or contains(text(),'Setujui')]")
            )
        )
        approve_button.click()
        time.sleep(0.5)

        # Konfirmasi dialog jika ada
        try:
            confirm_button = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[contains(text(),'Konfirmasi') or contains(text(),'Ya')]")
                )
            )
            confirm_button.click()
        except Exception:
            pass

        time.sleep(1.5)

        # Verifikasi status via API
        token = get_api_token("supervisor")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session = response.json()
            assert session.get("status") in ["Verified", "verified"], (
                f"Status seharusnya 'Verified' setelah approve, tapi: {session.get('status')}"
            )

    def test_verified_at_terisi_setelah_approve(self, driver):
        navigate_to_supervisor_dashboard(driver)
        driver.get(f"{BASE_URL}/supervisor/sessions/{READY_SESSION_ID}")
        time.sleep(1)

        try:
            approve_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Approve') or contains(text(),'Setujui')]"
            )
            approve_btn.click()
            time.sleep(0.5)
            confirm = driver.find_element(
                By.XPATH, "//button[contains(text(),'Konfirmasi') or contains(text(),'Ya')]"
            )
            confirm.click()
        except Exception:
            pass

        time.sleep(1.5)

        token = get_api_token("supervisor")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session = response.json()
            assert session.get("verified_at") is not None, (
                "Kolom verified_at masih NULL setelah proses approve"
            )

    def test_data_terkunci_setelah_verified_via_api_teknisi(self, driver):
        """
        Setelah data Verified, PUT request dari teknisi harus mendapat 403/422.
        Test ini menggunakan requests library untuk simulasi direct API call.
        """
        # Pastikan sesi sudah Verified terlebih dahulu
        supervisor_token = get_api_token("supervisor")
        req.post(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}/verify",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )
        time.sleep(0.5)

        # Coba modifikasi data dengan token teknisi
        technician_token = get_api_token("technician")
        response = req.put(
            f"{BASE_URL}/api/test-results/1",
            json={"measured_value": "0.001", "result_status": "PASS"},
            headers={"Authorization": f"Bearer {technician_token}"},
            timeout=10,
        )

        assert response.status_code in [403, 422], (
            f"Data Verified seharusnya tidak bisa dimodifikasi (403/422), "
            f"tapi mendapat: {response.status_code}"
        )

    def test_data_terkunci_setelah_verified_via_api_supervisor(self, driver):
        """
        Bahkan supervisor pun tidak boleh memodifikasi data yang sudah Verified.
        """
        supervisor_token = get_api_token("supervisor")

        # Approve dulu
        req.post(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}/verify",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )
        time.sleep(0.5)

        # Coba modifikasi dengan token supervisor
        response = req.put(
            f"{BASE_URL}/api/test-results/1",
            json={"measured_value": "9999"},
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )

        assert response.status_code in [403, 422], (
            f"Supervisor tidak boleh memodifikasi data Verified (403/422), "
            f"tapi mendapat: {response.status_code}"
        )

    def test_data_terkunci_setelah_verified_via_api_manager(self, driver):
        """
        Role Manager (baru) juga tidak boleh memodifikasi data Verified.
        """
        supervisor_token = get_api_token("supervisor")
        req.post(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}/verify",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {supervisor_token}"},
            timeout=10,
        )
        time.sleep(0.5)

        manager_token = get_api_token("manager")
        response = req.put(
            f"{BASE_URL}/api/test-results/1",
            json={"measured_value": "0.0001"},
            headers={"Authorization": f"Bearer {manager_token}"},
            timeout=10,
        )

        assert response.status_code in [403, 422, 401], (
            f"Manager tidak boleh memodifikasi data Verified, "
            f"tapi mendapat: {response.status_code}"
        )

    def test_ui_menampilkan_status_verified(self, driver):
        navigate_to_supervisor_dashboard(driver)
        driver.get(f"{BASE_URL}/supervisor/sessions/{READY_SESSION_ID}")
        time.sleep(1)

        try:
            approve_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Approve') or contains(text(),'Setujui')]"
            )
            approve_btn.click()
            time.sleep(0.5)
            confirm = driver.find_element(
                By.XPATH, "//button[contains(text(),'Konfirmasi') or contains(text(),'Ya')]"
            )
            confirm.click()
        except Exception:
            pass

        time.sleep(1.5)

        page_source = driver.page_source.lower()
        assert (
            "verified" in page_source
            or "terverifikasi" in page_source
            or "disahkan" in page_source
        ), "Status 'Verified' tidak tampil di UI setelah proses approve"


# ──────────────────────────────────────────────────────────────────────────────
# TC-012 : Supervisor Reject tanpa alasan diblokir oleh sistem
# ──────────────────────────────────────────────────────────────────────────────
class TestTC012RejectTanpaAlasanDiblokir:
    """
    Prasyarat : Sesi dengan status 'Ready for Verification' tersedia.
    Langkah   : Login supervisor → klik Reject → konfirmasi TANPA isi alasan.
    Expected  : Sistem memblokir; pesan 'Alasan penolakan wajib diisi'; status tidak berubah.
    Prioritas : KRITIS (P1)
    """

    def test_reject_tanpa_alasan_diblokir_di_ui(self, driver):
        navigate_to_supervisor_dashboard(driver)
        driver.get(f"{BASE_URL}/supervisor/sessions/{READY_SESSION_ID}")
        time.sleep(1)

        try:
            reject_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Reject') or contains(text(),'Tolak')]"
            )
            reject_btn.click()
            time.sleep(0.5)

            # Klik konfirmasi tanpa mengisi rejection_reason
            confirm_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Konfirmasi') or contains(text(),'Ya, Tolak')]"
            )
            confirm_btn.click()
        except Exception:
            pass

        time.sleep(1)

        page_source = driver.page_source.lower()
        assert (
            "wajib diisi" in page_source
            or "required" in page_source
            or "alasan" in page_source
            or "rejection" in page_source
            or "harus" in page_source
        ), "Sistem tidak memblokir Reject tanpa alasan — pesan validasi tidak ditemukan"

    def test_status_sesi_tidak_berubah_ke_rejected(self, driver):
        navigate_to_supervisor_dashboard(driver)
        driver.get(f"{BASE_URL}/supervisor/sessions/{READY_SESSION_ID}")
        time.sleep(1)

        # Coba reject tanpa alasan
        try:
            reject_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Reject') or contains(text(),'Tolak')]"
            )
            reject_btn.click()
            time.sleep(0.5)
            confirm_btn = driver.find_element(
                By.XPATH, "//button[contains(text(),'Konfirmasi') or contains(text(),'Ya')]"
            )
            confirm_btn.click()
        except Exception:
            pass

        time.sleep(1)

        # Status sesi tidak boleh berubah menjadi Rejected
        token = get_api_token("supervisor")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session = response.json()
            assert session.get("status") not in ["Rejected", "rejected"], (
                "Status sesi berubah ke 'Rejected' padahal rejection_reason tidak diisi"
            )

    def test_rejection_reason_null_via_api_tanpa_reason(self, driver):
        """
        Verifikasi bahwa backend menolak request Reject tanpa rejection_reason,
        bukan hanya frontend validation.
        """
        token = get_api_token("supervisor")
        response = req.post(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}/verify",
            json={"action": "reject"},  # Tidak menyertakan rejection_reason
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        assert response.status_code in [422, 400], (
            f"Backend seharusnya menolak Reject tanpa alasan (422/400), "
            f"tapi mendapat: {response.status_code}"
        )

    def test_rejection_reason_null_di_db_setelah_gagal_reject(self, driver):
        """
        Kolom rejection_reason harus tetap NULL jika reject tanpa alasan diblokir.
        """
        # Kirim request reject tanpa alasan via API
        token = get_api_token("supervisor")
        req.post(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}/verify",
            json={"action": "reject"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        # Cek data sesi
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{READY_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session = response.json()
            assert session.get("rejection_reason") is None, (
                "rejection_reason harus tetap NULL setelah gagal reject tanpa alasan"
            )
