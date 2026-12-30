class PointsItem(object):
    def __init__(self, rider_id: int, stage: int, points: int, combative: bool = False):
        self.rider_id = rider_id
        self.stage = stage
        self.points = points
        # For being the most combative rider of the stage, who can be known later than the rest.
        self.combative = combative
