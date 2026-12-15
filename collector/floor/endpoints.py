from core.endpoints import CONGRESS_API

HOUSE_FLOOR_WEEK = "https://docs.house.gov/floor/Download.aspx?file=/billsthisweek/{week}/{week}.xml"
SENATE_SESSIONS = "https://www.senate.gov/legislative/schedule/floor_schedule.xml"
SENATE_NOMINATIONS_ON_CALENDAR = (
    "https://www.senate.gov/legislative/LIS/nominations/NomCivilianPendingCalendar.xml",
    "https://www.senate.gov/legislative/LIS/nominations/NomNonCivilianPendingCalendar.xml",
)
NOMINATIONS = CONGRESS_API + "/nomination/{congress}?sort=updateDate+asc&limit=250&offset={offset}&format=json"
