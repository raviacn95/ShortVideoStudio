"""Searchable research notes shared by every story (SQLite full-text search, no server, no API).

    python scripts/research_notes.py add --story gimli --text "Pearson flew gliders" --source URL --tags person,skill
    python scripts/research_notes.py import runs/glider_reel/facts.tsv --story gimli
    python scripts/research_notes.py search "fuel units" [--story gimli] [--limit 8]
    python scripts/research_notes.py list --story gimli

Why: facts, sources and "what surprised us" notes from one story (units mix-ups, rescue timelines, how an agency
reports a number) are useful for the next one, and a research session should survive a context reset (idea adapted
from hyperresearch's notes-as-files memory and oh-story-claudecode's file-based memory). The database lives at
runs/research/notes.db; notes are plain rows, re-importing the same text for a story is ignored.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[1] / "runs" / "research" / "notes.db"


def connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, story TEXT, text TEXT, source TEXT, tags TEXT,"
                " added TEXT, digest TEXT UNIQUE)")
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(text, source, tags, story, content='notes', content_rowid='id',"
                " tokenize='unicode61')")
    return con


def add_note(con: sqlite3.Connection, story: str, text: str, source: str = "", tags: str = "") -> bool:
    text = text.strip()
    if not text:
        raise ValueError("note text is empty")
    digest = hashlib.sha1(f"{story}\x00{text}".encode("utf-8")).hexdigest()
    try:
        cur = con.execute("INSERT INTO notes (story, text, source, tags, added, digest) VALUES (?,?,?,?,?,?)",
                          (story, text, source.strip(), tags.strip(), dt.date.today().isoformat(), digest))
    except sqlite3.IntegrityError:
        return False
    con.execute("INSERT INTO notes_fts (rowid, text, source, tags, story) VALUES (?,?,?,?,?)",
                (cur.lastrowid, text, source, tags, story))
    con.commit()
    return True


def import_facts(con: sqlite3.Connection, story: str, path: Path) -> tuple[int, int]:
    added = skipped = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t") + [""] * 5
        if add_note(con, story, cols[0], cols[1], "fact" + (",checked" if cols[2].strip().lower() == "yes" else "")):
            added += 1
        else:
            skipped += 1
    return added, skipped


def fts_query(text: str) -> str:
    terms = re.findall(r"[\wऀ-ॿ]+", text)
    return " ".join(f'"{t}"*' for t in terms)


def search(con: sqlite3.Connection, query: str, story: str | None = None, limit: int = 8) -> list[tuple]:
    match = fts_query(query)
    if not match:
        return []
    sql = ("SELECT n.id, n.story, n.text, n.source, n.tags, n.added FROM notes_fts f JOIN notes n ON n.id = f.rowid "
           "WHERE notes_fts MATCH ?")
    args: list = [match]
    if story:
        sql += " AND n.story = ?"
        args.append(story)
    return con.execute(sql + " ORDER BY bm25(notes_fts) LIMIT ?", (*args, limit)).fetchall()


def listing(con: sqlite3.Connection, story: str | None) -> list[tuple]:
    sql = "SELECT id, story, text, source, tags, added FROM notes"
    return con.execute(sql + (" WHERE story = ?" if story else "") + " ORDER BY id", (story,) if story else ()).fetchall()


def show(rows: list[tuple]) -> None:
    for id_, story, text, source, tags, added in rows:
        print(f"#{id_} [{story}] {text}")
        print(f"     {source or 'no source'} | {tags or '-'} | {added}")
    print(f"{len(rows)} note(s)")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--story", required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--source", default="")
    p.add_argument("--tags", default="")
    p = sub.add_parser("import")
    p.add_argument("facts", type=Path)
    p.add_argument("--story", required=True)
    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("--story")
    p.add_argument("--limit", type=int, default=8)
    p = sub.add_parser("list")
    p.add_argument("--story")
    a = ap.parse_args(argv)
    con = connect(a.db)
    if a.cmd == "add":
        print("added" if add_note(con, a.story, a.text, a.source, a.tags) else "already stored, skipped")
    elif a.cmd == "import":
        added, skipped = import_facts(con, a.story, a.facts)
        print(f"imported {added} note(s), {skipped} already stored")
    elif a.cmd == "search":
        show(search(con, a.query, a.story, a.limit))
    else:
        show(listing(con, a.story))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
