import urllib.parse
import requests
from bs4 import BeautifulSoup

url = "https://www.syktsu.ru/about/smk/lnd/"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Referer": "https://www.syktsu.ru/",
}

r = requests.get(url, headers=headers, timeout=20)
print("Статус:", r.status_code, "| Итоговый URL:", r.url)
print("Тип:", r.headers.get("Content-Type"))
print("Размер:", len(r.text))

soup = BeautifulSoup(r.text, "html.parser")
content = soup.find("div", id="content")
print("Найден #content:", content is not None)

if content:
    pdfs = [urllib.parse.urljoin(url, a["href"])
            for a in content.find_all("a", href=True)
            if ".pdf" in a["href"].lower()]
    print("PDF-ссылок:", len(pdfs))
    for u in pdfs[:20]:
        print(" ", u)
