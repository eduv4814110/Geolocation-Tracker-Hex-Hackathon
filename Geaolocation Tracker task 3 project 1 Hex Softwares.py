#!/usr/bin/env python3
"""
ip_to_map.py

Fetch geolocation for an IP address and display it on an interactive map.

Usage examples:
    # Auto-detect public IP, look up and open map:
    python ip_to_map.py

    # Use a specific IP:
    python ip_to_map.py --ip 8.8.8.8

    # Save under a custom filename:
    python ip_to_map.py --ip 8.8.8.8 --out google-dns-map.html
"""

from __future__ import annotations
import argparse
import pathlib
import webbrowser
from typing import Optional, Dict, Any

# Third-party
import requests

# --- Configuration: endpoints used in this script ---
IPIFY_API = "https://api.ipify.org?format=json"       # returns {"ip":"x.x.x.x"}
IPAPI_CO = "https://ipapi.co/{ip}/json/"              # endpoint for specific IP
IPAPI_CO_SELF = "https://ipapi.co/json/"              # endpoint for caller


# -------------------------
# Helpers: network requests
# -------------------------
def get_public_ip(timeout: float = 5.0) -> Optional[str]:
    """Get the machine's public IP using ipify. Returns IP string or None on failure."""
    try:
        r = requests.get(IPIFY_API, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        return data.get("ip")
    except Exception as exc:
        print(f"[warning] failed to get public IP from ipify: {exc}")
        return None


def geolocate_ip(ip: Optional[str], timeout: float = 6.0) -> Dict[str, Any]:
    """Query ipapi.co for geolocation. Returns dict or raises RuntimeError."""
    url = IPAPI_CO.format(ip=ip) if ip else IPAPI_CO_SELF
    try:
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        data = r.json()
    except Exception as exc:
        raise RuntimeError(f"Failed to query geolocation service: {exc}") from exc

    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"Geolocation service error: {data.get('reason') or data}")

    if not any(data.get(k) for k in ("latitude", "lat")) or not any(data.get(k) for k in ("longitude", "lon")):
        raise RuntimeError(f"Geolocation response missing coordinates: {data!r}")

    return data


# -------------------------
# Build & open map (Leaflet + HTML)
# -------------------------
def create_map_and_open(lat: float, lon: float, popup_html: str, out_file: str = "ip_location_map.html") -> str:
    """Create a standalone HTML file with Leaflet.js and open it in the default browser."""
    out_path = pathlib.Path(out_file).expanduser().resolve()

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>IP Geolocation Map</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
  <style>
    #map {{ height: 100vh; width: 100%; }}
  </style>
</head>
<body>
<div id="map"></div>
<script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
<script>
  var map = L.map('map').setView([{lat}, {lon}], 12);
  L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
    attribution: '© OpenStreetMap contributors'
  }}).addTo(map);
  L.marker([{lat}, {lon}]).addTo(map)
    .bindPopup({popup_html!r})
    .openPopup();
</script>
</body>
</html>"""

    out_path.write_text(html_content, encoding="utf-8")
    webbrowser.open_new_tab(out_path.as_uri())
    return str(out_path)


# -------------------------
# Utility: extract coords & popup
# -------------------------
def extract_coords_and_build_popup(data: Dict[str, Any]) -> tuple[float, float, str]:
    """Extract (lat, lon) and build popup HTML string."""
    lat = data.get("latitude") or data.get("lat")
    lon = data.get("longitude") or data.get("lon")

    if lat is None or lon is None:
        raise RuntimeError("Could not find latitude/longitude in geolocation response.")

    lat, lon = float(lat), float(lon)

    ip = data.get("ip") or "unknown"
    city = data.get("city") or ""
    region = data.get("region") or ""
    country = data.get("country_name") or data.get("country") or ""
    org = data.get("org") or data.get("org_name") or data.get("asn") or data.get("isp") or ""
    timezone = data.get("timezone") or ""

    popup_html = (
        f"<b>IP:</b> {ip}<br>"
        f"<b>Location:</b> {city}, {region}, {country}<br>"
        f"<b>Coordinates:</b> {lat:.6f}, {lon:.6f}<br>"
        f"<b>ISP / Org:</b> {org}<br>"
        f"<b>Timezone:</b> {timezone}"
    )
    return lat, lon, popup_html


# -------------------------
# CLI entrypoint
# -------------------------
def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Geolocate an IP address and show it on a map (HTML).")
    parser.add_argument("--ip", "-i", help="IP address to lookup (if omitted, auto-detect public IP).")
    parser.add_argument("--out", "-o", default="ip_location_map.html", help="Output HTML filename for the map.")
    args = parser.parse_args(argv)

    ip = args.ip
    if not ip:
        print("No IP provided — attempting to auto-detect your public IP via ipify...")
        ip = get_public_ip()
        if not ip:
            print("[warning] Could not fetch public IP; falling back to ipapi self-check.")
            ip = None
        else:
            print(f"Detected public IP: {ip}")

    try:
        geo = geolocate_ip(ip)
    except Exception as exc:
        print(f"[error] Geolocation failed: {exc}")
        return 2

    try:
        lat, lon, popup = extract_coords_and_build_popup(geo)
    except Exception as exc:
        print(f"[error] Could not extract coordinates: {exc}")
        return 3

    try:
        out_path = create_map_and_open(lat, lon, popup, out_file=args.out)
    except Exception as exc:
        print(f"[error] Failed to create/open map: {exc}")
        return 4

    print(f"Map saved and opened: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
