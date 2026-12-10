#!/usr/bin/env python3
"""Non-blocking Stop hook for feature history entries — Claude Code, Codex, Cursor, Antigravity.

The hook records the final assistant response and latest real user prompt on a
feature branch. It accepts Claude's JSONL transcript shape and Codex Stop
payloads, where ``last_assistant_message`` is the authoritative final text, plus
the Cursor (``conversation_id``, ``workspace_roots``) and Antigravity
(``conversationId``, ``workspacePaths``, ``transcriptPath``, ``lastUserInput``)
Stop payloads. The installer passes ``--agent <vendor>``.
It intentionally writes nothing to stdout during normal hook execution:
Codex, Cursor and Antigravity Stop hooks read stdout as JSON if anything is printed.

Must stay Python 3.9-compatible and stdlib-only: it runs under the system python3.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys


def text_of(value):
    """Extract readable text from the common Claude and Codex content shapes."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(filter(None, (text_of(item) for item in value))).strip()
    if not isinstance(value, dict):
        return ""

    if value.get("type") == "tool_result":
        return ""
    text = value.get("text")
    if isinstance(text, str):
        return text.strip()
    for key in ("content", "message", "input", "payload"):
        extracted = text_of(value.get(key))
        if extracted:
            return extracted
    return ""


def is_tool_result(value):
    if isinstance(value, dict):
        return value.get("type") in {"tool_result", "function_call_output"}
    return isinstance(value, list) and any(is_tool_result(item) for item in value)


def transcript_records(transcript):
    if not transcript or not os.path.isfile(transcript):
        return []
    records = []
    try:
        with open(transcript, encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except (TypeError, ValueError):
                    continue
                if isinstance(record, dict):
                    records.append(record)
    except OSError:
        pass
    return records


AGY_REQUEST = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)


def normalized_message(record):
    """Normalize Claude records, the two Codex rollout message envelopes and Antigravity's steps."""
    kind = record.get("type")
    if kind == "PLANNER_RESPONSE":  # Antigravity: the model's text (tool calls carry none)
        return {"role": "assistant", "content": record.get("content") or ""}
    if kind == "USER_INPUT":  # Antigravity: the prompt, wrapped in <USER_REQUEST> with metadata
        content = record.get("content") or ""
        found = AGY_REQUEST.search(content) if isinstance(content, str) else None
        return {"role": "user", "content": found.group(1) if found else content}
    message = record.get("message")
    if isinstance(message, dict):
        return message
    payload = record.get("payload")
    if record.get("type") == "response_item" and isinstance(payload, dict):
        if payload.get("type") == "message":
            return payload
    if record.get("type") == "event_msg" and isinstance(payload, dict):
        if payload.get("type") == "user_message":
            return {"role": "user", "content": payload.get("message", "")}
    return record


def record_role(record):
    message = normalized_message(record)
    role = message.get("role") or message.get("type") or record.get("type")
    return role if isinstance(role, str) else ""


def record_content(record):
    message = normalized_message(record)
    for key in ("content", "text", "input", "payload"):
        if key in message:
            return message[key]
    return ""


COMMAND_NAME = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def command_prompt(text):
    """Claude Code records a slash command as <command-name>/x</command-name><command-args>…: the prompt
    the user typed is the two together."""
    name = COMMAND_NAME.search(text or "")
    if not name:
        return text
    args = COMMAND_ARGS.search(text)
    return (name.group(1).strip() + " " + (args.group(1).strip() if args else "")).strip()


def first(payload, *keys):
    """The first non-empty value among ``keys`` — the vendors spell the same field differently."""
    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            value = next((v for v in value if isinstance(v, str) and v), None)
        if value:
            return value
    return None


def extract_turn(payload):
    """Return (prompt, final_response, stable_response_id) for any supported agent."""
    records = transcript_records(first(payload, "transcript_path", "transcriptPath"))
    prompt = ""
    transcript_response = ""
    response_id = ""

    for record in reversed(records):
        normalized = normalized_message(record)
        role = record_role(record)
        content = record_content(record)
        if not transcript_response and role in {"assistant", "developer"}:
            candidate = text_of(content)
            if candidate:
                transcript_response = candidate
                response_id = str(
                    record.get("uuid") or normalized.get("id") or record.get("id") or ""
                )
                if not response_id and record.get("step_index") is not None:
                    response_id = "step:%s" % record["step_index"]  # Antigravity
        if not prompt and role == "user" and not record.get("isMeta"):
            if is_tool_result(content):
                continue
            candidate = command_prompt(text_of(content))
            if candidate and not candidate.lstrip().startswith("<"):
                prompt = candidate
        if prompt and transcript_response:
            break

    codex_response = payload.get("last_assistant_message")
    assistant_text = text_of(codex_response) or transcript_response
    prompt = text_of(payload.get("lastUserInput")) or prompt  # Antigravity sends it directly
    turn_id = first(payload, "turn_id", "generation_id")  # Codex · Cursor
    if turn_id:
        response_id = "turn:" + str(turn_id)
    elif response_id.startswith("step:") and first(payload, "conversationId"):
        # Antigravity: its executionNum is 0 on every turn (agy 1.5.28), so the final response's
        # step in the conversation's transcript is what tells one turn from the next
        response_id = "step:%s:%s" % (payload["conversationId"], response_id[len("step:"):])
    if not response_id and assistant_text:
        response_id = "text:" + hashlib.sha256(assistant_text.encode()).hexdigest()
    return prompt, assistant_text, response_id


def resolve_repo(payload):
    """The directory the session is working in, from whichever field this vendor sends."""
    candidate = (
        first(payload, "cwd", "workspace_roots", "workspacePaths")
        or os.environ.get("CLAUDE_PROJECT_DIR")
        or os.environ.get("CURSOR_PROJECT_DIR")
        or os.getcwd()
    )
    return candidate if isinstance(candidate, str) and os.path.isdir(candidate) else None


def state_file(repo):
    """Per-clone de-dupe state, kept inside the git dir so it can never be committed or show
    up as an untracked file (the pre-sdlc hook wrote it under .claude/ or .codex/)."""
    git_dir, rc = run_git(repo, "rev-parse", "--absolute-git-dir")
    if rc != 0 or not git_dir:
        return None
    return os.path.join(git_dir, "sdlc-history-state.json")


def run_git(repo, *args):
    try:
        result = subprocess.run(
            ["git", *args], cwd=repo, capture_output=True, text=True, check=False
        )
        return result.stdout.strip(), result.returncode
    except OSError:
        return "", 1


def workspace_above(repo):
    """The WORKSPACE root above `repo` (the nearest parent holding workspace.yaml), or None.

    In a workspace the ledger lives at the workspace root, but a session can be rooted in a child
    repo. So the hook writes to whichever ledger actually holds this feature, preferring the
    workspace. Same rule as ledger.py."""
    d = os.path.abspath(repo)
    while True:
        parent = os.path.dirname(d)
        if parent == d:
            return None
        if os.path.isfile(os.path.join(parent, "workspace.yaml")):
            return parent
        d = parent


def resolve_history_path(repo, slug, number):
    """Where this feature's history lives. The WORKSPACE's `changes/<slug>/` when it exists —
    that is the ledger now, and a child repo's `changes/` is the frozen pre-move archive, so
    appending there would bury the entry somewhere nobody reads. Falls back to the repo's own
    `changes/<slug>/` for a feature the workspace does not carry (or no workspace at all), which
    is also what keeps this hook working unchanged in a standalone clone."""
    name = f"{number}.01-HISTORY.md"
    ws = workspace_above(repo)
    if ws:
        ws_dir = os.path.join(ws, "changes", slug)
        if os.path.isdir(ws_dir):
            return os.path.join(ws_dir, name)
        # the slug may differ from the ledger dir name (an `iM` segment added later): match on
        # the leading number, which every parser in this workspace keys off.
        ws_changes = os.path.join(ws, "changes")
        if os.path.isdir(ws_changes):
            for entry in sorted(os.listdir(ws_changes)):
                if entry.split("-", 1)[0] == number:
                    return os.path.join(ws_changes, entry, name)
    return os.path.join(repo, "changes", slug, name)


def main(agent="unknown"):
    try:
        payload = json.load(sys.stdin)
    except (TypeError, ValueError, OSError):
        return 0
    if not isinstance(payload, dict):
        return 0

    repo = resolve_repo(payload)
    if not repo:
        return 0

    branch, rc = run_git(repo, "branch", "--show-current")
    if rc != 0 or not branch.startswith("feature/"):
        return 0
    slug = branch[len("feature/"):]
    number = slug.split("-", 1)[0]
    history_path = resolve_history_path(repo, slug, number)

    prompt, assistant_text, response_id = extract_turn(payload)
    if not assistant_text:
        return 0

    state_path = state_file(repo)
    session = "%s:%s" % (
        agent, first(payload, "session_id", "conversation_id", "conversationId") or "default"
    )
    state = {}
    try:
        with open(state_path, encoding="utf-8") as handle:
            state = json.load(handle)
    except (OSError, TypeError, ValueError):
        pass
    if isinstance(state, dict) and response_id and state.get(session) == response_id:
        return 0
    if not isinstance(state, dict):
        state = {}

    title_source = prompt or assistant_text
    title = re.sub(r"\s+", " ", title_source.splitlines()[0]).strip()[:64] or "turn"
    # Stage ONLY the feature's ledger (571). `git add -A` here swept a remote-mode
    # Package.resolved into a release branch (548.B2) and the owner's editor state into wip
    # commits; code is committed by whoever wrote it, never by this hook.
    ledger_dir = os.path.dirname(history_path)
    status, _ = run_git(repo, "status", "--porcelain", "--", ledger_dir)
    if status:
        run_git(repo, "add", "-A", "--", ledger_dir)
        run_git(repo, "commit", "-m", f"wip({slug}): {title}")
    head, _ = run_git(repo, "rev-parse", "--short", "HEAD")
    head = head or "(no commit)"

    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    quoted = "\n".join(
        "> " + line for line in (prompt or "(no prompt captured)").splitlines()
    )
    entry = (
        f"## {stamp} · commit {head} — {title}\n\n"
        f"{quoted}\n\n{assistant_text}\n"
    )
    try:
        if os.path.exists(history_path):
            with open(history_path, encoding="utf-8") as handle:
                body = handle.read()
        else:
            os.makedirs(os.path.dirname(history_path), exist_ok=True)
            body = f"# {slug} — History\n"
        heading = re.search(r"^#\s.*\n", body)
        if heading:
            body = body[:heading.end()] + "\n" + entry + "\n" + body[heading.end():].lstrip("\n")
        else:
            body = body.rstrip() + "\n\n" + entry
        with open(history_path, "w", encoding="utf-8") as handle:
            handle.write(body)
    except OSError:
        return 0

    try:
        state[session] = response_id
        with open(state_path, "w", encoding="utf-8") as handle:
            json.dump(state, handle, sort_keys=True)
    except (OSError, TypeError):
        pass
    return 0


def agent_from_argv(argv):
    if "--agent" in argv:
        i = argv.index("--agent")
        if i + 1 < len(argv):
            return argv[i + 1]
    return "unknown"


def self_test():
    claude = {
        "type": "assistant", "uuid": "claude-response",
        "message": {"content": [{"type": "text", "text": "Claude result"}]},
    }
    codex_payload = {
        "turn_id": "turn-1", "last_assistant_message": "Codex result",
    }
    codex_user_record = {
        "type": "event_msg",
        "payload": {"type": "user_message", "message": "Codex prompt"},
    }
    assert text_of([{"type": "text", "text": "hello"}]) == "hello"
    assert is_tool_result([{"type": "tool_result", "content": "ignore"}])
    assert extract_turn({"transcript_path": None, **codex_payload}) == (
        "", "Codex result", "turn:turn-1"
    )
    assert record_role(claude) == "assistant"
    assert text_of(record_content(claude)) == "Claude result"
    assert record_role(codex_user_record) == "user"
    assert text_of(record_content(codex_user_record)) == "Codex prompt"
    cursor_payload = {"generation_id": "gen-9", "workspace_roots": ["/"], "conversation_id": "c1"}
    assert extract_turn(cursor_payload)[2] == "turn:gen-9"
    assert resolve_repo(cursor_payload) == "/"
    antigravity_payload = {
        "conversationId": "conv-1", "executionNum": 0, "workspacePaths": ["/"],
        "lastUserInput": "Antigravity prompt", "transcriptPath": None,
    }
    prompt, _, rid = extract_turn(antigravity_payload)
    assert (prompt, rid) == ("Antigravity prompt", "")
    agy_user = {"type": "USER_INPUT", "content": "<USER_REQUEST>\nhi\n</USER_REQUEST>\n<X>y</X>"}
    agy_model = {"type": "PLANNER_RESPONSE", "step_index": 5, "content": "Antigravity result"}
    assert (record_role(agy_user), text_of(record_content(agy_user))) == ("user", "hi")
    assert (record_role(agy_model), text_of(record_content(agy_model))) == ("assistant", "Antigravity result")
    assert command_prompt("<command-message>p</command-message>\n<command-name>/sdlc:plan</command-name>\n"
                          "<command-args>explain</command-args>") == "/sdlc:plan explain"
    assert agent_from_argv(["x", "--agent", "cursor"]) == "cursor"
    print("log_history.py self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        try:
            sys.exit(main(agent_from_argv(sys.argv)))
        except Exception:
            # Hooks must never prevent a user from finishing a turn.
            sys.exit(0)
