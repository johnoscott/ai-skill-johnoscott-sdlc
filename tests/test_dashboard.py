"""043 Phase 0: the dashboard templates, the data shape (sdlc.dashboard/1) and the one renderer."""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "dashboards"
spec = importlib.util.spec_from_file_location("dashboard", ROOT / "src" / "scripts" / "dashboard.py")
dash = importlib.util.module_from_spec(spec)
sys.modules["dashboard"] = dash
spec.loader.exec_module(dash)

FIRST = {"feature", "loop", "milestones", "attention", "portfolio", "ship"}


def test_the_first_six_templates_exist_and_pass_check():
    assert FIRST <= set(dash.template_names())
    for name in dash.template_names():
        assert dash.check_template(dash.load_template(name), name) == [], name


def test_check_catches_an_unknown_part_path_option_and_when():
    bad = {"template": "x", "version": 1, "title": "X", "subject": "x", "options": {"log": True},
           "sizes": {"S": ["sparkle", "/summary"], "M": ["progress", "/nowhere"],
                     "L": {"col": [["log", "/log", {"colour": "red"}], {"box": "B", "when": "nope", "col": [["head", "/subject"]]}]}}}
    problems = " | ".join(dash.check_template(bad, "x"))
    assert "unknown part 'sparkle'" in problems and "/nowhere" in problems and "colour" in problems and "'nope'" in problems


@pytest.mark.parametrize("name", sorted(FIRST))
def test_each_sample_is_valid_and_renders_a_self_contained_page(name):
    d = json.loads((FIX / f"{name}.json").read_text())
    assert dash.check_data(d, name) == []
    page = dash.render_page(dash.load_template(name), d)
    assert "@" + "LAYOUT@" not in page and "/*@DATA@*/null" not in page
    assert re.findall(r'(?:src|href)="(?:https?:)?//', page) == []  # nothing from the network
    assert dash.summary_text(d) in page  # the line that reads without the script
    assert '"sizes"' in page and d["id"] in page


def test_data_is_trimmed_under_the_limit_and_says_what_was_cut():
    d = json.loads((FIX / "loop.json").read_text())
    d["log"] = [{"at": "2026-12-01T00:00:00Z", "verb": "progressed", "text": "x" * 200} for _ in range(4000)]
    assert dash.check_data(d) and "over" in dash.check_data(d)[-1]
    t = dash.trim(d)
    assert len(json.dumps(t).encode()) <= dash.MAX_BYTES and t["trimmed"]["log"] > 0 and dash.check_data(t) == []


def test_the_gallery_has_every_template_at_every_size_in_both_themes(tmp_path):
    out = dash.gallery(FIX, tmp_path)
    assert out["ok"] and set(out["templates"]) == FIRST
    index = (tmp_path / "index.html").read_text()
    for name in FIRST:
        assert (tmp_path / f"{name}.html").is_file()
        for size in ("S", "M", "L"):
            for theme in ("light", "dark"):
                assert f'src="{name}.html?theme={theme}#{size}"' in index
    assert dash.write_if_changed(tmp_path / "index.html", index) is False  # unchanged: not rewritten


def test_a_framed_page_reports_its_contents_height_not_the_documents():
    """The gallery's frames grew without end: the page reported the document's height, which is at least the frame's,
    so each fit made it taller. It reports its content's height, only when that changes; the gallery bounds it."""
    page = dash.TEMPLATE_HTML.read_text()
    assert "documentElement.scrollHeight" not in page
    assert 'getElementById("dash").getBoundingClientRect().height' in page and "Math.abs(h - told) < 2" in page
