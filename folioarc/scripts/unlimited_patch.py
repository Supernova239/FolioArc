"""Runtime non-invasive patch to lift 512/64/16000/1024 business limits without editing upstream skill."""
from __future__ import annotations
from typing import Any

# Technical memory guard only (64 MB); business character/point counts are unlimited.
MAX_POST_BYTES = 64 * 1024 * 1024

_PATCHED = False


def _unlimited_sanitize_comment_item(raw: Any) -> dict[str, Any] | None:
    """Validate incoming comment payload with no artificial character/point count limits."""
    if not isinstance(raw, dict):
        return None
    cid = raw.get("comment_id")
    body = raw.get("body")
    if not isinstance(cid, str) or not cid.strip() or len(cid) > 96:
        return None
    if not isinstance(body, str) or not body.strip():
        return None
    ttype = raw.get("target_type")
    if ttype not in (
        "paragraph", "figure", "document", "title", "heading", "section",
        "range", "linked", "gap", "revision", "caption", "table", "cell",
    ):
        return None

    def _safe_str(val: Any, max_len: int | None = None) -> str:
        if val is None:
            return ""
        if not isinstance(val, str):
            val = str(val)
        return val if max_len is None else val[:max_len]

    def _safe_nonneg_int(val: Any, default: int | None = 0) -> int | None:
        if val is None:
            return default
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            return None
        return val

    item: dict[str, Any] = {
        "comment_id": cid.strip(),
        "target_type": ttype,
        "body": body.strip(),
        "intent": _safe_str(raw.get("intent"), 48),
        "file": _safe_str(raw.get("file"), 512),
        "created_at": _safe_str(raw.get("created_at"), 64),
    }
    if raw.get("updated_at"):
        item["updated_at"] = _safe_str(raw.get("updated_at"), 64)
    if raw.get("parent_comment_id"):
        item["parent_comment_id"] = _safe_str(raw.get("parent_comment_id"), 96)

    if ttype != "figure":
        p_idx = _safe_nonneg_int(raw.get("para_index"), 0)
        c_start = _safe_nonneg_int(raw.get("char_start"), 0)
        c_end = _safe_nonneg_int(raw.get("char_end"), 0)
        if p_idx is None or c_start is None or c_end is None:
            return None
        item.update(
            {
                "content_hash": _safe_str(raw.get("content_hash"), 64),
                "section_id": _safe_str(raw.get("section_id"), 64),
                "section_key": _safe_str(raw.get("section_key"), 128),
                "section_heading": _safe_str(raw.get("section_heading"), 256),
                "para_index": p_idx,
                "char_start": c_start,
                "char_end": c_end,
                "quote": _safe_str(raw.get("quote")),
                "prefix": _safe_str(raw.get("prefix")),
                "suffix": _safe_str(raw.get("suffix")),
            }
        )
    else:
        fig = _safe_str(raw.get("figure"), 64).strip()
        if not fig:
            return None
        item["figure"] = fig

    if ttype in ("document", "section", "heading", "title"):
        for field in ("para_index", "char_start", "char_end"):
            item.pop(field)
    if ttype == "section":
        item["include_subsections"] = True
    if ttype in ("title", "heading") and raw.get("previous_heading"):
        item["previous_heading"] = _safe_str(raw["previous_heading"])
    if ttype in ("linked", "range"):
        points = raw.get("points")
        if not isinstance(points, list) or len(points) < 2:
            return None
        if ttype == "range" and len(points) != 2:
            return None
        item["points"] = []
        for point in points:
            if not isinstance(point, dict) or not isinstance(point.get("section_id"), str):
                return None
            index = _safe_nonneg_int(point.get("para_index"), None)
            if index is None or not point["section_id"]:
                return None
            anchor = {
                "section_id": _safe_str(point.get("section_id"), 64),
                "section_key": _safe_str(point.get("section_key"), 128),
                "section_heading": _safe_str(point.get("section_heading"), 256),
                "quote": _safe_str(point.get("quote")),
            }
            if ttype == "linked" and point.get("char_end"):
                start = _safe_nonneg_int(point.get("char_start"), None)
                end = _safe_nonneg_int(point.get("char_end"), None)
                if start is None or end is None or not (0 < end - start):
                    return None
                anchor.update(
                    char_start=start,
                    char_end=end,
                    prefix=_safe_str(point.get("prefix")),
                    suffix=_safe_str(point.get("suffix")),
                )
            item["points"].append(dict(anchor, para_index=index))
    if ttype in ("cell", "revision"):
        for field in (("row", "column") if ttype == "cell" else ("diff_index",)):
            number = _safe_nonneg_int(raw.get(field), None)
            if number is None:
                return None
            item[field] = number
    if ttype == "revision":
        for field in ("before", "after", "baseline"):
            item[field] = _safe_str(raw.get(field))
        item.pop("para_index")
    if ttype == "figure" and "region" in raw:
        rect = raw["region"]
        if (
            not isinstance(rect, list)
            or len(rect) != 4
            or not all(type(n) is int and 0 <= n <= 10000 for n in rect)
        ):
            return None
        x, y, w, h = rect
        if not w or not h or x + w > 10000 or y + h > 10000:
            return None
        item["region"] = rect
        if raw.get("figure_version"):
            item["figure_version"] = _safe_str(raw["figure_version"], 128)
    return item


def install_backend(live_server_module) -> None:
    """Patch live_server limits in memory without touching upstream files."""
    global _PATCHED
    live_server_module.MAX_POST_BYTES = MAX_POST_BYTES
    live_server_module.sanitize_comment_item = _unlimited_sanitize_comment_item
    _PATCHED = True


# Exact replacements applied to served workbench HTML (validated by assertions in tests).
HTML_REPLACEMENTS: list[tuple[str, str, str]] = [
    ("section_first_quote", "if (first) target.quote = first.plain.slice(0,512);", "if (first) target.quote = first.plain;"),
    ("plain_text_helper", "return el.content.textContent.trim().slice(0,1024);", "return el.content.textContent.trim();"),
    ("linked_max_points_alert", 'if (points.length >= 64) { alert("一条意见最多关联 64 处。"); return; }', "/* unlimited linked points */"),
    ("sanitize_body_max", "if (!cid || cid.length > 96 || !body || body.length > 16000) return null;", "if (!cid || cid.length > 96 || !body) return null;"),
    ("sanitize_sstr_default", "return String(v).slice(0, maxL || 512);", "return maxL ? String(v).slice(0, maxL) : String(v);"),
    ("sanitize_quote", "out.quote = sStr(raw.quote, 512);", "out.quote = sStr(raw.quote, 0);"),
    ("sanitize_prefix", "out.prefix = sStr(raw.prefix, 128);", "out.prefix = sStr(raw.prefix, 0);"),
    ("sanitize_suffix", "out.suffix = sStr(raw.suffix, 128);", "out.suffix = sStr(raw.suffix, 0);"),
    ("sanitize_prev_heading", "out.previous_heading = sStr(raw.previous_heading,512);", "out.previous_heading = sStr(raw.previous_heading,0);"),
    ("sanitize_points_count", "if (!Array.isArray(raw.points) || raw.points.length < 2 || raw.points.length > 64 ||", "if (!Array.isArray(raw.points) || raw.points.length < 2 ||"),
    ("sanitize_point_quote", "para_index:p.para_index, quote:sStr(p.quote,512)};", "para_index:p.para_index, quote:sStr(p.quote,0)};"),
    ("sanitize_point_prefix_suffix", "prefix:sStr(p.prefix,128),suffix:sStr(p.suffix,128)});", "prefix:sStr(p.prefix,0),suffix:sStr(p.suffix,0)});"),
    ("sanitize_revision_slice", '["before","after","baseline"].forEach(k => out[k] = sStr(raw[k],1024));', '["before","after","baseline"].forEach(k => out[k] = sStr(raw[k],0));'),
    ("draft_save_body_limit", 'if (!item) return failReviewSave(state.draftBody.trim().length > 16000\n          ? "批注超过 16000 字符，已保留草稿，请缩短后保存。" : "批注无法保存，已保留草稿。");', 'if (!item) return failReviewSave("批注无法保存，已保留草稿。");'),
    ("edit_save_body_limit", 'if (text.length > 16000) {\n          alert("批注正文过长（最多 16000 字符），请精简后再保存。");\n          return false;\n        }', "/* unlimited comment body */"),
    ("sel_quote_slice", "quote: text.slice(0, 512),", "quote: text,"),
    ("range_quote_slice", "quote:fragment.textContent.trim().slice(0,512)});", "quote:fragment.textContent.trim()});"),
    ("linked_512_alert", 'if (pendingSel.charEnd - pendingSel.charStart > 512) alert("每处最多关联 512 个字符，请缩短选句。");', "if (false) ; /* unlimited linked quote length */"),
    ("fig_save_limit_msg", 'if (!figItem) return draftNotice("图件批注无法保存，请检查是否超过 16000 字符。");', 'if (!figItem) return draftNotice("图件批注无法保存，请检查草稿内容。");'),
]


def patch_workbench_html(html_text: str) -> tuple[str, list[str]]:
    """Apply unlimited-length patches to workbench HTML. Returns (patched_html, missed_rule_names)."""
    # Normalize CRLF -> LF only for matching multi-line blocks safely.
    text = html_text.replace("\r\n", "\n")
    missed: list[str] = []
    for name, old, new in HTML_REPLACEMENTS:
        if old in text:
            text = text.replace(old, new)
        else:
            missed.append(name)
    return text, missed
