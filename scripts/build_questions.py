#!/usr/bin/env python3
"""Build docs/questions.json from the question bank (question text only, no answers).

Reads every `### Q<n>:` entry in 04-question-bank/ (including real-world-asked/) and writes
docs/questions.json for the Mock Interview page. Entries replaced by a "**Moved:**" pointer are
skipped, because the question lives in real-world-asked/.

Usage:  python scripts/build_questions.py [--summary]
"""
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "04-question-bank"
OUT = ROOT / "docs" / "questions.json"

# Folder (or real-world-asked file name) -> topic label shown on the page
TOPICS = {
    "sql": "SQL",
    "python-pyspark": "Python & PySpark",
    "gcp": "GCP",
    "azure": "Azure",
    "aws": "AWS",
    "databricks": "Databricks",
    "dbt": "dbt",
    "data-warehousing": "Data Warehousing",
    "scenario-based": "Scenario-Based",
    "behavioral": "Behavioral",
    "devops": "DevOps & CI/CD",
}
LEVELS = {"easy": "easy", "medium": "intermediate", "hard": "hard"}

# Skill shown as a checkbox on the page: decided by source file, then by keywords for mixed files.
FILE_SKILL = {
    "sql/": "SQL",
    "python-pyspark/python-interview-qa.md": "Python",
    "python-pyspark/pyspark-interview-qa.md": "PySpark",
    "gcp/bigquery-interview-qa.md": "BigQuery",
    "gcp/airflow-composer-interview-qa.md": "Airflow",
    "gcp/dataflow-interview-qa.md": "Dataflow",
    "gcp/pubsub-interview-qa.md": "Pub/Sub",
    "gcp/": "GCP (general)",
    "databricks/": "Databricks",
    "azure/": "Azure",
    "data-warehousing/teradata-to-bigquery-migration-qa.md": "Data Warehousing",
    "data-warehousing/": "Data Warehousing",
    "dbt/": "dbt",
    "devops/": "Terraform/Git",
    "scenario-based/": "Scenario-based",
    "real-world-asked/sql.md": "SQL",
    "real-world-asked/python-pyspark.md": "Python",
    "real-world-asked/gcp.md": "GCP (general)",
    "real-world-asked/databricks.md": "Databricks",
    "real-world-asked/azure.md": "Azure",
    "real-world-asked/aws.md": "AWS",
    "real-world-asked/data-warehousing.md": "Data Warehousing",
    "real-world-asked/scenario-based.md": "Scenario-based",
    "real-world-asked/behavioral.md": "Behavioral",
    "real-world-asked/devops.md": "Terraform/Git",
}
KEYWORDS = [   # (applies to skills, regex, new skill) - first match wins
    ({"GCP (general)"}, r"terraform|\bgit\b|github|infrastructure.as.code|\biac\b", "Terraform/Git"),
    ({"GCP (general)"}, r"airflow|composer|\bdags?\b|xcom|catchup|trigger rule|operator", "Airflow"),
    ({"GCP (general)"}, r"dataflow|apache beam|\bbeam\b", "Dataflow"),
    ({"GCP (general)"}, r"pub/sub|pubsub", "Pub/Sub"),
    ({"GCP (general)"}, r"bigquery|\bslots?\b|wildcard|materiali[sz]ed view|authorized view|partitioning and clustering", "BigQuery"),
    ({"Python"}, r"pyspark|spark|dataframe|udf|broadcast|repartition|coalesce|catalyst|lazy", "PySpark"),
    ({"Data Warehousing"}, r"star schema|snowflake schema|fact table|dimension|\bscd\b|slowly changing|model(l)?ing|\bgrain\b|data mart|oltp", "Data Modeling"),
]
SKIP_FILES = {"README.md", "_template.md"}

HEADING = re.compile(r"^### Q(\d+):\s*(.+?)\s*$")
SECTION = re.compile(r"^##\s+(.+?)\s*$")
DIFFICULTY = re.compile(r"^\*\*Difficulty:\*\*\s*(\w+)", re.I)


def clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)      # markdown links -> link text
    return re.sub(r"\s+", " ", text).strip()


MIXED_GCP_FILES = {"real-world-asked/gcp.md", "gcp/cloud-bigdata-ecosystem-interview-qa.md"}


def skill_for(rel: str, question: str) -> str:
    skill = next(v for k, v in sorted(FILE_SKILL.items(), key=lambda kv: -len(kv[0])) if rel.startswith(k) or rel == k)
    for applies, pattern, new in KEYWORDS:
        if skill == "GCP (general)" and rel not in MIXED_GCP_FILES:
            break                                      # general GCP files keep their skill
        if skill in applies and re.search(pattern, question, re.I):
            return new
    return skill


def parse_file(path: Path):
    rel = path.relative_to(BANK).as_posix()
    parts = rel.split("/")
    real_world = parts[0] == "real-world-asked"
    topic_key = path.stem if real_world else parts[0]
    topic = TOPICS.get(topic_key, topic_key.replace("-", " ").title())

    lines = path.read_text(encoding="utf-8").splitlines()
    company, current, entries = None, None, []

    def finish():
        if not current:
            return
        body = current["body"]
        if any(l.startswith("**Moved:**") for l in body):
            return                                   # pointer only; the question lives in real-world-asked/
        # Question text: the heading, or the paragraph between heading and the answer when there is one
        para = []
        for l in body:
            if l.startswith(("**Answer:**", "**Also asked at:**")):
                break
            para.append(l)
        paragraph = clean(" ".join(para))
        question = paragraph if paragraph else clean(current["title"])
        level = next((DIFFICULTY.match(l).group(1).lower() for l in body if DIFFICULTY.match(l)), None)
        entries.append({
            "id": f"{rel}#Q{current['n']}",
            "question": question,
            "topic": topic,
            "skill": skill_for(rel, question),
            "difficulty": LEVELS.get(level, "intermediate"),
            "company": company,
            "real_world": real_world,
            "source": f"04-question-bank/{rel}",
        })

    for line in lines:
        m = HEADING.match(line)
        if m:
            finish()
            current = {"n": int(m.group(1)), "title": m.group(2), "body": []}
            continue
        s = SECTION.match(line)
        if s and real_world:
            finish()
            current = None
            name = s.group(1)
            company = None if name.lower() == "unspecified company" else name
            continue
        if current is not None:
            current["body"].append(line.strip())
    finish()
    return entries


def main():
    files = sorted(p for p in BANK.rglob("*.md") if p.name not in SKIP_FILES)
    questions = [q for f in files for q in parse_file(f)]
    data = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(questions),
        "topics": sorted({q["topic"] for q in questions}),
        "skills": sorted({q["skill"] for q in questions}),
        "companies": sorted({q["company"] for q in questions if q["company"]}),
        "questions": questions,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(questions)} questions to {OUT.relative_to(ROOT)}")

    if "--summary" in sys.argv:
        levels = ["easy", "intermediate", "hard"]
        by = Counter((q["skill"], q["difficulty"]) for q in questions)
        print(f"\n{'Skill':<20}" + "".join(f"{l:>14}" for l in levels) + f"{'Total':>8}{'Real-world':>12}")
        for t in data["skills"]:
            rw = sum(1 for q in questions if q["skill"] == t and q["real_world"])
            print(f"{t:<20}" + "".join(f"{by[(t, l)]:>14}" for l in levels) + f"{sum(by[(t, l)] for l in levels):>8}{rw:>12}")
        print(f"{'TOTAL':<20}" + "".join(f"{sum(v for (t, l), v in by.items() if l == lv):>14}" for lv in levels)
              + f"{len(questions):>8}{sum(q['real_world'] for q in questions):>12}")
        print("\nReal-world by company:", dict(Counter(q["company"] or "Unspecified" for q in questions if q["real_world"])))


if __name__ == "__main__":
    main()
