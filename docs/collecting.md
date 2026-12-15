[Home](../README.md) · [Sources](sources.md) · **What we collect** · [Running it](running.md)

# What we collect

What the collector keeps, in plain terms. Everything goes into one SQLite file, `~/.we-the-people/congress.db`, covering the current Congress, from [these sources](sources.md).

| What | Detail |
|---|---|
| Members | Every member of Congress: party, state, district, terms, photo, and committee seats |
| Votes | Every House and Senate roll call, what it was about, the result, and how each member voted |
| Bills | Every bill: sponsor, cosponsors, topic, every action taken, official summary, and whether it passed or became law |
| Stock trades | Every House and Senate trade report: who, which asset or ticker, buy or sell, dollar range, trade date and when it was disclosed. When a member corrects a report, only the corrected version counts. A date that can't be right, such as a trade after it was reported, is left blank. House reports filed on paper are read off the scans by a vision model; a row it could not read is left out, and handwritten reports are checked by a person |
| Trade timing | Daily stock prices, and for every buy or sale how the stock did 1, 3 and 6 months later next to the S&P 500. A trade scores positive when it was well timed: the stock beat the market after a buy, or trailed it after a sale. Per member: average score, a dollar-weighted score and how often their trades beat the market |
| Net worth | Every asset and debt on each member's annual report (senators' from eFD), and a low, middle and high net worth per year. House paper reports are read off the scans by a vision model, and a person checks the handwritten ones; Senate paper reports are not read. Reports give dollar ranges, not exact amounts. A personal home usually isn't listed but its mortgage is, so homeowners can look poorer than they are |
| Scorecards | Per member: missed-vote %, how often they vote with their party, bills sponsored and passed, how often a bill has a cosponsor from the other party, trade counts |
