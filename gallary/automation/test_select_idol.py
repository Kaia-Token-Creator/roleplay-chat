import json
import datetime as dt
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from select_idol import plan, now_date, selection_weight, trend_is_fresh
from refresh_trends import overlay

class RosterTests(unittest.TestCase):
    def test_idempotent_gender_slots_and_rights(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"ref.jpg").write_bytes(b"test")
            common={"group_name":"Sample group","birth_date":"2000-01-01","reference":"ref.jpg","rights_reference":"synthetic fixture, not production","profile_source":"https://example.invalid/profile","features":["Test fixture"],"reference_approved":True,"distribution_approved":True,"verified_date":now_date().isoformat(),"trend_date":now_date().isoformat(),"group_rank":1,"popularity_source":"test fixture","active":True}
            rows=[{**common,"id":"test-m","idol":"Test M","gender":"male"},{**common,"id":"test-f","idol":"Test F","gender":"female"},{**common,"id":"blocked","idol":"Blocked","gender":"male","distribution_approved":False}]
            roster=p/"roster.json";roster.write_text(json.dumps(rows));db=p/"slots.sqlite"
            with patch('profile_facts.research',side_effect=lambda row:{**row,'features':['Fixture audition story','Fixture solo debut']}):
                m=plan(roster,db,"male");self.assertEqual(m["idol"],"Test M")
                self.assertEqual(m,plan(roster,db,"male"))
                self.assertEqual(plan(roster,db,"female")["idol"],"Test F")
    def test_trend_and_permission_overlay(self):
        self.assertGreater(selection_weight({"group_rank":3,"group_growth_7d":2}),selection_weight({"group_rank":3,"group_growth_7d":0}))
        row={"id":"Q1","group_id":"Q2","birth_date":"2000-01-01","gender":"male","active":True,"reference_approved":True,"distribution_approved":True,"reference":"ref.jpg","rights_reference":"test"}
        c={**row,"group_rank":2,"group_views_30d":100,"group_views_7d":50,"group_views_previous_7d":25,"group_growth_7d":1,"popularity_source":"fixture","trend_date":now_date().isoformat()}
        self.assertEqual(overlay([row],[c],now_date())[0]["group_rank"],2)
        self.assertEqual(overlay([{**row,"distribution_approved":False}],[c],now_date()),[])
        self.assertEqual(overlay([row],[{**c,"group_id":"Q3"}],now_date()),[])
    def test_weekly_cache_window(self):
        day=dt.date(2026,12,20)
        self.assertTrue(trend_is_fresh({"trend_date":"2026-12-13"},day))
        self.assertFalse(trend_is_fresh({"trend_date":"2026-12-12"},day))
        self.assertFalse(trend_is_fresh({"trend_date":"2026-12-21"},day))
        self.assertFalse(trend_is_fresh({},day))
    def test_no_approved_roster(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);r=p/"roster.json";r.write_text("[]")
            with self.assertRaisesRegex(RuntimeError,"No eligible"):
                plan(r,p/"db","male")

if __name__=="__main__":unittest.main()
