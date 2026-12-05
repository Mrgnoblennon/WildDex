# retrieve conservation listings for inaturalist taxa

import requests

# match conservation status codes to readable names
STATUS_NAMES = {
    "LC": "Least Concern",
    "NT": "Near Threatened",
    "VU": "Vulnerable",
    "EN": "Endangered",
    "CR": "Critically Endangered",
    "EW": "Extinct in the Wild",
    "EX": "Extinct",
    "DD": "Data Deficient",
    "NE": "Not Evaluated",
}

# categories considered threatened under the iucn classification
THREATENED = {"VU", "EN", "CR"}


def get_conservation_status(taxon_id):
    # request conservation information using the animal's taxon id
    url = f"https://api.inaturalist.org/v1/taxa/{taxon_id}"

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        # return an empty list if the api has no matching taxon
        results = data.get("results", [])
        if not results:
            return []

        taxon = results[0]
        listings = []

        # check each conservation listing separately as a species can have multiple listings
        for entry in taxon.get("conservation_statuses", []):
            if not isinstance(entry, dict):
                continue

            # normalise the status code and provide a fallback if the authority is missing
            code = str(entry.get("status") or "").upper()
            authority = entry.get("authority") or "Unspecified"
            place = entry.get("place")

            # only interpret recognised iucn category codes.
            if code not in STATUS_NAMES:
                continue

            # use the place details to distinguish global listings from regional ones
            region = "Global" if place is None else (
                place.get("display_name") or place.get("name")
                if isinstance(place, dict) else "Regional"
            )

            # store the readable status alongside its authority and region
            listings.append({
                "code": code,
                "name": STATUS_NAMES[code],
                "authority": authority,
                "region": region,
                "threatened": code in THREATENED,
            })

        return listings

    # return no listings if the request or data processing fails
    except (requests.RequestException, ValueError, TypeError, KeyError):
        return []
