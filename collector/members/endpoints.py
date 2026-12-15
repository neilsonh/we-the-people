from core.endpoints import CONGRESS_API

LEGISLATORS = "https://unitedstates.github.io/congress-legislators"
LEGISLATORS_CURRENT = f"{LEGISLATORS}/legislators-current.json"
LEGISLATORS_HISTORICAL = f"{LEGISLATORS}/legislators-historical.json"
LEGISLATORS_SOCIAL = f"{LEGISLATORS}/legislators-social-media.json"
COMMITTEES = f"{LEGISLATORS}/committees-current.json"
COMMITTEE_MEMBERSHIP = f"{LEGISLATORS}/committee-membership-current.json"
MEMBER_PHOTO = "https://unitedstates.github.io/images/congress/450x550/{bioguide}.jpg"
CONGRESS_MEMBERS = CONGRESS_API + "/member?currentMember=true&limit=250&offset={offset}&format=json"
