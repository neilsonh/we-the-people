from core.endpoints import CONGRESS_API

COMMITTEE_MEETINGS = (
    CONGRESS_API + "/committee-meeting/{congress}?sort=updateDate+asc&limit=250&offset={offset}&format=json"
)
COMMITTEE_MEETING = CONGRESS_API + "/committee-meeting/{congress}/{chamber}/{event_id}?format=json"
