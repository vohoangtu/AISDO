"""
Canonical Specification Registry
================================

Single source of truth for specification identifiers (REQ / INV / US / AC / SCR / GOAL / NFR)
extracted from the approved PRD (Stage 02). Downstream stages (03 Architecture, 04 RTM/WBS/UAT),
the UI prototyper and the gate validator all read from this registry instead of re-parsing
free text, so every proposal points to the exact approved specification item.

Flow:
    PRD approved (Gate 1) -> extract_spec_items() -> storage.save_spec_items()
    Stage 03/04 prompt    -> build_prompt_context()   (locked IDs injected verbatim)
    Stage 03/04 output    -> validate_document()      (unknown IDs, drifted meaning, missing coverage)
                          -> extract_links()          (traceability graph -> spec_links)
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# ID grammar
# ---------------------------------------------------------------------------

ITEM_TYPES = ("REQ", "INV", "US", "AC", "SCR", "GOAL", "NFR")

# Order matters: AC before generic patterns.
_ID_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("AC", re.compile(r"\bAC-(\d{1,2})\.(\d{1,2})\b")),
    ("REQ", re.compile(r"\bREQ-(\d{1,3})\b")),
    ("INV", re.compile(r"\bINV-(\d{1,3})\b")),
    ("US", re.compile(r"\bUS-?(\d{1,3})\b")),
    ("SCR", re.compile(r"\bSCR-(\d{1,3})\b")),
    ("GOAL", re.compile(r"\b(?:G|GOAL)-(\d{1,3})\b")),
    ("NFR", re.compile(r"\bNFR-([A-Z]{2,10})\b")),
]

# Downstream artefact IDs (not part of the registry but linked to it).
_ARTEFACT_PATTERN = re.compile(r"\b(TSK-\d{1,3}|UAT-\d{1,3}|ADR-\d{1,3}|TC-[A-Z]+-\d{1,4}|RISK-\d{1,3}|CTR-\d{1,3})\b")

# Which registry types every downstream stage must cover.
STAGE_COVERAGE_RULES: Dict[int, Tuple[str, ...]] = {
    3: ("REQ", "INV", "SCR"),
    4: ("REQ", "INV", "US", "SCR"),
}

# Minimum keyword-overlap ratio below which a row is considered to have redefined an ID.
DRIFT_THRESHOLD = 0.2

_STOPWORDS = {
    "va", "cua", "cac", "cho", "voi", "khi", "the", "mot", "nhung", "duoc", "trong", "theo", "tren",
    "tai", "den", "tu", "la", "co", "khong", "he", "thong", "nguoi", "dung", "and", "for", "with",
    "the", "from", "into", "that", "this", "when", "then", "san", "pham", "bao", "gom", "phai",
    "hoac", "nay", "do", "da", "se", "bat", "ky", "moi", "toan", "bo", "api", "get", "post",
    "bien", "rang", "buoc", "quy", "tac", "luat", "invariant", "rule", "yeu", "cau", "chuc", "nang",
}


def normalize_id(item_type: str, match: re.Match) -> str:
    if item_type == "AC":
        return f"AC-{int(match.group(1)):02d}.{int(match.group(2))}"
    if item_type == "US":
        return f"US{int(match.group(1)):02d}"
    if item_type == "GOAL":
        return f"G-{int(match.group(1)):02d}"
    if item_type == "NFR":
        return f"NFR-{match.group(1)}"
    return f"{item_type}-{int(match.group(1)):02d}"


def find_ids(text: str) -> List[Tuple[str, str]]:
    """Returns [(item_type, canonical_id)] for every registry ID mentioned in text (ordered, de-duplicated)."""
    found: List[Tuple[int, str, str]] = []
    taken: List[Tuple[int, int]] = []
    for item_type, pat in _ID_PATTERNS:
        for m in pat.finditer(text or ""):
            span = m.span()
            if any(s <= span[0] < e for s, e in taken):
                continue
            # Skip TC-INV-001 / WBS-INV-01 style artefact codes.
            prefix = (text[max(0, span[0] - 1):span[0]] if span[0] > 0 else "")
            if prefix == "-":
                continue
            taken.append(span)
            found.append((span[0], item_type, normalize_id(item_type, m)))
    found.sort()
    seen = set()
    out: List[Tuple[str, str]] = []
    for _, t, i in found:
        if i not in seen:
            seen.add(i)
            out.append((t, i))
    return out


def raw_id_variants(text: str) -> List[str]:
    """Returns non-canonical spellings (e.g. US-01, GOAL-03) so validators can warn about format drift."""
    variants = re.findall(r"\b(US-\d{1,3}|GOAL-\d{1,3})\b", text or "")
    return sorted(set(variants))


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def _clean_md(text: str) -> str:
    text = re.sub(r"<br\s*/?>", " ", text or "", flags=re.I)
    text = re.sub(r"[`*_]+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" |:-")


def unaccent(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def keywords(text: str) -> set:
    base = unaccent(_clean_md(text)).lower()
    # Remove IDs so they do not inflate similarity.
    base = re.sub(r"\b(req|inv|us|ac|scr|g|goal|nfr|tsk|uat|adr|tc)-?[\w.]*\d\b", " ", base)
    tokens = re.findall(r"[a-z0-9]{3,}", base)
    return {t for t in tokens if t not in _STOPWORDS and not t.isdigit()}


def similarity(doc_text: str, registry_text: str) -> float:
    """Share of the document row's keywords that also appear in the registry item."""
    d = keywords(doc_text)
    if not d:
        return 1.0
    r = keywords(registry_text)
    return len(d & r) / len(d)


def _split_row(line: str) -> List[str]:
    s = line.strip()
    if not (s.startswith("|") and s.count("|") >= 3):
        return []
    cells = [c.strip() for c in s.strip("|").split("|")]
    if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells):
        return []
    return cells


def iter_table_rows(markdown: str) -> Iterable[Tuple[int, List[str]]]:
    for idx, line in enumerate((markdown or "").splitlines(), start=1):
        cells = _split_row(line)
        if cells:
            yield idx, cells


def content_hash(item: Dict[str, Any]) -> str:
    raw = json.dumps(
        {"t": item.get("title", ""), "b": item.get("body", ""), "a": item.get("attrs", {})},
        ensure_ascii=False, sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Extraction from approved PRD
# ---------------------------------------------------------------------------

_SCR_STATE_HEADERS = {
    "loading": ("loading",),
    "empty": ("empty",),
    "error": ("error", "lỗi"),
    "success": ("success", "thành công"),
    "api": ("api", "endpoint"),
    "purpose": ("mục đích", "purpose"),
    "name": ("tên màn hình", "name", "url"),
}


def _header_map(header_cells: List[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for i, h in enumerate(header_cells):
        hl = h.lower()
        for key, needles in _SCR_STATE_HEADERS.items():
            if key not in mapping and any(n in hl for n in needles):
                mapping[key] = i
    return mapping


def _short_title(cells: List[str], item_type: str) -> str:
    """Picks the most title-like cell from a table row (excluding the ID cell and priority markers)."""
    candidates = []
    for c in cells[1:]:
        cc = _clean_md(c)
        if not cc or re.fullmatch(r"P[0-3]", cc) or len(cc) < 4:
            continue
        # INV style: "**Title:** long rule" -> keep Title.
        m = re.match(r"^\*\*([^*]{3,120}?)[:：]?\*\*", c.strip())
        if m and not re.match(r"^(WHEN|THEN|GIVEN|IF)\b", m.group(1).strip(), flags=re.I):
            return _clean_md(m.group(1))
        candidates.append(cc)
    if not candidates:
        return ""
    if item_type == "REQ":
        # Prefer the THEN clause of a WHEN/THEN behaviour.
        for c in candidates:
            m = re.search(r"THEN\s+(.+)", c)
            if m:
                return m.group(1)[:140].strip()
    first = candidates[0]
    first = re.sub(r"\s*\(([^)]*)\)\s*$", "", first) if len(first) > 60 else first
    return first[:140].strip()


def extract_spec_items(prd_markdown: str) -> List[Dict[str, Any]]:
    """Parses an approved PRD into canonical registry items.

    Supported shapes:
      * Markdown tables whose first cell is an ID (REQ / INV / SCR / G / NFR rows)
      * User story headings:  #### US06: Title   or  ### US-06 (...): Title
      * Acceptance criteria:  - **AC-04.1:** text
    The first definition of an ID wins; later rows (e.g. RTM tables) only enrich the body.
    """
    items: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    alt_titles: Dict[str, str] = {}

    def upsert(item_id: str, item_type: str, title: str, body: str, attrs: Optional[Dict[str, Any]] = None, line_no: int = 0):
        if item_id not in items:
            items[item_id] = {
                "item_id": item_id, "item_type": item_type, "title": title.strip(),
                "body": body.strip(), "attrs": dict(attrs or {}), "line_no": line_no,
            }
            order.append(item_id)
        else:
            it = items[item_id]
            if not it["title"] and title:
                it["title"] = title.strip()
            if body and body not in it["body"]:
                it.setdefault("attrs", {}).setdefault("mentions", []).append(body[:400])
            for k, v in (attrs or {}).items():
                it["attrs"].setdefault(k, v)

    lines = (prd_markdown or "").splitlines()

    # 1. Tables -------------------------------------------------------------
    header: List[str] = []
    for idx, line in enumerate(lines, start=1):
        cells = _split_row(line)
        if not cells:
            if not line.strip().startswith("|"):
                header = []
            continue
        first_ids = find_ids(_clean_md(cells[0]))
        is_definition_row = bool(first_ids) and len(_clean_md(cells[0])) <= 24
        if not is_definition_row:
            # Header row of a table (no ID in first cell).
            if not any(find_ids(c) for c in cells):
                header = cells
            continue
        item_type, item_id = first_ids[0]
        if item_type == "AC":
            continue
        body = " | ".join(_clean_md(c) for c in cells[1:])
        title = _short_title(cells, item_type)
        attrs: Dict[str, Any] = {}
        if item_type == "REQ":
            for c in cells[1:]:
                if re.fullmatch(r"P[0-3]", _clean_md(c)):
                    attrs["priority"] = _clean_md(c)
                    break
        if item_type == "SCR" and header:
            hm = _header_map(header)
            for key, col in hm.items():
                if col < len(cells) and key != "name":
                    attrs[key] = _clean_md(cells[col])
            name_cell = cells[1] if len(cells) > 1 else ""
            m_path = re.search(r"\(`?(/[^)`]*)`?\)", name_cell)
            attrs["path"] = m_path.group(1) if m_path else "/" + item_id.lower()
            clean_name = re.sub(r"\s*\([^)]*\)", "", _clean_md(name_cell)).strip()
            title = clean_name or title
        if item_type == "INV":
            if len(cells) > 2:
                attrs["enforcement"] = _clean_md(cells[2])
            if len(cells) > 3:
                attrs["violation"] = _clean_md(cells[3])
            rule = re.sub(r"^\*\*[^*]+\*\*\s*", "", cells[1].strip()) if len(cells) > 1 else ""
            attrs["rule"] = _clean_md(rule)
        if item_type == "GOAL" and len(cells) > 3:
            attrs["kpi"] = _clean_md(cells[1])
            attrs["target"] = _clean_md(cells[3])
        if item_id in items and len(cells) > 1:
            plain = _clean_md(cells[1])
            if 6 <= len(plain) <= 110 and not re.search(r"\b(WHEN|THEN)\b", plain) and not re.fullmatch(r"P[0-3]", plain):
                alt_titles.setdefault(item_id, plain)
        upsert(item_id, item_type, title, body, attrs, idx)

    # REQ rows in PRDs are WHEN/THEN behaviours; prefer a short label from a later table (e.g. RTM) as title.
    for rid, alt in alt_titles.items():
        it = items[rid]
        if it["item_type"] == "REQ":
            it["attrs"]["behavior"] = it["body"][:600]
            it["title"] = alt

    # 2. User stories --------------------------------------------------------
    us_heading = re.compile(r"^#{2,6}\s*(US-?\d{1,3})\b[^:：]*[:：]\s*(.+)$")
    current_us: Optional[str] = None
    us_buffer: List[str] = []

    def flush_us():
        if not current_us:
            return
        block = "\n".join(us_buffer)
        attrs = {}
        for key, pat in (("persona", r"\*\*As a\*\*\s*(.+)|\*\*Là một\*\*\s*(.+)"),
                         ("intent", r"\*\*I want to\*\*\s*(.+)|\*\*Tôi muốn\*\*\s*(.+)"),
                         ("benefit", r"\*\*So that\*\*\s*(.+)|\*\*Để\*\*\s*(.+)")):
            m = re.search(pat, block, flags=re.I)
            if m:
                attrs[key] = _clean_md(next(g for g in m.groups() if g)).rstrip(",")
        scen = re.findall(r"Scenario:\s*(.+)", block)
        if scen:
            attrs["scenarios"] = [s.strip() for s in scen]
        items[current_us]["attrs"].update(attrs)
        items[current_us]["body"] = _clean_md(" ".join(v for v in attrs.values() if isinstance(v, str)))

    for idx, line in enumerate(lines, start=1):
        m = us_heading.match(line.strip())
        if m:
            flush_us()
            ids = find_ids(m.group(1))
            if ids:
                current_us = ids[0][1]
                us_buffer = []
                upsert(current_us, "US", _clean_md(m.group(2)), "", {}, idx)
                continue
        if current_us is not None:
            if re.match(r"^#{1,3}\s", line) and not us_heading.match(line.strip()):
                flush_us()
                current_us = None
                continue
            us_buffer.append(line)
    flush_us()

    # 3. Acceptance criteria -------------------------------------------------
    ac_line = re.compile(r"^\s*[-*]?\s*\**\s*(AC-\d{1,2}\.\d{1,2})\s*\**\s*[:：]\s*\**\s*(.+)$")
    for idx, line in enumerate(lines, start=1):
        m = ac_line.match(line)
        if not m:
            continue
        ids = find_ids(m.group(1))
        if not ids:
            continue
        ac_id = ids[0][1]
        story = f"US{ac_id[3:5]}"
        upsert(ac_id, "AC", _clean_md(m.group(2))[:160], _clean_md(m.group(2)), {"story": story}, idx)

    result = [items[i] for i in order]
    for it in result:
        it["content_hash"] = content_hash(it)
    return result


# ---------------------------------------------------------------------------
# Prompt context for downstream stages
# ---------------------------------------------------------------------------

def build_prompt_context(items: List[Dict[str, Any]], stage_id: int) -> str:
    if not items:
        return ""
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        by_type.setdefault(it["item_type"], []).append(it)

    labels = {
        "REQ": "Yêu cầu chức năng", "INV": "Luật bất biến", "US": "User Stories",
        "SCR": "Màn hình (UI/UX Screen State Flow)", "GOAL": "Mục tiêu KPI", "NFR": "Yêu cầu phi chức năng",
        "AC": "Acceptance Criteria",
    }
    required = STAGE_COVERAGE_RULES.get(stage_id, ())
    out = [
        "## SPEC REGISTRY (LOCKED — nguồn sự thật duy nhất sau Gate 1)",
        "QUY TẮC BẮT BUỘC:",
        "1. CHỈ được tham chiếu các mã dưới đây, giữ NGUYÊN nghĩa và tiêu đề. KHÔNG được tạo mã mới cùng loại, KHÔNG đánh số lại, KHÔNG định nghĩa lại.",
        "2. Định dạng mã chuẩn: REQ-01, INV-01, US01, AC-01.1, SCR-01, G-01.",
        f"3. Tài liệu phải phủ 100% các mã thuộc nhóm: {', '.join(required) if required else 'không bắt buộc'}.",
        "4. Khi bảng có cột mã, ô thứ hai phải mô tả đúng nội dung của mã đó theo registry.",
        "",
    ]
    for t in ("GOAL", "REQ", "INV", "US", "AC", "SCR", "NFR"):
        group = by_type.get(t)
        if not group:
            continue
        out.append(f"### {labels[t]} ({len(group)})")
        for it in group:
            extra = ""
            a = it.get("attrs", {})
            if t == "REQ" and a.get("priority"):
                extra = f" [{a['priority']}]"
            if t == "SCR":
                extra = f" ({a.get('path', '')}) — Loading: {a.get('loading', '-')} | Empty: {a.get('empty', '-')} | Error: {a.get('error', '-')}"
            if t == "INV" and a.get("rule"):
                extra = f" — {a['rule'][:220]}"
            out.append(f"- {it['item_id']}: {it['title']}{extra}")
        out.append("")
    return "\n".join(out).strip() + "\n"


# ---------------------------------------------------------------------------
# Validation of downstream documents
# ---------------------------------------------------------------------------

def validate_document(markdown: str, items: List[Dict[str, Any]], stage_id: int) -> Dict[str, Any]:
    registry = {it["item_id"]: it for it in items}
    registry_types = {it["item_type"] for it in items}

    references: List[Dict[str, Any]] = []
    unknown: Dict[str, List[int]] = {}
    drift: List[Dict[str, Any]] = []
    mentioned: set = set()

    for line_no, line in enumerate((markdown or "").splitlines(), start=1):
        for item_type, item_id in find_ids(line):
            if item_type not in registry_types:
                continue
            valid = item_id in registry
            references.append({"item_id": item_id, "line_no": line_no, "valid": valid})
            if valid:
                mentioned.add(item_id)
            else:
                unknown.setdefault(item_id, []).append(line_no)

    # Drift: table rows whose first cell is a registry ID but whose description talks about something else.
    for line_no, cells in iter_table_rows(markdown):
        first = find_ids(_clean_md(cells[0]))
        if not first or len(_clean_md(cells[0])) > 24 or len(cells) < 2:
            continue
        _, item_id = first[0]
        reg = registry.get(item_id)
        if not reg or reg["item_type"] == "AC":
            continue
        desc = _clean_md(cells[1])
        if len(keywords(desc)) < 3:
            continue
        reg_text = " ".join([reg["title"], reg["body"], json.dumps(reg.get("attrs", {}), ensure_ascii=False)])
        score = similarity(desc, reg_text)
        if score < DRIFT_THRESHOLD:
            drift.append({
                "item_id": item_id, "line_no": line_no, "score": round(score, 2),
                "document_says": desc[:160], "registry_says": reg["title"][:160],
            })
            for ref in references:
                if ref["item_id"] == item_id and ref["line_no"] == line_no:
                    ref["valid"] = False

    required_types = STAGE_COVERAGE_RULES.get(stage_id, ())
    missing = [it["item_id"] for it in items if it["item_type"] in required_types and it["item_id"] not in mentioned]
    required_total = sum(1 for it in items if it["item_type"] in required_types)
    coverage = 1.0 if required_total == 0 else (required_total - len(missing)) / required_total

    format_warnings = raw_id_variants(markdown)
    passed = not unknown and not drift and not missing

    return {
        "stage_id": stage_id,
        "passed": passed,
        "coverage": round(coverage, 4),
        "required_types": list(required_types),
        "registry_size": len(items),
        "unknown_ids": [{"item_id": k, "lines": v[:10]} for k, v in sorted(unknown.items())],
        "drift": drift,
        "missing": missing,
        "format_warnings": format_warnings,
        "references": references,
    }


def format_violations(report: Dict[str, Any]) -> List[str]:
    """Human readable critique points (also fed back to the agent for self-correction)."""
    pts: List[str] = []
    for u in report.get("unknown_ids", []):
        pts.append(f"Mã {u['item_id']} không tồn tại trong Spec Registry (dòng {', '.join(map(str, u['lines']))}). Không được tự tạo mã mới.")
    for d in report.get("drift", []):
        pts.append(
            f"{d['item_id']} bị định nghĩa lại (dòng {d['line_no']}): tài liệu ghi '{d['document_says']}' "
            f"nhưng registry là '{d['registry_says']}'."
        )
    if report.get("missing"):
        pts.append(f"Thiếu truy vết các mã bắt buộc: {', '.join(report['missing'])}.")
    if report.get("format_warnings"):
        pts.append(f"Sai định dạng mã: {', '.join(report['format_warnings'])} (chuẩn: US01, G-01).")
    return pts


# ---------------------------------------------------------------------------
# Traceability graph
# ---------------------------------------------------------------------------

def _relation_for(target: str) -> str:
    if target.startswith("TSK-"):
        return "implemented_by"
    if target.startswith(("UAT-", "TC-")):
        return "tested_by"
    if target.startswith("ADR-"):
        return "decided_by"
    if target.startswith("SCR-"):
        return "rendered_by"
    if target.startswith("CTR-"):
        return "contracted_by"
    return "traces"


def extract_links(markdown: str, items: List[Dict[str, Any]], stage_id: int) -> List[Dict[str, Any]]:
    """Every table row whose first cell is a registry ID links that ID to all other IDs on the row."""
    registry = {it["item_id"] for it in items}
    links: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for line_no, cells in iter_table_rows(markdown):
        first = find_ids(_clean_md(cells[0]))
        art_first = _ARTEFACT_PATTERN.findall(_clean_md(cells[0]))
        if first and first[0][1] in registry:
            src = first[0][1]
        elif art_first:
            src = art_first[0]
        else:
            continue
        row_text = " ".join(cells[1:])
        targets = [i for _, i in find_ids(row_text) if i in registry] + _ARTEFACT_PATTERN.findall(row_text)
        for tgt in targets:
            if tgt == src:
                continue
            key = (src, tgt, _relation_for(tgt))
            links.setdefault(key, {"from_id": src, "to_id": tgt, "relation": key[2], "stage": stage_id, "line_no": line_no})
    return list(links.values())


def items_to_prototype_spec(items: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Maps registry items into the structure consumed by UIPrototyper."""
    stories, invariants, screens = [], [], []
    acs: Dict[str, List[Dict[str, str]]] = {}
    for it in items:
        if it["item_type"] == "AC":
            acs.setdefault(it["attrs"].get("story", ""), []).append({"id": it["item_id"], "text": it["title"]})
    for it in items:
        a = it.get("attrs", {})
        if it["item_type"] == "US":
            stories.append({
                "id": it["item_id"], "title": it["title"],
                "persona": a.get("persona", "Người dùng"), "intent": a.get("intent", it["title"]),
                "benefit": a.get("benefit", ""), "acceptance_criteria": acs.get(it["item_id"], []),
                "scenarios": a.get("scenarios", []),
            })
        elif it["item_type"] == "INV":
            invariants.append({
                "id": it["item_id"], "name": it["title"], "rule": a.get("rule", it["body"])[:400],
                "enforcement": a.get("enforcement", "Constraint")[:120], "violation": a.get("violation", "Báo lỗi")[:200],
            })
        elif it["item_type"] == "SCR":
            screens.append({
                "id": it["item_id"], "name": it["title"], "path": a.get("path", "/"),
                "purpose": a.get("purpose", ""), "loading": a.get("loading", ""), "empty": a.get("empty", ""),
                "error": a.get("error", ""), "success": a.get("success", ""), "api": a.get("api", ""),
            })
    return {"stories": stories, "invariants": invariants, "screens": screens}
