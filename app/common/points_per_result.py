STAGE_NORMAL: list[int] = [125, 80, 70, 60, 50, 40, 30, 25, 20, 17, 15, 13, 11, 9, 7, 5, 4, 3, 2, 1]
STAGE_GC: list[int] = [30, 15, 10, 5, 2, 1]
STAGE_TTT: list[int] = [50, 25, 5]

FINAL_GC: list[int] = [500, 400, 325, 225, 190, 160, 135, 120, 105, 90, 75, 65, 55, 45, 35, 30, 25, 20, 15, 10, 7, 5, 3, 2, 1]
FINAL_KOM: list[int] = [100]
FINAL_GREEN: list[int] = [100]
FINAL_YOUTH: list[int] = [100]
FINAL_FIRST_BASQUE: list[int] = [100]
FINAL_TEAMS: list[int] = [50]

QUESTIONS: int = 50

# Every league lineup contains this many riders. Used as the denominator
# when deriving "number of submitted lineups" from the flat riders_poll
# row count, and as the item-count cap in the ideal-team knapsack. If the
# product ever ships a variable-size lineup, thread this through the
# Competition model instead of bumping the constant in place.
RIDERS_PER_LINEUP: int = 12

# A lineup may cost up to 150 million; the 0.05 absorbs rounding in the
# stored values. Keep equal to MAX_BUDGET in the web app (src/common/const.ts),
# or players will see lineups their page allows rejected on save.
MAX_LINEUP_VALUE: float = 150.05

