"""
conftest.py — Konfigurasi global pytest untuk Selenium Tests LIMS Kemasan
Menyediakan fixture WebDriver, base URL, dan helper login yang digunakan
oleh seluruh file test.
"""

import pytest
import os
import time
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────
# Konfigurasi
# ──────────────────────────────────────────────
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

CREDENTIALS = {
    "technician": {
        "email": os.getenv("TECHNICIAN_EMAIL", "teknisi@lims.test"),
        "password": os.getenv("TECHNICIAN_PASSWORD", "password123"),
    },
    "supervisor": {
        "email": os.getenv("SUPERVISOR_EMAIL", "supervisor@lims.test"),
        "password": os.getenv("SUPERVISOR_PASSWORD", "password123"),
    },
    "manager": {
        "email": os.getenv("MANAGER_EMAIL", "manager@lims.test"),
        "password": os.getenv("MANAGER_PASSWORD", "password123"),
    },
}

WRONG_PASSWORD = "wrongpassword_xyz_999"
WRONG_EMAIL    = "tidakterdaftar@notexist.com"


# ──────────────────────────────────────────────
# Fixture: WebDriver (scope=function — fresh per test)
# ──────────────────────────────────────────────
@pytest.fixture(scope="function")
def driver():
    """
    Membuat instance Chrome WebDriver baru untuk setiap test function.
    Headless mode diaktifkan agar bisa dijalankan di CI/CD tanpa display.
    """
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")

    service = Service(ChromeDriverManager().install())
    _driver = webdriver.Chrome(service=service, options=options)
    _driver.implicitly_wait(10)

    yield _driver

    _driver.quit()


# ──────────────────────────────────────────────
# Fixture: WebDriver dengan dua session (untuk RBAC cross-role test)
# ──────────────────────────────────────────────
@pytest.fixture(scope="function")
def dual_driver():
    """
    Membuat dua instance WebDriver terpisah untuk pengujian cross-role.
    driver_a = sesi Teknisi, driver_b = sesi Supervisor.
    """
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--disable-gpu")

    service_a = Service(ChromeDriverManager().install())
    service_b = Service(ChromeDriverManager().install())

    driver_a = webdriver.Chrome(service=service_a, options=options)
    driver_b = webdriver.Chrome(service=service_b, options=options)
    driver_a.implicitly_wait(10)
    driver_b.implicitly_wait(10)

    yield driver_a, driver_b

    driver_a.quit()
    driver_b.quit()


# ──────────────────────────────────────────────
# Helper: login ke sistem (digunakan oleh test lain via import)
# ──────────────────────────────────────────────
def login(driver, role: str = "technician") -> None:
    """
    Melakukan login ke LIMS Kemasan menggunakan kredensial sesuai role.
    Fungsi ini mengasumsikan driver belum berada di halaman login.

    Args:
        driver: instance Selenium WebDriver
        role: 'technician' | 'supervisor' | 'manager'
    """
    from selenium.webdriver.common.by import By

    creds = CREDENTIALS[role]
    driver.get(f"{BASE_URL}/login")
    time.sleep(0.5)

    driver.find_element(By.NAME, "email").clear()
    driver.find_element(By.NAME, "email").send_keys(creds["email"])
    driver.find_element(By.NAME, "password").clear()
    driver.find_element(By.NAME, "password").send_keys(creds["password"])
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    time.sleep(1)


def get_api_token(role: str = "technician") -> str:
    """
    Mendapatkan JWT token via API login endpoint untuk digunakan
    pada pengujian yang memerlukan direct API call (Postman-style via requests).

    Returns:
        str: Bearer token
    """
    creds = CREDENTIALS[role]
    response = requests.post(
        f"{BASE_URL}/api/login",
        json={"email": creds["email"], "password": creds["password"]},
        timeout=10,
    )
    assert response.status_code == 200, f"API login gagal untuk role {role}: {response.text}"
    return response.json().get("token", "")


# ──────────────────────────────────────────────
# Fixture: base_url untuk digunakan langsung di test
# ──────────────────────────────────────────────
@pytest.fixture(scope="session")
def base_url():
    return BASE_URL
