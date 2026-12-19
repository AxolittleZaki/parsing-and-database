import os
import time
import urllib.parse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.syktsu.ru"
START_URL = "https://www.syktsu.ru/about/smk/lnd/"
ROBOTS_URL = f"{BASE_URL}/robots.txt"

DELAY = 1.5
MAX_PAGES = 300

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Referer": "https://www.syktsu.ru/",
}


def load_robots():
    rp = RobotFileParser()
    rp.set_url(ROBOTS_URL)
    try:
        rp.read()
    except Exception as e:
        print(f"Не удалось прочитать robots.txt: {e}")
        return None
    return rp


def is_allowed(rp, url):
    if rp is None:
        return not url.endswith(".off")
    return rp.can_fetch(HEADERS["User-Agent"], url)


def normalize(url, base):
    url = urllib.parse.urljoin(base, url)
    parsed = urllib.parse.urlparse(url)
    return urllib.parse.urlunparse(parsed._replace(fragment=""))


def extract_pdf_links(html, page_url):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find("div", id="content")
    if content is None:
        return set()

    pdfs = set()
    for a in content.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith("javascript:"):
            continue

        url = normalize(href, page_url)
        path = urllib.parse.urlparse(url).path.lower()

        if path.endswith(".off"):
            continue
        if path.endswith(".pdf"):
            pdfs.add(url)
    return pdfs


def extract_internal_links(html, page_url):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find("div", id="content")
    if content is None:
        return []

    links = []
    for a in content.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith("javascript:"):
            continue

        url = normalize(href, page_url)
        if not url.startswith(BASE_URL):
            continue

        path = urllib.parse.urlparse(url).path.lower()
        if path.endswith(".pdf") or path.endswith(".off"):
            continue

        if path.startswith("/about/") or path.startswith("/sveden/"):
            links.append(url)
    return links


def crawl():
    rp = load_robots()
    session = requests.Session()
    session.headers.update(HEADERS)

    visited = set()
    to_visit = [START_URL]
    pdf_links = set()

    while to_visit and len(visited) < MAX_PAGES:
        url = to_visit.pop(0)
        if url in visited:
            continue
        visited.add(url)

        if not is_allowed(rp, url):
            print(f"[robots] пропуск: {url}")
            continue

        try:
            resp = session.get(url, timeout=20)
        except requests.RequestException as e:
            print(f"[error] {url}: {e}")
            continue

        if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
            continue

        print(f"[page] {url}")
        pdf_links |= extract_pdf_links(resp.text, resp.url)
        to_visit.extend(extract_internal_links(resp.text, resp.url))
        time.sleep(DELAY)

    return pdf_links


def download_pdfs(pdf_links, out_dir="pdfs"):
    os.makedirs(out_dir, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)

    for i, url in enumerate(sorted(pdf_links), 1):
        name = os.path.basename(urllib.parse.urlparse(url).path) or f"file_{i}.pdf"
        name = urllib.parse.unquote(name)
        path = os.path.join(out_dir, name)

        if os.path.exists(path):
            print(f"[skip] уже есть: {name}")
            continue

        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            with open(path, "wb") as f:
                f.write(r.content)
            print(f"[pdf] {name} ({len(r.content)} байт)")
        except requests.RequestException as e:
            print(f"[error] {url}: {e}")

        time.sleep(DELAY)


if __name__ == "__main__":
    pdfs = crawl()
    print(f"\nНайдено PDF: {len(pdfs)}")
    for u in sorted(pdfs):
        print(" ", u)

    download_pdfs(pdfs)