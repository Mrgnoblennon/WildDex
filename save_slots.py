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


# simulated records with plausible habitats and approximate locations
# negative ids distinguish unverified demo taxa from live api records
DEMO_SPECIES = [
    (42955, "Quokka", "Setonix brachyurus", "Mammals", "Rottnest Island", -31.995, 115.54, "Feeding beside a walking track"),
    (7070, "Australian Shelduck", "Tadorna tadornoides", "Birds", "Bibra Lake", -32.095, 115.825, "Pair swimming near reeds"),
    (-3, "Shingleback", "Tiliqua rugosa", "Reptiles", "Yanchep", -31.55, 115.69, "Basking beside sandy trail"),
    (-4, "Western Grey Kangaroo", "Macropus fuliginosus", "Mammals", "John Forrest National Park", -31.88, 116.09, "Small mob grazing"),
    (-5, "Splendid Fairywren", "Malurus splendens", "Birds", "Dryandra Woodland", -32.78, 116.9, "Moving through low scrub"),
    (-6, "Motorbike Frog", "Litoria moorei", "Amphibians", "Herdsman Lake", -31.92, 115.81, "Calling near water"),
    (-7, "Australian Painted Lady", "Vanessa kershawi", "Insects", "Kings Park", -31.96, 115.83, "Visiting flowers"),
    (20504, "Emu", "Dromaius novaehollandiae", "Birds", "Kalbarri", -27.81, 114.45, "Walking through open scrub"),
    (-9, "Australian Pelican", "Pelecanus conspicillatus", "Birds", "Mandurah", -32.53, 115.72, "Resting near estuary"),
    (-10, "Bottlenose Dolphin", "Tursiops aduncus", "Mammals", "Monkey Mia", -25.79, 113.72, "Surfacing offshore"),
    (42983, "Koala", "Phascolarctos cinereus", "Mammals", "Kennett River", -38.67, 143.86, "Resting in eucalyptus"),
    (42888, "Eastern Grey Kangaroo", "Macropus giganteus", "Mammals", "Grampians", -37.14, 142.52, "Grazing in clearing"),
    (-13, "Common Wombat", "Vombatus ursinus", "Mammals", "Cradle Mountain", -41.63, 145.95, "Feeding on grass"),
    (-14, "Short-beaked Echidna", "Tachyglossus aculeatus", "Mammals", "Kangaroo Island", -35.94, 136.74, "Searching leaf litter"),
    (-15, "Platypus", "Ornithorhynchus anatinus", "Mammals", "Eungella", -21.17, 148.5, "Swimming at creek surface"),
    (-16, "Laughing Kookaburra", "Dacelo novaeguineae", "Birds", "Blue Mountains", -33.72, 150.31, "Calling from branch"),
    (-17, "Superb Fairywren", "Malurus cyaneus", "Birds", "Canberra", -35.28, 149.11, "Foraging in shrubs"),
    (-18, "Rainbow Lorikeet", "Trichoglossus moluccanus", "Birds", "Brisbane", -27.48, 153.03, "Feeding in flowering tree"),
    (-19, "Sulphur-crested Cockatoo", "Cacatua galerita", "Birds", "Sydney", -33.82, 151.24, "Perched above track"),
    (-20, "Southern Cassowary", "Casuarius casuarius", "Birds", "Mission Beach", -17.87, 146.08, "Walking near rainforest edge"),
    (-21, "Eastern Water Dragon", "Intellagama lesueurii", "Reptiles", "Brisbane River", -27.47, 153.04, "Basking on riverbank"),
    (-22, "Lace Monitor", "Varanus varius", "Reptiles", "Heathcote National Park", -34.12, 150.99, "Climbing tree trunk"),
    (-23, "Frilled Lizard", "Chlamydosaurus kingii", "Reptiles", "Litchfield National Park", -13.12, 130.78, "Resting on tree"),
    (-24, "Australian Green Tree Frog", "Litoria caerulea", "Amphibians", "Darwin", -12.43, 130.84, "Calling after rain"),
    (-25, "Eastern Dwarf Tree Frog", "Litoria fallax", "Amphibians", "Noosa", -26.39, 153.08, "Sitting on reed"),
    (-26, "Ulysses Butterfly", "Papilio ulysses", "Insects", "Daintree", -16.25, 145.42, "Flying near rainforest canopy"),
    (-27, "Monarch", "Danaus plexippus", "Insects", "Gold Coast", -28.02, 153.4, "Feeding on flowers"),
    (-28, "Common Blue-banded Bee", "Amegilla cingulata", "Insects", "Adelaide", -34.92, 138.61, "Visiting garden flowers"),
    (-29, "Australian Magpie", "Gymnorhina tibicen", "Birds", "Melbourne", -37.83, 144.98, "Foraging on lawn"),
    (-30, "Little Penguin", "Eudyptula minor", "Birds", "Phillip Island", -38.51, 145.15, "Near coastal burrows"),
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
            # choose different species and locations for each demo collection
            species_index = index if number == 2 else (index + 5) % len(DEMO_SPECIES)
            taxon_id, name, scientific, group, location, latitude, longitude, report = DEMO_SPECIES[species_index]
            animal = Animal(taxon_id, name, scientific, "species")
            animal.group = group
            recorded = (date.today() - timedelta(days=count - index)).isoformat()
            sighting = Sighting(index + 1, animal, "", recorded, latitude,
                                longitude, "Simulated: " + report, location)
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
