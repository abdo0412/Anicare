"""List {% trans %} msgids used in templates that are missing from locale/en/LC_MESSAGES/django.po."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compile_messages import parse_po  # noqa: E402

VET = Path(__file__).resolve().parent.parent
TRANS_RE = re.compile(r"""\{%\s*trans\s+(["'])(.+?)\1""")

known = parse_po(VET / "locale" / "en" / "LC_MESSAGES" / "django.po")
missing = {}
for tpl in sorted((VET / "templates").rglob("*.html")):
    for m in TRANS_RE.finditer(tpl.read_text(encoding="utf-8")):
        msgid = m.group(2).replace("\\'", "'")
        if msgid not in known:
            missing.setdefault(msgid, tpl.relative_to(VET).as_posix())
for k, v in missing.items():
    print(f"{v}\t{k}")
print(f"TOTAL_MISSING={len(missing)}")
