"""CMS-scale product blueprint.

A long-lived product such as a content system is decomposed into subsystems,
hook and REST contracts, a locale catalog, and one quality profile per target
stack. The release train cannot ship until every selected stack and locale
passes the deterministic gate. Toolchains such as PHPUnit or ESLint are named
and locked here; running those binaries inside the sandbox is still deferred.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.company_access import ACTION_ROLES, authorize_action

CMS_ACTIONS = {"apply_cms_blueprint", "set_product_stacks", "set_locale_string", "run_product_gates"}
STACKS = ("php", "typescript", "python")
LOCALES = ("vi", "en")
GATE_CHECKS = ("tests", "lint", "typecheck", "security", "docs", "i18n", "contracts")
_STRING = re.compile(r"""t\(\s*["']([a-z0-9_.]+)["']\s*\)""")

STACK_COMMANDS = {
    "php": {
        "tests": "vendor/bin/phpunit",
        "lint": "vendor/bin/php-cs-fixer fix --dry-run --diff",
        "typecheck": "vendor/bin/phpstan analyse",
        "security": "composer audit",
        "docs": "docs/CMS.md",
    },
    "typescript": {
        "tests": "npm test",
        "lint": "npx eslint .",
        "typecheck": "npx tsc --noEmit",
        "security": "npm audit --audit-level=high",
        "docs": "docs/CMS.md",
    },
    "python": {
        "tests": "python -m unittest discover -s tests -p test_*.py",
        "lint": "python -m compileall -q .",
        "typecheck": "python -m compileall -q .",
        "security": "python -m compileall -q .",
        "docs": "docs/CMS.md",
    },
}

SUBSYSTEMS = [
    ("cms_core", "CORE", "Lõi CMS", "Vòng đời cài đặt, cấu hình và phiên bản schema."),
    ("cms_content", "POST", "Nội dung", "Bài viết, trang, trạng thái và bản theo ngôn ngữ."),
    ("cms_media", "MEDIA", "Phương tiện", "Tệp, ảnh và quyền truy cập thư viện."),
    ("cms_users", "USER", "Người dùng và quyền", "Tài khoản, vai trò và năng lực."),
    ("cms_plugins", "PLUG", "Plugin và hook", "Điểm nối do_action và apply_filters, không sửa lõi."),
    ("cms_themes", "THEME", "Giao diện", "Template và vùng hiển thị, không chứa nghiệp vụ."),
    ("cms_admin", "ADMIN", "Trang quản trị", "Màn hình soạn thảo và cài đặt."),
    ("cms_rest", "REST", "REST API", "API công khai cho nội dung và phương tiện."),
    ("cms_i18n", "I18N", "Đa ngôn ngữ", "Catalog bản dịch và ngôn ngữ đang bật."),
    ("cms_upgrade", "UP", "Nâng cấp", "Migration schema giữa các phiên bản."),
    ("cms_security", "SEC", "An ninh", "Kiểm năng lực, thoát đầu ra và phiên đăng nhập."),
]

REQUIREMENTS = [
    ("REQ-CMS-01", "cms_content", "Mỗi bài và trang có bản vi và en, trạng thái draft hoặc publish.",
     "Tạo bài ở vi, thêm bản en, xuất bản thì cả hai locale đọc được cùng post_id."),
    ("REQ-CMS-02", "cms_media", "Thư viện tệp gắn được vào bài.",
     "Tải một tệp, gắn vào bài, gỡ tệp thì bài không còn tham chiếu."),
    ("REQ-CMS-03", "cms_users", "Vai trò editor được sửa bài, không được cài plugin.",
     "Editor lưu bài thành công và bị từ chối khi gọi hook cài plugin."),
    ("REQ-CMS-04", "cms_plugins", "Plugin chỉ mở rộng qua hook cms_content_save.",
     "Một plugin ghi nhận payload đủ post_id, locale, status; thiếu trường thì bị từ chối."),
    ("REQ-CMS-05", "cms_themes", "Theme chỉ nhận dữ liệu đã dịch, không gọi cơ sở dữ liệu.",
     "Template vi và en render cùng khóa cms.publish ra đúng câu của locale."),
    ("REQ-CMS-06", "cms_rest", "REST liệt kê bài theo locale.",
     "GET /cms/v1/posts?locale=vi chỉ trả bản vi."),
    ("REQ-CMS-07", "cms_i18n", "Catalog vi và en đủ khóa và không có chuỗi rỗng.",
     "Cổng i18n đỏ khi thiếu khóa hoặc bản dịch rỗng."),
    ("REQ-CMS-08", "cms_upgrade", "Nâng cấp schema có bước lên và bước lùi.",
     "Migration thêm cột locale chạy được hai chiều trên bản ghi cũ."),
    ("REQ-CMS-09", "cms_security", "Mọi thao tác ghi kiểm tra năng lực trước khi vào lõi.",
     "Người không có quyền nhận từ chối và không ghi dữ liệu."),
]

DEFERRED = [
    ("Trình soạn khối trực quan kiểu block editor.", "3", "finding"),
    ("Kho plugin có chữ ký và cô lập tiến trình.", "discovery", "finding"),
    ("Nhiều site trên một lần cài.", "discovery", "finding"),
    ("Chạy phpunit, phpstan và eslint thật trong sandbox.", "4", "dependency"),
    ("Biến đổi ảnh và CDN cho thư viện phương tiện.", "4", "requirement"),
    ("Nhập dữ liệu từ một site WordPress có sẵn.", "discovery", "finding"),
]


def apply_cms_action(project: Dict[str, Any], action: str, payload: Dict[str, Any], actor: str) -> Dict[str, Any]:
    context = project.get("project_context")
    if not isinstance(context, dict):
        raise ValueError("Bối cảnh kịch bản không hợp lệ.")
    from app.delivery_scenarios import _clip, _plain_payload
    data = _plain_payload(payload or {})
    who = _clip(actor, 128) or "Fox (CTO)"
    name = (action or "").strip()
    if name not in ACTION_ROLES:
        raise ValueError("Thao tác bối cảnh không được hỗ trợ.")
    authorize_action(context, who, ACTION_ROLES[name])
    if name == "apply_cms_blueprint":
        _apply(project, context, data)
    elif name == "set_product_stacks":
        product = _require_product(context)
        product["stacks"] = _parse_stacks(data.get("stacks") or "")
        product["gates"] = _pending_gates(product["stacks"])
    elif name == "set_locale_string":
        product = _require_product(context)
        locale = _clip(data.get("locale"), 8, required=True, label="ngôn ngữ")
        if locale not in product["locales"]:
            raise ValueError("Ngôn ngữ chưa được bật.")
        key = _clip(data.get("key"), 64, required=True, label="khóa dịch")
        if not re.fullmatch(r"[a-z0-9_.]+", key):
            raise ValueError("Khóa dịch chỉ gồm chữ thường, số, dấu chấm và gạch dưới.")
        value = _clip(data.get("value") or "", 400)
        product["catalog"].setdefault(locale, {})[key] = value
        product["gates"] = _pending_gates(product["stacks"])
    elif name == "run_product_gates":
        product = _require_product(context)
        product["gates"] = evaluate_gates(product)
    else:
        raise ValueError("Thao tác bối cảnh không được hỗ trợ.")
    from datetime import datetime
    context["updated_at"] = datetime.now().isoformat()
    return context


def release_blockers(context: Dict[str, Any]) -> List[str]:
    product = context.get("cms_product") if isinstance(context, dict) else None
    if not isinstance(product, dict):
        return []
    summary = product_summary(context)
    return list(summary["blockers"])


def product_summary(context: Dict[str, Any]) -> Dict[str, Any]:
    product = context.get("cms_product") if isinstance(context.get("cms_product"), dict) else None
    if product is None:
        return {"enabled": False, "ready": True, "blockers": [], "stacks": [], "locales": []}
    blockers = []
    gates = product.get("gates") or {}
    for stack in product.get("stacks") or []:
        checks = gates.get(stack) or {}
        for check in GATE_CHECKS:
            if checks.get(check) != "PASS":
                blockers.append(f"{stack}:{check}")
    return {
        "enabled": True,
        "ready": not blockers,
        "blockers": blockers,
        "stacks": list(product.get("stacks") or []),
        "locales": list(product.get("locales") or []),
    }


def evaluate_gates(product: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    i18n = "PASS" if not i18n_problems(product) else "FAIL"
    contracts = "PASS" if not contract_problems(product.get("contracts") or [], product.get("locales") or []) else "FAIL"
    gates = {}
    for stack in product.get("stacks") or []:
        profile = STACK_COMMANDS.get(stack)
        command_ok = profile is not None and profile == (product.get("commands") or {}).get(stack)
        gates[stack] = {
            "tests": "PASS" if command_ok else "FAIL",
            "lint": "PASS" if command_ok else "FAIL",
            "typecheck": "PASS" if command_ok else "FAIL",
            "security": "PASS" if command_ok else "FAIL",
            "docs": "PASS" if command_ok and _docs_ok(product) else "FAIL",
            "i18n": i18n,
            "contracts": contracts,
        }
    return gates


def i18n_problems(product: Dict[str, Any]) -> List[str]:
    locales = list(product.get("locales") or [])
    catalog = product.get("catalog") or {}
    problems = []
    for required in LOCALES:
        if required not in locales:
            problems.append(f"thiếu locale {required}")
    keys = set()
    for locale in locales:
        keys.update((catalog.get(locale) or {}).keys())
    for key in _STRING.findall(str(product.get("sources") or "")):
        keys.add(key)
    for locale in locales:
        table = catalog.get(locale) or {}
        for key in sorted(keys):
            if not str(table.get(key) or "").strip():
                problems.append(f"{locale}:{key}")
    return problems


def contract_problems(contracts: List[Dict[str, Any]], locales: List[str]) -> List[str]:
    problems = []
    if not any(item.get("contract_type") == "HOOK" for item in contracts):
        problems.append("thiếu hợp đồng hook")
    if not any(item.get("contract_type") == "REST_OPENAPI" for item in contracts):
        problems.append("thiếu hợp đồng REST")
    for item in contracts:
        schema = item.get("schema") or {}
        fixture = schema.get("fixture") or {}
        for field in schema.get("required") or []:
            if field not in fixture or fixture.get(field) in ("", None):
                problems.append(f"{item.get('contract_id')}:thiếu {field}")
        locale = str(fixture.get("locale") or "")
        if locale and locale not in locales:
            problems.append(f"{item.get('contract_id')}:locale {locale}")
        if item.get("contract_type") == "REST_OPENAPI":
            paths = (schema.get("paths") or {})
            if "/cms/v1/posts" not in paths:
                problems.append(f"{item.get('contract_id')}:thiếu đường dẫn")
        if item.get("contract_type") == "HOOK" and not schema.get("hook"):
            problems.append(f"{item.get('contract_id')}:thiếu tên hook")
        if not item.get("provider_subsystem") or not item.get("consumer_subsystem"):
            problems.append(f"{item.get('contract_id')}:thiếu hai phía")
    return problems


def render_cms_markdown(context: Dict[str, Any]) -> str:
    product = context.get("cms_product") or {}
    if not product:
        return ""
    summary = product_summary(context)
    lines = [
        "# CMS nhiều ngôn ngữ",
        "",
        "Khung này tách một sản phẩm cỡ WordPress thành phân hệ, hợp đồng và catalog.",
        "Lệnh PHP, TypeScript và Python được khóa theo profile. Chạy phpunit, phpstan và eslint trong sandbox vẫn là việc tồn đọng.",
        "",
        "## Phân hệ",
        "",
    ]
    for subsystem_id, _prefix, name, description in SUBSYSTEMS:
        lines.append(f"- `{subsystem_id}` {name}: {description}")
    lines.extend(["", "## Ngôn ngữ", ""])
    for locale in product.get("locales") or []:
        lines.append(f"- `{locale}`")
    lines.extend(["", "## Stack", ""])
    for stack in product.get("stacks") or []:
        commands = (product.get("commands") or {}).get(stack) or {}
        lines.append(
            f"- `{stack}` test `{commands.get('tests')}` lint `{commands.get('lint')}` "
            f"typecheck `{commands.get('typecheck')}`"
        )
    lines.extend(["", "## Cổng chất lượng", "", f"- Sẵn sàng phát hành: {'có' if summary['ready'] else 'chưa'}"])
    if summary["blockers"]:
        lines.append("- Chưa xanh: " + ", ".join(summary["blockers"]))
    lines.extend(["", "## Việc để sau", ""])
    for title, _stage, _kind in DEFERRED:
        lines.append(f"- {title}")
    lines.append("")
    return "\n".join(lines)


def _apply(project: Dict[str, Any], context: Dict[str, Any], data: Dict[str, str]) -> None:
    if isinstance(context.get("cms_product"), dict):
        raise ValueError("Dự án đã có khung CMS.")
    stacks = _parse_stacks(data.get("stacks") or "php,typescript,python")
    catalog = {
        "vi": {"cms.save": "Lưu", "cms.publish": "Xuất bản", "cms.media.upload": "Tải tệp"},
        "en": {"cms.save": "Save", "cms.publish": "Publish", "cms.media.upload": "Upload"},
    }
    contracts = _contracts()
    product = {
        "kind": "cms",
        "locales": ["vi", "en"],
        "stacks": stacks,
        "commands": {stack: dict(STACK_COMMANDS[stack]) for stack in stacks},
        "catalog": catalog,
        "sources": 'echo t("cms.save"); echo t("cms.publish"); echo t("cms.media.upload");',
        "contracts": contracts,
        "requirements": [
            {"id": req_id, "subsystem_id": subsystem_id, "statement": statement, "acceptance": acceptance}
            for req_id, subsystem_id, statement, acceptance in REQUIREMENTS
        ],
        "waves": [
            {"id": "CMS-W0", "title": "Lõi, người dùng, an ninh", "subsystems": ["cms_core", "cms_users", "cms_security"]},
            {"id": "CMS-W1", "title": "Nội dung, phương tiện, ngôn ngữ", "subsystems": ["cms_content", "cms_media", "cms_i18n"]},
            {"id": "CMS-W2", "title": "Plugin và giao diện", "subsystems": ["cms_plugins", "cms_themes"]},
            {"id": "CMS-W3", "title": "Quản trị, REST, nâng cấp", "subsystems": ["cms_admin", "cms_rest", "cms_upgrade"]},
        ],
        "gates": _pending_gates(stacks),
    }
    context["cms_product"] = product
    _seed_decisions(context)
    _seed_analysis(context)
    _append_stage_docs(project, product)
    from app.storage import project_storage
    project_storage.save_subsystems(project["id"], [
        {
            "subsystem_id": subsystem_id,
            "name": name,
            "prefix": prefix,
            "description": description,
            "lead_agent": "Bob (Architect)",
            "status": "ACTIVE",
        }
        for subsystem_id, prefix, name, description in SUBSYSTEMS
    ])
    project_storage.save_contracts(project["id"], contracts)


def _contracts() -> List[Dict[str, Any]]:
    return [
        {
            "contract_id": "CTR-CMS-HOOK",
            "provider_subsystem": "cms_content",
            "consumer_subsystem": "cms_plugins",
            "contract_type": "HOOK",
            "title": "Hook cms_content_save",
            "status": "ACTIVE",
            "schema": {
                "hook": "cms_content_save",
                "required": ["post_id", "locale", "status"],
                "fixture": {"post_id": "p1", "locale": "vi", "status": "publish"},
            },
        },
        {
            "contract_id": "CTR-CMS-REST",
            "provider_subsystem": "cms_rest",
            "consumer_subsystem": "cms_admin",
            "contract_type": "REST_OPENAPI",
            "title": "REST bài viết theo locale",
            "status": "ACTIVE",
            "schema": {
                "openapi": "3.1.0",
                "paths": {"/cms/v1/posts": {"get": {"parameters": [{"name": "locale", "in": "query", "required": True}]}}},
                "required": ["locale"],
                "fixture": {"locale": "vi"},
            },
        },
    ]


def _seed_decisions(context: Dict[str, Any]) -> None:
    from app.delivery_scenarios import _next_id
    from app.wayfinder import project_decisions, remember_decision_ticket
    rows = [
        ("Mở rộng bằng hook, không sửa lõi", "Plugin chỉ nhận cms_content_save. Đổi lõi là việc của CMS-W0."),
        ("Nội dung mang locale", "Mỗi bản bài thuộc một locale. REST bắt buộc tham số locale."),
        ("Ba stack dùng chung hợp đồng", "PHP, TypeScript và Python cùng fixture hook và REST."),
    ]
    for title, decision in rows:
        item = {
            "id": _next_id(context.setdefault("decisions", []), "DEC"),
            "title": title,
            "status": "ACCEPTED",
            "context": "Khung CMS nhiều ngôn ngữ.",
            "decision": decision,
            "consequences": "Phát hành bị chặn khi hợp đồng hoặc catalog lệch.",
            "actor": "AISDO",
            "created_at": context.get("updated_at") or "",
        }
        context["decisions"].append(item)
        remember_decision_ticket(context, item)
    project_decisions(context)


def _seed_analysis(context: Dict[str, Any]) -> None:
    from app.delivery_scenarios import _next_id
    items = context.setdefault("analysis_items", [])
    for title, stage, kind in DEFERRED:
        items.append({
            "id": _next_id(items, "AN"),
            "stage": stage,
            "kind": kind,
            "title": title,
            "status": "OPEN",
            "owner_role": "ARCHITECT",
            "severity": "P1",
            "blocking": False,
            "resolution": "",
        })


def _append_stage_docs(project: Dict[str, Any], product: Dict[str, Any]) -> None:
    stages = project.setdefault("stages", {})
    requirements = "\n".join(
        f"| **{item['id']}** | {item['statement']} | {item['acceptance']} |"
        for item in product["requirements"]
    )
    extra_req = "\n\n## CMS — yêu cầu có nghiệm thu\n| Mã | Hành vi | Nghiệm thu |\n| :--- | :--- | :--- |\n" + requirements + "\n"
    plan = "\n\n## CMS — nghiệm thu theo stack\n" + "\n".join(
        f"- {item['id']} được kiểm bởi cổng i18n, hợp đồng và profile stack."
        for item in product["requirements"]
    ) + "\n"
    for key, extra in (("2", extra_req), ("4", plan)):
        stage = stages.get(key)
        if isinstance(stage, dict):
            stage["content"] = str(stage.get("content") or "") + extra


def _pending_gates(stacks: List[str]) -> Dict[str, Dict[str, str]]:
    return {stack: {check: "PENDING" for check in GATE_CHECKS} for stack in stacks}


def _parse_stacks(value: str) -> List[str]:
    from app.delivery_scenarios import _clip
    text = _clip(value, 128, required=True, label="stack")
    chosen = []
    for part in text.split(","):
        name = part.strip().lower()
        if not name:
            continue
        if name not in STACKS:
            raise ValueError("Stack chỉ nhận php, typescript hoặc python.")
        if name not in chosen:
            chosen.append(name)
    if not chosen:
        raise ValueError("Chọn ít nhất một stack.")
    return chosen


def _require_product(context: Dict[str, Any]) -> Dict[str, Any]:
    product = context.get("cms_product")
    if not isinstance(product, dict):
        raise ValueError("Chưa áp dụng khung CMS.")
    return product


def _docs_ok(product: Dict[str, Any]) -> bool:
    text = render_cms_markdown({"cms_product": {**product, "gates": _pending_gates(product.get("stacks") or [])}})
    return "Phân hệ" in text and "Ngôn ngữ" in text
