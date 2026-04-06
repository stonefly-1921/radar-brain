"""
sync_sessions_to_memory.py
将 JSONL 会话文件增量同步到 memory/ 目录，供 memory_search 检索
"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

SESSIONS_DIR = Path(r"C:\Users\15041\.openclaw\agents\main\sessions")
MEMORY_DIR = Path(r"C:\Users\15041\.openclaw\workspace\memory")
STATE_FILE = MEMORY_DIR / "_sync_state.json"


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"synced_files": {}, "last_sync": None}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))


def parse_jsonl(path: Path) -> list[dict]:
    """解析 OpenClaw JSONL 格式，提取 type:message 的内容"""
    messages = []
    try:
        content = path.read_text(encoding="utf-8")
        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                # 只处理 type:message 的行
                if obj.get("type") != "message":
                    continue
                msg = obj.get("message", {})
                role = msg.get("role", "")
                if role not in ("user", "assistant"):
                    continue
                content_list = msg.get("content", [])
                if isinstance(content_list, list):
                    for item in content_list:
                        if isinstance(item, dict) and item.get("type") == "text":
                            text = item.get("text", "").strip()
                            if text:
                                ts = obj.get("timestamp", "")
                                messages.append({"role": role, "text": text, "ts": ts})
            except json.JSONDecodeError:
                continue
    except Exception as e:
        print(f"  [WARN] 读取失败 {path.name}: {e}")
    return messages


def extract_text(msg: dict) -> str:
    """提取消息文本"""
    text = msg.get("text", "")
    if not text:
        return ""
    # 过长内容截断
    if len(text) > 50000:
        text = text[:25000] + "\n...(内容过长已截断)..."
    return text


def format_messages(messages: list[dict], session_key: str, file_mtime: float) -> str:
    """将消息列表格式化为可读文本段"""
    lines = []
    date_str = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")
    lines.append(f"\n## 会话片段: {session_key} ({date_str})\n")
    prev_was_user = False
    for msg in messages:
        role = msg.get("role", "")
        text = extract_text(msg)
        if not text:
            continue
        if role == "user":
            # 连续短用户消息合并为一行
            if prev_was_user and len(text) < 300:
                lines.append(f" | {text[:300]}")
            else:
                lines.append(f"\n**用户**: {text[:500]}")
            prev_was_user = True
        elif role == "assistant":
            display = text[:600] + "..." if len(text) > 600 else text
            lines.append(f"\n**助手**: {display}")
            prev_was_user = False
    return "\n".join(lines)


def sync_file(path: Path, state: dict) -> bool:
    """同步单个 JSONL 文件，返回是否有新内容"""
    session_key = path.stem
    file_mtime = path.stat().st_mtime
    last_synced_mtime = state["synced_files"].get(session_key, 0)

    if file_mtime <= last_synced_mtime:
        return False  # 未修改，跳过

    messages = parse_jsonl(path)
    if not messages:
        return False

    date_str = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")
    mem_file = get_memory_file(date_str)

    formatted = format_messages(messages, session_key, file_mtime)
    if not formatted.strip():
        return False

    marker = f"<!-- session:{session_key} -->"
    with open(mem_file, "a", encoding="utf-8") as f:
        f.write(f"\n{marker}\n")
        f.write(formatted)
        f.write("\n")

    state["synced_files"][session_key] = file_mtime
    print(f"  [OK] {session_key} -> memory/{date_str}.md ({len(messages)} 条消息)")
    return True


def get_memory_file(date_str: str) -> Path:
    file_path = MEMORY_DIR / f"{date_str}.md"
    if not file_path.exists():
        header = f"# {date_str}\n\n---\n"
        file_path.write_text(header, encoding="utf-8")
    return file_path


def main():
    print("=" * 50)
    print("会话 → Memory 同步工具")
    print("=" * 50)

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)

    state = load_state()
    print(f"\n当前已同步 {len(state['synced_files'])} 个会话文件")

    jsonl_files = list(SESSIONS_DIR.glob("*.jsonl"))
    print(f"发现 {len(jsonl_files)} 个会话文件\n")

    synced_count = 0
    for path in sorted(jsonl_files, key=lambda p: p.stat().st_mtime, reverse=True):
        session_key = path.stem
        size_kb = path.stat().st_size / 1024
        print(f"处理: {session_key} ({size_kb:.1f} KB)...", end=" ")
        if sync_file(path, state):
            synced_count += 1
        else:
            print("跳过（无新消息或未修改）")

    state["last_sync"] = datetime.now().isoformat()
    save_state(state)

    print(f"\n完成！新增/更新 {synced_count} 个文件")
    print(f"正在重建向量索引...")
    result = subprocess.run(
        ["python", str(Path(__file__).parent / "local_embed_search.py"), "index"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print("向量索引更新完成")
    else:
        print(f"索引更新失败: {result.stderr}")
    print(f"同步状态已保存，下次运行将增量同步")


if __name__ == "__main__":
    main()
