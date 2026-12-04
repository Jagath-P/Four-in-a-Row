"""#21: the client and the template have to agree on element ids.

A typo in `$("rp-nxt")` is silent - the handler simply never fires, and it
fails in front of the room rather than in CI. These tests are cheap and catch
exactly that.
"""
import pathlib
import re

JS = pathlib.Path("v2/web/static/js/app.js").read_text()
HTML = pathlib.Path("v2/web/templates/index.html").read_text()
CSS = pathlib.Path("v2/web/static/css/app.css").read_text()

#: ids the client builds at runtime, with the player number substituted in
TEMPLATED = re.compile(r"^(panel|score|turns|agent|tray-pieces|v)-")


def _html_ids() -> set[str]:
    return set(re.findall(r'\bid="([^"]+)"', HTML))


def _js_ids() -> set[str]:
    """Every literal id the client looks up, template literals excluded."""
    return set(re.findall(r'\$\("([a-z0-9-]+)"\)', JS))


def test_every_id_the_client_looks_up_exists_in_the_template():
    missing = {i for i in _js_ids() if not TEMPLATED.match(i)} - _html_ids()
    assert not missing, f"app.js looks up ids the template does not define: {missing}"


def test_the_templated_ids_exist_for_both_players():
    for stem in ("panel", "score", "turns", "agent", "tray-pieces"):
        for p in (1, 2):
            assert f'id="{stem}-{p}"' in HTML, f"{stem}-{p}"


def test_slider_readouts_exist_for_every_numeric_option():
    """validateForm() writes `v-<name>` for each of these, so all five must be
    in the template or the new-game screen throws on first input."""
    for name in ("N", "K", "P", "S", "M"):
        assert f'id="v-{name}"' in HTML, f"v-{name}"
        assert f'id="f-{name}"' in HTML or f'name="{name}"' in HTML, name


def test_every_rules_option_is_settable():
    """#21: every option in the RULES.md table, settable from the screen."""
    for field in ("N", "K", "P", "S", "M", "opening", "move_type",
                  "drop_rule", "phase2_first"):
        assert f'name="{field}"' in HTML, f"{field} is not in the new-game form"


def test_replay_controls_are_all_present():
    for ctl in ("rp-first", "rp-prev", "rp-play", "rp-next", "rp-last",
                "rp-scrub", "rp-count", "rp-exit"):
        assert f'id="{ctl}"' in HTML, ctl


def test_results_screen_has_every_field_the_issue_asks_for():
    # winner, final scores, game length, move list, score timeline, download
    for part in ("r-title", "r-sub", "r-score-1", "r-score-2", "r-plies",
                 "r-timeline", "r-moves", "r-download", "r-replay", "r-new"):
        assert f'id="{part}"' in HTML, part


def test_no_game_rule_leaked_into_the_client():
    """The convention that keeps the engine and the UI from disagreeing."""
    for banned in ("K - 1", "findRuns", "function legalMoves",
                   "would_complete", "clearRuns"):
        assert banned not in JS, f"{banned!r} suggests a rule leaked into the client"


def test_new_css_classes_the_client_sets_are_styled():
    """A class the JS adds but the CSS never styles renders as nothing."""
    for cls in ("replay-bar", "preview", "timeline", "movelist", "pip",
                "track", "mv", "rp-count", "result-stats"):
        assert f".{cls}" in CSS, f".{cls} is unstyled"
