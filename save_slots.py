from pathlib import Path
from datetime import date, timedelta
from animal import Animal
from sighting import Sighting
from player_manager import PlayerManager
from wilddex_manager import WildDexManager

ROOT = Path(__file__).resolve().parent


def slot_folder(number):
    # keep each players progress and sightings in a separate folder
    return ROOT / "saves" / f"player_{number}"


# example species use real taxon ids rather than placeholder ids
DEMO_SPECIES = [
    (42955, "Quokka", "Setonix brachyurus", "Mammals", "Rottnest Island", -31.995, 115.54),
    (42983, "Koala", "Phascolarctos cinereus", "Mammals", "Blue Mountains", -33.72, 150.31),
    (7070, "Australian Shelduck", "Tadorna tadornoides", "Birds", "Bibra Lake", -32.095, 115.825),
    (2413, "Laughing Kookaburra", "Dacelo novaeguineae", "Birds", "Kings Park", -31.96, 115.83),
    (20504, "Emu", "Dromaius novaehollandiae", "Birds", "Yanchep National Park", -31.55, 115.68),
]


def seed_demo_players():
    # leave slot one available and never overwrite an existing save
    for number, username, count in [(2, "Chase", 10), (3, "Brooke", 25)]:
        folder = slot_folder(number)
        if (folder / "player.json").exists() or (folder / "sightings.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        player_manager, manager = load_slot(number)
        player = player_manager.player
        player.username = username
        for index in range(count):
            # vary the locations slightly for repeat sightings and mark all records as examples
            taxon_id, name, scientific, group, location, latitude, longitude = DEMO_SPECIES[index % len(DEMO_SPECIES)]
            animal = Animal(taxon_id, name, scientific, "species")
            animal.group = group
            recorded = (date.today() - timedelta(days=count - index)).isoformat()
            offset = (index // len(DEMO_SPECIES)) * 0.001
            sighting = Sighting(index + 1, animal, "", recorded, latitude + offset,
                                longitude + offset, "Demonstration sighting (simulated)", location)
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
