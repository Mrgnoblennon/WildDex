from pathlib import Path
from shutil import copy2
from player_manager import PlayerManager
from wilddex_manager import WildDexManager

ROOT = Path(__file__).resolve().parent


def slot_folder(number):
    # keep each players progress and sightings in a separate folder
    return ROOT / "saves" / f"player_{number}"


def migrate_legacy():
    # copy old saves into slot one without deleting or overwriting existing data
    folder = slot_folder(1)
    if (folder / "player.json").exists() or (folder / "sightings.json").exists():
        return
    for name in ("sightings.json", "player.json"):
        original = ROOT / name
        if original.exists():
            folder.mkdir(parents=True, exist_ok=True)
            copy2(original, folder / name)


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
