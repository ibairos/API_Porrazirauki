from enum import Enum, auto


class StageType(Enum):
    NORMAL = auto()
    LAST = auto()
    GC = auto()
    TTT = auto()
    ONE_DAY = auto()
