"""Keep the depicted performer at their actual age; no age cutoff for selection."""
import datetime as dt
from zoneinfo import ZoneInfo

YOUTH_CONCEPTS=("gender swap","student","pirate","wizard","royalty","knight")
def age_years(m,day=None):
    day=day or dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
    born=dt.date.fromisoformat(m["birth_date"])
    if born>day:raise ValueError("Birth date in future")
    return day.year-born.year-((day.month,day.day)<(born.month,born.day))

def eligible_concepts(m,concepts):
    return [c for c in concepts if age_years(m)>=18 or c in YOUTH_CONCEPTS]
