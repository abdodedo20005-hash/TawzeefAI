"""DEV/DEMO ONLY: a rule-based stand-in for the LLM parser, used when LLM_PROVIDER=fake.

It lets the whole flow (upload -> parse -> mask -> status) run on a laptop with no API key. It understands the layout of
our generated sample CVs and is NOT representative of real parsing quality: measure the real parser with
`python -m evaluation.run_parse` once a real LLM is configured.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
PHONE = re.compile(r"(?<!\d)01[0-25]\d{8}(?!\d)")
JOB_LINE = re.compile(r"^(?P<title>[^|]+?)\s*\|\s*(?P<company>[^|]+?)\s*\|\s*(?P<start>\d{4})(?:\s*-\s*(?P<end>\d{4}|Present|حتى الآن))?\s*$")
EDU_EN = re.compile(r"Bachelor of (?P<field>[^,]+),\s*(?P<inst>[^,]+),\s*(?P<year>\d{4})")
EDU_AR = re.compile(r"بكالوريوس\s+(?P<field>[^,،]+)[,،]\s*(?P<inst>[^,،]+)[,،]\s*(?P<year>\d{4})")
LABELS = {"governorate": r"(?:Governorate|المحافظة)", "date_of_birth": r"(?:Date of birth|تاريخ الميلاد)",
          "marital_status": r"(?:Marital status|الحالة الاجتماعية)", "military_status": r"(?:Military service|الموقف من التجنيد)"}


@lru_cache(maxsize=1)
def _vocabulary() -> list[str]:
    terms: set[str] = set()
    for path in (ROOT / "data/jobs").glob("*.json"):
        spec = json.loads(path.read_text(encoding="utf-8"))
        for skill in spec["must_have"] + spec["nice_to_have"]:
            terms.add(skill["skill"])
            terms.update(skill["aliases"])
    return sorted(terms, key=len, reverse=True)


def _skills(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text)  # a skill name may be wrapped over two lines in a PDF
    # ASCII-only boundaries: in Arabic CVs a skill is often glued to the previous Arabic word (e.g. "باستخدامPython")
    return [t for t in _vocabulary() if re.search(rf"(?<![A-Za-z0-9_]){re.escape(t)}(?![A-Za-z0-9_])", flat, re.IGNORECASE)]


def fake_extraction(system: str, user: str) -> dict:
    text = user.split("<<<CV", 1)[-1].rsplit("CV>>>", 1)[0].strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    name = first if (len(first) <= 40 and not re.search(r"[\d@|:]", first)) else None
    email, phone = EMAIL.search(text), PHONE.search(text)
    out: dict = {"name": name, "email": email.group(0) if email else None, "phone": phone.group(0) if phone else None}
    for key, label in LABELS.items():
        m = re.search(rf"^{label}\s*:\s*(.+)$", text, re.MULTILINE)
        out[key] = m.group(1).strip() if m else None
    experience, current = [], None
    for ln in lines:
        m = JOB_LINE.match(ln)
        if m:
            end = m.group("end")
            current = {"title": m.group("title"), "company": m.group("company"), "start_year": int(m.group("start")),
                       "end_year": int(end) if end and end.isdigit() else None, "bullets": []}
            experience.append(current)
        elif current is not None and ln.startswith("•"):
            current["bullets"].append(ln.lstrip("• ").strip())
    education = []
    for rx, degree in ((EDU_EN, "Bachelor"), (EDU_AR, "بكالوريوس")):
        m = rx.search(text)
        if m:
            education.append({"degree": degree, "field": m.group("field").strip(), "institution": m.group("inst").strip(),
                              "year": int(m.group("year"))})
    out.update(skills=_skills(text), experience=experience, education=education, projects=[], languages=[])
    return out
