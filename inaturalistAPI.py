
import requests
import folium
from pathlib import Path

from animal import Animal
from observation import Observation

# api url
url = "https://api.inaturalist.org/v1/observations"

# added arguments to change data retrieval
params = {
    "taxon_id": 1,
    "per_page": 200,
    "lat": -31.9965,
    "lng": 115.5404,
    "radius": 7
}



def fetch_observations(latitude=-31.9965, longitude=115.5404, radius=7):
    # keep collection of each individual observation object
    observations = []
    # copy the default settings so changing the location does not change the original dictionary
    search_params = params.copy()
    search_params["lat"] = latitude
    search_params["lng"] = longitude
    search_params["radius"] = radius
    try:
        print("Connection started...")

        # send the location and search settings to the api with a timeout
        response = requests.get(url, params=search_params, timeout=10)
        # raise an error if the server returns an unsuccessful http status
        response.raise_for_status()
        data = response.json()

        # skip observations that do not have the species or coordinate data needed by the app
        for result in data["results"]:
            if (
                result.get("species_guess") is not None
                and result.get("taxon") is not None
                and result.get("geojson") is not None
            ):
                # geojson stores longitude first and latitude second
                coordinates = result["geojson"]["coordinates"]
                latitude = coordinates[1]
                longitude = coordinates[0]

                # create an animal object using the species details returned by the api
                new_animal = Animal(
                    result["taxon"]["id"],
                    result.get("species_guess"),
                    result["taxon"]["name"],
                    result["taxon"]["rank"]
                )

                # translate scientific animal group names into labels used by the field guide
                groups = {
                    "Aves": "Birds",
                    "Mammalia": "Mammals",
                    "Reptilia": "Reptiles",
                    "Amphibia": "Amphibians",
                    "Insecta": "Insects",
                    "Arachnida": "Arachnids",
                    "Actinopterygii": "Fish",
                    "Mollusca": "Molluscs",
                    "Plantae": "Plants",
                    "Fungi": "Fungi"
                }

                iconic_group = result["taxon"].get(
                    "iconic_taxon_name"
                )

                # use other as the group if the api category is not recognised
                new_animal.group = groups.get(
                    iconic_group, "Other"
                )               

                image_urls = []

                # request larger versions of the observation photos instead of square thumbnails
                for photo in result.get("photos", []):
                    image_url = photo["url"].replace("square", "large")
                    image_urls.append(image_url)

                # combine the animal object with the observer, location and photo details
                new_observation = Observation(
                    new_animal,
                    result.get("user", {}).get("login", "Unknown"),
                    result.get("observed_on"),
                    result.get("place_guess"),
                    latitude,
                    longitude,
                    image_urls
                )

                observations.append(new_observation)

    except (requests.exceptions.RequestException, ValueError, KeyError, TypeError, IndexError) as error:
        print(f"Connection or API data error: {error}")
        # discard incomplete downloads so they cannot replace a valid cache
        observations = []

    else:
        print("Connection successful!")

    # run this whether the request succeeds or fails
    finally:
        print("Connection over")

    return observations


# search the species database directly without needing a location
def find_animals(search_name):
    animals = []
    search_params = {
        "q": search_name,
        "taxon_id": 1,
        "rank": "species",
        "is_active": True,
        "per_page": 20
    }
    groups = {
        "Aves": "Birds", "Mammalia": "Mammals",
        "Reptilia": "Reptiles", "Amphibia": "Amphibians",
        "Insecta": "Insects", "Arachnida": "Arachnids",
        "Actinopterygii": "Fish", "Mollusca": "Molluscs"
    }
    try:
        response = requests.get("https://api.inaturalist.org/v1/taxa",
                                params=search_params, timeout=10)
        response.raise_for_status()
        # turn each matching species into an animal object
        for result in response.json()["results"]:
            animal = Animal(result["id"],
                            result.get("preferred_common_name") or result["name"],
                            result["name"], result["rank"])
            animal.group = groups.get(result.get("iconic_taxon_name"), "Other")
            animals.append(animal)
    except (requests.exceptions.RequestException, ValueError, KeyError, TypeError) as error:
        print(f"Unable to search for animals: {error}")
        return []
    return animals


def search_species(observations, search_name):
    # convert search to lowercase and remove spaces
    search_name = search_name.strip().lower()

    # count sightings for each species
    species_count = {}

    for observation in observations:
        name = observation.animal.name.lower()

        # increase the count for an existing species or start its count at one
        if name in species_count:
            species_count[name] += 1
        else:
            species_count[name] = 1

    # find number of matching sightings
    count = species_count.get(search_name, 0)

    return count



def generate_map(observations):
    # use the first observation as the starting position of the map
    first = observations[0]

    wildlife_map = folium.Map(
        location=[first.latitude, first.longitude],
        zoom_start=10
    )

    # add a marker for each observation
    for observation in observations:
        popup = f"<b>{observation.animal.name}</b>"

        # add animal image if available
        if observation.image_urls:
            popup += (
                f'<p><img src="{observation.image_urls[0]}" '
                f'width="200"></p>'
            )

        # place a marker at the observation coordinates with a clickable popup
        folium.Marker(
            location=[
                observation.latitude,
                observation.longitude
            ],
            popup=folium.Popup(popup, max_width=250)
        ).add_to(wildlife_map)

    # save map as html
    output_folder = Path(__file__).resolve().parent / "generated"
    # create the output folder if it does not already exist
    output_folder.mkdir(exist_ok=True)

    output_file = output_folder / "wilddex_map.html"
    wildlife_map.save(str(output_file))
    print("WildDex map generated successfully!")


def main():
    # retrieve observations from inaturalist
    observations = fetch_observations()

    # check if observations were retrieved
    if not observations:
        print("No observations found.")
        return

    # display retrieved observations
    print("----------------------------------")

    for observation in observations:
        print(
            f"ID: {observation.animal.id}, "
            f"Name: {observation.animal.name} | "
            f"Lat: {observation.latitude}, "
            f"Long: {observation.longitude}"
        )

    print("----------------------------------")
    print(f"Total observations: {len(observations)}")

    # generate wildlife map
    generate_map(observations)


# only run the standalone demo when this file is executed directly
if __name__ == "__main__":
    main()


