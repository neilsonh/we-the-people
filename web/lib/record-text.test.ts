import assert from "node:assert/strict";
import { test } from "node:test";
import { reportWhy, statementParagraphs, textUrl } from "./record-text.ts";

const REPORT = [
  "    The Committee reports favorably.",
  "",
  "                          PURPOSE AND SUMMARY",
  "",
  "    H.R. 973 requires the Commission to",
  "issue a safety standard.\\1\\",
  "",
  "                  BACKGROUND AND NEED FOR LEGISLATION",
  "",
  "    Batteries can ignite when",
  "poorly made.",
  "    Fires have risen.",
  "",
  "    \\1\\ A footnote source.",
  "",
  "                      SECTION-BY-SECTION ANALYSIS",
  "",
  "    Section 1 sets the title.",
].join("\n");

test("committee reports yield their purpose and background in plain paragraphs", () => {
  assert.deepEqual(reportWhy(REPORT), [
    { heading: "Purpose and Summary", paragraphs: ["H.R. 973 requires the Commission to issue a safety standard."] },
    { heading: "Background and Need for Legislation", paragraphs: ["Batteries can ignite when poorly made.", "Fires have risen."] },
  ]);
});

const STATEMENT = [
  "[Congressional Record Volume 172]",
  "From the Congressional Record Online through the Government Publishing Office [www.gpo.gov]",
  "",
  "  Ms. SMITH. Mr. President, I rise on another bill.",
  "",
  "                                 ______",
  "",
  "      By Mr. REED:",
  "  S. 5912. A bill to protect passengers.",
  "  Mr. REED. Mr. President, today I am introducing",
  "a bill about flights.",
  "  It bans violent flyers.",
  "",
  "                                 ______",
  "",
  "  Mr. LEE. Mr. President, something else.",
].join("\n");

test("statements start at the speaker who talks about this bill and stop at the divider", () => {
  assert.deepEqual(statementParagraphs(STATEMENT, "S. 5912"), [
    "Mr. REED. Mr. President, today I am introducing a bill about flights.",
    "It bans violent flyers.",
  ]);
});

test("bill text links point at the readable page instead of raw XML", () => {
  assert.equal(
    textUrl("https://www.govinfo.gov/content/pkg/BILLS-119hr973ih/xml/BILLS-119hr973ih.xml"),
    "https://www.govinfo.gov/content/pkg/BILLS-119hr973ih/html/BILLS-119hr973ih.htm",
  );
  assert.equal(textUrl(null), null);
});
