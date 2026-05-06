"""Shared slice sizes and URL templates for the two PCS scraping backends.

Both ``PCSRepository`` (procyclingstats library) and ``PCSRepositoryCustom``
(crochet + scrapy) produce the same shape of ``PCSRaceResult`` lists; these
constants govern how many rows each classification returns to the points
calculator.

Historically these values were duplicated across four near-identical
modules. Keep them here so the two remaining repositories stay in sync.
"""
STAGE_LEN = 20
STAGE_TTT_LEN = 3
STAGE_GC_LEN = 6
FINAL_GC_LEN = 25
FINAL_POINTS_LEN = 1
FINAL_KOM_LEN = 1
FINAL_YOUTH_LEN = 1
FINAL_TEAMS_LEN = 1

# Custom (Scrapy) backend pulls a longer GC table so the "first basque"
# helper can look past the top-25 if needed.
FINAL_GC_LEN_CUSTOM = 100

# URL templates consumed by the custom scraper backend.
STAGE_URL = "{race_name}/{year}/stage-{stage}"
STAGE_GC_URL = "{race_name}/{year}/stage-{stage}-gc"
FINAL_GC_URL = "{race_name}/{year}/gc"
FINAL_POINTS_URL = "{race_name}/{year}/points"
FINAL_KOM_URL = "{race_name}/{year}/kom"
FINAL_YOUTH_URL = "{race_name}/{year}/youth"
FINAL_TEAMS_URL = "{race_name}/{year}/teams-gc"

TEAM_MANDATORY_FIELD = "Team"
