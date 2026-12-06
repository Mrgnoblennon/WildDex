import json
from pathlib import Path
from datetime import date

from animal import Animal
from observation import Observation

# keep downloaded wildlife data separate from personal sightings
CACHE_PATH = Path(__file__).resolve().parent / "wildlife_cache.json"


def load_cache():
    # start with an empty cache if the file is missing or damaged
    try:
        with open(CACHE_PATH, "r") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("Invalid cache format")
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError) as error:
        print(f"Unable to load wildlife cache: {error}")
        return {}


def save_cache(data):
    # write to a temporary file before replacing the existing cache
    try:
        temporary_file = CACHE_PATH.with_suffix(".json.tmp")
        with open(temporary_file, "w") as file:
            json.dump(data, file, indent=4)
        temporary_file.replace(CACHE_PATH)
        return True
    except (OSError, ValueError, TypeError) as error:
        print(f"Unable to save wildlife cache: {error}")
        return False


def animal_data(animal):
    # convert an animal object into data that json can store
    return {
        "id": animal.id,
        "name": animal.name,
        "scientific_name": animal.scientific_name,
        "rank": animal.rank,
        "group": getattr(animal, "group", "Unknown")
    }


def restore_animal(data):
    # rebuild an animal object using its saved attributes
    animal = Animal(data["id"], data["name"], data["scientific_name"], data["rank"])
    animal.group = data.get("group", "Unknown")
    return animal


def cache_observations(location, observations):
    # keep a separate set of observations for each downloaded location
    data = load_cache()
    records = []
    for observation in observations:
        records.append({
            "animal": animal_data(observation.animal),
            "observer": observation.observer,
            "date": observation.date,
            "location": observation.location,
            "latitude": observation.latitude,
            "longitude": observation.longitude,
            "image_urls": observation.image_urls
        })
    data[location] = {"downloaded": date.today().isoformat(), "observations": records}
    return save_cache(data)


def cached_locations():
    # list locations that have been downloaded before
    locations = []
    for name, entry in load_cache().items():
        if isinstance(entry, dict) and entry.get("observations"):
            locations.append(name)
    return sorted(locations)


def load_observations(location):
    # rebuild observations so the existing explorer functions can use them
    observations = []
    try:
        entry = load_cache().get(location, {})
        for record in entry.get("observations", []):
            observations.append(Observation(
                restore_animal(record["animal"]),
                record["observer"], record["date"], record["location"],
                record["latitude"], record["longitude"], record["image_urls"]
            ))
        # mark restored observations so the field guide skips live requests
        for observation in observations:
            observation.offline = True
        return observations, entry.get("downloaded", "Unknown")
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        print(f"Unable to read cached observations: {error}")
        return [], "Unknown"


def search_cached_animals(search_name, sightings):
    # search downloaded species and personal sightings without using the internet
    search_name = search_name.strip().lower()
    animals = {}
    if not search_name:
        return []
    for location in cached_locations():
        observations, downloaded = load_observations(location)
        for observation in observations:
            animals[observation.animal.id] = observation.animal
    for sighting in sightings:
        animals[sighting.animal.id] = sighting.animal

    # use animal ids to avoid duplicate species in the search results
    matches = []
    for animal in animals.values():
        if search_name in animal.name.lower() or search_name in animal.scientific_name.lower():
            matches.append(animal)
    return matches
