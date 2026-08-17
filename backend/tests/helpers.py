DEFAULT_PASSWORD = "ChangeMe123!"


def get_token(client, email: str, password: str = DEFAULT_PASSWORD) -> str:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def login_headers(client, email: str, password: str = DEFAULT_PASSWORD) -> dict:
    return auth_headers(get_token(client, email, password))
