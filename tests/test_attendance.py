
from app import app

def test_attendance_page():
    app.testing = True
    client = app.test_client()

    client.post("/login", data={
        "username": "admin",
        "password": "admin123"
    })

    response = client.get("/attendance/mark")
    assert response.status_code == 200
