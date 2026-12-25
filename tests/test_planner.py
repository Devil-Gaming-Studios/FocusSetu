from datetime import datetime
import unittest
from planner import IST, tasks_from, build_plan, parse_due

def task(name, minutes=30, due="", priority="normal"):
    return {"title":name,"minutes":minutes,"due":due,"priority":priority}

class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,25,17,tzinfo=IST)
        self.settings={"start":"18:00","end":"19:00","days":2,"chunk":25}
    def plan(self,raw):
        return build_plan(tasks_from(raw),self.settings,self.now)
    def test_earliest_deadline_first(self):
        p=self.plan([task("Later",due="2026-12-26"),task("Soon",due="2026-12-25T18:30")])
        self.assertEqual(p["blocks"][0]["title"],"Soon")
        self.assertEqual(sum(b["minutes"] for b in p["blocks"] if b["title"]=="Soon"),25)
        self.assertTrue(any(x["title"]=="Soon" and x["minutes"]==5 for x in p["risks"]))
    def test_tie_priority(self):
        p=self.plan([task("Low",priority="low"),task("High",priority="high")])
        self.assertEqual(p["blocks"][0]["title"],"High")
    def test_no_overlap_or_after_deadline(self):
        p=self.plan([task("A",120,due="2026-12-25T18:40"),task("B",60)])
        blocks=p["blocks"]
        self.assertTrue(all(a["end"]<=b["start"] for a,b in zip(blocks,blocks[1:])))
        self.assertTrue(all(b["end"]<="2026-12-25T18:40+05:30" for b in blocks if b["title"]=="A"))
        self.assertTrue(p["unscheduledMinutes"]>0)
    def test_overdue(self):
        p=self.plan([task("Past",due="2026-12-24")])
        self.assertFalse(p["blocks"])
        self.assertIn("passed",p["risks"][0]["reason"])
    def test_done(self):
        p=self.plan([{**task("Done"),"done":True}])
        self.assertEqual(p["pendingTasks"],0)
    def test_horizon(self):
        p=self.plan([task("Large",180)])
        self.assertGreater(p["unscheduledMinutes"],0)
        self.assertEqual(p["scheduledMinutes"]+p["unscheduledMinutes"],180)
    def test_input(self):
        with self.assertRaises(ValueError):tasks_from([task("Bad",-1)])
        with self.assertRaises(ValueError):tasks_from([task("Bad",due="tomorrow")])
    def test_date_only(self):
        self.assertEqual(parse_due("2026-12-25").strftime("%H:%M"),"23:59")
    def test_now_inside_window(self):
        p=build_plan(tasks_from([task("A")]),self.settings,datetime(2026,12,25,18,20,tzinfo=IST))
        self.assertTrue(p["blocks"][0]["start"].startswith("2026-12-25T18:20"))

if __name__=="__main__":unittest.main()
