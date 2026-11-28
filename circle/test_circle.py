"""Run: python3 -m unittest discover -s circle"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import circle  # noqa: E402

MEMBERS = {"ann", "bob", "cat"}


def c(user, body, day="2026-12-01"):
    return {"user": user, "created_at": f"{day}T10:00:00Z", "body": body}


COMMENTS = [
    c("ann", "app: com.ann.habits Habit Hero"),
    c("bob", "Hi!\napp: com.bob.notes Quick Notes"),
    c("cat", "app: com.cat.game Space Cat"),
    c("bob", "feedback com.ann.habits: streak resets at midnight UTC", "2026-12-02"),
    c("bob", "feedback com.ann.habits: dark mode text unreadable", "2026-12-03"),
    c("cat", "feedback com.ann.habits: crash on rotate", "2026-12-02"),
    c("ann", "feedback com.ann.habits: self feedback ignored", "2026-12-02"),
    c("ann", "fixed com.ann.habits: streak uses local time (v1.0.2)", "2026-12-04"),
    c("bob", "fixed com.ann.habits: not the owner", "2026-12-04"),
    c("eve", "app: com.ann.habits Stolen", "2026-12-04"),
    c("bob", "app: com.ann.habits Hijack", "2026-12-04"),
    c("ann", "feedback com.unknown.app: nobody owns this"),
]


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.p = circle.parse_comments(COMMENTS, MEMBERS)

    def test_apps_belong_to_first_poster_and_ignore_outsiders(self):
        self.assertEqual(set(self.p["apps"]), {"com.ann.habits", "com.bob.notes", "com.cat.game"})
        self.assertEqual(self.p["apps"]["com.ann.habits"], {"owner": "ann", "name": "Habit Hero"})

    def test_feedback_skips_self_and_unknown_apps(self):
        users = [(f["user"], f["package"]) for f in self.p["feedback"]]
        self.assertEqual(users, [("bob", "com.ann.habits"), ("cat", "com.ann.habits"), ("bob", "com.ann.habits")])

    def test_only_owner_can_post_fixes(self):
        self.assertEqual([f["user"] for f in self.p["fixes"]], ["ann"])

    def test_engagement_and_laggards(self):
        table = circle.engagement(self.p, sorted(MEMBERS))
        self.assertEqual(table["bob"], {"com.ann.habits": 2, "com.cat.game": 0})
        self.assertNotIn("com.ann.habits", table["ann"])
        self.assertEqual(circle.laggards(table), {"ann": 2, "bob": 1, "cat": 2})

    def test_feedback_export_links_later_fix(self):
        out = circle.feedback_export("com.ann.habits", self.p, "c001")
        self.assertEqual(out["kind"], "circle-feedback")
        self.assertEqual(len(out["log"]), 3)
        self.assertTrue(all(e["fix"] == "streak uses local time (v1.0.2)" for e in out["log"]))

    def test_page_renders_without_start(self):
        cohort = {"id": "c001", "tracking_issue": 7, "group_url": "https://groups.google.com/g/x",
                  "start_date": None, "members": [{"github": m} for m in sorted(MEMBERS)]}
        html = circle.render_page(cohort, self.p, date(2026, 12, 5))
        self.assertIn("play.google.com/apps/testing/com.cat.game", html)
        self.assertIn("noindex", html)
        self.assertIn("Open for new members · 3 of 13 apps", html)

    def test_day_counter_caps_at_14(self):
        self.assertEqual(circle.day_of({"start_date": "2026-12-01"}, date(2026, 12, 1)), 1)
        self.assertEqual(circle.day_of({"start_date": "2026-12-01"}, date(2027, 1, 1)), 14)


class WaitlistTests(unittest.TestCase):
    def test_pick_oldest_not_in_cohort(self):
        issues = [
            {"number": 3, "created_at": "2026-12-03", "labels": ["circle-waitlist"]},
            {"number": 1, "created_at": "2026-12-01", "labels": ["circle-waitlist", "cohort-c001"]},
            {"number": 2, "created_at": "2026-12-02", "labels": ["circle-waitlist"]},
        ]
        self.assertEqual([i["number"] for i in circle.pick_waitlist(issues, 5)], [2, 3])


if __name__ == "__main__":
    unittest.main()
