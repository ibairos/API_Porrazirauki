from __future__ import annotations


class User(object):
    def __init__(self, name: str, email: str, method: str, photo_url: str, uid: str, token: str, sign_up_date="",
                 sign_in_date=""):
        self.name = name
        self.email = email
        self.method = method
        self.photo_url = photo_url
        self.uid = uid
        self.token = token
        self.sign_up_date = sign_up_date
        self.sign_in_date = sign_in_date

    def get_external_model(self) -> dict:
        return {
            "name": self.name,
            "email": self.email,
            "method": self.method,
            "photoUrl": self.photo_url,
            "uid": self.uid,
            "token": self.token,
            "signUpDate": self.sign_up_date,
            "signInDate": self.sign_in_date
        }

    @staticmethod
    def from_db_object(db_object: dict) -> User:
        return User(db_object.get("name"), db_object.get("email"), db_object.get("method"), db_object.get("photo_url"),
                    db_object.get("uid"), db_object.get("token"), db_object.get("sign_up_date"),
                    db_object.get("sign_in_date"))

    @staticmethod
    def from_external_model(external: dict) -> User:
        return User(external.get("name"), external.get("email"), external.get("method"), external.get("photo_url"),
                    external.get("uid"), external.get("token"))
