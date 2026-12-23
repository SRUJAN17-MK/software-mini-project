
from app import app

def test_login_page():
    app.testing = True
    client = app.test_client()

    response = client.get("/login")
    assert response.status_code == 200

def test_admin_login():
    app.testing = True
    client = app.test_client()

    response = client.post("/login", data={
        "username": "admin",
        "password": "admin123"
    }, follow_redirects=True)

    assert response.status_code == 200
