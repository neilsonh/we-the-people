FEDERAL_REGISTER = "https://www.federalregister.gov/api/v1"
AGENCIES = FEDERAL_REGISTER + "/agencies.json"
DOCUMENT_TYPES = ("PRORULE", "RULE", "PRESDOCU")
DOCUMENT_FIELDS = (
    "document_number",
    "type",
    "subtype",
    "title",
    "abstract",
    "action",
    "publication_date",
    "signing_date",
    "comments_close_on",
    "effective_on",
    "dates",
    "significant",
    "page_length",
    "start_page",
    "end_page",
    "volume",
    "citation",
    "docket_ids",
    "regulation_id_numbers",
    "regulation_id_number_info",
    "cfr_references",
    "topics",
    "executive_order_number",
    "presidential_document_number",
    "proclamation_number",
    "president",
    "html_url",
    "pdf_url",
    "raw_text_url",
    "full_text_xml_url",
    "comment_url",
    "regulations_dot_gov_url",
    "correction_of",
    "agencies",
)
DOCUMENTS = (
    FEDERAL_REGISTER
    + "/documents.json?"
    + "".join(f"conditions%5Btype%5D%5B%5D={t}&" for t in DOCUMENT_TYPES)
    + "conditions%5Bpublication_date%5D%5Bgte%5D={start}&conditions%5Bpublication_date%5D%5Blte%5D={end}"
    + "&order=oldest&per_page=1000&page={page}"
    + "".join(f"&fields%5B%5D={f}" for f in DOCUMENT_FIELDS)
)
