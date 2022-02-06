from __future__ import annotations


class Team(object):
    def __init__(self, team_id: int, name: str, img: str, link: str):
        self.team_id = team_id
        self.name = name
        self.img = img
        self.link = link

    def get_external_model(self) -> dict:
        return {
            "teamId": self.team_id,
            "name": self.name,
            "img": self.img,
            "link": self.link
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Team:
        return Team(db_object.get("id"), db_object.get("name"), db_object.get("img"), db_object.get("link"))
