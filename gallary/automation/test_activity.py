import datetime as dt
import unittest
from unittest.mock import patch
from activity import is_member, popular, last_release, score, draw

class CurrentTests(unittest.TestCase):
    def test_filter(self):
        self.assertFalse(popular({"group_views_7d":354}))
        self.assertTrue(popular({"group_views_7d":2000}))
        self.assertTrue(popular({"overseas_chart_scores":{"jp":0.4}}))
        row=dict(idol="Name",group_id="Q1",profile_article="https://en.wikipedia.org/wiki/Name")
        self.assertTrue(is_member(row,{},{"name"}))
        self.assertFalse(is_member(row,{},{"other"}))
        former={"claims":{"P463":[{"mainsnak":{"datavalue":{"value":{"id":"Q1"}}},"qualifiers":{"P582":[{}]}}]}}
        self.assertFalse(is_member(row,former,{"name"}))

    def test_recent_release(self):
        day=dt.date(2026,12,20)
        entity={"claims":{"P2850":[{"mainsnak":{"datavalue":{"value":"123"}}}]}}
        for age in (-1,0,180,181):
            date=str(day-dt.timedelta(days=age))
            with patch("activity.request_json",return_value={"results":[{"artistName":"Team"},{"artistId":123,"releaseDate":date}]}):
                self.assertEqual(last_release("Team",entity,day),date if 0<=age<=180 else None)

    def test_weights(self):
        r=dict(group_views_7d=2500)
        for more in [dict(group_views_7d=10000),dict(idol_views_7d=5000),dict(overseas_chart_scores={"jp":0.8}),dict(group_growth_7d=1)]:
            self.assertGreater(score({**r,**more}),score(r))

    def test_new_release(self):
        from release_priority import multiplier, newest
        day=dt.date(2026,12,20)
        def ago(n):return (day-dt.timedelta(days=n)).isoformat()
        for age,w in [(-1,1),(0,8),(2,8),(3,4),(6,4),(7,2),(13,2),(14,1)]:
            self.assertEqual(multiplier(ago(age),day),w)
        def song(title,n,artist=123,album="Single"):
            return dict(trackName=title,kind="song",artistId=artist,releaseDate=ago(n),collectionName=album)
        items=[dict(artistName="Team",artistId=123),song("Old",0),song("Old",60),song("Hit (Remix)",0),
               song("Soon",-1),song("Other",0,456),song("Intro",0,album="Live in Seoul"),song("New",4)]
        self.assertEqual(newest(items,"123","Team",day),ago(4))
        with self.assertRaises(ValueError):newest(items,"123","Different",day)

    def test_group_boost_only(self):
        from unittest.mock import Mock
        rng=Mock()
        rng.choices.side_effect=lambda pool,weights,k:pool[:1]
        pairs=[(dict(group_id=g,group_views_7d=3000),[]) for g in ("A","A","B")]
        draw(pairs,rng,{"A":8})
        w=score(pairs[0][0])
        self.assertEqual([c.kwargs["weights"] for c in rng.choices.call_args_list],[[8*w,w],[w,w]])

    def test_lite_joint_catalog(self):
        from recent_groups import lite_release, SEED
        from release_priority import newest
        self.assertIn("A2O LITE",SEED.split("|"))
        day=dt.date(2026,12,24)
        head=dict(artistId=1794043761,artistName="A2O")
        lite=dict(head,artistName="A2O & A2O LITE",kind="song",trackName="NEON",releaseDate="2026-10-13")
        songs=[head,lite,dict(lite,artistName="A2O & A2O SOUL",trackName="Fixture",releaseDate=str(day))]
        with patch("recent_groups.request_json",return_value={"results":songs}):
            self.assertEqual(lite_release(day,{}),"2026-10-13")
        self.assertEqual(newest(songs,"1794043761","A2O LITE",day),"2026-10-13")
