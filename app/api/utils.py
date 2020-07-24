import json


# Custom response
def custom_return(code, endpoint, method):
    response = dict()
    if code == 400:
        response['description'] = "Bad request."
    elif code == 401:
        response['description'] = "Unauthorized."
    elif code == 403:
        response['description'] = "Forbidden."
    elif code == 404:
        response['description'] = "Resource not found."
    elif code == 409:
        if endpoint == "/auth/register":
            response['description'] = "User already exists."
        elif endpoint == "/memberships":
            if method == "POST":
                response['description'] = "User already member of this league or league does not exist."
            elif method == "DELETE":
                response['description'] = "User is not member of this league."
        elif endpoint == "/competitions":
            if method == "POST":
                response['description'] = "Competition already exists."
            elif method == "DELETE":
                response['description'] = "Competition does not exist."
        elif endpoint == "/leagues":
            if method == "POST":
                response['description'] = "League already exists."
            elif method == "DELETE":
                response['description'] = "League does not exist."
    return json.dumps(response), code
