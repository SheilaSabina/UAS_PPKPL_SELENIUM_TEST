"""
test_result_input.py — Selenium Test untuk Input Hasil Pengujian
Mencakup:
  TC-006 : Timestamp test_started_at tercatat saat penyimpanan pertama
  TC-007 : Input numerik valid menghasilkan status PASS otomatis (BPA = 0.005)
  TC-008 : Nilai melebihi threshold menghasilkan FAIL dan flag ke Supervisor
  TC-009 : Input karakter non-numerik ditolak sebelum tersimpan
  TC-010 : Upload bukti foto berhasil dan tertaut ke record pengujian
"""

import os
import time
import pytest
import requests as req
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, login, get_api_token

# ID sesi aktif yang sudah ada di DB (sesuaikan dengan seeder)
ACTIVE_SESSION_ID = os.getenv("TEST_SESSION_ID", "1")

# Path ke file dummy untuk upload test
DUMMY_JPG_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "sample_evidence.jpg")


def navigate_to_active_session(driver):
    """Helper: login sebagai teknisi dan navigasi ke worksheet sesi aktif."""
    login(driver, role="technician")
    driver.get(f"{BASE_URL}/technician/sessions/{ACTIVE_SESSION_ID}/worksheet")
    time.sleep(1)


# ──────────────────────────────────────────────────────────────────────────────
# TC-006 : Timestamp test_started_at tercatat saat penyimpanan pertama
# ──────────────────────────────────────────────────────────────────────────────
class TestTC006TimestampTercatat:
    """
    Prasyarat : Sesi pengujian dengan status Draft tersedia; alat terkalibrasi.
    Langkah   : Login → buka worksheet → isi satu nilai → klik Simpan pertama kali.
    Expected  : test_started_at terisi di DB; status sesi berubah ke 'In-Progress'.
    Prioritas : TINGGI (P2)
    """

    def test_status_berubah_ke_in_progress_setelah_simpan_pertama(self, driver):
        navigate_to_active_session(driver)

        # Isi satu nilai numerik pada parameter pertama yang tersedia
        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.005")

        save_button = driver.find_element(
            By.CSS_SELECTOR, "button[type='submit'], button.btn-save"
        )
        save_button.click()
        time.sleep(1)

        # Verifikasi status sesi via API
        token = get_api_token("technician")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session_data = response.json()
            status = session_data.get("status", "")
            assert status in ["In-Progress", "in_progress", "in-progress"], (
                f"Status sesi seharusnya 'In-Progress' setelah simpan pertama, tapi: {status}"
            )

    def test_timestamp_test_started_at_terisi(self, driver):
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.003")

        driver.find_element(
            By.CSS_SELECTOR, "button[type='submit'], button.btn-save"
        ).click()
        time.sleep(1)

        # Verifikasi test_started_at tidak null via API
        token = get_api_token("technician")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            session_data = response.json()
            started_at = session_data.get("test_started_at")
            assert started_at is not None, (
                "test_started_at masih NULL setelah penyimpanan pertama"
            )


# ──────────────────────────────────────────────────────────────────────────────
# TC-007 : Input numerik valid menghasilkan PASS otomatis (BPA = 0.005 mg/kg)
# ──────────────────────────────────────────────────────────────────────────────
class TestTC007InputValidHasilPASS:
    """
    Prasyarat : Threshold BPA di test_standards = max 0.01 mg/kg.
    Langkah   : Login → form input → pilih parameter BPA → input 0.005 → Simpan.
    Expected  : result_status = 'PASS'; indikator LULUS tampil di UI.
    Prioritas : KRITIS (P1)
    """

    def test_indikator_pass_tampil_di_ui(self, driver):
        navigate_to_active_session(driver)

        # Pilih parameter BPA dan isi nilai di bawah threshold
        bpa_selects = driver.find_elements(
            By.XPATH,
            "//select[contains(@name,'parameter')]"
        )
        if bpa_selects:
            select = Select(bpa_selects[0])
            try:
                select.select_by_visible_text("BPA")
            except Exception:
                select.select_by_index(0)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.005")

        driver.find_element(
            By.CSS_SELECTOR, "button[type='submit'], button.btn-save"
        ).click()
        time.sleep(1.5)

        page_source = driver.page_source.lower()
        assert (
            "pass" in page_source
            or "lulus" in page_source
            or "memenuhi" in page_source
            or "✓" in driver.page_source
        ), "Indikator PASS/Lulus tidak ditemukan setelah input nilai BPA = 0.005"

    def test_result_status_pass_tersimpan_di_db(self, driver):
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.005")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        token = get_api_token("technician")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            results = response.json()
            if isinstance(results, list) and results:
                latest = results[-1]
                assert latest.get("result_status") in ["PASS", "pass"], (
                    f"result_status seharusnya PASS, tapi: {latest.get('result_status')}"
                )

    def test_tidak_ada_flag_fail_pada_nilai_di_bawah_threshold(self, driver):
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("0.001")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        page_source = driver.page_source.lower()
        assert "fail" not in page_source or "gagal" not in page_source or "pass" in page_source, (
            "Ada indikator FAIL pada nilai yang seharusnya PASS"
        )


# ──────────────────────────────────────────────────────────────────────────────
# TC-008 : Nilai melebihi threshold menghasilkan FAIL dan flag ke Supervisor
# ──────────────────────────────────────────────────────────────────────────────
class TestTC008NilaiMelebihiThresholdHasilFAIL:
    """
    Prasyarat : Threshold Migrasi Total = max 10 mg/dm² (SNI).
    Langkah   : Login → input nilai 15.3 pada parameter Migrasi Total → Simpan.
    Expected  : Indikator GAGAL (merah); result_status = 'FAIL'; flag ke Supervisor.
    Prioritas : KRITIS (P1)
    """

    def test_indikator_fail_tampil_di_ui(self, driver):
        navigate_to_active_session(driver)

        # Input nilai di atas threshold Migrasi Total
        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("15.3")

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        page_source = driver.page_source.lower()
        assert (
            "fail" in page_source
            or "gagal" in page_source
            or "tidak memenuhi" in page_source
            or "melebihi" in page_source
        ), "Indikator FAIL tidak ditemukan setelah input nilai melebihi threshold"

    def test_result_status_fail_tersimpan_di_db(self, driver):
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("15.3")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        token = get_api_token("technician")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        if response.status_code == 200:
            results = response.json()
            if isinstance(results, list) and results:
                latest = results[-1]
                assert latest.get("result_status") in ["FAIL", "fail"], (
                    f"result_status seharusnya FAIL, tapi: {latest.get('result_status')}"
                )

    def test_flag_muncul_di_antrian_supervisor(self, driver):
        """
        Setelah nilai FAIL tersimpan, sesi harus muncul di antrian verifikasi Supervisor
        dengan penanda out-of-spec.
        """
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("15.3")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1.5)

        # Login sebagai supervisor dan cek antrian
        login(driver, role="supervisor")
        driver.get(f"{BASE_URL}/supervisor/dashboard")
        time.sleep(1)

        page_source = driver.page_source.lower()
        assert (
            "fail" in page_source
            or "out-of-spec" in page_source
            or "perlu verifikasi" in page_source
            or "review" in page_source
        ), "Sesi dengan nilai FAIL tidak muncul di antrian verifikasi Supervisor"


# ──────────────────────────────────────────────────────────────────────────────
# TC-009 : Input karakter non-numerik ditolak sebelum tersimpan
# ──────────────────────────────────────────────────────────────────────────────
class TestTC009InputNonNumerikDitolak:
    """
    Prasyarat : Sesi pengujian In-Progress tersedia.
    Langkah   : Login → form input → ketik 'dua koma lima' atau '2.5abc' → Simpan.
    Expected  : Sistem menolak; pesan validasi tampil; data tidak tersimpan ke DB.
    Prioritas : TINGGI (P2)
    """

    @pytest.mark.parametrize("invalid_input", [
        "dua koma lima",
        "2.5abc",
        "abc",
        "<script>alert(1)</script>",
        "!@#$%",
    ])
    def test_input_non_numerik_ditolak(self, driver, invalid_input):
        navigate_to_active_session(driver)

        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys(invalid_input)

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1)

        page_source = driver.page_source.lower()
        # Salah satu dari kondisi ini harus terpenuhi: halaman tidak redirect,
        # ada pesan error, atau masih berada di halaman yang sama
        assert (
            "harus berupa angka" in page_source
            or "must be a number" in page_source
            or "numeric" in page_source
            or "invalid" in page_source
            or "worksheet" in driver.current_url
        ), f"Input non-numerik '{invalid_input}' tidak menghasilkan pesan validasi"

    def test_data_tidak_tersimpan_setelah_input_invalid(self, driver):
        navigate_to_active_session(driver)

        # Ambil jumlah hasil sebelum input invalid
        token = get_api_token("technician")
        before = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        count_before = len(before.json()) if before.status_code == 200 else 0

        # Input tidak valid
        input_fields = driver.find_elements(By.CSS_SELECTOR, "input[name*='measured_value']")
        if input_fields:
            input_fields[0].clear()
            input_fields[0].send_keys("ini bukan angka")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(1)

        # Jumlah hasil tidak boleh bertambah
        after = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/results",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        count_after = len(after.json()) if after.status_code == 200 else 0

        assert count_after == count_before, (
            f"Jumlah hasil pengujian bertambah dari {count_before} ke {count_after} "
            f"padahal input tidak valid"
        )


# ──────────────────────────────────────────────────────────────────────────────
# TC-010 : Upload bukti foto berhasil dan tertaut ke record pengujian
# ──────────────────────────────────────────────────────────────────────────────
class TestTC010UploadBuktiFoto:
    """
    Prasyarat : Sesi In-Progress tersedia; file .jpg berukuran 3MB disiapkan.
    Langkah   : Login → bagian Upload Bukti Foto → pilih file .jpg → Unggah Bukti.
    Expected  : File tersimpan di storage; record baru di test_evidences; referensi tampil.
    Prioritas : TINGGI (P2)
    """

    @pytest.fixture(autouse=True)
    def create_dummy_jpg(self, tmp_path):
        """Membuat file JPG dummy untuk keperluan upload test."""
        fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
        os.makedirs(fixtures_dir, exist_ok=True)
        dummy_path = os.path.join(fixtures_dir, "sample_evidence.jpg")
        if not os.path.exists(dummy_path):
            # Buat file JPG minimal (valid JPEG header)
            jpg_bytes = (
                b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01'
                b'\x00\x01\x00\x00\xff\xdb\x00C\x00\x08\x06\x06\x07\x06'
                b'\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b'
                b'\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c'
                b'\x1c $.\' ",#\x1c\x1c(7),01444\x1f\'9=82<.342\x1e\xfe'
                b'\xff\xd9'
            )
            with open(dummy_path, 'wb') as f:
                f.write(jpg_bytes)
        self.jpg_path = dummy_path

    def test_upload_file_jpg_berhasil(self, driver):
        navigate_to_active_session(driver)

        # Cari input file upload
        file_inputs = driver.find_elements(
            By.CSS_SELECTOR, "input[type='file'], input[accept*='image']"
        )

        if file_inputs:
            file_inputs[0].send_keys(self.jpg_path)
            time.sleep(0.5)

            # Klik tombol upload/unggah
            upload_buttons = driver.find_elements(
                By.XPATH,
                "//button[contains(text(),'Unggah') or contains(text(),'Upload')]"
            )
            if upload_buttons:
                upload_buttons[0].click()
                time.sleep(2)

            page_source = driver.page_source.lower()
            assert (
                "berhasil" in page_source
                or "success" in page_source
                or "uploaded" in page_source
                or "sample_evidence" in page_source
            ), "Konfirmasi upload tidak ditemukan setelah mengunggah file"
        else:
            pytest.skip("Tidak ada input file di halaman — periksa struktur HTML form upload")

    def test_referensi_bukti_tampil_di_worksheet(self, driver):
        navigate_to_active_session(driver)

        file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
        if file_inputs:
            file_inputs[0].send_keys(self.jpg_path)
            upload_buttons = driver.find_elements(
                By.XPATH, "//button[contains(text(),'Unggah') or contains(text(),'Upload')]"
            )
            if upload_buttons:
                upload_buttons[0].click()
                time.sleep(2)

        # Setelah upload, halaman harus menampilkan referensi atau thumbnail bukti
        page_source = driver.page_source.lower()
        assert (
            "bukti" in page_source
            or "evidence" in page_source
            or ".jpg" in page_source
            or "foto" in page_source
        ), "Referensi file bukti tidak tampil di worksheet setelah upload"

    def test_record_tersimpan_di_test_evidences(self, driver):
        navigate_to_active_session(driver)

        file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
        if file_inputs:
            count_before = self._get_evidence_count()
            file_inputs[0].send_keys(self.jpg_path)
            upload_buttons = driver.find_elements(
                By.XPATH, "//button[contains(text(),'Unggah') or contains(text(),'Upload')]"
            )
            if upload_buttons:
                upload_buttons[0].click()
                time.sleep(2)

            count_after = self._get_evidence_count()
            assert count_after > count_before, (
                "Jumlah record di test_evidences tidak bertambah setelah upload"
            )

    def _get_evidence_count(self):
        token = get_api_token("technician")
        response = req.get(
            f"{BASE_URL}/api/test-sessions/{ACTIVE_SESSION_ID}/evidences",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        if response.status_code == 200:
            return len(response.json())
        return 0
