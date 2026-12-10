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


def agy_step(i, kind, content):
    src = "USER_EXPLICIT" if kind == "USER_INPUT" else "MODEL"
    return {"step_index": i, "source": src, "type": kind, "status": "DONE", "content": content}


def agy_request(text):
    return f"<USER_REQUEST>\n{text}\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nThe current local time is: now.\n</ADDITIONAL_METADATA>"


def test_antigravity_turns_from_its_transcript(repo, tmp_path):
    """agy 1.5.28: executionNum is 0 on every turn, even in one process, and the transcript is
    brain/<conv>/.system_generated/logs/transcript_full.jsonl (USER_INPUT / PLANNER_RESPONSE steps).
    Shapes recorded from a real two-turn run (030.02)."""
    t = tmp_path / "transcript_full.jsonl"
    steps = [agy_step(0, "USER_INPUT", agy_request("Reply with the word one.")),
             {**agy_step(1, "PLANNER_RESPONSE", ""), "tool_calls": [{"name": "view_file", "args": {}}]},
             agy_step(2, "PLANNER_RESPONSE", "one")]
    t.write_text("".join(json.dumps(s) + "\n" for s in steps))
    stop = {"conversationId": "a0a1", "executionNum": 0, "cwd": str(repo), "workspacePaths": [str(repo)],
            "transcriptPath": str(t), "lastUserInput": "Reply with the word one.", "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL", "hookEventName": "Stop"}
    assert run_hook(tmp_path, "antigravity", stop).stdout == ""
    assert run_hook(tmp_path, "antigravity", stop).returncode == 0  # the same turn again: one entry
    steps += [agy_step(3, "USER_INPUT", agy_request("Reply with the word two.")),
              agy_step(4, "PLANNER_RESPONSE", "two")]
    t.write_text("".join(json.dumps(s) + "\n" for s in steps))
    run_hook(tmp_path, "antigravity", {**stop, "lastUserInput": "Reply with the word two."})
    text = history(repo)
    assert text.count("> Reply with the word one.") == 1 and text.count("> Reply with the word two.") == 1
    assert "\none\n" in text and "\ntwo\n" in text


def test_antigravity_prompt_from_the_transcript_alone(repo, tmp_path):
    t = tmp_path / "transcript_full.jsonl"
    t.write_text(json.dumps(agy_step(0, "USER_INPUT", agy_request("add a widget"))) + "\n"
                 + json.dumps(agy_step(1, "PLANNER_RESPONSE", "Widget added.")) + "\n")
    run_hook(tmp_path, "antigravity", {"conversationId": "c9", "executionNum": 0, "cwd": str(repo),
                                       "transcriptPath": str(t)})
    assert "> add a widget" in history(repo) and "Widget added." in history(repo)


def test_claude_and_antigravity_share_one_history(repo, tmp_path):
    """Both agents in one project: each Stop hook writes its own turn into the same NNN.01-HISTORY.md."""
    p = payloads(repo, tmp_path)
    run_hook(tmp_path, "claude", p["claude"])
    t = tmp_path / "agy.jsonl"
    t.write_text(json.dumps(agy_step(0, "USER_INPUT", agy_request("now from agy"))) + "\n"
                 + json.dumps(agy_step(1, "PLANNER_RESPONSE", "agy did it.")) + "\n")
    run_hook(tmp_path, "antigravity", {"conversationId": "c1", "executionNum": 0, "cwd": str(repo),
                                       "transcriptPath": str(t), "lastUserInput": "now from agy"})
    text = history(repo)
    assert "Widget added." in text and "agy did it." in text


def test_claude_slash_command_is_the_prompt(repo, tmp_path):
    t = transcript(tmp_path, [
        {"type": "user", "message": {"role": "user", "content":
            "<command-message>sdlc:plan</command-message>\n<command-name>/sdlc:plan</command-name>\n"
            "<command-args>explain</command-args>"}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{"type": "text", "text": "Base directory…"}]}},
        {"type": "assistant", "uuid": "u9", "message": {"role": "assistant", "content": [{"type": "text", "text": "Explained."}]}},
    ])
    run_hook(tmp_path, "claude", {"session_id": "s9", "cwd": str(repo), "transcript_path": t})
    assert "> /sdlc:plan explain" in history(repo)
