# Profile maintenance

The README is a single native monospace block. No external widgets, artwork, project descriptions, repeated profile metadata, or public event totals. The opening line preserves the original profile's wording. GitHub's pinned projects and contribution graph remain the source for those details.

The composition uses primary language counts of owned, public, non-fork repositories, excluding the profile itself. Every eligible repository is one unit. For up to 36 repositories each glyph represents one repository; above that limit the largest remainder method assigns exactly 36 cells to the categories. The same integer allocation rounds shares to tenths of a percent that sum to exactly 100%. The six largest categories plus a remainder are shown when needed. The 90-day push statistic is repository metadata, not the user's commit count or coding time, and can include other contributors. No repository names or private data are printed.

The weekly workflow runs Mondays 02:23 UTC (09:23 WIB); PR validation runs tests and a read-only live preview. Manual dispatch is available after merge. If an API request fails, the previous README is preserved. No external credentials are needed. Do not disable branch protection to allow automation.

Local checks: `python3 -m unittest discover -s tests -v`. To preview real data online, run `python3 scripts/fieldlog.py --preview`. To update README, run without the flag and review the diff. Keep both marker boundaries intact. The legacy updater remains retired.

Actual coding time would require separate opt-in telemetry. Do not infer it from repository languages, events, or pushes. The current design deliberately does not install a tracker or publish private work.

Publication review: the pre-redesign audit covered 13 commits reachable from main and 15 unique file blobs. No recognizable hardcoded credential patterns were identified, but two non-noreply email addresses were observed in commit metadata. Review those addresses, all refs and historical Actions logs/settings before changing visibility; the audit is not a guarantee of no sensitive content. Keep the repository private until the owner approves publication.
