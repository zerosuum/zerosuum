# Profile maintenance

The profile README is text-first. Keep one original ASCII moth specimen (editable glyph master in assets/moth.txt; light and dark local SVGs), a short introduction and evidence-based project descriptions. The public field log is intentionally separate from project descriptions. No third-party stats widgets, WakaTime, personal access token, private repository names from API data, or fabricated coding-time estimates are required.

The activity index counts owned, public non-fork repositories and stars, with primary-language repository counts (not coding time). The repository inventory is capped at ten pages. The generator queries up to three pages of public Events API results, deduplicates event IDs, excludes this profile repository, and reports seven complete UTC days. The API is delayed and bounded; it is not a comprehensive measure of work or commits. The weekly workflow runs Mondays 02:23 UTC (09:23 WIB); manual dispatch is available after merge. If the API fails, the existing snapshot remains unchanged. Git push can fail if default branch rules disallow automated commits; do not disable protection just to refresh the log. Use a manual PR update instead until an appropriate automation policy is chosen.

Run `python3 -m unittest discover -s tests -v` locally. Run `python3 scripts/fieldlog.py` only when online and review `git diff -- README.md`. Keep marker pairs intact.

The portfolio URL is intentionally omitted pending deployment. Confirm approval for public high-level project descriptions before changing repository visibility; no private repository URLs or scientific validation claims are included. MulaiDulu and RAG Engine public repository links were verified.

PR CI runs a read-only live API preview and parses both SVG assets. It never publishes from a PR. Review the preview log for the current snapshot before merging.

The legacy daily updater and its marker-based script have been retired. Do not re-enable that workflow alongside the field log. To publish the GitHub profile README, review the entire Git history for sensitive content before explicitly making this repository public.
