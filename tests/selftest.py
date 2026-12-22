"""selftest: the entries, the planner, and the refusals that make the lane honest."""
import json
import pathlib
import re
import unittest

from eclectics import cli, entries as E
from eclectics.plan import PlanError, card, plan, table


class TestEntries(unittest.TestCase):
    def test_every_entry_states_both_modes_with_a_status(self):
        for name in E.names():
            entry = E.get(name)
            for mode in E.MODES:
                self.assertIn(mode, entry, name)
                self.assertIn(entry[mode]["status"], E.STATUSES, f"{name}.{mode}")

    def test_a_refused_or_limited_mode_says_why(self):
        for name in E.names():
            for mode in E.MODES:
                spec = E.get(name)[mode]
                if spec["status"] in ("refused", "not-applicable"):
                    self.assertTrue(spec.get("why"), f"{name}.{mode} refuses without a reason")

    def test_every_refusal_is_a_sentence_a_caller_can_act_on(self):
        self.assertGreaterEqual(len(E.REFUSED), 10)
        for key, why in E.REFUSED.items():
            self.assertGreater(len(why), 50, key)

    def test_no_entry_claims_a_verb_set_it_does_not_declare(self):
        for name in E.names():
            for mode in E.MODES:
                for vs in E.get(name)[mode].get("verbsets", []):
                    self.assertIn(vs, E.VERBSETS, f"{name}.{mode}")


class TestPlan(unittest.TestCase):
    def test_the_watch_is_refused_in_both_modes(self):
        for mode in E.MODES:
            got = plan("apple-watch", mode)
            self.assertFalse(got["ok"], mode)
            self.assertTrue(got["refusals"][0])

    def test_a_chromebook_native_grants_both_verb_sets(self):
        got = plan("chromebook", "native")
        self.assertTrue(got["ok"])
        for verb in ("run", "tap_text", "screen"):
            self.assertIn(verb, got["granted"])

    def test_a_chromebook_virtualised_is_refused_and_points_at_its_partial(self):
        got = plan("chromebook", "virtualised")
        self.assertFalse(got["ok"])
        self.assertIn("kernel modules", got["refusals"][0])
        self.assertIn("chromiumos", got["partial"])
        self.assertEqual(got["partial"]["chromiumos"]["status"], "planned")

    def test_a_chromebook_virtualised_refuses_android_in_words(self):
        got = plan("chromebook", "virtualised")
        self.assertIn("android-app testing", " ".join(got["refusals"]))

    def test_the_ds_seeds_a_sav_not_a_savestate(self):
        got = plan("nintendo-ds", "virtualised")
        self.assertEqual(got["seed_format"], ".sav")
        self.assertIn("savestates do not include", " ".join(got["warnings"]))

    def test_the_ds_names_its_missing_driver(self):
        got = plan("nintendo-ds", "virtualised")
        self.assertIn("no upstream headless cli", " ".join(got["warnings"]))
        self.assertIn("planned, not built", " ".join(got["warnings"]))

    def test_the_switch_needs_your_own_keys_and_is_not_ok_without_them(self):
        got = plan("nintendo-switch", "virtualised")
        self.assertFalse(got["ok"])
        self.assertEqual(got["gate"], "own-keys-required")
        self.assertIn("physically own", got["refusals"][0],
                      "the gate is the reason the plan fails, so it leads the refusals")

    def test_both_switch_engines_are_named_with_their_lineage(self):
        engines = E.get("nintendo-switch")["virtualised"]["engines"]
        self.assertEqual(engines["eden"]["lineage"], "yuzu fork")
        self.assertEqual(engines["ryubing"]["lineage"], "ryujinx fork")
        self.assertIn("linux", engines["ryubing"]["platforms"])

    def test_a_time_dependent_entry_gets_the_clock_warning(self):
        got = plan("nintendo-ds", "virtualised")
        self.assertIn("clock story", " ".join(got["warnings"]))
        plain = plan("chromebook", "native")
        self.assertNotIn("clock story", " ".join(plain["warnings"]))

    def test_asking_for_a_verb_the_mode_does_not_grant_fails_and_names_it(self):
        got = plan("ipod-classic", "native", wants=["tap_text"])
        self.assertFalse(got["ok"])
        self.assertIn("tap_text", " ".join(got["refusals"]))

    def test_asking_for_a_granted_verb_succeeds(self):
        got = plan("chromebook", "native", wants=["tap_text"])
        self.assertTrue(got["ok"])

    def test_an_unknown_entry_refuses_with_the_list(self):
        with self.assertRaises(KeyError) as exc:
            plan("steam-deck", "native")
        self.assertIn("chromebook", str(exc.exception))

    def test_an_unknown_mode_is_a_plan_error(self):
        with self.assertRaises(PlanError):
            plan("chromebook", "teleported")

    def test_the_card_is_json_and_covers_every_entry(self):
        got = json.loads(json.dumps(card()))
        self.assertEqual(sorted(got["entries"]), E.names())
        self.assertIn("borrow a word", got["rule"])

    def test_the_table_matches_the_data(self):
        for row in table():
            entry = E.get(row["entry"])
            self.assertEqual(row["native"], entry["native"]["status"])
            self.assertEqual(row["virtualised"], entry["virtualised"]["status"])


class TestCli(unittest.TestCase):
    def test_bare_is_the_card(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main([]), 0)
        self.assertIn("entries", json.loads(buf.getvalue()))

    def test_a_refusal_exits_one(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["plan", "apple-watch"]), 1)

    def test_an_unknown_entry_exits_two(self):
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["plan", "steam-deck"]), 2)
        self.assertIn("refused", err.getvalue())


class TestReadmeAgrees(unittest.TestCase):
    def test_every_entry_appears_in_the_readme_table(self):
        text = (pathlib.Path(__file__).resolve().parents[1] / "eclectics-readme.md").read_text()
        text = re.sub(r"\s+", " ", text.lower())
        for name in E.names():
            if name == "consoles":
                continue          # the general case is prose, not a table row of its own
            self.assertIn(name.replace("-", " "), text, name)

    def test_the_readme_keeps_the_rule_it_is_built_on(self):
        text = re.sub(r"\s+", " ",
                      (pathlib.Path(__file__).resolve().parents[1] /
                       "eclectics-readme.md").read_text().lower())
        for needle in ("native first", "refusal is a legitimate status", "accuracy, not a frame rate"):
            self.assertIn(needle, text, needle)


if __name__ == "__main__":
    unittest.main(verbosity=1)
