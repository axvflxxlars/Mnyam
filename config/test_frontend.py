# Tests: Django serves the frontend pages and still redirects API paths without a slash.
import pytest


@pytest.mark.parametrize(
    ("path", "content_type", "marker"),
    [
        ("/", "text/html", "Знайдіть, що приготувати"),
        ("/api.js", "javascript", "const API_URL"),
        ("/style.css", "text/css", ":root"),
    ],
)
def test_frontend_files_are_served(client, path, content_type, marker):
    response = client.get(path)

    assert response.status_code == 200
    assert content_type in response["Content-Type"]
    assert marker in b"".join(response.streaming_content).decode()


def test_unknown_page_returns_404(client):
    assert client.get("/no-such-page.html").status_code == 404


def test_path_outside_frontend_is_not_served(client):
    assert client.get("/..%2Fmanage.py").status_code == 404


@pytest.mark.django_db
def test_api_path_without_slash_still_redirects(client):
    response = client.get("/api/v1/recipes")

    assert response.status_code == 301
    assert response["Location"] == "/api/v1/recipes/"
