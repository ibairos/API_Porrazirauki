from app.model import Rider


def fetch_ideal_team(riders: list[Rider], no_of_items=176, max_items=12, max_weight=1500) -> list[Rider]:
    if len(list(filter(lambda x: x.points > 0, riders))) == 0:
        return []

    def riders2arrays():
        weights_arr = list()
        items_arr = list()
        for item in riders:
            weights_arr.append(int(item.value * 10))
            items_arr.append(item.points)
        return weights_arr, items_arr

    def riders2map():
        d = dict()
        for element in riders:
            d[int(element.value * 10) * element.points] = element
        return d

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
        if v1 >= v2:
            res.append((idx, items[idx], values[idx]))
            extract_ideal_team(idx + 1, current_weight - items[idx], items_left - 1)
            return
        else:
            extract_ideal_team(idx + 1, current_weight, items_left)
            return

    items, values = riders2arrays()
    dp = [[[-1] * (max_items + 1) for _ in range(max_weight + 1)] for _ in range(no_of_items + 1)]
    res = list()
    extract_ideal_team(0, max_weight, max_items)

    rids = riders2map()
    ideal_team = list()

    [ideal_team.append(rids[r[1] * r[2]]) for r in res]

    return ideal_team
