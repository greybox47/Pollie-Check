# Pollie Check

What every federal MP and senator earns, spends, declares and votes for. Every fact comes from an official source and links back to it.

## The rule

Programs read each source, save a copy, and build the site data. A second program checks everything before it goes live. If a check fails, the site stays on its last good version.

Only two things are typed in by hand, and both are marked on the site: a fact missing from a Parliament page (`config/people_overrides.json`, each with the page that shows it), and the three House interest statements Parliament only has as pictures of paper pages (Albanese, Gosling, Katter, in `config/transcriptions/`). Those were copied word for word, each word checked against a separate machine reading, and each entry keeps its page number. If Parliament replaces one of those forms, the check warns every week and the page says so until the new pages are copied.

## Where the facts come from

| What | Source |
|---|---|
| Who's in Parliament, party, seat, roles, electorate size | Parliament of Australia member pages |
| Votes | They Vote For You (built from Hansard). The question each vote was on is read from the Hansard debate. |
| Pay | Remuneration Tribunal (Members of Parliament) Determination 2026, and the 2026 Report on Ministerial Salaries |
| Money spent | IPEA quarterly data files on data.gov.au (CC BY 3.0 AU) |
| Declared interests | Register of Members' Interests (each statement read from the member's form; three picture-only forms copied by hand) and Register of Senators' Interests (each statement shown as lodged) |

## The parts

```
pipeline/collect/   one reader per source; saves a copy into evidence/
evidence/           what each source said, with the date (git history keeps every past version)
config/issues.json  the bills we track, and which recorded vote counts for each (the one human choice)
config/pay_rules.json  the Tribunal's pay rules, copied from the documents linked in the file
config/super_rules.json  super rules and rates (Finance, PCSS Handbook, Tribunal Part 6, ATO), each with its source
config/people_overrides.json  facts missing from a Parliament page, filled in by hand with the page that shows them
config/transcriptions/       hand copies of the three picture-only House interest forms, tied to the exact file copied
pipeline/build.py   evidence -> src/data/site.json (+ public/data/ for senators' statements)
pipeline/check.py   the gatekeeper
tests/              each reader tested against a real saved page
src/                the website (React)
```

## Updates

- **Every Monday 9am Perth** the "Weekly data refresh" workflow reads every source again, rebuilds, checks every fact and link, saves, and publishes.
- **Run it now:** GitHub → Actions → Weekly data refresh → Run workflow.
- **If it fails:** GitHub emails the repo owner. The site stays as it was. The failed run's log says exactly what didn't pass.
- **After an election or a big reshuffle** the safety stop will hold the update (too much changed at once). Check the change looks right, then run the workflow with "Allow a big change" ticked.

## Adding a bill to the vote list

Add it to `config/issues.json` with the recorded vote(s) that passed it in each chamber. Use the same rule as every other bill: the final vote on passing the bill; if none was recorded, the vote on its main idea. Never an amendment.

## Renaming the repo

Nothing to change. The site address is taken from the repo name automatically.

## Run it on your computer

```
npm ci
npm run dev
```

Rebuild the data from the saved evidence: `python pipeline/build.py` then `python pipeline/check.py`.
