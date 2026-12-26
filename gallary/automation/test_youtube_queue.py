import datetime as dt
import unittest
from unittest.mock import patch
import youtube_queue as q

class QueueTests(unittest.TestCase):
    def test_delayed_morning_and_overnight(self):
        for day,hour,minute,key in [(18,11,49,"2026-12-18-male"),(18,17,48,"2026-12-18-h15"),
                                    (18,5,48,"2026-12-18-h03"),(18,1,12,"2026-12-17-female"),(18,21,0,"2026-12-18-female")]:
            now=dt.datetime(2026,12,day,hour,minute,tzinfo=q.KST)
            self.assertEqual(next(q.due(now))[0],key)
            self.assertTrue(all(dt.timedelta()<=age<q.WINDOW for _,age in q.due(now)))

    def test_early_expired_and_manual(self):
        t=dt.datetime(2026,12,18,8,53,tzinfo=q.KST)
        self.assertEqual(q.wait_before_slot(t),420)
        self.assertEqual(list(q.due(t,"male","2026-12-18")),[])
        self.assertEqual(list(q.due(t,"female","2026-12-16")),[])
        self.assertEqual(next(q.due(t,"female","2026-12-17"))[0],"2026-12-17-female")
        self.assertEqual(list(q.due(q.FIRST-dt.timedelta(seconds=1))),[])

    @patch.object(q,"attempted",return_value=False)
    @patch.object(q,"released",return_value=True)
    def test_public_skipped_and_missed_previous_recovered(self,ready,attempt):
        slots=list(q.due(dt.datetime(2026,12,18,12,tzinfo=q.KST)))
        def video(slot):
            return {"snippet":{"description":"title\nKPOP episode: "+slot},"status":{"privacyStatus":"public"}}
        self.assertEqual(q.choose(slots,[]),slots[0][0])
        self.assertEqual(q.choose(slots,[video(slots[0][0])]),slots[1][0])
        self.assertIsNone(q.choose(slots,[video(s) for s,_ in slots]))
        ready.return_value=False
        self.assertIsNone(q.choose(slots,[]))
        attempt.return_value=True
        with self.assertRaises(RuntimeError): q.choose(slots,[])

    @patch.object(q,"attempted",return_value=False)
    def test_private_and_duplicates_block_insert(self,attempt):
        slots=list(q.due(q.FIRST))
        v={"snippet":{"description":"KPOP episode: "+slots[0][0]},"status":{"privacyStatus":"private"}}
        with self.assertRaises(RuntimeError): q.choose(slots,[v])
        v["status"]["privacyStatus"]="public"
        with self.assertRaises(RuntimeError): q.choose(slots,[v,v])
        self.assertEqual(q.choose(slots,[]),slots[0][0])

    @patch.object(q.youtube,"service",return_value=(object(),None))
    @patch.object(q.youtube,"verify_channel")
    @patch.object(q.youtube,"inspect_latest")
    @patch.object(q,"attempted",return_value=False)
    @patch.object(q,"choose")
    def test_push_and_probe_never_select(self,choose,*unused):
        for event,probe in [("push","false"),("workflow_dispatch","true")]:
            with patch.dict(q.os.environ,GITHUB_EVENT_NAME=event,PROBE=probe):
                q.main()
        choose.assert_not_called()
