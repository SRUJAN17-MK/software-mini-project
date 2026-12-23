from app import app

def test_student_dashboard():
    app.testing = True
    client = app.test_client()

    response = client.get("/student", follow_redirects=True)
    assert response.status_code == 200