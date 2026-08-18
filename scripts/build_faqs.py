"""Validate and format both maintained JSON knowledge files."""
from __future__ import annotations
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
for rel in ("data/faqs.json","data/agency_faqs.json"):
    path=ROOT/rel; data=json.loads(path.read_text(encoding="utf-8")); path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
from lib.faq_engine import engine
ids=[str(item["id"]) for item in engine.faqs]; questions=[re.sub(r"\s+"," ",item["question"].strip().lower()) for item in engine.faqs]
if len(ids)!=len(set(ids)): raise SystemExit("Duplicate FAQ IDs found in merged data.")
if len(questions)!=len(set(questions)): raise SystemExit("Duplicate primary FAQ questions found in merged data.")
print(f"Validated {len(engine.faqs)} merged FAQ records.")
