from __future__ import annotations
import ast,json,re,tomllib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REQUIRED=["index.html","styles.css","script.js","api/chat.py","lib/faq_engine.py","lib/gemini_client.py","data/faqs.json","data/agency_faqs.json","data/knowledge_base.txt","pyproject.toml","requirements.txt","vercel.json",".gitignore",".env.example","README.md"]
errors=[]
for rel in REQUIRED:
    if not (ROOT/rel).is_file(): errors.append(f"Missing required file: {rel}")
for path in ROOT.rglob("*.py"):
    if any(part in {".venv","venv"} for part in path.parts): continue
    try: ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
    except SyntaxError as exc: errors.append(f"Python syntax error in {path.relative_to(ROOT)}: {exc}")
try:
    pyproject=tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf-8"))
    if "project" not in pyproject: errors.append("pyproject.toml is missing [project].")
    if pyproject.get("tool",{}).get("vercel",{}).get("entrypoint")!="api.chat:handler": errors.append("pyproject.toml has the wrong Vercel entrypoint.")
except Exception as exc: errors.append(f"Invalid pyproject.toml: {exc}")
for rel in ("data/faqs.json","data/agency_faqs.json","vercel.json"):
    try: json.loads((ROOT/rel).read_text(encoding="utf-8"))
    except Exception as exc: errors.append(f"Invalid JSON in {rel}: {exc}")
try:
    from lib.faq_engine import engine
    faqs=engine.faqs; ids=[str(item.get("id","")) for item in faqs]; questions=[re.sub(r"\s+"," ",str(item.get("question","")).strip().lower()) for item in faqs]
    if len(ids)!=len(set(ids)): errors.append("Duplicate FAQ IDs found in merged runtime data.")
    if len(questions)!=len(set(questions)): errors.append("Duplicate primary FAQ questions found in merged runtime data.")
    if any(not item.get("answer") for item in faqs): errors.append("FAQ record with empty answer found.")
except Exception as exc: errors.append(f"Unable to validate merged FAQ data: {exc}")
html=(ROOT/"index.html").read_text(encoding="utf-8") if (ROOT/"index.html").exists() else ""; js=(ROOT/"script.js").read_text(encoding="utf-8") if (ROOT/"script.js").exists() else ""
if 'href="/styles.css"' not in html or 'src="/script.js"' not in html: errors.append("index.html does not reference /styles.css and /script.js.")
if "fetch('/api/chat'" not in js and 'fetch("/api/chat"' not in js: errors.append("script.js does not POST to /api/chat.")
if (ROOT/".env.example").read_text(encoding="utf-8")!="GEMINI_API_KEY=your_gemini_api_key_here\n": errors.append(".env.example must contain only the documented GEMINI_API_KEY placeholder.")
for path in ROOT.rglob("*"):
    if not path.is_file() or path.suffix in {".pyc",".zip"} or ".git" in path.parts: continue
    try: text=path.read_text(encoding="utf-8")
    except UnicodeDecodeError: continue
    if re.search(r"AIza[0-9A-Za-z_-]{20,}",text): errors.append(f"Possible exposed secret in {path.relative_to(ROOT)}")
if errors:
    print("VALIDATION FAILED"); [print(f"- {error}") for error in errors]; raise SystemExit(1)
print("VALIDATION PASSED"); print(f"- Required files: {len(REQUIRED)}"); print(f"- FAQ records: {len(faqs)}"); print("- Python syntax: OK\n- pyproject.toml: OK\n- JSON: OK\n- Duplicate FAQ IDs/questions: none\n- Client routes and secret scan: OK")
