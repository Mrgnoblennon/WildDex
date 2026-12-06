from pathlib import Path
import requests
from time import sleep
from datetime import date, timedelta
from animal import Animal
from sighting import Sighting
from player_manager import PlayerManager
from wilddex_manager import WildDexManager

ROOT = Path(__file__).resolve().parent


def slot_folder(number):
    # keep each players progress and sightings in a separate folder
    return ROOT / "saves" / f"player_{number}"


# simulated records with plausible habitats and approximate locations
# negative ids distinguish unverified demo taxa from live api records
DEMO_SPECIES = [
    (-101, "Australian Magpie", "Gymnorhina tibicen", "Birds", "Coolbellup", -32.0815, 115.8065, "Foraging on park lawn"),
    (-102, "Rainbow Lorikeet", "Trichoglossus moluccanus", "Birds", "Coolbellup", -32.0831, 115.8092, "Feeding in flowering gum"),
    (-103, "Common Blue-banded Bee", "Amegilla cingulata", "Insects", "Coolbellup", -32.0822, 115.8078, "Visiting flowers"),
    (7070, "Australian Shelduck", "Tadorna tadornoides", "Birds", "Bibra Lake", -32.0935, 115.824, "Swimming on lake"),
    (-104, "Motorbike Frog", "Litoria moorei", "Amphibians", "Bibra Lake Reserve", -32.0918, 115.8279, "Calling near reeds"),
    (-105, "Australian Pelican", "Pelecanus conspicillatus", "Birds", "Bibra Lake", -32.0971, 115.8231, "Swimming in open water"),
    (-106, "Splendid Fairywren", "Malurus splendens", "Birds", "Bibra Lake Reserve", -32.0964, 115.8291, "Foraging in scrub"),
    (42955, "Quokka", "Setonix brachyurus", "Mammals", "Rottnest Island – Oliver Hill", -32.0103, 115.5218, "Feeding near track"),
    (-107, "King's Skink", "Egernia kingii", "Reptiles", "Rottnest Island – Wadjemup Hill", -32.0088, 115.5077, "Basking beside rocks"),
    (-108, "Osprey", "Pandion haliaetus", "Birds", "Rottnest Island – West End", -32.0245, 115.4519, "Flying above coastal heath"),
    (-109, "Australian Painted Lady", "Vanessa kershawi", "Insects", "Kings Park", -31.9618, 115.8334, "Visiting flowers"),
    (-110, "New Holland Honeyeater", "Phylidonyris novaehollandiae", "Birds", "Kings Park", -31.9649, 115.8339, "Feeding on banksia"),
    (-111, "Western Wattlebird", "Anthochaera lunulata", "Birds", "Kings Park", -31.9589, 115.8346, "Calling from canopy"),
    (-112, "Shingleback", "Tiliqua rugosa", "Reptiles", "Kings Park", -31.967, 115.8308, "Basking on sandy track"),
    (-113, "Galah", "Eolophus roseicapilla", "Birds", "Kings Park", -31.9574, 115.8371, "Feeding on grass"),
    (-114, "Australian Ringneck", "Barnardius zonarius", "Birds", "Kings Park", -31.963, 115.8296, "Perched in gum tree"),
    (-115, "Western Spinebill", "Acanthorhynchus superciliosus", "Birds", "Kings Park", -31.9657, 115.8355, "Feeding on nectar"),
    (-116, "Australian Raven", "Corvus coronoides", "Birds", "Kings Park", -31.9604, 115.8375, "Calling from branch"),
    (-117, "Australian Admiral", "Vanessa itea", "Insects", "Kings Park", -31.9681, 115.8331, "Flying along bush track"),
    (-118, "Laughing Kookaburra", "Dacelo novaeguineae", "Birds", "Kings Park", -31.9628, 115.8359, "Perched above path"),
    (-119, "Silver Gull", "Chroicocephalus novaehollandiae", "Birds", "North Fremantle foreshore", -32.0387, 115.7554, "Flying over river"),
    (-120, "Little Pied Cormorant", "Microcarbo melanoleucos", "Birds", "North Fremantle – Swan River", -32.0391, 115.7573, "Diving for fish"),
    (-121, "Australian Darter", "Anhinga novaehollandiae", "Birds", "North Fremantle – Swan River", -32.0395, 115.7561, "Swimming near shore"),
    (-122, "Bottlenose Dolphin", "Tursiops aduncus", "Mammals", "North Fremantle – Swan River", -32.0401, 115.7578, "Surfacing in river"),
    (-123, "Pied Cormorant", "Phalacrocorax varius", "Birds", "North Fremantle – Swan River", -32.0389, 115.7584, "Fishing in river"),
    (-124, "Pacific Black Duck", "Anas superciliosa", "Birds", "North Fremantle – Swan River", -32.0384, 115.7578, "Swimming near bank"),
    (-105, "Australian Pelican", "Pelecanus conspicillatus", "Birds", "North Fremantle – Swan River", -32.0404, 115.7558, "Gliding across river"),
    (42955, "Quokka", "Setonix brachyurus", "Mammals", "Rottnest Island – Bare Hill", -31.9999, 115.5035, "Resting in shade"),
    (-107, "King's Skink", "Egernia kingii", "Reptiles", "Rottnest Island – Tree Hill", -32.0198, 115.5305, "Sheltering beside rocks"),
    (-125, "Australian Fairy Tern", "Sternula nereis", "Birds", "Rottnest Island – Geordie Bay", -31.9898, 115.5225, "Flying over bay"),
    (-126, "Crested Tern", "Thalasseus bergii", "Birds", "Rottnest Island – Salmon Bay", -32.0212, 115.5164, "Flying over water"),
    (-127, "White-fronted Chat", "Epthianura albifrons", "Birds", "Rottnest Island – Forbes Hill", -32.0027, 115.5179, "Foraging in low scrub"),
    (-128, "Australian Sea Lion", "Neophoca cinerea", "Mammals", "Rottnest Island – offshore West End", -32.027, 115.444, "Swimming offshore"),
    (-129, "Singing Honeyeater", "Gavicalis virescens", "Birds", "Rottnest Island – White Hill", -32.014, 115.489, "Calling from coastal shrubs"),
    (-130, "Welcome Swallow", "Hirundo neoxena", "Birds", "Rottnest Island – Kingston", -32.008, 115.549, "Flying above open ground"),
]


def reference_photo(scientific, fallback_id):
    # find the exact species and an openly licensed reference photograph
    try:
        response = requests.get("https://api.inaturalist.org/v1/taxa",
                                params={"q": scientific, "rank": "species", "is_active": "true"},
                                timeout=5)
        response.raise_for_status()
        for taxon in response.json().get("results", []):
            if taxon.get("name", "").lower() != scientific.lower():
                continue
            photo = taxon.get("default_photo") or {}
            url = photo.get("medium_url") or photo.get("url") or ""
            licence = photo.get("license_code")
            credit = photo.get("attribution") or ""
            if url.startswith("https://") and licence in ("cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa", "cc-by-nd", "cc-by-nc-nd") and credit:
                return taxon["id"], url, "Reference photo: " + credit + " | https://www.inaturalist.org/taxa/" + str(taxon["id"])
            return taxon["id"], "", ""
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return fallback_id, "", ""


def seed_demo_players():
    # reuse species lookups across both demo collections
    references = {}
    # leave slot one available and never overwrite an existing save
    for number, username, count in [(2, "Chase", 10), (3, "Brooke", 25)]:
        folder = slot_folder(number)
        if (folder / "player.json").exists() or (folder / "sightings.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        player_manager, manager = load_slot(number)
        player = player_manager.player
        player.username = username
        print(f"Preparing reference photos for {username}...")
        for index in range(count):
            # choose different species and locations for each demo collection
            species_index = index if number == 2 else index + 10
            taxon_id, name, scientific, group, location, latitude, longitude, report = DEMO_SPECIES[species_index]
            if scientific not in references:
                references[scientific] = reference_photo(scientific, taxon_id)
                sleep(1)
            taxon_id, image, credit = references[scientific]
            animal = Animal(taxon_id, name, scientific, "species")
            animal.group = group
            recorded = (date.today() - timedelta(days=count - index)).isoformat()
            notes = "Simulated: " + report
            if credit:
                notes += " | " + credit
            sighting = Sighting(index + 1, animal, image, recorded, latitude,
                                longitude, notes, location)
            manager.sightings.append(sighting)
            # calculate progress using the same rules as normal sightings
            if animal.id in player.discovered_species:
                player.gain_xp(10)
            else:
                player.discovered_species.add(animal.id)
                player.gain_xp(50)
        if not manager.save_sightings() or not player_manager.save_player():
            raise OSError("Unable to save demo player")


def load_slot(number):
    # load both managers using the same save folder
    folder = slot_folder(number)
    return PlayerManager(folder / "player.json"), WildDexManager(folder / "sightings.json")


def shared_sightings():
    # collect saved sightings for viewing only, without changing player progress
    players = []
    for number in range(1, 4):
        folder = slot_folder(number)
        if (folder / "player.json").exists() or (folder / "sightings.json").exists():
            player_manager, manager = load_slot(number)
            players.append((number, player_manager.player.username, manager.sightings))
    return players
