from app.database.repository.exception import InvalidRidersException
from app.model import Rider


def get_rider_list(body: dict) -> list[Rider]:
    """The riders sent for a competition, all of them readable.

    The list takes the place of the one the competition has, so an empty one
    would leave it without riders and every lineup without picks.
    """
    riders = [Rider.from_external_model(rider) for rider in body.get('riders') or []]
    if not riders:
        raise InvalidRidersException("There are no riders on the list")
    for rider in riders:
        if not (_is_text(rider.name) and _is_text(rider.team) and _is_value(rider.value)):
            raise InvalidRidersException(f"Name, team or value missing: {rider.name}, {rider.team}, {rider.value}")
    return riders


def _is_text(text) -> bool:
    return isinstance(text, str) and bool(text.strip())


def _is_value(value) -> bool:
    return isinstance(value, (int, float)) and 0 < value < float("inf")
