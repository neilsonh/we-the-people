CREATE TABLE IF NOT EXISTS federal_register_agencies (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT,
    name TEXT NOT NULL, short_name TEXT, slug TEXT, url TEXT, agency_url TEXT, description TEXT,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS federal_register_documents (
    document_number TEXT PRIMARY KEY,
    type TEXT NOT NULL, subtype TEXT,
    title TEXT, abstract TEXT, action TEXT,
    publication_date TEXT NOT NULL, signing_date TEXT, comments_close_on TEXT, effective_on TEXT, dates TEXT,
    significant BIGINT,
    page_length BIGINT, start_page BIGINT, end_page BIGINT, volume BIGINT, citation TEXT,
    docket_ids JSONB NOT NULL, cfr_references JSONB NOT NULL, topics JSONB NOT NULL,
    executive_order_number TEXT, presidential_document_number TEXT, proclamation_number TEXT, president TEXT,
    html_url TEXT, pdf_url TEXT, raw_text_url TEXT, full_text_xml_url TEXT,
    comment_url TEXT, regulations_dot_gov_url TEXT,
    correction_of TEXT, correction_of_number TEXT,
    fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS federal_register_documents_published ON federal_register_documents(publication_date);
CREATE INDEX IF NOT EXISTS federal_register_documents_type ON federal_register_documents(type, publication_date);
CREATE TABLE IF NOT EXISTS federal_register_document_agencies (
    document_number TEXT NOT NULL REFERENCES federal_register_documents(document_number),
    position BIGINT NOT NULL,
    agency_id BIGINT, name TEXT, raw_name TEXT,
    PRIMARY KEY (document_number, position)
);
CREATE INDEX IF NOT EXISTS federal_register_document_agencies_agency ON federal_register_document_agencies(agency_id);
CREATE TABLE IF NOT EXISTS federal_register_document_rins (
    document_number TEXT NOT NULL REFERENCES federal_register_documents(document_number),
    rin TEXT NOT NULL,
    title TEXT, priority_category TEXT, issue TEXT, html_url TEXT,
    PRIMARY KEY (document_number, rin)
);
CREATE INDEX IF NOT EXISTS federal_register_document_rins_rin ON federal_register_document_rins(rin);
