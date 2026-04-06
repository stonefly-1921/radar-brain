"""
local_embed_search.py
本地语义搜索：用 Ollama Embedding API + sqlite-vec 做向量检索
"""
import requests
import json
import math
import sqlite3
import os
from pathlib import Path

# ========== 配置 ==========
OLLAMA_URL = "http://127.0.0.1:11434"
EMBED_MODEL = "nomic-embed-text"
DB_PATH = Path(__file__).parent / "memory_vectors.db"
MEMORY_DIR = Path(r"C:\Users\15041\.openclaw\workspace\memory")
TOP_K = 5


def get_embedding(text: str) -> list[float]:
    """调用 Ollama 嵌入模型"""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": text},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]


def cosine_sim(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def init_db():
    """初始化向量数据库"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file TEXT,
            chunk_text TEXT,
            embed BLOB
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_file ON chunks(file)")
    conn.commit()
    return conn


def chunk_text(text: str, max_chars: int = 500) -> list[str]:
    """按字符数分块，保留结构"""
    lines = text.split("\n")
    chunks, current = [], ""
    for line in lines:
        if len(current) + len(line) <= max_chars:
            current += "\n" + line
        else:
            if current.strip():
                chunks.append(current.strip())
            current = line
    if current.strip():
        chunks.append(current.strip())
    return chunks


def embed_and_store(memory_file: Path, conn: sqlite3.Connection):
    """对单个 memory 文件做嵌入并存入数据库"""
    text = memory_file.read_text(encoding="utf-8", errors="ignore")
    chunks = chunk_text(text)
    print(f"  {memory_file.name}: {len(chunks)} 个块")
    existing = conn.execute(
        "SELECT COUNT(*) FROM chunks WHERE file=?", (memory_file.name,)
    ).fetchone()[0]
    if existing:
        print(f"    已存在 {existing} 条，跳过")
        return
    for chunk in chunks:
        try:
            embed = get_embedding(chunk)
            embed_bytes = json.dumps(embed).encode()
            conn.execute(
                "INSERT INTO chunks (file, chunk_text, embed) VALUES (?, ?, ?)",
                (memory_file.name, chunk[:2000], embed_bytes)
            )
        except Exception as e:
            print(f"    [WARN] 嵌入失败: {e}")
    conn.commit()


def index_all():
    """建立全量索引"""
    DB_PATH.unlink(missing_ok=True)
    conn = init_db()
    md_files = list(MEMORY_DIR.glob("*.md"))
    md_files = [f for f in md_files if f.name != "_sync_state.json"]
    print(f"发现 {len(md_files)} 个 memory 文件\n")
    for mf in sorted(md_files):
        embed_and_store(mf, conn)
    print(f"\n索引完成: {DB_PATH}")
    conn.close()


def search(query: str, top_k: int = TOP_K) -> list[dict]:
    """语义搜索"""
    conn = sqlite3.connect(DB_PATH)
    try:
        q_embed = get_embedding(query)
    except Exception as e:
        print(f"查询嵌入失败: {e}")
        return []
    rows = conn.execute(
        "SELECT id, file, chunk_text, embed FROM chunks"
    ).fetchall()
    scored = []
    for row_id, file, chunk_text, embed_bytes in rows:
        e = json.loads(embed_bytes)
        score = cosine_sim(q_embed, e)
        scored.append({"id": row_id, "file": file, "text": chunk_text, "score": score})
    conn.close()
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python local_embed_search.py <index|search> [查询内容]")
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "index":
        print("开始建立索引...\n")
        index_all()
    elif cmd == "search":
        query = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else input("输入查询: ")
        print(f"\n搜索: {query}\n")
        results = search(query)
        if not results:
            print("无结果")
        for i, r in enumerate(results, 1):
            print(f"[{i}] {r['file']} (相似度: {r['score']:.3f})")
            print(f"    {r['text'][:200]}...")
            print()
    else:
        print(f"未知命令: {cmd}")
