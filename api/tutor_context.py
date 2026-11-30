"""第一层核心教材的体积控制。

本模块只拼静态主线，不读取、不写入学员的测验、知识点、卡点或讲解偏好。
第二层文本由调用方按已落库的学习记录生成后原样传入，不会为了第一层被缩短。
"""

from __future__ import annotations

from pathlib import Path

from catalog import REPO_ROOT, get_catalog_item

SPINE_PATH = REPO_ROOT / "library" / "core-spine.md"

# 第一层整段（标题、主线、可选节选、截断说明）的字符上限。
# 上限只约束可选的材料节选。主线全文始终保留。
# 第二层不占用这个额度，也不因第一层超限而被缩短。
LAYER1_MAX_CHARS = 3500

LAYER1_TRUNCATION_NOTE = "\n…（第一层已截断：主线核心保留，超限的材料节选已裁剪）"

_LAYER1_HEADER = (
    "[第一层 核心教材]\n"
    "静态教学主线，与学习者个人记录分开。\n\n"
)
_EXCERPT_HEADER = "\n\n当前材料节选：\n"


def load_core_spine() -> str:
    """读取静态主线。文件只放授课顺序，不放学习者记录。"""
    if not SPINE_PATH.is_file():
        raise RuntimeError(f"核心教材主线不存在: {SPINE_PATH}")
    text = SPINE_PATH.read_text(encoding="utf-8").strip()
    if not text:
        raise RuntimeError("核心教材主线为空")
    return text


def load_item_excerpt(item_id: str) -> str | None:
    """取当前材料的导读节选。

    只读 guide，不读 cn.md / en.md，避免把论文文稿整篇送进提示词。
    目录未登记 guide 时，若与已登记阅读文件同目录存在 guide.md，则使用该导读。
    """
    item = get_catalog_item(item_id)
    if not item:
        return None
    reading = item.get("reading") or {}
    guide_rel = reading.get("guide")
    if isinstance(guide_rel, str) and guide_rel.strip():
        path = _safe_repo_file(guide_rel)
        if path is not None:
            return path.read_text(encoding="utf-8")
    for key in ("cn", "en"):
        rel = reading.get(key)
        if not isinstance(rel, str) or not rel.strip():
            continue
        sibling = str(Path(rel).with_name("guide.md"))
        path = _safe_repo_file(sibling)
        if path is not None:
            return path.read_text(encoding="utf-8")
    return None


def render_layer1(*, spine: str, excerpt: str | None) -> str:
    """组装第一层。主线全文保留；只有材料节选会按上限裁剪。"""
    spine_text = spine.strip()
    if not spine_text:
        raise ValueError("核心教材主线不能为空")
    base = _LAYER1_HEADER + spine_text
    if excerpt is None or not str(excerpt).strip():
        return base
    if len(base) > LAYER1_MAX_CHARS:
        return base
    excerpt_text = str(excerpt).strip()
    remaining = LAYER1_MAX_CHARS - len(base) - len(_EXCERPT_HEADER)
    if remaining <= 0:
        return base
    if len(excerpt_text) <= remaining:
        return base + _EXCERPT_HEADER + excerpt_text
    note_budget = remaining - len(LAYER1_TRUNCATION_NOTE)
    if note_budget <= 0:
        return base
    clipped = excerpt_text[:note_budget].rstrip()
    return base + _EXCERPT_HEADER + clipped + LAYER1_TRUNCATION_NOTE


def assemble_tutor_prompt(
    *,
    layer1: str,
    layer2: str,
    reading_lines: list[str],
    user_message: str,
) -> str:
    """把两层和原有阅读上下文拼成一次请求。

    layer2 必须由调用方按已确认的学习记录自行生成。本函数不解析、不删减它。
    """
    if not layer1.strip():
        raise ValueError("第一层不能为空")
    if not layer2.strip():
        raise ValueError("第二层不能为空")
    parts = [layer1.rstrip(), layer2.rstrip()]
    if reading_lines:
        parts.append("[平台阅读上下文]\n" + "\n".join(reading_lines))
    parts.append("[用户问题]\n" + user_message)
    return "\n\n".join(parts)


def _safe_repo_file(rel: str) -> Path | None:
    path = (REPO_ROOT / rel).resolve()
    root = REPO_ROOT.resolve()
    if path != root and root not in path.parents:
        return None
    if not path.is_file():
        return None
    return path
