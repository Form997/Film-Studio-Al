"""Owner-controlled Studio presentation settings stored outside the source tree."""
from __future__ import annotations
import json, os, re, tempfile
from pathlib import Path
_FONT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,79}$")
def settings_path() -> Path:
    return Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "owner-settings.json"
def validate_font_family(value: str) -> str:
    name = value.strip()
    if not _FONT_NAME.fullmatch(name):
        raise ValueError("Tên font chỉ được gồm chữ Latin, số, dấu cách, gạch ngang hoặc gạch dưới; tối đa 80 ký tự.")
    return name
def get_owner_settings() -> dict:
    path = settings_path()
    if not path.is_file(): return {"font_family": ""}
    try: data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): raise RuntimeError("Không đọc được cấu hình chủ sở hữu.")
    name = data.get("font_family", "")
    if not isinstance(name, str): raise RuntimeError("Cấu hình font không hợp lệ.")
    return {"font_family": name}
def save_owner_settings(font_family: str) -> dict:
    name = validate_font_family(font_family)
    path = settings_path(); path.parent.mkdir(parents=True, exist_ok=True)
    fd, tempname = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle: json.dump({"font_family": name}, handle, ensure_ascii=False, indent=2)
        os.replace(tempname, path)
    finally:
        if os.path.exists(tempname): os.unlink(tempname)
    return {"font_family": name}
