OPENSTATES_PEOPLE = "https://data.openstates.org/people/current/{state}.csv"
OPENSTATES_API = "https://v3.openstates.org"
OPENSTATES_EXECUTIVES = (
    OPENSTATES_API + "/people?jurisdiction={state}&org_classification=executive&per_page=50&page={page}"
    "&include=links&include=offices"
)
