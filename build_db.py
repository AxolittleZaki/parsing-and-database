import json
import os
import sqlite3
from datetime import datetime

import pdfplumber

PDF_DIR = "pdfs"
DB_PATH = "documents.db"
JSONL_PATH = "pages.jsonl"


def init_db(conn):
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        filepath TEXT NOT NULL,
        pages INTEGER,
        processed_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS pages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id INTEGER NOT NULL,
        page_number INTEGER NOT NULL,
        text TEXT,
        FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts
    USING fts5(text, content='pages', content_rowid='id')
    """)

    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS pages_ai AFTER INSERT ON pages BEGIN
        INSERT INTO documents_fts(rowid, text) VALUES (new.id, new.text);
    END
    """)
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS pages_ad AFTER DELETE ON pages BEGIN
        INSERT INTO documents_fts(documents_fts, rowid, text)
        VALUES ('delete', old.id, old.text);
    END
    """)
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS pages_au AFTER UPDATE ON pages BEGIN
        INSERT INTO documents_fts(documents_fts, rowid, text)
        VALUES ('delete', old.id, old.text);
        INSERT INTO documents_fts(rowid, text) VALUES (new.id, new.text);
    END
    """)

    conn.commit()


def extract_pages(path):
    """Возвращает список текстов страниц PDF. Пустые страницы -> ''."""
    with pdfplumber.open(path) as pdf:
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(pdf.pages)]


def process_pdf(conn, path):
    fname = os.path.basename(path)
    now = datetime.now().isoformat(timespec="seconds")

    try:
        pages = extract_pages(path)
    except Exception as e:
        print(f"[skip] {fname}: не удалось открыть PDF ({e})")
        return 0

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO documents (filename, filepath, pages, processed_at) VALUES (?, ?, ?, ?)",
        (fname, path, len(pages), now),
    )
    doc_id = cur.lastrowid

    cur.executemany(
        "INSERT INTO pages (document_id, page_number, text) VALUES (?, ?, ?)",
        [(doc_id, num, text) for num, text in pages],
    )
    conn.commit()

    non_empty = sum(1 for _, t in pages if t.strip())
    print(f"[ok] {fname}: {len(pages)} стр., {non_empty} с текстом")
    return len(pages)


def export_jsonl(conn, out_path=JSONL_PATH):
    """Экспорт постранично в JSON Lines — удобно для ML-пайплайнов."""
    cur = conn.cursor()
    cur.execute("""
        SELECT p.id, d.filename, d.filepath, p.page_number, p.text
        FROM pages p
        JOIN documents d ON d.id = p.document_id
        ORDER BY d.id, p.page_number
    """)
    with open(out_path, "w", encoding="utf-8") as f:
        for row in cur:
            obj = {
                "page_id": row[0],
                "filename": row[1],
                "filepath": row[2],
                "page_number": row[3],
                "text": row[4],
            }
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    print(f"[export] {out_path}")


def main():
    if not os.path.isdir(PDF_DIR):
        print(f"Папка {PDF_DIR} не найдена. Сначала запустите парсер.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)

    cur = conn.cursor()
    existing = {row[0] for row in cur.execute("SELECT filename FROM documents")}

    pdfs = sorted(f for f in os.listdir(PDF_DIR) if f.lower().endswith(".pdf"))
    print(f"Найдено PDF: {len(pdfs)}")

    total_pages = 0
    for fname in pdfs:
        if fname in existing:
            print(f"[skip] уже в базе: {fname}")
            continue
        total_pages += process_pdf(conn, os.path.join(PDF_DIR, fname))

    print(f"\nГотово. Обработано страниц: {total_pages}")

    export_jsonl(conn)
    conn.close()
    print(f"База: {DB_PATH}")


if __name__ == "__main__":
    main()
