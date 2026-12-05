"""Normalize Office authorship metadata and check local release material."""

from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from crossborder.model import ROOT

CORE = "docProps/core.xml"
APP = "docProps/app.xml"
AUTHOR = "CROSSBORDER Research"
EXCEL_SAVE_PATH = re.compile(
    rb'<mc:AlternateContent(?:\s[^>]*)?><mc:Choice\s+Requires="x15">'
    rb'<x15ac:absPath\b[^>]*/></mc:Choice></mc:AlternateContent>'
)
PROPERTIES = re.compile(
    rb"(<(?P<tag>(?:[A-Za-z0-9_-]+:)?(?:creator|lastModifiedBy|Company|Manager))"
    rb"(?:\s[^>]*)?>)([^<]*)(</(?P=tag)>)"
)
PRIVATE = re.compile(
    rb"[A-Z]:[/\\]+(?:Users|Documents)[/\\]|/(?:home|Users)/[^/\s]+/"
    rb"|BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{25,}"
    rb"|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9]{25,}", re.IGNORECASE
)


def clean_properties(path):
    with NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with ZipFile(path) as source, ZipFile(temporary, "w") as output:
            for info in source.infolist():
                data = source.read(info)
                if info.filename in (CORE, APP):
                    # Preserve prefixes used by QName-valued attributes in Office property XML.
                    def replace_property(match):
                        tag = match.group("tag").split(b":")[-1]
                        value = AUTHOR.encode() if tag in (b"creator", b"lastModifiedBy") else b""
                        return match.group(1) + value + match.group(4)

                    data = PROPERTIES.sub(replace_property, data)
                if info.filename == "xl/workbook.xml":
                    data = EXCEL_SAVE_PATH.sub(b"", data)
                output.writestr(info, data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def validate_release():
    source_count = 0
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if not path.is_file() or any(part in {".git", ".venv", "outputs", "__pycache__"} for part in relative.parts):
            continue
        if path.name in {".env", "secrets.toml"} or path.suffix in {".pem", ".key"}:
            raise ValueError(f"Unexpected secret file in project: {relative}")
        if path.suffix in {".md", ".py", ".csv", ".ps1", ".toml", ".txt", ".yml"} or path.name in {"LICENSE", ".gitignore"}:
            if PRIVATE.search(path.read_bytes()):
                raise ValueError(f"Local path or credential pattern in {relative}")
            source_count += 1
    for filename in ("CROSSBORDER_MA_Advisory_Model.xlsx", "CROSSBORDER_Advisory_Pitchbook.pptx"):
        path = ROOT / "outputs" / filename
        clean_properties(path)
        with ZipFile(path) as archive:
            for name in archive.namelist():
                if name.endswith((".xml", ".rels")) and PRIVATE.search(archive.read(name)):
                    raise ValueError(f"Local path or credential pattern in {filename}: {name}")
    print(f"Scanned {source_count} release text files and both Office packages. Normalized Office author metadata.")


if __name__ == "__main__":
    validate_release()
