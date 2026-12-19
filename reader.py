import sqlite3

conn = sqlite3.connect("documents.db")
cur = conn.cursor()

print("Документов:", cur.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
print("Страниц:", cur.execute("SELECT COUNT(*) FROM pages").fetchone()[0])

for row in cur.execute("SELECT id, filename, pages FROM documents ORDER BY id"):
    print(row)

for row in cur.execute("""
    SELECT page_number, substr(text, 1, 300)
    FROM pages WHERE document_id = 1
    ORDER BY page_number LIMIT 3
"""):
    print(f"--- стр. {row[0]} ---")
    print(row[1])

conn.close()

import json
with open("pages.jsonl", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        obj = json.loads(line)
        print(obj["filename"], "стр.", obj["page_number"])
        print(obj["text"][:300])
        print("-" * 40)
