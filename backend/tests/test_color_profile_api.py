from io import BytesIO

import pytest
from httpx import AsyncClient
from PIL import Image

from app.services import color_analysis_service


def _jpeg() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (64, 64), (200, 160, 140)).save(buffer, format="JPEG")
    return buffer.getvalue()


def _profile() -> dict:
    return {
        "undertone": "warm",
        "depth": "deep",
        "contrast": "medium",
        "season": "deep_autumn",
        "source": "selfie",
        "confidence": 0.72,
        "hair_color": "black",
        "enabled": True,
        "analyzed_at": "2026-12-07T10:00:00+00:00",
    }


async def test_get_color_profile_is_empty_by_default(
    client: AsyncClient, test_user, auth_headers
):
    response = await client.get("/api/v1/users/me/color-profile", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"profile": None}


async def test_manual_season_fills_axes_and_palette(
    client: AsyncClient, test_user, auth_headers
):
    response = await client.patch(
        "/api/v1/users/me/color-profile",
        json={"season": "deep_autumn"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    profile = response.json()["profile"]
    assert profile["season"] == "deep_autumn"
    assert profile["label"] == "Deep Autumn"
    assert profile["undertone"] == "warm"
    assert profile["depth"] == "deep"
    assert profile["source"] == "manual"
    assert len(profile["palette"]) >= 8


async def test_manual_axes_resolve_a_season(client: AsyncClient, test_user, auth_headers):
    response = await client.patch(
        "/api/v1/users/me/color-profile",
        json={"undertone": "cool", "depth": "deep", "contrast": "high"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["profile"]["season"] == "deep_winter"


async def test_unknown_season_is_refused(client: AsyncClient, test_user, auth_headers):
    response = await client.patch(
        "/api/v1/users/me/color-profile",
        json={"season": "banana"},
        headers=auth_headers,
    )
    assert response.status_code == 422


async def test_empty_update_is_refused(client: AsyncClient, test_user, auth_headers):
    response = await client.patch(
        "/api/v1/users/me/color-profile", json={}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "EMPTY_UPDATE"


async def test_delete_clears_the_profile(client: AsyncClient, test_user, auth_headers):
    await client.patch(
        "/api/v1/users/me/color-profile",
        json={"season": "cool_winter"},
        headers=auth_headers,
    )
    response = await client.delete("/api/v1/users/me/color-profile", headers=auth_headers)
    assert response.status_code == 204

    fetched = await client.get("/api/v1/users/me/color-profile", headers=auth_headers)
    assert fetched.json() == {"profile": None}


async def test_analyze_stores_the_reading(
    client: AsyncClient, test_user, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        color_analysis_service, "analyze_upload", lambda *args, **kwargs: _profile()
    )
    response = await client.post(
        "/api/v1/users/me/color-profile/analyze",
        files={"image": ("selfie.jpg", _jpeg(), "image/jpeg")},
        data={"hair_color": "black"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    profile = response.json()["profile"]
    assert profile["season"] == "deep_autumn"
    assert profile["confidence"] == 0.72


async def test_analyze_without_a_face_is_a_422(
    client: AsyncClient, test_user, auth_headers, monkeypatch
):
    def no_face(*args, **kwargs):
        raise color_analysis_service.FaceNotFoundError

    monkeypatch.setattr(color_analysis_service, "analyze_upload", no_face)
    response = await client.post(
        "/api/v1/users/me/color-profile/analyze",
        files={"image": ("selfie.jpg", _jpeg(), "image/jpeg")},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "NO_FACE_DETECTED"


async def test_analyze_bad_image_is_refused(client: AsyncClient, test_user, auth_headers):
    response = await client.post(
        "/api/v1/users/me/color-profile/analyze",
        files={"image": ("selfie.jpg", b"not an image", "image/jpeg")},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_IMAGE"


async def test_analyze_unknown_hair_color_is_refused(
    client: AsyncClient, test_user, auth_headers, monkeypatch
):
    def bad_hair(*args, **kwargs):
        raise color_analysis_service.InvalidHairColorError("neon")

    monkeypatch.setattr(color_analysis_service, "analyze_upload", bad_hair)
    response = await client.post(
        "/api/v1/users/me/color-profile/analyze",
        files={"image": ("selfie.jpg", _jpeg(), "image/jpeg")},
        data={"hair_color": "neon"},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_HAIR_COLOR"


@pytest.mark.parametrize("path", ["/api/v1/users/me/color-profile"])
async def test_profile_endpoints_need_auth(client: AsyncClient, path):
    response = await client.get(path)
    assert response.status_code == 401
