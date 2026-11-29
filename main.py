import os
import re
import time
import json
import pickle
import random
import urllib.request

import pandas as pd
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

COOKIE_FILE = "ig_cookies.pkl"


def buat_driver(headless=False):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--lang=en-US")  # supaya format teks (likes/comments) konsisten
    return webdriver.Chrome(options=opts)


def jeda(a=2, b=4):
    time.sleep(random.uniform(a, b))


def login(driver, username, password):
    driver.get("https://www.instagram.com/")
    jeda()

    # Coba pakai cookie yang tersimpan dulu
    if os.path.exists(COOKIE_FILE):
        for c in pickle.load(open(COOKIE_FILE, "rb")):
            try:
                driver.add_cookie(c)
            except Exception:
                pass
        # sessionid pasti ada (baru kita pasang), jadi cek dengan halaman yang wajib login
        driver.get("https://www.instagram.com/accounts/edit/")
        jeda()
        if "/accounts/login" not in driver.current_url:
            print("[+] Login via cookie berhasil")
            return
        print("[!] Cookie kedaluwarsa, login ulang")
        driver.delete_all_cookies()  # buang sessionid lama supaya wait di bawah tidak lolos palsu

    # Login manual — homepage tidak selalu menampilkan form, jadi buka halaman login langsung
    driver.get("https://www.instagram.com/accounts/login/")
    wait = WebDriverWait(driver, 20)
    # IG kadang pakai name="username"/"password", kadang "email"/"pass"
    wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, "input[name='username'], input[name='email']"))).send_keys(username)
    driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[name='pass']").send_keys(password + Keys.ENTER)

    # Tunggu sampai cookie session muncul (kalau ada 2FA, selesaikan manual di browser)
    WebDriverWait(driver, 120).until(
        lambda d: any(c["name"] == "sessionid" for c in d.get_cookies())
    )
    pickle.dump(driver.get_cookies(), open(COOKIE_FILE, "wb"))
    print("[+] Login berhasil, cookie disimpan")
    jeda()


def ambil_link_post(driver, username, max_post=50):
    driver.get(f"https://www.instagram.com/{username}/")
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "a[href*='/p/'], a[href*='/reel/']"))
    )

    links = []
    seen = set()
    tinggi_terakhir = 0
    gagal_scroll = 0

    while len(links) < max_post:
        for a in driver.find_elements(By.CSS_SELECTOR, "a[href*='/p/'], a[href*='/reel/']"):
            href = a.get_attribute("href").split("?")[0]
            if href not in seen:
                seen.add(href)
                links.append(href)

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        jeda(2, 3.5)

        tinggi_baru = driver.execute_script("return document.body.scrollHeight")
        if tinggi_baru == tinggi_terakhir:
            gagal_scroll += 1
            if gagal_scroll >= 3:  # sudah mentok
                break
        else:
            gagal_scroll = 0
        tinggi_terakhir = tinggi_baru

    print(f"[+] Dapat {len(links)} link post")
    return links[:max_post]


def meta(driver, prop):
    try:
        return driver.find_element(By.XPATH, f"//meta[@property='{prop}']").get_attribute("content")
    except Exception:
        return None


def parse_angka(teks):
    """'1,234' -> 1234, '12.5K' -> 12500"""
    teks = teks.replace(",", "").strip()
    mult = 1
    if teks[-1:].upper() == "K":
        mult, teks = 1_000, teks[:-1]
    elif teks[-1:].upper() == "M":
        mult, teks = 1_000_000, teks[:-1]
    try:
        return int(float(teks) * mult)
    except ValueError:
        return None


def scrape_post(driver, url):
    driver.get(url)
    try:
        WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.TAG_NAME, "time")))
    except TimeoutException:
        pass

    data = {"url": url, "tipe": "reel" if "/reel/" in url else "post"}

    # Tanggal
    try:
        data["tanggal"] = driver.find_element(By.TAG_NAME, "time").get_attribute("datetime")
    except Exception:
        data["tanggal"] = None

    # og:description formatnya kira-kira:
    # '1,234 likes, 56 comments - username on May 1, 2026: "caption..."'
    desc = meta(driver, "og:description") or ""
    m_like = re.search(r"([\d.,]+[KM]?)\s+likes?", desc)
    m_kom = re.search(r"([\d.,]+[KM]?)\s+comments?", desc)
    data["likes"] = parse_angka(m_like.group(1)) if m_like else None
    data["komentar"] = parse_angka(m_kom.group(1)) if m_kom else None

    m_cap = re.search(r':\s*"(.*)"\s*$', desc, re.S)
    data["caption"] = m_cap.group(1) if m_cap else desc
    data["hashtag"] = " ".join(re.findall(r"#\w+", data["caption"] or ""))

    # og:image = thumbnail persegi yang di-crop; ambil versi penuh dari srcset <img> post
    data["gambar"] = driver.execute_script("""
        let best = null, bw = 0;
        for (const img of document.querySelectorAll('main img')) {
            if (/profile picture|foto profil/i.test(img.alt)) continue;
            // lewati grid "More posts from ..." di bawah post: tiap tile adalah link ke post lain
            if (img.closest('a[href*="/p/"], a[href*="/reel/"]')) continue;
            const cands = (img.srcset || '').split(',').map(s => s.trim().split(/\\s+/));
            cands.push([img.src, img.naturalWidth + 'w']);
            for (const [u, w] of cands) {
                const n = parseInt(w) || 0;
                // path "-19/" = foto profil (komentator/akun login), media post pakai "-15/"
                if (u && u.includes('fbcdn') && !u.includes('-19/') && n > bw) { bw = n; best = u; }
            }
        }
        return best;
    """) or meta(driver, "og:image")
    return data


def unduh_gambar(url, folder, nama):
    """Simpan gambar ke disk karena link fbcdn kedaluwarsa (parameter oe=)."""
    os.makedirs(folder, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        ext = ".webp" if "webp" in r.headers.get("Content-Type", "") else ".jpg"
        path = os.path.join(folder, nama + ext)
        with open(path, "wb") as f:
            f.write(r.read())
    return path


def main():
    load_dotenv()  # baca IG_USER / IG_PASS / TARGET dari .env
    IG_USER = os.getenv("IG_USER")        # akun login kamu
    IG_PASS = os.getenv("IG_PASS")
    TARGET = os.getenv("TARGET")                     # profil yang mau di-scrape
    MAX_POST = 1500
    if not (IG_USER and IG_PASS and TARGET):
        raise SystemExit("[-] IG_USER, IG_PASS, dan TARGET wajib diisi di file .env")

    driver = buat_driver(headless=False)
    try:
        login(driver, IG_USER, IG_PASS)
        links = ambil_link_post(driver, TARGET, MAX_POST)

        hasil = []
        for i, url in enumerate(links, 1):
            print(f"[{i}/{len(links)}] {url}")
            try:
                data = scrape_post(driver, url)
            except Exception as e:
                print("   gagal:", e)
                continue
            data["gambar_file"] = None
            if data["gambar"]:
                try:
                    shortcode = url.rstrip("/").split("/")[-1]
                    data["gambar_file"] = unduh_gambar(data["gambar"], f"{TARGET}_images", shortcode)
                except Exception as e:
                    print("   gagal unduh gambar:", e)  # data post tetap disimpan
            hasil.append(data)
            jeda(3, 6)  # jangan terlalu cepat

        df = pd.DataFrame(hasil)
        df.to_csv(f"{TARGET}_posts.csv", index=False, encoding="utf-8-sig")
        with open(f"{TARGET}_posts.json", "w", encoding="utf-8") as f:
            json.dump(hasil, f, ensure_ascii=False, indent=2)
        print(f"[+] Selesai: {len(df)} post disimpan ke {TARGET}_posts.csv")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()