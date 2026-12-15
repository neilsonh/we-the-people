LDA_API = "https://lda.gov/api/v1"
LDA_FILINGS = LDA_API + "/filings/?filing_year={year}&ordering=dt_posted&page_size=25&page={page}&format=json"
LDA_CONTRIBUTIONS = (
    LDA_API + "/contributions/?filing_year={year}&ordering=dt_posted&page_size=25&page={page}&format=json"
)
