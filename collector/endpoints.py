LEGISLATORS = "https://unitedstates.github.io/congress-legislators"
LEGISLATORS_CURRENT = f"{LEGISLATORS}/legislators-current.json"
LEGISLATORS_HISTORICAL = f"{LEGISLATORS}/legislators-historical.json"
LEGISLATORS_SOCIAL = f"{LEGISLATORS}/legislators-social-media.json"
COMMITTEES = f"{LEGISLATORS}/committees-current.json"
COMMITTEE_MEMBERSHIP = f"{LEGISLATORS}/committee-membership-current.json"
MEMBER_PHOTO = "https://unitedstates.github.io/images/congress/450x550/{bioguide}.jpg"

HOUSE_VOTE = "https://clerk.house.gov/evs/{year}/roll{number:03d}.xml"
SENATE_VOTE_MENU = "https://www.senate.gov/legislative/LIS/roll_call_lists/vote_menu_{congress}_{session}.xml"
SENATE_VOTE = (
    "https://www.senate.gov/legislative/LIS/roll_call_votes/vote{congress}{session}/"
    "vote_{congress}_{session}_{number:05d}.xml"
)

GOVINFO_LISTING = "https://www.govinfo.gov/bulkdata/json/BILLSTATUS/{congress}/{bill_type}"
GOVINFO_BILL = (
    "https://www.govinfo.gov/bulkdata/BILLSTATUS/{congress}/{bill_type}/BILLSTATUS-{congress}{bill_type}{number}.xml"
)
CONGRESS_API = "https://api.congress.gov/v3"
CONGRESS_GOV_BILL = "https://www.congress.gov/bill/{ordinal}-congress/{bill_type}/{number}"

HOUSE_DISCLOSURE_INDEX = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{year}FD.zip"
HOUSE_ANNUAL_PDF = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{year}/{doc_id}.pdf"
HOUSE_PTR_PDF = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{year}/{doc_id}.pdf"
OPENROUTER_CHAT = "https://openrouter.ai/api/v1/chat/completions"

SENATE_PTR_DATASET = "https://raw.githubusercontent.com/matr-co/senate-ptr/main/senate_ptrs.json"

SENATE_EFD = "https://efdsearch.senate.gov"
SENATE_EFD_HOME = f"{SENATE_EFD}/search/home/"
SENATE_EFD_SEARCH = f"{SENATE_EFD}/search/"
SENATE_EFD_DATA = f"{SENATE_EFD}/search/report/data/"

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={start}&period2={end}&interval=1d"
HOUSE_FLOOR_WEEK = "https://docs.house.gov/floor/Download.aspx?file=/billsthisweek/{week}/{week}.xml"
SENATE_SESSIONS = "https://www.senate.gov/legislative/schedule/floor_schedule.xml"
SENATE_NOMINATIONS_ON_CALENDAR = (
    "https://www.senate.gov/legislative/LIS/nominations/NomCivilianPendingCalendar.xml",
    "https://www.senate.gov/legislative/LIS/nominations/NomNonCivilianPendingCalendar.xml",
)
GOVINFO_CONTENT = "https://www.govinfo.gov/content/pkg"
COMMITTEE_REPORT_TEXT = GOVINFO_CONTENT + "/{package}/html/{file}.htm"
RECORD_TEXT = GOVINFO_CONTENT + "/CREC-{day}/html/{granule}.htm"
GOVINFO_API = "https://api.govinfo.gov"
RECORD_GRANULES = GOVINFO_API + "/packages/CREC-{day}/granules?offsetMark=*&pageSize=1000"
RECORD_GRANULE_SUMMARY = GOVINFO_API + "/packages/CREC-{day}/granules/{granule}/summary"
COMMITTEE_MEETINGS = (
    CONGRESS_API + "/committee-meeting/{congress}?sort=updateDate+asc&limit=250&offset={offset}&format=json"
)
COMMITTEE_MEETING = CONGRESS_API + "/committee-meeting/{congress}/{chamber}/{event_id}?format=json"
