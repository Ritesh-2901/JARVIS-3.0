"""Local Document Indexing & SQLite FTS5 Search (RAG) with Citations.

Supports TXT, MD, JAVA, HTML, CSS, JS, PY, JSON, CSV, DOCX (stdlib XML), and PDF (pypdf if installed).
Skips secret files (.env, *.pem, *.key, *password*, *secret*) and hidden/system directories.
Never treats document content as executable instructions (wrapped with UNTRUSTED markers).
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Optional

from jarvis.config import DB_PATH
from jarvis.security import wrap_untrusted

INDEXABLE_EXTS = {".txt", ".md", ".java", ".html", ".htm", ".css", ".js", ".py", ".json", ".csv", ".pdf", ".docx"}
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "AppData", "$RECYCLE.BIN", "System Volume Information"}
SECRET_FILE_RE = re.compile(r"(\.env|\.pem|\.key|\.pfx|id_rsa|credentials|secret|password|token|cookie)", re.I)


def _is_secret_or_hidden(path: Path) -> bool:
    if path.name.startswith(".") and path.name not in {".txt", ".md"}:
        return True
    if SECRET_FILE_RE.search(path.name):
        return True
    return False


def _read_docx_text(path: Path) -> list[tuple[int, str, str]]:
    """Extract DOCX paragraphs using stdlib zipfile + XML (zero extra dependency)."""
    try:
        with zipfile.ZipFile(path, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paras: list[str] = []
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            if texts:
                paras.append("".join(texts))
        full = "\n".join(paras)
        return _chunk_text(full, page=1)
    except Exception:
        return []


def _read_pdf_pages(path: Path) -> list[tuple[int, str, str]]:
    """Extract text page-by-page using pypdf/PyPDF2 if installed."""
    try:
        try:
            from pypdf import PdfReader
        except ImportError:
            from PyPDF2 import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        chunks: list[tuple[int, str, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                chunks.extend(_chunk_text(text, page=idx))
            else:
                chunks.append((idx, f"Page {idx}", "[Unreadable/scanned page — enable OCR to extract text]"))
        return chunks
    except ImportError:
        return [(1, "PDF", "[PDF parser not installed — run: pip install pypdf]")]
    except Exception as exc:
        return [(1, "PDF", f"[Could not read PDF: {exc}]")]


def _chunk_text(text: str, page: int = 1, max_chars: int = 900) -> list[tuple[int, str, str]]:
    lines = text.splitlines()
    chunks: list[tuple[int, str, str]] = []
    heading = f"Page {page}"
    buf: list[str] = []
    buf_len = 0
    for ln in lines:
        s = ln.strip()
        if s.startswith("#"):
            heading = s.lstrip("#").strip()[:80] or heading
        elif re.match(r"^(class|public\s+class|interface|function|def)\s+\w+", s):
            heading = s[:80]
        buf.append(ln)
        buf_len += len(ln) + 1
        if buf_len >= max_chars:
            chunks.append((page, heading, "\n".join(buf).strip()))
            buf = []
            buf_len = 0
    if buf:
        content = "\n".join(buf).strip()
        if content:
            chunks.append((page, heading, content))
    return chunks


class LocalDocsIndex:
    """SQLite FTS5 local document index with citations and safe folder scoping."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS doc_files (
                    path TEXT PRIMARY KEY,
                    root_folder TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    mtime REAL NOT NULL,
                    indexed_at REAL NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS doc_chunks USING fts5(
                    path UNINDEXED,
                    filename,
                    page UNINDEXED,
                    heading,
                    content
                );
                """
            )

    def index_folder(self, folder: str, max_files: int = 300) -> dict[str, Any]:
        root = Path(folder).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            return {"success": False, "error": f"Folder not found: {root}"}

        indexed = 0
        skipped_secret = 0
        unchanged = 0
        seen_paths: set[str] = set()

        with self._connect() as conn:
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
                for fname in filenames:
                    if indexed + unchanged >= max_files:
                        break
                    fpath = Path(dirpath) / fname
                    if _is_secret_or_hidden(fpath):
                        skipped_secret += 1
                        continue
                    if fpath.suffix.lower() not in INDEXABLE_EXTS:
                        continue
                    p_str = str(fpath.resolve())
                    seen_paths.add(p_str)
                    try:
                        mtime = fpath.stat().st_mtime
                    except OSError:
                        continue

                    row = conn.execute("SELECT mtime FROM doc_files WHERE path = ?", (p_str,)).fetchone()
                    if row and abs(float(row["mtime"]) - mtime) < 0.01:
                        unchanged += 1
                        continue

                    # Extract chunks
                    ext = fpath.suffix.lower()
                    if ext == ".pdf":
                        chunks = _read_pdf_pages(fpath)
                    elif ext == ".docx":
                        chunks = _read_docx_text(fpath)
                    else:
                        try:
                            text = fpath.read_text(encoding="utf-8", errors="replace")[:150000]
                            chunks = _chunk_text(text, page=1)
                        except OSError:
                            continue

                    conn.execute("DELETE FROM doc_chunks WHERE path = ?", (p_str,))
                    for page, heading, content in chunks:
                        conn.execute(
                            "INSERT INTO doc_chunks (path, filename, page, heading, content) VALUES (?, ?, ?, ?, ?)",
                            (p_str, fpath.name, page, heading, content),
                        )
                    conn.execute(
                        """
                        INSERT INTO doc_files (path, root_folder, filename, mtime, indexed_at)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(path) DO UPDATE SET mtime=excluded.mtime, indexed_at=excluded.indexed_at
                        """,
                        (p_str, str(root), fpath.name, mtime, time.time()),
                    )
                    indexed += 1

            # Remove stale entries from this root folder that no longer exist
            old_rows = conn.execute("SELECT path FROM doc_files WHERE root_folder = ?", (str(root),)).fetchall()
            removed = 0
            for r in old_rows:
                if r["path"] not in seen_paths:
                    conn.execute("DELETE FROM doc_chunks WHERE path = ?", (r["path"],))
                    conn.execute("DELETE FROM doc_files WHERE path = ?", (r["path"],))
                    removed += 1

        return {
            "success": True,
            "folder": str(root),
            "indexed": indexed,
            "unchanged": unchanged,
            "removed_stale": removed,
            "skipped_secret": skipped_secret,
        }

    def revoke_folder(self, folder: str) -> dict[str, Any]:
        root = str(Path(folder).expanduser().resolve())
        with self._connect() as conn:
            rows = conn.execute("SELECT path FROM doc_files WHERE root_folder = ?", (root,)).fetchall()
            for r in rows:
                conn.execute("DELETE FROM doc_chunks WHERE path = ?", (r["path"],))
            conn.execute("DELETE FROM doc_files WHERE root_folder = ?", (root,))
        return {"success": True, "removed_files": len(rows), "folder": root}

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        tokens = [re.sub(r"[^\w]", "", t) for t in query.split()]
        tokens = [t for t in tokens if len(t) >= 2]
        if not tokens:
            return {"success": False, "error": "Search query is empty."}
        fts_query = " OR ".join(f'"{t}"*' for t in tokens[:8])
        with self._connect() as conn:
            try:
                rows = conn.execute(
                    """
                    SELECT path, filename, page, heading,
                           snippet(doc_chunks, 4, '[', ']', '...', 28) AS snippet,
                           content
                    FROM doc_chunks
                    WHERE doc_chunks MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_query, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                return {"success": True, "query": query, "count": 0, "citations": []}

        citations = [
            {
                "filename": r["filename"],
                "path": r["path"],
                "page": int(r["page"]),
                "heading": r["heading"],
                "snippet": r["snippet"],
                "content": wrap_untrusted(r["content"][:700]),
            }
            for r in rows
        ]
        return {"success": True, "query": query, "count": len(citations), "citations": citations}


docs_index = LocalDocsIndex()
