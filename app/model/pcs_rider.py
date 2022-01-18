from __future__ import annotations


class PCSRider(object):
    def __init__(self, preferred_name: str, link: str, img: str, country: str):
        self.preferred_name = preferred_name
        self.link = link
        self.img = img
        self.country = country

    @staticmethod
    def from_external_model(external: dict) -> PCSRider:
        return PCSRider(external.get("preferred_name"), external.get("link"), external.get("img"),
                        external.get("country"))
