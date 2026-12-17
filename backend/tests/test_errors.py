import logging


def test_unhandled_error_is_logged_sanitized_and_keeps_cors(client, caplog):
    async def explode():
        raise RuntimeError("secret-db-password-must-not-leak")

    client.app.add_api_route("/api/test-unhandled-error", explode, methods=["GET"])
    caplog.set_level(logging.ERROR)

    response = client.get(
        "/api/test-unhandled-error",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "INTERNAL_ERROR", "message": "Internal error"}
    }
    assert "secret-db-password-must-not-leak" not in response.text
    assert "secret-db-password-must-not-leak" in caplog.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
