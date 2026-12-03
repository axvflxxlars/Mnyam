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
    assert response["Cache-Control"] == "no-cache"
    assert marker in b"".join(response.streaming_content).decode()


def test_unchanged_file_returns_304(client):
    first = client.get("/api.js")

    second = client.get("/api.js", HTTP_IF_MODIFIED_SINCE=first["Last-Modified"])

    assert second.status_code == 304


def test_unknown_page_returns_404(client):
    assert client.get("/no-such-page.html").status_code == 404


@pytest.mark.parametrize("method", ["post", "put", "delete"])
def test_frontend_accepts_only_reading(client, method):
    assert getattr(client, method)("/api.js").status_code == 405


@pytest.fixture
def frontend_dir(tmp_path, settings):
    """Тимчасова папка фронтенду з файлом у підпапці й файлом поруч із нею."""
    folder = tmp_path / "frontend"
    (folder / "nested").mkdir(parents=True)
    (folder / "index.html").write_text("index", encoding="utf-8")
    (folder / "nested" / "inner.js").write_text("inner", encoding="utf-8")
    (tmp_path / "secret.js").write_text("secret", encoding="utf-8")
    settings.FRONTEND_DIR = folder
    return folder


@pytest.mark.parametrize(
    "path",
    ["/nested/inner.js", "/../secret.js", "/..%2Fsecret.js", "/%2e%2e/secret.js"],
)
def test_only_files_from_frontend_root_are_served(client, frontend_dir, path):
    assert client.get("/").status_code == 200
    assert client.get(path).status_code == 404


@pytest.mark.django_db
def test_api_path_without_slash_still_redirects(client):
    response = client.get("/api/v1/recipes")

    assert response.status_code == 301
    assert response["Location"] == "/api/v1/recipes/"
