# We the People

Who represents you in Congress and in your state, how they vote, what they're passing, and what they trade.

![A member's profile](screenshots/person.png)

This collects public records on everyone serving in Congress right now: their votes, the bills they sponsor and pass, the stock trades they report, and what they own and owe. It also lists every sitting state legislator, governor and statewide official, and gives each person one permanent ID that follows them between Congress and state office. It keeps them in one database and shows them on a web page.

## What you can see

**Right now.** What the House may vote on this week, what Congress just decided, newly filed stock trades, and upcoming committee meetings.

![What's going on in Congress right now](screenshots/now.png)

**A page for every member of Congress.** Their committees, how often they vote and side with their party, the bills they sponsor, their campaign money, net worth and stock trades, and facts about the district they represent, with a map of it.

<table>
  <tr>
    <td><img src="screenshots/trades.png" alt="A member's stock trades"></td>
    <td><img src="screenshots/map.png" alt="House seats by party"></td>
  </tr>
</table>

**A page for every bill.** How far it got, what it does in plain English, why its sponsor and the committee say it's needed, how each party voted, who cosponsored it, who lobbied on it, and every step it took.

![A bill that became law](screenshots/bill-overview.png)
![How the House voted](screenshots/bill-vote.png)
![Who lobbied on it, and its timeline](screenshots/bill-lobbying.png)

**Committees and leaderboards.** Who sits on each committee and what it's working on, and who misses the most votes, trades the most, or reports the highest net worth.

Everything shown comes straight from official records. Nothing is summarized or guessed by AI.

## Where the data comes from

### Congress

| Source | What it gives us |
|---|---|
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Every member: name, party, state, district, every term they've served, website, contact form, office and phone, their IDs on other sites (Wikipedia, Ballotpedia, OpenSecrets, the FEC and more), social media accounts, and committee and subcommittee seats |
| [unitedstates/images](https://github.com/unitedstates/images) | Member photos (public domain) |
| [House Clerk roll calls](https://clerk.house.gov/Votes) | Every House roll-call vote and how each representative voted |
| [House floor schedule](https://docs.house.gov/floor/) | What the House plans to take up this week and next, and how (fast-track suspension votes or under a rule), with links to each bill's text |
| [Senate nominations](https://www.senate.gov/general/XML.htm) | Every nominee approved by committee and waiting for a Senate floor vote: who they are, the job, and their place on the Senate's calendar |
| [Senate session calendar](https://www.senate.gov/legislative/schedule/floor_schedule.xml) | When the Senate meets, when it next meets, and whether that's a short session with no business |
| [Senate roll calls](https://www.senate.gov/legislative/votes_new.htm) | Every Senate roll-call vote and how each senator voted |
| [GovInfo bill status](https://www.govinfo.gov/bulkdata/BILLSTATUS) | Every bill: sponsor, cosponsors, topic, every action taken, official summary, and whether it passed or became law, every amendment offered to it (sponsor, cosponsors, purpose, what happened and its roll-call vote), plus each bill's links to its full text, committee reports, cost estimates and the sponsor's constitutional authority statement |
| [GovInfo bill text](https://www.govinfo.gov/app/collection/bills) | The "Findings" and "Purpose" sections of each bill's latest text, and the "Whereas" clauses of resolutions: the authors' own reasons for it |
| [GovInfo committee reports](https://www.govinfo.gov/app/collection/crpt) | The full text of each committee report on a bill, which explains its purpose and the need for it |
| [Congressional Record](https://www.govinfo.gov/app/collection/crec) | The sponsor's floor statement introducing a bill, matched by the Record's own tags for the bills and members in each speech |
| [Congressional Budget Office](https://www.cbo.gov/cost-estimates) | Links to each bill's cost estimate |
| [Congress.gov API](https://api.congress.gov) | Which bills changed since the last check, and every presidential nomination with each step it reaches (in committee, on the floor, a motion to end debate filed, confirmed), and every committee hearing and markup: when and where, its status, the witnesses and who they represent, testimony and statements, and the bills or nominations it covers |
| [House financial disclosures](https://disclosures-clerk.house.gov/FinancialDisclosure) | Representatives' stock trade reports, and their annual reports of what they own and owe |
| [senate-ptr](https://github.com/matr-co/senate-ptr) | Senators' stock trade reports |
| [Senate financial disclosures](https://efdsearch.senate.gov/search/) | Senators' annual reports of what they own and owe, and their trade reports when senate-ptr falls behind |
| [Yahoo Finance](https://finance.yahoo.com) | Daily stock prices, to see how each trade did against the S&P 500 |
| [OpenRouter](https://openrouter.ai) | An AI model that reads disclosure reports filed on paper and scanned |
| [Lobbying Disclosure (lda.gov)](https://lda.gov/api/) | Every lobbying report this Congress: who lobbied, for which client, how much they were paid, the issues and the bills they named, which offices they contacted, and lobbyists' former government jobs. Plus lobbyists' reported campaign donations, linked to the member they went to when the name matches exactly one |
| [FEC bulk data](https://www.fec.gov/data/browse-data/?tab=bulk-data) | Campaign money for this election cycle and the last: each candidate's money raised, spent, cash on hand and debt, split by individuals, PACs, party and their own money; every PAC's totals; and every gift from a PAC or committee to a candidate. Linked to members by their FEC candidate IDs |
| [Census Data API](https://www.census.gov/data/developers/data-sets/acs-5year.html) | The American Community Survey 5-year profile for every House district and state: population, age, race and ethnicity, income, poverty, jobs, education, veterans, housing and health insurance (1,084 figures each), matched to each member's district or, for senators, their state |
| [Census TIGERweb](https://tigerweb.geo.census.gov/tigerwebmain/TIGERweb_main.html) | The outline of every House district for the current Congress and, once drawn, the next one, and of every state senate and state house district, stored as map shapes |

### Federal agencies and the President

| Source | What it gives us |
|---|---|
| [Federal Register](https://www.federalregister.gov/developers/documentation/api/v1) | Every proposed rule, final rule and presidential document (executive orders, proclamations, memoranda) published since January 1, 2025: title, summary, the agencies behind it, publication, comment-deadline and effective dates, whether it is marked significant, docket numbers, the regulation number (RIN) that ties a proposed rule to its final rule, the parts of the Code of Federal Regulations it changes, and links to the full text and the comment page. Plus the list of every federal agency and its parent department |

### State governments

| Source | What it gives us |
|---|---|
| [Open States](https://github.com/openstates/people) | Every sitting state legislator in all 50 states, DC and Puerto Rico, plus governors and other statewide officials: party, chamber, district, term dates, photo, email, capitol and district offices and phones, website, social accounts and their Ballotpedia, Wikipedia and Vote Smart pages; and every committee in each legislature with its members and their roles |
| [Utah Legislature](https://le.utah.gov) | What each Utah bill does: the general description and highlighted provisions printed at the top of its current version |
| [Open States session files](https://open.pluralpolicy.com/data/session-csv/) | Every bill and resolution in each state legislature's sessions of the last two years: title, sponsors, every action taken, the state's own summary where it publishes one, links to the text, and every recorded vote with how each legislator voted |

## License

The code is [MIT](LICENSE). The records belong to their sources, each under its own terms. Senate financial disclosures may not be used for commercial purposes, credit ratings or soliciting money.
