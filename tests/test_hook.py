"""End-to-end: run the Stop hook the way each vendor would, under the SYSTEM python3."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "src" / "hooks" / "log_history.py"
# the hook must run on whatever python3 the vendor finds first — test the oldest one we have
SYSTEM_PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else shutil.which("python3")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "commit", "-q", "--allow-empty", "-m", "init")
    git(r, "checkout", "-q", "-b", "feature/123-DEMO")
    (r / "changes" / "123-DEMO").mkdir(parents=True)
    return r


def transcript(tmp_path, records):
    path = tmp_path / f"t{len(list(tmp_path.glob('t*.jsonl')))}.jsonl"
    path.write_text("\n".join(json.dumps(x) for x in records) + "\n")
    return str(path)


def run_hook(repo, agent, payload, env=None):
    return subprocess.run([SYSTEM_PY, "-B", str(HOOK), "--agent", agent], input=json.dumps(payload),
                          capture_output=True, text=True, cwd=repo, env={**os.environ, **(env or {})})


def history(repo):
    p = repo / "changes" / "123-DEMO" / "123.01-HISTORY.md"
    return p.read_text() if p.exists() else ""


def payloads(repo, tmp_path):
    claude_t = transcript(tmp_path, [
        {"type": "user", "message": {"role": "user", "content": "add a widget"}},
        {"type": "assistant", "uuid": "u1", "message": {"role": "assistant", "content": [{"type": "text", "text": "Widget added."}]}},
    ])
    generic_t = transcript(tmp_path, [
        {"role": "user", "content": "add a widget"},
        {"role": "assistant", "content": "Widget added."},
    ])
    codex_t = transcript(tmp_path, [
        {"type": "event_msg", "payload": {"type": "user_message", "message": "add a widget"}},
    ])
    return {
        "claude": {"session_id": "s1", "cwd": str(repo), "transcript_path": claude_t, "hook_event_name": "Stop"},
        "codex": {"session_id": "s1", "cwd": str(repo), "turn_id": "t1", "last_assistant_message": "Widget added.",
                  "transcript_path": codex_t},
        "cursor": {"conversation_id": "c1", "generation_id": "g1", "status": "completed",
                   "workspace_roots": [str(repo)], "transcript_path": generic_t},
        "antigravity": {"conversationId": "c1", "executionNum": 1, "workspacePaths": [str(repo)],
                        "transcriptPath": generic_t, "lastUserInput": "add a widget", "fullyIdle": True},
    }


@pytest.mark.parametrize("agent", ["claude", "codex", "cursor", "antigravity"])
def test_hook_logs_once_and_stays_silent(repo, tmp_path, agent):
    payload = payloads(repo, tmp_path)[agent]
    out = run_hook(tmp_path, agent, payload)  # cwd deliberately NOT the repo: payload must locate it
    assert out.returncode == 0 and out.stdout == "", out.stderr
    text = history(repo)
    assert "Widget added." in text and "> add a widget" in text

    run_hook(tmp_path, agent, payload)
    assert history(repo).count("Widget added.") == 1  # de-duped

    state = repo / ".git" / "sdlc-history-state.json"
    assert state.exists()
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout
    # only the ledger is touched (the entry itself is committed by the NEXT turn's wip commit —
    # by design, so each entry's hash names the commit holding that turn's work); no state file
    assert all(line.endswith("changes/") or "changes/123-DEMO" in line for line in status.splitlines()), status


def test_hook_noops_on_main_and_on_garbage(repo, tmp_path):
    git(repo, "checkout", "-q", "main")
    assert run_hook(repo, "codex", payloads(repo, tmp_path)["codex"]).returncode == 0
    assert history(repo) == ""
    bad = subprocess.run([SYSTEM_PY, str(HOOK)], input="not json", capture_output=True, text=True)
    assert bad.returncode == 0 and bad.stdout == ""


def test_self_test():
    out = subprocess.run([SYSTEM_PY, str(HOOK), "--self-test"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
