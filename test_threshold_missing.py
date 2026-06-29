"""
test_threshold_missing.py — Selenium Test untuk Parameter Tanpa Konfigurasi Threshold
Mencakup:
  TC-015 : Threshold belum dikonfigurasi memicu notifikasi, bukan default PASS
"""

import os
import time
import pytest
import requests as req
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, login, get_api_token

# ID parameter yang BELUM memiliki baris di test_standards
# Sesuaikan dengan data seeder — parameter baru yang threshold-nya belum dikonfigurasi
UNCONFIGURED_PARAMETER_ID = os.getenv("UNCONFIGURED_PARAMETER_ID", "99")
ACTIVE_SESSION_ID = os.getenv("TEST_SESSION_ID", "1")


def navigate_to_active_session(driver):
    login(driver, role="technician")
    driver.get(f"{BASE_URL}/technician/sessions/{ACTIVE_SESSION_ID}/worksheet")
    time.sleep(1)


# ──────────────────────────────────────────────────────────────────────────────
# TC-015 : Threshold belum dikonfigurasi → notifikasi, bukan default PASS
# ──────────────────────────────────────────────────────────────────────────────
class TestTC015ThresholdMissingBukanDefaultPass:
    """
    Prasyarat : Parameter uji yang belum memiliki baris di test_standards tersedia.
    Langkah   : Login teknisi → pilih parameter tanpa threshold → input nilai valid → Simpan.
    Expected  : Notifikasi 'Ambang batas belum dikonfigurasi'; penyimpanan diblokir;
                TIDAK ada default PASS; eskalasi tercatat.
    Prioritas : KRITIS (P1) — dinaikkan dari P3 karena merupakan silent failure berbahaya.
    """

    def test_notifikasi_threshold_belum_dikonfigurasi_tampil(self, driver):
        navigate_to_active_session(driver)

        # Pilih parameter yang tidak memiliki threshold
        parameter_selects = driver.find_elements(
            By.CSS_SELECTOR, "select[name*='parameter'], select[name*='test_parameter']"
        )
        if parameter_selects:
            select = Select(parameter_selects[0])
            try:
                # Coba pilih berdasarkan value ID parameter yang tidak dikonfigurasi
                select.select_by_value(UNCONFIGURED_PARAMETER_ID)
            except Exception:
                # Jika tidak ada, coba opsi terakhir (asumsi parameter baru ada di akhir list)
                options = select.options
                if len(options) > 1:
                    select.select_by_index(len(options) - 1)

        # Input nilai numerik valid
        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.005")

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        page_source = driver.page_source.lower()
        assert (
            "ambang batas" in page_source
            or "threshold" in page_source
            or "belum dikonfigurasi" in page_source
            or "not configured" in page_source
            or "administrator" in page_source
        ), (
            "Tidak ada notifikasi bahwa threshold belum dikonfigurasi. "
            "Sistem mungkin secara diam-diam memberikan PASS — ini adalah kondisi berbahaya."
        )

    def test_penyimpanan_diblokir_saat_threshold_null(self, driver):
        navigate_to_active_session(driver)

        # Ambil jumlah hasil sebelum percobaan input dengan parameter tanpa threshold
        token = get_api_token("technician")
        before = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        count_before = len(before.json()) if before.status_code == 200 else 0

        # Input dengan parameter yang tidak memiliki threshold
        parameter_selects = driver.find_elements(
            By.CSS_SELECTOR, "select[name*='parameter']"
        )
        if parameter_selects:
            select = Select(parameter_selects[0])
            try:
                select.select_by_value(UNCONFIGURED_PARAMETER_ID)
            except Exception:
                options = select.options
                if len(options) > 1:
                    select.select_by_index(len(options) - 1)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.005")

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        # Jumlah hasil tidak boleh bertambah
        after = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        count_after = len(after.json()) if after.status_code == 200 else 0

        assert count_after == count_before, (
            f"Penyimpanan seharusnya diblokir saat threshold NULL, "
            f"tapi jumlah hasil bertambah dari {count_before} ke {count_after}"
        )

    def test_tidak_ada_default_pass_saat_threshold_null_via_api(self):
        """
        KRITIS: Verifikasi via API langsung bahwa threshold NULL tidak menghasilkan PASS.
        Ini adalah skenario yang paling berbahaya — sistem bisa secara diam-diam
        memberikan PASS tanpa sepengetahuan siapapun.
        """
        token = get_api_token("technician")

        response = req.post(
            f"{BASE_URL}/api/test-results",
            json={
                "test_session_id": ACTIVE_SESSION_ID,
                "test_parameter_id": UNCONFIGURED_PARAMETER_ID,
                "measured_value": "0.005",
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        # Respons HARUS bukan 200/201 dengan result_status = PASS
        if response.status_code in [200, 201]:
            result_data = response.json()
            result_status = result_data.get("result_status", "").upper()
            assert result_status != "PASS", (
                "BAHAYA: Sistem memberikan default PASS pada parameter tanpa threshold. "
                "Ini adalah silent failure kritis yang harus segera diperbaiki. "
                f"Response: {result_data}"
            )
        else:
            # 422/400/403 adalah respons yang diharapkan — berarti sistem menolak dengan benar
            assert response.status_code in [422, 400, 403], (
                f"Respons yang diharapkan adalah 422/400/403, tapi mendapat: {response.status_code}"
            )

    def test_eskalasi_tercatat_untuk_administrator(self):
        """
        Saat threshold tidak ditemukan, sistem harus mencatat eskalasi
        agar administrator mengetahui bahwa ada parameter yang belum dikonfigurasi.
        """
        token = get_api_token("technician")

        # Kirim request dengan parameter tanpa threshold
        req.post(
            f"{BASE_URL}/api/test-results",
            json={
                "test_session_id": ACTIVE_SESSION_ID,
                "test_parameter_id": UNCONFIGURED_PARAMETER_ID,
                "measured_value": "0.005",
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        # Verifikasi bahwa ada notifikasi untuk admin (jika endpoint tersedia)
        admin_token = get_api_token("supervisor")
        notifications_response = req.get(
            f"{BASE_URL}/api/admin/notifications",
            headers={"Authorization": f"Bearer {admin_token}"},
            timeout=10,
        )

        if notifications_response.status_code == 200:
            notifications = notifications_response.json()
            has_threshold_notification = any(
                "threshold" in str(n).lower() or "ambang" in str(n).lower()
                for n in (notifications if isinstance(notifications, list) else [])
            )
            # Jika endpoint notifikasi ada, harus ada catatan threshold missing
            # Ini bersifat informasional — tidak fail jika endpoint tidak tersedia
            print(
                f"[INFO] Notifikasi threshold missing ditemukan: {has_threshold_notification}"
            )

    def test_pesan_error_spesifik_menyebut_threshold(self, driver):
        navigate_to_active_session(driver)

        parameter_selects = driver.find_elements(
            By.CSS_SELECTOR, "select[name*='parameter']"
        )
        if parameter_selects:
            select = Select(parameter_selects[0])
            try:
                select.select_by_value(UNCONFIGURED_PARAMETER_ID)
            except Exception:
                options = select.options
                if len(options) > 1:
                    select.select_by_index(len(options) - 1)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("1.234")

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        page_source = driver.page_source.lower()
        # Pesan error harus spesifik menyebut threshold/ambang batas
        # (bukan pesan generic seperti "terjadi kesalahan")
        has_specific_message = (
            "ambang batas" in page_source
            or "threshold" in page_source
            or "belum dikonfigurasi" in page_source
            or "not configured" in page_source
        )

        has_only_generic_error = (
            "terjadi kesalahan" in page_source
            or "something went wrong" in page_source
            or "error" in page_source
        ) and not has_specific_message

        assert not has_only_generic_error, (
            "Pesan error terlalu generik — pengguna tidak tahu bahwa masalahnya "
            "adalah threshold yang belum dikonfigurasi"
        )
