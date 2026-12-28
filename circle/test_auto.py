"""Run: python3 -m unittest discover -s circle"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import auto  # noqa: E402

CFG = {"group_url": "https://groups.google.com/g/circle", "group_email": "circle@googlegroups.com",
       "size": 4, "open_at": 2, "start_apps": 4, "app_days": 5, "remind_days": [5, 9, 12]}


def wl(n, user, created="2026-12-01", labels=("circle-waitlist",)):
    return {"number": n, "title": "x", "user": user, "created_at": f"{created}T00:00:00Z", "labels": list(labels)}


def com(i, user, body, day="2026-12-02"):
    return {"id": i, "user": user, "created_at": f"{day}T10:00:00Z", "body": body}


def circle_state(status="forming", start=None, created="2026-12-01"):
    return {"id": "c001", "created": created, "status": status, "tracking_issue": 50, "start_date": start,
            "group_url": CFG["group_url"], "reminded": [], "hinted": [],
            "members": [{"github": u, "issue": n} for n, u in enumerate(["ann", "bob", "cat", "dan"], 1)]}


APPS = [com(1, "ann", "app: com.ann.a Ann"), com(2, "bob", "app: com.bob.b Bob"),
        com(3, "cat", "app: com.cat.c Cat"), com(4, "dan", "app: com.dan.d Dan")]


def types(acts):
    return [a["type"] for a in acts]


class WaitlistTests(unittest.TestCase):
    def test_welcome_once_with_position(self):
        acts = auto.plan({**CFG, "open_at": 3}, [], [wl(1, "ann"), wl(2, "bob", labels=("circle-waitlist", "welcomed"))], {},
                         date(2026, 12, 2))
        self.assertEqual(types(acts), ["comment", "label"])
        self.assertEqual(acts[0]["issue"], 1)
        self.assertIn("number **1**", acts[0]["body"])

    def test_opens_circle_early_up_to_size_and_skips_welcome_for_them(self):
        people = [wl(i, u) for i, u in enumerate(["ann", "bob", "cat", "dan", "eve"], 1)]
        acts = auto.plan(CFG, [], people, {}, date(2026, 12, 2))
        self.assertEqual(acts[0]["type"], "create_circle")
        self.assertEqual([m["user"] for m in acts[0]["members"]], ["ann", "bob", "cat", "dan"])
        self.assertEqual(acts[0]["id"], "c001")
        self.assertEqual([a["issue"] for a in acts if a["type"] == "comment"], [5])

    def test_opens_as_soon_as_open_at_people_wait(self):
        self.assertNotIn("create_circle", types(auto.plan(CFG, [], [wl(1, "ann")], {}, date(2026, 12, 2))))
        acts = auto.plan(CFG, [], [wl(1, "ann"), wl(2, "bob")], {}, date(2026, 12, 2))
        self.assertEqual(len(acts[0]["members"]), 2)

    def test_new_signups_join_the_open_circle(self):
        c = circle_state()
        c["members"] = c["members"][:2]  # ann, bob
        acts = auto.plan(CFG, [c], [wl(7, "eve")], {50: APPS[:1]}, date(2026, 12, 3))
        self.assertEqual(types(acts)[:2], ["add_members", "comment"])
        self.assertEqual([m["github"] for m in c["members"]], ["ann", "bob", "eve"])
        self.assertEqual(c["members"][-1]["joined"], "2026-12-03")
        self.assertIn("@eve", acts[1]["body"])
        self.assertIn("3 of 4 members, 1 of 4 apps", acts[1]["body"])
        self.assertNotIn("create_circle", types(acts))

    def test_full_open_circle_sends_newcomers_to_a_new_one(self):
        acts = auto.plan(CFG, [circle_state()], [wl(7, "eve"), wl(8, "fay")], {50: []}, date(2026, 12, 2))
        self.assertIn("create_circle", types(acts))
        self.assertEqual(next(a for a in acts if a["type"] == "create_circle")["id"], "c002")

    def test_no_circle_without_group(self):
        people = [wl(i, u) for i, u in enumerate(["ann", "bob", "cat", "dan"], 1)]
        acts = auto.plan({**CFG, "group_url": ""}, [], people, {}, date(2026, 12, 2))
        self.assertNotIn("create_circle", types(acts))

    def test_flakes_and_current_members_are_not_picked(self):
        people = [wl(1, "ann", labels=("circle-waitlist", "circle-flake", "welcomed")),
                  wl(2, "bob", labels=("circle-waitlist", "welcomed"))]
        acts = auto.plan(CFG, [circle_state()], people, {50: []}, date(2026, 12, 2))
        self.assertEqual(acts, [])


class LifecycleTests(unittest.TestCase):
    def test_starts_when_all_apps_posted(self):
        c = circle_state()
        acts = auto.plan(CFG, [c], [], {50: APPS}, date(2026, 12, 2))
        self.assertEqual(c["status"], "running")
        self.assertEqual(c["start_date"], "2026-12-02")
        self.assertIn("Day 1 of 14", acts[0]["body"])

    def test_does_not_start_below_start_apps(self):
        c = circle_state()
        auto.plan(CFG, [c], [], {50: APPS[:3]}, date(2026, 12, 2))
        self.assertEqual(c["status"], "forming")

    def test_reminds_missing_apps_once_and_keeps_the_place_while_nobody_waits(self):
        c = circle_state()
        acts = auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 3))
        self.assertIn("@cat @dan", acts[0]["body"])
        self.assertEqual(auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 4)), [])
        acts = auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 20))  # long past app_days
        self.assertNotIn("drop_member", types(acts))
        self.assertEqual(len(c["members"]), 4)

    def test_frees_only_as_many_places_as_people_wait_oldest_first(self):
        c = circle_state()  # full: size 4
        for m, d in zip(c["members"], ["2026-12-01", "2026-12-01", "2026-12-02", "2026-12-01"]):
            m["joined"] = d
        acts = auto.plan(CFG, [c], [wl(9, "eve")], {50: APPS[:2]}, date(2026, 12, 8))
        self.assertEqual([a["user"] for a in acts if a["type"] == "drop_member"], ["dan"])
        self.assertIn("went to someone who is waiting", next(a for a in acts if a["type"] == "drop_member")["body"])
        self.assertEqual([m["github"] for m in c["members"]], ["ann", "bob", "cat", "eve"])  # in the same run
        self.assertEqual(c["status"], "forming")

    def test_closes_a_circle_that_ends_up_empty(self):
        c = circle_state()
        c["last_call"] = {u: "2026-12-06" for u in ["ann", "bob", "cat", "dan"]}
        acts = auto.plan({**CFG, "last_call": True}, [c], [], {50: []}, date(2026, 12, 8))
        self.assertEqual(c["members"], [])
        self.assertEqual(c["status"], "done")
        self.assertEqual(types(acts)[-2:], ["comment", "close"])
        self.assertEqual(acts[-1]["issue"], 50)

    def test_invites_others_every_4_days_until_the_start(self):
        c = circle_state()
        c["members"] = c["members"][:2]
        acts = auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 5))
        share = [a for a in acts if "to go" in a.get("body", "")]
        self.assertEqual(len(share), 1)
        self.assertIn("t.me/ClosedTestingCircleBot", share[0]["body"])
        self.assertIn("2 more apps", share[0]["body"])
        self.assertEqual(auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 6)), [])
        self.assertTrue(any("to go" in a.get("body", "") for a in auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 9))))

    def test_joined_message_asks_to_post_and_invite(self):
        c = circle_state()
        c["members"] = c["members"][:2]
        acts = auto.plan(CFG, [c], [wl(9, "eve")], {50: []}, date(2026, 12, 2))
        body = next(a["body"] for a in acts if a["type"] == "comment" and "New in the circle" in a["body"])
        self.assertIn("4 more apps to go", body)
        self.assertIn("Post yours first", body)
        self.assertIn("1 seat left", body)

    def test_feedback_reminder_on_day_5_only_once(self):
        c = circle_state("running", "2026-12-01")
        acts = auto.plan(CFG, [c], [], {50: APPS}, date(2026, 12, 5))
        self.assertEqual(len(acts), 1)
        self.assertIn("Day 5", acts[0]["body"])
        self.assertEqual(auto.plan(CFG, [c], [], {50: APPS}, date(2026, 12, 6)), [])

    def test_finishes_after_14_days(self):
        c = circle_state("running", "2026-12-01")
        c["reminded"] = [5, 9, 12]
        fb = [com(10 + i, u, f"feedback com.ann.a: issue {i}") for i, u in enumerate(["bob", "bob", "cat", "cat", "dan", "dan"])]
        acts = auto.plan(CFG, [c], [], {50: APPS + fb}, date(2026, 12, 15))
        self.assertEqual(c["status"], "done")
        summary = acts[0]["body"]
        self.assertIn("finished 14 days", summary)
        self.assertIn("circles/c001-feedback/com.ann.a.json", summary)
        labels = {a["issue"]: a["add"][0] for a in acts if a["type"] == "label"}
        self.assertEqual(labels[1], "circle-flake")  # ann gave no feedback at all
        self.assertEqual(types(acts).count("close"), 5)

    def test_hint_for_broken_command_only_once(self):
        c = circle_state("running", "2026-12-01")
        c["reminded"] = [5, 9, 12]
        cm = APPS + [com(20, "bob", "feedback ann: crashes"), com(21, "bob", "App looks great, thanks!")]
        acts = auto.plan(CFG, [c], [], {50: cm}, date(2026, 12, 3))
        self.assertEqual(len(acts), 1)
        self.assertTrue(acts[0]["body"].startswith("@bob"))
        self.assertEqual(auto.plan(CFG, [c], [], {50: cm}, date(2026, 12, 3)), [])

    def test_outsider_gets_waitlist_link(self):
        c = circle_state("running", "2026-12-01")
        c["reminded"] = [5, 9, 12]
        acts = auto.plan(CFG, [c], [], {50: APPS + [com(30, "zed", "app: com.zed.z Zed")]}, date(2026, 12, 3))
        self.assertIn("circle.html", acts[0]["body"])


class TelegramTests(unittest.TestCase):
    def test_marker_trusted_only_from_bridge(self):
        body = "app: com.x.y X\n<!-- tg:tg_ab12 -->"
        self.assertEqual(auto.C.resolve_user("walkmn", body), "tg_ab12")
        self.assertEqual(auto.C.resolve_user("mallory", body), "mallory")
        self.assertEqual(auto.C.resolve_user("walkmn", "app: com.x.y X"), "walkmn")

    def test_mentions_have_no_at_for_telegram(self):
        self.assertEqual(auto.C.mention("ann"), "@ann")
        self.assertEqual(auto.C.mention("tg_ab12"), "tg_ab12")

    def test_recipients(self):
        c = circle_state()
        c["members"][1]["github"] = "tg_b0b"
        c["members"][2]["github"] = "tg_ca7"
        wl_ = [wl(9, "tg_new"), wl(8, "eve")]
        self.assertEqual(auto.tg_recipients(50, "Day 1 starts", [c], wl_), ["tg_b0b", "tg_ca7"])
        self.assertEqual(auto.tg_recipients(50, "- tg_ca7: 2 app(s)", [c], wl_), ["tg_ca7"])
        self.assertEqual(auto.tg_recipients(9, "welcome", [c], wl_), ["tg_new"])
        self.assertEqual(auto.tg_recipients(2, "your circle is ready", [c], wl_), ["tg_b0b"])
        self.assertEqual(auto.tg_recipients(8, "welcome", [c], wl_), [])

    def test_telegram_member_takes_part_and_is_named_without_at(self):
        c = circle_state("running", "2026-12-01")
        c["members"][1]["github"] = "tg_b0b"
        cm = [com(1, "ann", "app: com.ann.a Ann"), com(2, "tg_b0b", "app: com.bob.b Bob")]
        acts = auto.plan(CFG, [c], [], {50: cm}, date(2026, 12, 5))
        self.assertIn("- tg_b0b:", acts[0]["body"])
        self.assertNotIn("@tg_b0b", acts[0]["body"])


class CheckinTests(unittest.TestCase):
    CFG2 = {**CFG, "checkin_days": [3, 7, 11]}

    def test_asks_once_per_checkin_day_with_buttons(self):
        c = circle_state("running", start="2026-12-02")
        c["reminded"] = [5, 9, 12]
        acts = auto.plan(self.CFG2, [c], [], {50: APPS}, date(2026, 12, 4))  # day 3
        ci = [a for a in acts if a.get("buttons") == "checkin"]
        self.assertEqual(len(ci), 1)
        self.assertIn("Day 3 of 14 check-in", ci[0]["body"])
        self.assertIn("installed: yes", ci[0]["body"])
        self.assertEqual(auto.plan(self.CFG2, [c], [], {50: APPS}, date(2026, 12, 4)), [])

    def test_missed_runs_do_not_send_a_burst(self):
        c = circle_state("running", start="2026-12-02")
        c["reminded"] = [5, 9, 12]
        acts = auto.plan(self.CFG2, [c], [], {50: APPS}, date(2026, 12, 9))  # day 8: 3 and 7 both due
        self.assertEqual(sum(1 for a in acts if a.get("buttons")), 1)
        self.assertIn("ci3", c["reminded"]); self.assertIn("ci7", c["reminded"])

    def test_progress_saved_for_the_bot(self):
        c = circle_state("running", start="2026-12-02")
        c["reminded"] = [5, 9, 12, "ci3", "ci7", "ci11"]
        cm = APPS + [com(9, "bob", "installed: yes", "2026-12-04"), com(10, "cat", "installed: no", "2026-12-05")]
        auto.plan(self.CFG2, [c], [], {50: cm}, date(2026, 12, 6))
        self.assertEqual(c["progress"]["bob"]["installed"], {"date": "2026-12-04", "ok": True})
        self.assertFalse(c["progress"]["cat"]["installed"]["ok"])
        self.assertIsNone(c["progress"]["ann"]["installed"])
        self.assertEqual(c["progress"]["ann"]["short"], ["com.bob.b", "com.cat.c", "com.dan.d"])
        page = auto.C.render_page(c, auto.C.parse_comments(cm, {"ann", "bob", "cat", "dan"}), date(2026, 12, 6))
        self.assertIn("✓ day 3", page)
        self.assertIn("✗ removed · day 4", page)


class SignupPackageTests(unittest.TestCase):
    def test_package_read_from_the_form(self):
        body = "### Your app\r\n\r\nHabit Hero\r\n\r\n### Package name\r\n\r\ncom.a.b\r\n\r\n### Fair play"
        self.assertEqual(auto.C.app_package(body), "com.a.b")
        self.assertEqual(auto.C.app_package("### Package name\n\nnot a package\n"), "")
        self.assertEqual(auto.C.app_package("### Your app\n\ncom.a.b"), "")

    def test_app_counts_from_the_signup_and_is_announced_once(self):
        c = circle_state()
        c["members"], c["apps"] = c["members"][:2], {}
        eve = {**wl(9, "eve"), "label": "Eve App", "package": "com.eve.e"}
        acts = auto.plan(CFG, [c], [eve], {50: []}, date(2026, 12, 2))
        news = [a["body"] for a in acts if "com.eve.e" in a.get("body", "")]
        self.assertEqual(len(news), 1)
        self.assertIn("1 of 4 apps posted", news[0])
        self.assertIn("apps/testing/com.eve.e", news[0])
        self.assertEqual(c["apps"], {"com.eve.e": {"owner": "eve", "name": "Eve App"}})
        self.assertFalse(any("com.eve.e" in a.get("body", "") for a in auto.plan(CFG, [c], [], {50: []}, date(2026, 12, 2))))

    def test_comment_replaces_the_signup_package(self):
        c = circle_state()
        c["members"][0]["package"] = "com.wrong.x"
        self.assertEqual(list(auto.C.parse_circle(c, APPS[:1])["apps"]), ["com.ann.a"])


class InactiveTests(unittest.TestCase):
    ON = {**CFG, "last_call": True, "last_call_days": 2}

    def test_off_by_default_nobody_is_asked_or_dropped(self):
        c = circle_state()
        acts = auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 20))
        self.assertFalse(any(a.get("buttons") == "lastcall" for a in acts))
        self.assertNotIn("drop_member", types(acts))

    def test_asks_once_then_frees_the_place_after_two_days(self):
        c = circle_state()
        ask = [a for a in auto.plan(self.ON, [c], [], {50: APPS[:2]}, date(2026, 12, 10)) if a.get("buttons") == "lastcall"]
        self.assertEqual(len(ask), 1)
        self.assertIn("@cat @dan", ask[0]["body"])
        self.assertNotIn("@ann", ask[0]["body"])
        acts = auto.plan(self.ON, [c], [], {50: APPS[:2]}, date(2026, 12, 11))
        self.assertFalse(any(a.get("buttons") == "lastcall" or a["type"] == "drop_member" for a in acts))
        acts = auto.plan(self.ON, [c], [], {50: APPS[:3]}, date(2026, 12, 12))  # cat answered with an app
        self.assertEqual([a["user"] for a in acts if a["type"] == "drop_member"], ["dan"])
        self.assertEqual(c["last_call"], {})

    def test_leave_frees_the_place_once_and_never_an_app_owner(self):
        c = circle_state()
        cm = APPS[:3] + [com(8, "ann", "leave"), com(9, "dan", "leave\n\n<!-- x -->")]
        acts = auto.plan(CFG, [c], [], {50: cm}, date(2026, 12, 2))
        self.assertEqual([a["user"] for a in acts if a["type"] == "drop_member"], ["dan"])
        self.assertIn("you left circle c001", acts[0]["body"])
        auto.plan(CFG, [c], [wl(12, "dan")], {50: cm}, date(2026, 12, 3))  # back again: the old line is history
        self.assertIn("dan", [m["github"] for m in c["members"]])
        self.assertNotIn("drop_member", types(auto.plan(CFG, [c], [], {50: cm}, date(2026, 12, 3))))


class TransparencyTests(unittest.TestCase):
    def test_app_label_from_join_issue(self):
        self.assertEqual(auto.C.app_label("### Your app\n\nHabit Hero — habit tracker with streaks\n\n### Fair play"), "Habit Hero")
        self.assertEqual(auto.C.app_label("### Your app\n\nLeqaa pet finder\n\n### Fair play"), "Leqaa pet finder")
        self.assertEqual(auto.C.app_label("no form"), "")

    def test_new_app_is_announced_once_to_everyone(self):
        c = circle_state()
        c["apps"] = {}
        acts = auto.plan(CFG, [c], [], {50: APPS[:1]}, date(2026, 12, 2))
        news = [a for a in acts if "is in" in a.get("body", "")]
        self.assertEqual(len(news), 1)
        self.assertIn("**Ann** is in", news[0]["body"])
        self.assertIn("1 of 4", news[0]["body"])
        self.assertIn("3 members to post their app", news[0]["body"])
        self.assertNotIn("ann", news[0]["body"].replace("com.ann.a", ""))  # names no member, so all get it
        self.assertFalse(any("is in" in a.get("body", "") for a in auto.plan(CFG, [c], [], {50: APPS[:1]}, date(2026, 12, 2))))

    def test_no_news_burst_on_the_first_run(self):
        c = circle_state()  # no "apps" key yet
        self.assertFalse(any("is in" in a.get("body", "") for a in auto.plan(CFG, [c], [], {50: APPS[:2]}, date(2026, 12, 2))))

    def test_labels_backfilled_and_used_when_someone_joins(self):
        c = circle_state()
        c["members"] = c["members"][:2]
        people = [wl(1, "ann", labels=("circle-waitlist", "cohort-c001")), wl(9, "eve")]
        people[0]["label"], people[1]["label"] = "Agro Map", "Habit Hero"
        acts = auto.plan(CFG, [c], people, {50: []}, date(2026, 12, 2))
        self.assertEqual(c["members"][0]["label"], "Agro Map")
        self.assertEqual(c["members"][-1]["label"], "Habit Hero")
        self.assertIn("New in the circle: **Habit Hero**", next(a["body"] for a in acts if "New in the circle" in a.get("body", "")))

    def test_chat_link_announced_once(self):
        c = circle_state()
        c["chat"] = "https://t.me/+abc"
        acts = auto.plan(CFG, [c], [], {50: APPS[:1]}, date(2026, 12, 2))
        self.assertEqual(sum("t.me/+abc" in a.get("body", "") for a in acts), 1)
        self.assertFalse(any("t.me/+abc" in a.get("body", "") for a in auto.plan(CFG, [c], [], {50: APPS[:1]}, date(2026, 12, 2))))

    def test_page_lists_members_by_app_before_the_start(self):
        c = circle_state()
        c["members"][1]["label"] = "Bob's Map"
        parsed = auto.C.parse_comments(APPS[:1], {"ann", "bob", "cat", "dan"})
        page = auto.C.render_page(c, parsed, date(2026, 12, 2))
        self.assertIn("✅</td><td>Ann", page)
        self.assertIn("⏳</td><td>Bob&#x27;s Map", page)


if __name__ == "__main__":
    unittest.main()
