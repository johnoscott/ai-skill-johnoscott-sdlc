import re

import pytest
import yaml

from sdlc import render
from sdlc.vendors import VENDORS

CLAUDE, CODEX, CURSOR, ANTIGRAVITY = (VENDORS[k] for k in ("claude", "codex", "cursor", "antigravity"))
PLUGIN = VENDORS["claude-plugin"]
SKILL_WORDS = "feature|plan|ship|sync|diary|quick|loop-next"


def r(text, vendor, prefix="", namespace=""):
    return render.render(text, render.Context(vendor, prefix, namespace))


def test_cmd_and_skill_tokens_follow_vendor_prefix():
    assert r("`{%cmd feature%}`", CLAUDE) == "`/feature`"
    assert r("`{%cmd feature%}`", CODEX) == "`$feature`"
    assert r("{%skill ship%}", CURSOR) == "the `/ship` skill"
    assert r("{%cmd feature%}", ANTIGRAVITY, "sdlc-") == "/sdlc-feature"


def test_loop_token_is_claude_cadence_only():
    assert r("`{%loop loop-next%}`", CLAUDE) == "`/loop /loop-next`"
    assert r("`{%loop loop-next%}`", CODEX) == "`$loop-next`"


def test_rules_file():
    assert r("{%rules%}", CLAUDE) == "CLAUDE.md"
    assert r("{%rules%}", CODEX) == "AGENTS.md"


def test_conditionals_with_elif_else_and_nesting():
    t = "a{%if claude%}C{%elif codex,cursor%}X{%if cursor%}!{%endif%}{%else%}G{%endif%}z"
    assert r(t, CLAUDE) == "aCz"
    assert r(t, CODEX) == "aXz"
    assert r(t, CURSOR) == "aX!z"
    assert r(t, ANTIGRAVITY) == "aGz"


@pytest.mark.parametrize("bad", ["{%if nope%}x{%endif%}", "{%if claude%}x", "{%endif%}", "{%cmd Bad Name%}", "{%frob%}"])
def test_template_errors(bad):
    with pytest.raises(render.TemplateError):
        r(bad, CLAUDE)


def test_literal_double_brace_placeholders_survive():
    assert r("into `{{REPO}}`", CODEX) == "into `{{REPO}}`"


@pytest.mark.parametrize("vendor", list(VENDORS.values()), ids=list(VENDORS))
def test_every_vendor_builds_clean(vendor):
    files = render.build_files(render.Context(vendor))
    skills = [p for p in files if p.endswith("/SKILL.md")]
    assert len(skills) == len(render.load_skills())
    for path, data in files.items():
        if path.endswith((".png", ".jpg", ".ico")):  # a script's binary assets (the viewer's icons) are copied as is
            continue
        text = data.decode()
        assert not render.TAG.search(text), path
        if not path.endswith("SKILL.md"):
            continue
        fm = yaml.safe_load(text.split("\n---\n", 1)[0][4:])
        assert fm["name"] == path.split("/")[1]  # Cursor requires name == folder
        assert fm["description"]
        if not vendor.supports_disable_model_invocation:
            assert "disable-model-invocation" not in fm
        body = text.split("\n---\n", 1)[1]
        other = "$" if vendor.invoke_prefix == "/" else "/"
        # no skill invoked with the other vendor's prefix (paths/URLs like `GET /fleet/x` excluded)
        leaked = re.findall(r"(?<![\w./$-])%s(feature|plan|ship|sync|diary|quick|loop-next)(?![\w/-])" % re.escape(other), body)
        assert not leaked, f"{path}: {leaked}"
        if vendor.plugin:
            # every invocation is namespaced: no bare /feature left behind
            bare = re.findall(r"(?<![\w./$:-])/(%s)(?![\w/:-])" % SKILL_WORDS, body)
            assert not bare, f"{path}: {bare}"
        if vendor.family_key != "claude":
            for claude_only in ("subagent_type", "Plan subagent", "`/loop`", "`! gh", "Claude Code loads"):
                assert claude_only not in body, f"{path}: {claude_only}"


def test_codex_emits_openai_yaml_with_manual_policy():
    files = render.build_files(render.Context(CODEX))
    doc = yaml.safe_load(files["skills/ship/agents/openai.yaml"])
    assert doc["policy"] == {"allow_implicit_invocation": False}
    assert "$" in doc["interface"]["default_prompt"]


def test_only_the_outward_skills_are_user_only():
    """An agent (a manager session, a fleet lane, a loop) must be able to run the skills that read or change
    this clone's own files; only the ones that push, merge, tag or release wait for a person to type them."""
    files = render.build_files(render.Context(CLAUDE))
    user_only = {path.split("/")[1] for path, body in files.items()
                 if path.endswith("/SKILL.md") and b"disable-model-invocation: true" in body}
    assert user_only == {"feature", "ship", "quick"}
    codex = render.build_files(render.Context(CODEX))
    assert "policy" not in yaml.safe_load(codex["skills/sync/agents/openai.yaml"])


def test_prefix_namespaces_folders_names_and_cross_references():
    files = render.build_files(render.Context(CLAUDE, "sdlc-"))
    text = files["skills/sdlc-plan/SKILL.md"].decode()
    assert "name: sdlc-plan" in text
    assert "/sdlc-feature" in text and "`/feature`" not in text


def test_loop_skills_bundle_the_process_docs():
    files = render.build_files(render.Context(CURSOR))
    assert "skills/loop-next/references/LOOP-PROCESS.md" in files
    assert "references/LOOP-PROCESS.md" in files["skills/loop-next/SKILL.md"].decode()


def test_plugin_namespace_is_configurable():
    assert r("`{%cmd ship%}`", PLUGIN) == "`/sdlc:ship`"  # default namespace
    assert r("{%cmd ship%}", PLUGIN, namespace="dv") == "/dv:ship"
    assert r("{%skill plan%}", PLUGIN, namespace="dv") == "the `/dv:plan` skill"
    assert r("{%loop loop-next%}", PLUGIN, namespace="dv") == "/loop /dv:loop-next"
    assert r("{%if claude%}C{%else%}X{%endif%}", PLUGIN) == "C"  # shares Claude's branches
    assert r("{%rules%}", PLUGIN) == "CLAUDE.md"


@pytest.mark.parametrize("bad", ["Bad", "a:b", "a b", "-x"])
def test_plugin_namespace_must_be_kebab_case(bad):
    with pytest.raises(render.TemplateError):
        render.Context(PLUGIN, namespace=bad)


def test_namespace_is_ignored_for_plain_vendors():
    assert render.Context(CLAUDE, namespace="dv").cmd("ship") == "/ship"


def test_plugin_build_is_a_plugin_directory():
    import json

    files = render.build_files(render.Context(PLUGIN, namespace="dv"))
    manifest = json.loads(files[".claude-plugin/plugin.json"])
    assert manifest["name"] == "dv" and manifest["version"] == render.version()
    assert "/dv:feature" in manifest["description"]
    hook = json.loads(files["hooks/hooks.json"])["hooks"]["Stop"][0]["hooks"][0]["command"]
    assert hook == 'python3 -B "${CLAUDE_PLUGIN_ROOT}/hooks/log_history.py" --agent claude'
    assert "skills/ship/SKILL.md" in files  # skill folders keep their plain names


def test_skills_can_bundle_scripts(tmp_path):
    src = tmp_path / "src"
    (src / "skills" / "demo").mkdir(parents=True)
    (src / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: d\nscripts: [tool.py, viewer]\n---\nRun `scripts/tool.py`.\n")
    (src / "scripts" / "viewer").mkdir(parents=True)
    (src / "scripts" / "tool.py").write_text("print('{%not a tag for us%}')\n")
    (src / "scripts" / "viewer" / "index.html").write_text("<p>v</p>\n")
    (src / "hooks").mkdir()
    (src / "hooks" / "log_history.py").write_text("")
    files = render.build_files(render.Context(CODEX, "x-"), src)
    assert files["skills/x-demo/scripts/tool.py"] == b"print('{%not a tag for us%}')\n"  # copied, never templated
    assert "skills/x-demo/scripts/viewer/index.html" in files
    fm = files["skills/x-demo/SKILL.md"].decode().split("---")[1]
    assert "scripts" not in fm  # a source-only key
    assert render.is_executable("skills/x-demo/scripts/tool.py")
    assert not render.is_executable("skills/x-demo/scripts/viewer/index.html")


def test_missing_script_is_an_error(tmp_path):
    src = tmp_path / "src"
    (src / "skills" / "demo").mkdir(parents=True)
    (src / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\ndescription: d\nscripts: [nope.py]\n---\nx\n")
    with pytest.raises(render.TemplateError, match="script not found"):
        render.build_files(render.Context(CLAUDE), src)


def test_a_dirty_source_folder_stamps_the_same_time_on_every_build(tmp_path):
    """039: with uncommitted edits a build stamped the time to the second, so two builds a second apart differed
    and install tests failed at random. Now it is when the changed files were last written."""
    import os
    import subprocess
    import time

    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@t", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"})
    folder = tmp_path / "viewer"
    folder.mkdir()
    (folder / "app.js").write_text("one\n")
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "one")
    assert render.source_time(folder) == "2026-01-01T00:00:00Z"
    (folder / "app.js").write_text("two\n")
    os.utime(folder / "app.js", (1767268800, 1767268800))  # 2026-01-01T12:00:00Z
    first = render.source_time(folder)
    time.sleep(1.1)
    assert render.source_time(folder) == first == "2026-01-01T12:00:00Z"
