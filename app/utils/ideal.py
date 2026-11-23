from app.model import Rider


def fetch_ideal_team(riders: list[Rider], no_of_items=176, max_items=12, max_weight=1500) -> list[Rider]:
    """Pick the subset of riders maximizing total points under weight/count budgets.

    Classic 0/1 knapsack with an extra cap on the number of picked items.
    Weights are each rider's value*10 (so 1.0 and 1.2 become 10 and 12).
    Values are each rider's points. The DP returns the picked indices into
    the 'riders' list directly, so riders with identical (value, points)
    pairs are no longer merged into a single map key (previous bug).
    """
    if len(list(filter(lambda x: x.points > 0, riders))) == 0:
        return []

    def riders2arrays():
        weights_arr = list()
        items_arr = list()
        for item in riders:
            weights_arr.append(int(item.value * 10))
            items_arr.append(item.points)
        return weights_arr, items_arr

    def solve(idx: int, current_weight: int, items_left: int):
        if idx == no_of_items or items_left == 0:
            return 0
        if dp[idx][current_weight][items_left] != -1:
            return dp[idx][current_weight][items_left]
        v1 = 0
        if current_weight >= items[idx]:
            v1 = solve(idx + 1, current_weight - items[idx], items_left - 1) + values[idx]
        v2 = solve(idx + 1, current_weight, items_left)
        dp[idx][current_weight][items_left] = max(v1, v2)
        return dp[idx][current_weight][items_left]

    def extract_ideal_team(idx: int, current_weight: int, items_left: int):
        if idx == no_of_items or items_left == 0:
            return
        v1 = 0
        if current_weight >= items[idx]:
            v1 = solve(idx + 1, current_weight - items[idx], items_left - 1) + values[idx]
        v2 = solve(idx + 1, current_weight, items_left)
        # Only take the rider if they fit: when they don't, v1 is 0 and a
        # zero-valued remainder would otherwise tie and pick them anyway,
        # pushing the team over budget (and current_weight negative).
        if current_weight >= items[idx] and v1 >= v2:
            picked_indices.append(idx)
            extract_ideal_team(idx + 1, current_weight - items[idx], items_left - 1)
            return
        else:
            extract_ideal_team(idx + 1, current_weight, items_left)
            return

    items, values = riders2arrays()
    dp = [[[-1] * (max_items + 1) for _ in range(max_weight + 1)] for _ in range(no_of_items + 1)]
    picked_indices: list[int] = []
    extract_ideal_team(0, max_weight, max_items)

    return [riders[idx] for idx in picked_indices]
