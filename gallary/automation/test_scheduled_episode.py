import datetime as dt,json,tempfile,unittest
from pathlib import Path
from scheduled_episode import available_pairs,member_key,seed_first_public,schedule_slot,reserve_first_female
from select_idol import connect
from zoneinfo import ZoneInfo
class ScheduledTests(unittest.TestCase):
    def test_only_member_concept_is_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.jpg";p.write_bytes(b"x")
            day=dt.date(2026,12,16)
            common={"gender":"male","birth_date":"2000-01-01","trend_date":"2026-12-16","reference":str(p),"reference_approved":True,"reference_review":"automatic_source_license_filter","source_credit":"fixture","source_license":"CC BY 4.0","source_license_url":"https://creativecommons.org/licenses/by/4.0","source_url":"https://commons.wikimedia.org/wiki/File:Fixture.jpg","rights_reference":"fixture","popularity_source":"fixture"}
            rows=[{**common,"id":"Q1","profile_source":"https://www.wikidata.org/wiki/Q1"},{**common,"id":"Q2","profile_source":"https://www.wikidata.org/wiki/Q2"}]
            out=dict((member_key(r),cs) for r,cs in available_pairs(rows,{("Q1","gender swap")}, "male",day))
            self.assertNotIn("gender swap",out["Q1"])
            self.assertIn("doctor",out["Q1"])
            self.assertIn("gender swap",out["Q2"])
    def test_seed_previous_public_and_duplicate_constraint(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);m=p/"public-samples/2026-12-16-male/manifest.json";m.parent.mkdir(parents=True);m.write_text(json.dumps({"id":"2026-12-16-male","concept":"gender swap","profile_source":"https://www.wikidata.org/wiki/Q1"}))
            with connect(p/"slots.sqlite3") as db:
                seed_first_public(db,p);seed_first_public(db,p)
                self.assertEqual(db.execute("SELECT idol_key,concept FROM slots").fetchall(),[("Q1","gender swap")])
                db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",("2026-12-17","male","Q1","doctor","{}"))
                import sqlite3
                with self.assertRaises(sqlite3.IntegrityError):db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",("2026-12-18","male","Q1","gender swap","{}"))
    def test_four_kst_slots_and_retry_limits(self):
        from episode_slots import HOURS,SETTINGS,SLOT_ID
        from youtube_queue import due,wait_before_slot
        tz=ZoneInfo("Asia/Seoul")
        self.assertEqual(HOURS,{"h03":3,"male":9,"h15":15,"female":21})
        cfg=SETTINGS["image"]
        self.assertEqual((cfg["model"],cfg["quality"]),("gpt-image-2.5-sunburst","medium"))
        self.assertEqual(len(HOURS)*cfg["count"]*cfg["maxAttemptsPerImage"],48)
        self.assertEqual(cfg["maxAttemptsPerDay"],48)
        for key,hour in HOURS.items():
            now=dt.datetime(2026,12,19,hour,0,tzinfo=tz)
            day,target=schedule_slot(key,now-dt.timedelta(minutes=22))
            self.assertEqual(target,now)
            slot=day.isoformat()+"-"+key
            self.assertTrue(SLOT_ID.fullmatch(slot))
            self.assertEqual(next(due(now))[0],slot)
            self.assertEqual(len(list(due(now))),4)
            self.assertEqual(wait_before_slot(now-dt.timedelta(minutes=7)),420)
            with self.assertRaises(RuntimeError):schedule_slot(key,now+dt.timedelta(minutes=90))
        self.assertFalse(SLOT_ID.fullmatch("2026-12-18-h05"))

    def test_schedule(self):
        tz=ZoneInfo("Asia/Seoul")
        day,target=schedule_slot("female",dt.datetime(2026,12,16,20,45,tzinfo=tz))
        self.assertEqual(target.hour,21)
        with self.assertRaises(RuntimeError):schedule_slot("male",dt.datetime(2026,12,16,20,45,tzinfo=tz))

    def test_today_preview_reservation_only_once(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)
            m={"member_id":"Q2","concept":"gender swap","id":"2026-12-16-female"}
            with connect(state/"db") as db, patch("scheduled_episode.preview_public_manifest",return_value=({},m)):
                self.assertEqual(reserve_first_female(db,state,set()),m)
                with self.assertRaises(RuntimeError):reserve_first_female(db,state,{("Q2","gender swap")})

    def test_mixed_gender_pool_for_all_time_slots(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ref.jpg";p.write_bytes(b"x")
            day=dt.date(2026,12,18)
            common={"birth_date":"2000-01-01","trend_date":day.isoformat(),"reference":str(p),"reference_approved":True,"reference_review":"automatic_source_license_filter","source_credit":"fixture","source_license":"CC BY 4.0","source_license_url":"https://creativecommons.org/licenses/by/4.0","source_url":"https://commons.wikimedia.org/wiki/File:Fixture.jpg","rights_reference":"fixture","popularity_source":"fixture"}
            rows=[{**common,"gender":"male","profile_source":"https://www.wikidata.org/wiki/Q1"},{**common,"gender":"female","profile_source":"https://www.wikidata.org/wiki/Q2"}]
            self.assertEqual(len(available_pairs(rows,set(),None,day)),2)
            self.assertEqual(len(available_pairs(rows,set(),"male",day)),1)
