from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.parse import quote, urlparse
from datetime import date
import os
import time

# Kalau berjalan di container (Render dsb), path Chromium & chromedriver
# di-set lewat environment variable CHROME_BIN / CHROMEDRIVER_PATH (lihat Dockerfile).
# Kalau tidak di-set (mis. jalan di laptop lokal), fallback pakai webdriver-manager.
CHROME_BIN = os.environ.get("CHROME_BIN")
CHROMEDRIVER_PATH = os.environ.get("CHROMEDRIVER_PATH")


def build_driver(headless: bool = True) -> webdriver.Chrome:
    """Buat Chrome/Chromium driver dengan opsi anti-detection & hemat memori."""
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-software-rasterizer")
    # Hemat RAM tambahan — penting untuk hosting free tier (RAM kecil, mis. 512MB di Render)
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-default-apps")
    options.add_argument("--disable-sync")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1366,768")

    if CHROME_BIN:
        options.binary_location = CHROME_BIN

    if CHROMEDRIVER_PATH:
        service = Service(CHROMEDRIVER_PATH)
    else:
        # Fallback untuk development lokal tanpa Docker
        from webdriver_manager.chrome import ChromeDriverManager
        service = Service(ChromeDriverManager().install())

    driver = webdriver.Chrome(service=service, options=options)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"},
    )
    return driver


class ScraperManager:
    """
    Manager utama untuk scraping toko Lazada.
    Dijalankan di thread terpisah oleh Flask.
    """

    def __init__(self, job_id, jobs, keywords, target_toko=100,
                 location_code="R80010424", headless=True):
        self.job_id = job_id
        self.jobs = jobs
        self.keywords = keywords
        self.target_toko = target_toko
        self.location_code = location_code
        self.headless = headless

        self.data = []
        self.visited_shop = set()
        self.driver = None
        self.wait = None

        # Mapping kode lokasi Lazada -> nama wilayah (untuk kolom laporan)
        self.location_labels = {
            "R80010424": "Kota Bekasi",
            "R80010413": "Kabupaten Bekasi",
            "R80010001": "Jakarta",
            "R80010411": "Bandung",
            "": "Semua Lokasi",
        }

    # ----------------------------------------------------------
    # LOGGING HELPER
    # ----------------------------------------------------------
    def log(self, msg: str):
        self.jobs[self.job_id]["logs"].append(msg)
        # Batasi log agar memori tidak penuh
        if len(self.jobs[self.job_id]["logs"]) > 200:
            self.jobs[self.job_id]["logs"] = self.jobs[self.job_id]["logs"][-200:]

    def update_progress(self):
        count = len(self.data)
        pct = int((count / self.target_toko) * 100)
        self.jobs[self.job_id]["progress"] = min(pct, 100)
        self.jobs[self.job_id]["data"] = self.data.copy()

    # ----------------------------------------------------------
    # SCRAPE KEYWORD → kumpulkan URL produk
    # ----------------------------------------------------------
    def get_product_urls(self, keyword: str) -> set:
        search_url = (
            f"https://www.lazada.co.id/catalog/?q={quote(keyword)}"
            f"&location={self.location_code}"
        )
        self.log(f"🔍 Membuka: {search_url}")
        self.driver.get(search_url)
        time.sleep(5)

        # Scroll untuk load lebih banyak produk
        for i in range(6):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            self.log(f"   ↕ Scroll {i+1}/6")

        elements = self.driver.find_elements(
            By.XPATH, "//a[contains(@href,'/products/')]"
        )
        urls = set()
        for el in elements:
            href = el.get_attribute("href")
            if href:
                urls.add(href.split("?")[0])

        self.log(f"✅ Ditemukan {len(urls)} URL produk untuk '{keyword}'")
        return urls

    # ----------------------------------------------------------
    # SCRAPE PRODUK → ambil toko
    # ----------------------------------------------------------
    def scrape_toko_from_product(self, product_url: str, keyword: str) -> bool:
        """
        Buka halaman produk → ambil link toko → buka halaman toko → ambil data.
        Return True jika berhasil menambahkan toko baru.
        """
        try:
            self.driver.get(product_url)
            time.sleep(3)

            shop_element = self.wait.until(
                EC.presence_of_element_located(
                    (By.XPATH, "//a[contains(@href,'/shop/')]")
                )
            )
            shop_url = shop_element.get_attribute("href")

            # Normalisasi URL toko
            parsed = urlparse(shop_url)
            clean_shop_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

            if clean_shop_url in self.visited_shop:
                return False

            self.visited_shop.add(clean_shop_url)

            # Buka halaman toko
            self.driver.get(clean_shop_url)
            time.sleep(3)

            nama_toko = self.driver.find_element(By.TAG_NAME, "h1").text.strip()
            username = clean_shop_url.split("/")[-1]

            self.data.append({
                "nama_toko": nama_toko,
                "username_penjual": username,
                "link_toko": clean_shop_url,
                "keyword": keyword,
                "wilayah": self.location_labels.get(self.location_code, self.location_code or "Semua Lokasi"),
                "tanggal_pengambilan": date.today().isoformat(),
            })

            self.log(f"✔ [{len(self.data)}/{self.target_toko}] {nama_toko}")
            self.update_progress()
            return True

        except Exception as e:
            self.log(f"⚠ Lewati produk ({str(e)[:60]})")
            return False

    # ----------------------------------------------------------
    # MAIN RUN
    # ----------------------------------------------------------
    def run(self):
        self.log("🚀 Memulai scraper...")
        self.driver = build_driver(headless=self.headless)
        self.wait = WebDriverWait(self.driver, 15)

        try:
            for keyword in self.keywords:
                if len(self.data) >= self.target_toko:
                    break

                self.log(f"\n📌 Keyword: '{keyword}'")
                product_urls = self.get_product_urls(keyword)

                for url in product_urls:
                    if len(self.data) >= self.target_toko:
                        break
                    self.scrape_toko_from_product(url, keyword)

            self.jobs[self.job_id]["status"] = "done"
            self.jobs[self.job_id]["progress"] = 100
            self.jobs[self.job_id]["data"] = self.data.copy()
            self.log(f"\n🎉 Selesai! Total toko unik: {len(self.data)}")

        except Exception as e:
            self.jobs[self.job_id]["status"] = "error"
            self.jobs[self.job_id]["error"] = str(e)
            self.log(f"❌ Error: {str(e)}")

        finally:
            if self.driver:
                self.driver.quit()
                self.log("🔒 Browser ditutup")
