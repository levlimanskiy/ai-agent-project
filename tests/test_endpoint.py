import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SKIP_DIRS = {".venv", ".ipynb_checkpoints", ".git", ".pytest_cache", "__pycache__"}

_URL_RE = re.compile(r"https?://[^\s\"'`)\]>]+")
_ALLOWED_HOSTS = ("localhost", "127.0.0.1")
# Deliberately specific so it cannot match this test's own definition of the pattern.
_OPENAI_ENV_RE = re.compile(r"(?:os\.)?(?:getenv|environ\.get|environ)\s*[\(\[]\s*[\"']OPENAI_")


def _py_files():
    for f in ROOT.rglob("*.py"):
        if not any(part in _SKIP_DIRS for part in f.parts):
            yield f


def test_no_nonlocal_urls_in_code():
    offenders = []
    for f in _py_files():
        text = f.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            for url in _URL_RE.findall(line):
                host = url.split("://", 1)[1].split("/", 1)[0].split(":", 1)[0].lower()
                if host not in _ALLOWED_HOSTS:
                    offenders.append(f"{f.relative_to(ROOT)}:{lineno}: {url}")
    assert not offenders, "Non-localhost URL(s) found in code:\n" + "\n".join(offenders)


def test_code_never_reads_openai_env_vars():
    offenders = []
    for f in _py_files():
        text = f.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if _OPENAI_ENV_RE.search(line):
                offenders.append(f"{f.relative_to(ROOT)}:{lineno}: {line.strip()}")
    assert not offenders, "Code reads OPENAI_* env vars:\n" + "\n".join(offenders)
