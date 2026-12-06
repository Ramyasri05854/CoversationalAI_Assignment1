from pathlib import Path

for folder in [
    "docs",
    "evidence/prayogshala_screenshots",
    "evidence/transcripts",
    "evidence/test_logs",
    "report",
    "src",
    "tests",
]:
    Path(folder).mkdir(parents=True, exist_ok=True)

Path(".gitignore").write_text(
    """__pycache__/
*.py[cod]
*$py.class
.pytest_cache/
*.egg-info/
build/
dist/
.venv/
venv/
.env
*.db
*.sqlite
*.sqlite3
"""
)

Path(".env.example").write_text(
    """APP_ENV=development
GROUP_ID=69
DB_PATH=evidence/group69_restoration.db
"""
)

print("Step 1 complete!")
