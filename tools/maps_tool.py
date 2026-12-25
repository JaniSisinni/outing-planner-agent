"""
maps_tool.py — Google Maps Places API integration.
"""

import os
from functools import lru_cache

import requests


class MapsTool:
    GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
    PLACES_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    MAPS_BASE = "https://www.google.com/maps/search/?api=1"

    def __init__(self):
        self.api_key = os.getenv("GOOGLE_MAPS_API_KEY")
        if not self.api_key:
            raise RuntimeError("GOOGLE_MAPS_API_KEY is not configured")

    def search_places(
        self,
        location: str,
        query: str,
        max_results: int = 5,
        min_rating: float = 3.5,
    ) -> dict:
        """Search for places by query near a location."""
        if not isinstance(location, str) or not location.strip():
            raise ValueError("Location must not be empty")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty")
        if not isinstance(max_results, int) or isinstance(max_results, bool):
            raise ValueError("max_results must be an integer")
        max_results = min(max(max_results, 1), 10)
        if not isinstance(min_rating, (int, float)) or isinstance(min_rating, bool):
            raise ValueError("min_rating must be numeric")
        min_rating = min(max(float(min_rating), 0), 5)
        coords = self._geocode(location)

        params = {
            "query": f"{query} in {location}",
            "key": self.api_key,
        }
        if coords:
            params["location"] = f"{coords['lat']},{coords['lng']}"
            params["radius"] = 5000  # 5 km radius

        resp = requests.get(self.PLACES_URL, params=params, timeout=10)
        resp.raise_for_status()
        results = resp.json().get("results", [])

        places = []
        for place in results[:max_results]:
            rating = place.get("rating", 0)
            if rating < min_rating:
                continue

            place_id = place.get("place_id", "")
            name = requests.utils.quote(place["name"])
            maps_url = (
                f"{self.MAPS_BASE}&query={name}&query_place_id={place_id}"
            )

            places.append({
                "name": place.get("name"),
                "address": place.get("formatted_address"),
                "rating": rating,
                "user_ratings_total": place.get("user_ratings_total", 0),
                "price_level": self._price_label(place.get("price_level")),
                "open_now": place.get("opening_hours", {}).get("open_now"),
                "maps_url": maps_url,
            })

        return {
            "query": query,
            "location": location,
            "results_count": len(places),
            "places": places,
        }

    @lru_cache(maxsize=128)
    def _geocode(self, location: str) -> dict | None:
        resp = requests.get(
            self.GEOCODE_URL,
            params={"address": location, "key": self.api_key},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("results"):
            return data["results"][0]["geometry"]["location"]
        return None

    @staticmethod
    def _price_label(level: int | None) -> str:
        return {0: "Free", 1: "$", 2: "$$", 3: "$$$", 4: "$$$$"}.get(level, "Unknown")
