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
