"""Accessibility helpers on `cua do a11y tree --json` output (screen-pixel bounds)."""

from __future__ import annotations

INTERACTIVE = {"text_field", "entry", "text", "button", "push_button", "radio_button", "check_box",
               "combo_box", "link", "menu_item", "list_item", "toggle_button", "password_text", "spin_button",
               "page_tab", "heading", "label"}


def nodes(tree: dict) -> list[dict]:
    return [n for n in (tree or {}).get("nodes", []) if n.get("bounds")]


def _contains(n, x, y):
    bx, by, bw, bh = n["bounds"]
    return bx <= x <= bx + bw and by <= y <= by + bh


def clean_name(s: str | None) -> str:
    return (s or "").replace("￼", "").strip()


def hit_test(tree: dict, x: int, y: int) -> dict | None:
    """Deepest meaningful node under (x, y)."""
    best = None
    for n in nodes(tree):
        if not _contains(n, x, y):
            continue
        name = clean_name(n.get("name"))
        meaningful = n.get("role") in INTERACTIVE or (name and n.get("role") not in ("panel", "section", "window", "frame"))
        if not meaningful:
            continue
        if best is None or n.get("depth", 0) >= best.get("depth", 0):
            best = n
    return describe(best) if best else None


def describe(n: dict) -> dict:
    return {"role": n.get("role"), "name": clean_name(n.get("name"))[:120],
            "value": (n.get("value") or "")[:300], "bounds": n.get("bounds")}


def window_name(tree: dict) -> str:
    for n in (tree or {}).get("nodes", []):
        if n.get("role") in ("window", "frame") and n.get("depth", 0) == 0:
            return clean_name(n.get("name"))
    return ""


def find_by_value(tree: dict, text: str) -> dict | None:
    text = text.strip()
    if not text:
        return None
    for n in nodes(tree):
        if n.get("role") in ("text_field", "entry", "text", "password_text") and text in (n.get("value") or ""):
            return describe(n)
    return None


def find(tree: dict, name: str, role: str | None = None) -> list[dict]:
    """Elements whose name equals (preferred) or contains `name`, optionally filtered by role family."""
    want = name.strip().lower()
    fam = role_family(role) if role else None
    exact, partial = [], []
    for n in nodes(tree):
        nm = clean_name(n.get("name")).lower()
        if not nm or (fam and role_family(n.get("role")) != fam):
            continue
        if nm == want:
            exact.append(describe(n))
        elif want in nm:
            partial.append(describe(n))
    return exact or partial


def role_family(role: str | None) -> str:
    r = (role or "").lower()
    if r in ("text_field", "entry", "text", "password_text", "textbox", "spin_button"):
        return "text"
    if r in ("button", "push_button", "toggle_button"):
        return "button"
    if r in ("radio_button", "radio"):
        return "radio"
    if r in ("link", "list_item"):
        return "link"
    return r


def center(el: dict) -> tuple[int, int]:
    x, y, w, h = el["bounds"]
    return int(x + w / 2), int(y + h / 2)


def visible_text(tree: dict, limit: int = 4000) -> str:
    out, seen = [], set()
    for n in nodes(tree):
        nm = clean_name(n.get("name"))
        if nm and nm not in seen and n.get("role") not in ("window", "panel"):
            seen.add(nm)
            out.append(nm)
    return " | ".join(out)[:limit]
