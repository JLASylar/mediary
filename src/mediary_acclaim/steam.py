"""Steam store: review totals and the Metacritic score Valve lists for an app (no key)."""

import requests

REVIEWS = "https://store.steampowered.com/appreviews/{app_id}"
DETAILS = "https://store.steampowered.com/api/appdetails"
TIMEOUT = 10
HEADERS = {"User-Agent": "Mediary/1.0 (self-hosted media tracker)"}


def reviews(app_id, session=None):
    """Return what the store says: any of ``percent``, ``total``, ``metacritic``, ``metacritic_url``.

    The review summary endpoint answers with a redirect from some networks; the
    app-details endpoint still gives the Metacritic score and the review total.
    """
    if not str(app_id or "").isdigit():
        return {}
    http = session or requests
    out = {"app_id": str(app_id)}
    try:
        response = http.get(REVIEWS.format(app_id=app_id), timeout=TIMEOUT, headers=HEADERS, allow_redirects=False,
                            params={"json": 1, "language": "all", "purchase_type": "all", "num_per_page": 0})
        summary = (response.json().get("query_summary") or {}) if response.status_code == 200 else {}  # noqa: PLR2004
        total = int(summary.get("total_reviews") or 0)
        if total > 0:
            out.update(total=total, percent=round(int(summary.get("total_positive") or 0) / total * 100))
    except (requests.RequestException, ValueError, AttributeError):
        pass
    try:
        response = http.get(DETAILS, timeout=TIMEOUT, headers=HEADERS,
                            params={"appids": app_id, "filters": "metacritic,recommendations"})
        data = ((response.json() or {}).get(str(app_id)) or {}).get("data") or {}
        if isinstance(data, dict):
            score = (data.get("metacritic") or {}).get("score")
            if score:
                out.update(metacritic=int(score), metacritic_url=str((data.get("metacritic") or {}).get("url") or "").split("?")[0])
            if not out.get("total") and (data.get("recommendations") or {}).get("total"):
                out["recommendations"] = int(data["recommendations"]["total"])
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        pass
    return out if len(out) > 1 else {}
