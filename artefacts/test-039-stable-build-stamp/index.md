# Test: a stable build stamp (039)

**The flake:** with uncommitted edits under the viewer folder, every build stamped the viewer's `.built.json` with
the time to the second. An install and the doctor's check (or two installs) a second apart then differed, and two
tests failed at random: `test_doctor.py::test_fresh_install_matches_src` and
`test_antigravity.py::test_install_enables_it_and_uninstall_takes_back_only_ours` (seen three times during 033).

**The fix:** with uncommitted changes the stamp is when the changed files were last written (or the last commit, if
later), so the same edits always stamp the same time.

## Results

| Run | Before | After | |
|---|---|---|---|
| New test: a dirty folder, two builds 1.1 s apart | (would differ) | the same stamp, the file's write time | pass |
| `test_doctor.py` + `test_antigravity.py` with an edit under the viewer, 4 runs | failed about 1 run in 3 | 4 of 4 pass (31 each) | pass |
| The full suite with an edit under the viewer | 1–2 random failures | 333 passed | pass |
| ruff | | clean | pass |
