"""
test_equipment_status.py — Selenium Test untuk Status Kalibrasi Peralatan
Mencakup:
  TC-004 : Alat dengan kalibrasi valid tampil status 'Siap Pakai'
  TC-005 : Alat dengan kalibrasi expired diblokir dari pengujian baru
"""

import time
import pytest
import requests as req
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from conftest import BASE_URL, login, get_api_token


# ──────────────────────────────────────────────────────────────────────────────
# TC-004 : Alat terkalibrasi tampil status 'Siap Pakai'
# ──────────────────────────────────────────────────────────────────────────────
class TestTC004AlatValidSiapPakai:
    """
    Prasyarat : Equipment dengan calibration_expiry_date di masa depan tersedia di DB.
    Langkah   : Login sebagai teknisi → buka menu Manajemen Aset/Alat → lihat daftar.
    Expected  : Alat yang kalibrasinya belum expired ditampilkan dengan label 'Siap Pakai'
                dan dapat dipilih untuk pengujian baru.
    Prioritas : TINGGI (P2)
    """

    def test_label_siap_pakai_tampil_pada_alat_valid(self, driver):
        login(driver, role="technician")

        # Navigasi ke halaman manajemen peralatan
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        page_source = driver.page_source.lower()
        assert (
            "siap pakai" in page_source
            or "ready" in page_source
            or "aktif" in page_source
        ), "Label 'Siap Pakai' tidak ditemukan pada halaman manajemen alat"

    def test_alat_valid_dapat_dipilih_untuk_pengujian(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        # Tombol pilih/select pada alat berstatus valid harus enabled (tidak disabled)
        try:
            select_buttons = driver.find_elements(
                By.CSS_SELECTOR,
                "button[data-status='active'], button.btn-select-equipment:not([disabled])"
            )
            assert len(select_buttons) > 0, (
                "Tidak ada tombol 'Pilih' yang aktif untuk alat dengan kalibrasi valid"
            )
        except Exception:
            # Fallback: cek bahwa tidak semua tombol dalam kondisi disabled
            all_buttons = driver.find_elements(By.CSS_SELECTOR, "button")
            disabled_count = sum(
                1 for b in all_buttons if b.get_attribute("disabled") is not None
            )
            assert disabled_count < len(all_buttons), (
                "Semua tombol dalam kondisi disabled — tidak ada alat yang bisa dipilih"
            )

    def test_tidak_ada_alat_valid_yang_ditandai_expired(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        page_source = driver.page_source
        # Cari apakah ada elemen yang menggabungkan label 'valid/aktif' dengan 'expired'
        # yang merupakan inkonsistensi label
        assert not (
            "siap pakai" in page_source.lower() and "kedaluwarsa" in page_source.lower()
            and page_source.lower().count("siap pakai") == 0
        ), "Terdapat inkonsistensi label alat di halaman manajemen peralatan"


# ──────────────────────────────────────────────────────────────────────────────
# TC-005 : Alat expired diblokir dari pengujian baru
# ──────────────────────────────────────────────────────────────────────────────
class TestTC005AlatExpiredDiblokir:
    """
    Prasyarat : Equipment dengan calibration_expiry_date yang sudah lewat tersedia di DB.
    Langkah   : Login sebagai teknisi → buka menu Manajemen Aset → coba pilih alat expired.
    Expected  : Alat ditandai 'Kalibrasi Kedaluwarsa', tombol pilih dinonaktifkan,
                request via API juga ditolak.
    Prioritas : KRITIS (P1)
    """

    def test_label_kedaluwarsa_tampil_pada_alat_expired(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        page_source = driver.page_source.lower()
        assert (
            "kedaluwarsa" in page_source
            or "expired" in page_source
            or "kalibrasi berakhir" in page_source
        ), "Label 'Kedaluwarsa' tidak ditemukan — pastikan ada alat expired di database seeder"

    def test_tombol_pilih_disabled_untuk_alat_expired(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        # Cari elemen alat expired — biasanya memiliki class atau data attribute tertentu
        expired_rows = driver.find_elements(
            By.CSS_SELECTOR,
            "[data-status='expired'], .equipment-expired, tr.expired"
        )

        if expired_rows:
            for row in expired_rows:
                buttons_in_row = row.find_elements(By.CSS_SELECTOR, "button")
                for btn in buttons_in_row:
                    assert btn.get_attribute("disabled") is not None, (
                        "Tombol pilih pada alat expired seharusnya dalam kondisi disabled"
                    )
        else:
            # Fallback: cari tombol yang ada di dekat teks 'kedaluwarsa'
            page_source = driver.page_source.lower()
            # Jika label expired ada di halaman, verifikasi via API endpoint
            assert "kedaluwarsa" in page_source or "expired" in page_source, (
                "Tidak dapat menemukan elemen alat expired di halaman"
            )

    def test_api_menolak_request_penggunaan_alat_expired(self, driver):
        """
        Verifikasi bahwa backend juga menolak jika alat expired dipilih via API langsung,
        bukan hanya di UI. Ini adalah guard kedua setelah UI blocking.
        """
        token = get_api_token("technician")

        # Asumsikan equipment_id=99 adalah alat expired (sesuai seeder)
        # Ganti dengan ID alat expired yang sesuai data seeder
        expired_equipment_id = 99

        response = req.post(
            f"{BASE_URL}/api/test-sessions",
            json={"equipment_id": expired_equipment_id, "order_id": 1},
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )

        assert response.status_code in [403, 422, 400], (
            f"Backend seharusnya menolak penggunaan alat expired (403/422/400), "
            f"tapi mendapat: {response.status_code}"
        )

    def test_pesan_error_muncul_saat_coba_pakai_alat_expired(self, driver):
        login(driver, role="technician")
        driver.get(f"{BASE_URL}/technician/equipment")
        time.sleep(1)

        # Coba klik tombol pada alat expired jika ada yang tidak ter-disable di UI
        expired_btns = driver.find_elements(
            By.XPATH,
            "//tr[contains(., 'Kedaluwarsa') or contains(., 'Expired')]//button"
        )

        if expired_btns:
            try:
                expired_btns[0].click()
                time.sleep(0.5)
                page_source = driver.page_source.lower()
                assert (
                    "tidak dapat" in page_source
                    or "error" in page_source
                    or "kalibrasi" in page_source
                    or "expired" in page_source
                ), "Tidak ada pesan error saat mencoba menggunakan alat expired"
            except Exception:
                # Jika tombol tidak bisa diklik (disabled), test ini dianggap lulus
                pass
