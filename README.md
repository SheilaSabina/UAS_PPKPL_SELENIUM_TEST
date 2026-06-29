# 🧪 LIMS Kemasan — Selenium Regression Test Suite

**Kelompok 4 — UAS Pengujian dan Penjaminan Kualitas Perangkat Lunak 2026**  
Studi Kasus: Sistem Manajemen Pengujian Keamanan Kemasan Produk Pangan (LIMS Kemasan)

---

## 📋 Cakupan Test Case

| File | TC | Prioritas | Deskripsi |
|---|---|---|---|
| `test_login.py` | TC-001, TC-002, TC-003 | KRITIS (P1) | Autentikasi: login valid, email tidak terdaftar, lockout brute-force |
| `test_equipment_status.py` | TC-004, TC-005 | P2 & P1 | Status kalibrasi alat: valid (Siap Pakai) dan expired (diblokir) |
| `test_result_input.py` | TC-006, TC-007, TC-008, TC-009, TC-010 | P1 & P2 | Input hasil uji: timestamp, PASS/FAIL otomatis, validasi input, upload bukti |
| `test_supervisor_approval.py` | TC-011, TC-012 | KRITIS (P1) | Verifikasi Supervisor: approve + immutability, reject tanpa alasan diblokir |
| `test_rbac_access.py` | TC-013, TC-014 | KRITIS (P1) | RBAC: Teknisi diblokir dari route Supervisor; data Verified tidak bisa diubah siapapun |
| `test_threshold_missing.py` | TC-015 | KRITIS (P1) | Parameter tanpa threshold → notifikasi + blokir; bukan default PASS |

**Total: 15 skenario utama, ~40 sub-test**

---

## 🔧 Prasyarat

- Python 3.9+
- Google Chrome (versi terbaru)
- ChromeDriver (dikelola otomatis oleh `webdriver-manager`)
- Aplikasi LIMS Kemasan berjalan di `http://localhost:8000`
- Database sudah di-seed dengan data pengujian (jalankan `php artisan db:seed`)

---

## ⚙️ Instalasi

```bash
# 1. Clone repository (jika belum)
git clone https://github.com/SheilaSabina/food_packaging_lims.git
cd food_packaging_lims/tests/selenium

# 2. Buat virtual environment (opsional tapi disarankan)
python -m venv venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows

# 3. Install dependensi
pip install -r requirements.txt
```

---

## 🌐 Konfigurasi

Buat file `.env` di folder ini (salin dari `.env.example`):

```env
# URL aplikasi LIMS yang sedang diuji
BASE_URL=http://localhost:8000

# Kredensial akun pengujian (sesuaikan dengan data seeder)
TECHNICIAN_EMAIL=teknisi@lims.test
TECHNICIAN_PASSWORD=password123

SUPERVISOR_EMAIL=supervisor@lims.test
SUPERVISOR_PASSWORD=password123

MANAGER_EMAIL=manager@lims.test
MANAGER_PASSWORD=password123

# ID record untuk pengujian (sesuaikan dengan hasil seeder)
TEST_SESSION_ID=1         # Sesi dengan status In-Progress atau Draft
READY_SESSION_ID=2        # Sesi dengan status Ready for Verification
VERIFIED_SESSION_ID=3     # Sesi dengan status Verified
VERIFIED_RESULT_ID=1      # ID test_result yang sudah Verified
UNCONFIGURED_PARAMETER_ID=99  # ID parameter tanpa threshold di test_standards
```

---

## ▶️ Menjalankan Test

### Jalankan semua test
```bash
pytest -v
```

### Jalankan satu file test saja
```bash
pytest test_login.py -v
pytest test_supervisor_approval.py -v
```

### Jalankan hanya test KRITIS (P1)
```bash
pytest -v -k "not TC004 and not TC006 and not TC009 and not TC010"
```

### Generate laporan HTML
```bash
pytest -v --html=laporan_selenium.html --self-contained-html
```

### Jalankan dengan mode tidak headless (tampilkan browser)
```bash
# Edit conftest.py: hapus baris options.add_argument("--headless")
pytest -v
```

---

## 🏗️ Struktur Direktori

```
tests/selenium/
├── README.md                     ← Dokumentasi ini
├── requirements.txt              ← Dependensi Python
├── conftest.py                   ← Konfigurasi WebDriver & shared fixtures
├── test_login.py                 ← TC-001, TC-002, TC-003
├── test_equipment_status.py      ← TC-004, TC-005
├── test_result_input.py          ← TC-006, TC-007, TC-008, TC-009, TC-010
├── test_supervisor_approval.py   ← TC-011, TC-012
├── test_rbac_access.py           ← TC-013, TC-014
├── test_threshold_missing.py     ← TC-015
└── fixtures/
    └── sample_evidence.jpg       ← File dummy untuk test upload (auto-generated)
```

---

## 🔄 Integrasi CI/CD (GitHub Actions)

Test suite ini dijalankan otomatis melalui GitHub Actions setiap kali ada:
- `push` ke branch `main`
- `pull request` dibuat ke branch `main`

Konfigurasi pipeline ada di `.github/workflows/selenium-tests.yml`.

```yaml
# Cuplikan konfigurasi GitHub Actions
- name: Run Selenium Tests
  run: |
    cd tests/selenium
    pip install -r requirements.txt
    pytest -v --html=laporan_selenium.html --self-contained-html
```

---

## 📝 Catatan Teknis

- **Headless mode**: semua test berjalan tanpa tampilan browser (headless) agar kompatibel dengan CI/CD.
- **WebDriver**: menggunakan `webdriver-manager` untuk mengunduh ChromeDriver secara otomatis — tidak perlu install manual.
- **API Testing**: beberapa test case menggunakan `requests` library untuk direct API call (simulasi Postman), terutama untuk verifikasi data immutability yang tidak bisa diuji hanya dari UI.
- **Dual Driver**: TC-013 menggunakan dua instance browser terpisah untuk simulasi cross-role access secara bersamaan.
- **Parametrize**: TC-009 menggunakan `@pytest.mark.parametrize` untuk menguji berbagai variasi input tidak valid dalam satu test function.

---

## 🚨 Troubleshooting

| Error | Solusi |
|---|---|
| `WebDriverException: chromedriver not found` | `pip install webdriver-manager` sudah dijalankan? Periksa koneksi internet saat pertama kali dijalankan. |
| `ConnectionRefusedError: localhost:8000` | Pastikan `php artisan serve` sudah berjalan di terminal terpisah. |
| `NoSuchElementException` | Periksa apakah struktur HTML sesuai dengan selector CSS/XPath di test. Gunakan DevTools browser untuk inspeksi. |
| `AssertionError: Status PASS pada threshold NULL` | **Bug kritis ditemukan!** Segera laporkan ke Engineering Lead dan perbaiki `TestResultComparisonService`. |
| Test TC-003 gagal | Pastikan Laravel Throttle/Rate Limiting sudah dikonfigurasi di `app/Http/Kernel.php`. |

---

*Repository: https://github.com/SheilaSabina/food_packaging_lims.git*  
*Direktori Selenium: `tests/selenium/`*
