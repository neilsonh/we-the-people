from core.endpoints import GOVINFO_API, GOVINFO_CONTENT

COMMITTEE_REPORT_TEXT = GOVINFO_CONTENT + "/{package}/html/{file}.htm"
RECORD_TEXT = GOVINFO_CONTENT + "/CREC-{day}/html/{granule}.htm"
RECORD_GRANULES = GOVINFO_API + "/packages/CREC-{day}/granules?offsetMark=*&pageSize=1000"
RECORD_GRANULE_SUMMARY = GOVINFO_API + "/packages/CREC-{day}/granules/{granule}/summary"
