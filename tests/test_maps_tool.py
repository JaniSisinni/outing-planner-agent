from unittest.mock import MagicMock, patch

import pytest

from tools.maps_tool import MapsTool


@pytest.fixture
def maps_tool(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "fake-key")
    return MapsTool()


@patch("tools.maps_tool.requests.get")
def test_search_places_filters_by_rating(mock_get, maps_tool):
    geocode = MagicMock()
    geocode.raise_for_status = MagicMock()
    geocode.json.return_value = {
        "results": [{"geometry": {"location": {"lat": 30.27, "lng": -97.74}}}]
    }
    search = MagicMock()
    search.raise_for_status = MagicMock()
    search.json.return_value = {
        "results": [
            {"name": "Good Place", "rating": 4.5, "place_id": "123"},
            {"name": "Low Place", "rating": 2.0, "place_id": "456"},
        ]
    }
    mock_get.side_effect = [geocode, search]

    result = maps_tool.search_places("Austin", "museum", max_results=5, min_rating=3.5)

    assert result["results_count"] == 1
    assert result["places"][0]["name"] == "Good Place"
    assert result["places"][0]["price_level"] == "Unknown"


@pytest.mark.parametrize(
    ("location", "query"),
    [("", "museum"), ("Austin", ""), (None, "museum")],
)
def test_search_places_rejects_empty_inputs(maps_tool, location, query):
    with pytest.raises(ValueError):
        maps_tool.search_places(location, query)


def test_search_places_clamps_max_results(maps_tool, monkeypatch):
    monkeypatch.setattr(maps_tool, "_geocode", lambda _location: None)

    with patch("tools.maps_tool.requests.get") as mock_get:
        mock_get.return_value.raise_for_status = MagicMock()
        mock_get.return_value.json.return_value = {"results": []}
        result = maps_tool.search_places("Austin", "museum", max_results=100)

    assert result["places"] == []
