
import json
from pathlib import Path

from player import Player


# handle loading and saving player progress
class PlayerManager:
    def __init__(self, file_path=None):
        # player data stored in the project folder
        self.file_path = Path(__file__).resolve().parent / "player.json"
        # use the selected save slot when a path is provided
        if file_path is not None:
            self.file_path = Path(file_path)

        # load the existing player
        self.player = self.load_player()

    def load_player(self):
        # create a default player
        player = Player("Explorer")

        # use the default player if the app has no saved progress yet
        if not self.file_path.exists():
            return player

        try:
            # read the saved json data into a dictionary
            with open(self.file_path, "r") as file:
                data = json.load(file)

            # restore saved player progress
            player.username = data["username"]
            player.level = data["level"]
            player.xp = data["xp"]
            # convert the saved list back into a set to prevent duplicate discoveries
            player.discovered_species = set(
                data["discovered_species"]
            )

            return player

        # keep the app running if the saved file cannot be read
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            print(f"Error loading player: {error}")
            return player

    def save_player(self):
        # convert player data into a dictionary
        data = {
            "username": self.player.username,
            "level": self.player.level,
            "xp": self.player.xp,
            # json cannot store sets directly so convert the discoveries to a list
            "discovered_species": list(
                self.player.discovered_species
            )
        }

        try:
            # write to a temporary file first
            temporary_file = self.file_path.with_suffix(".json.tmp")

            with open(temporary_file, "w") as file:
                json.dump(data, file, indent=4)

            # only replace the original save once the new data has been written
            temporary_file.replace(self.file_path)
            return True

        except (OSError, TypeError, ValueError) as error:
            print(f"Error saving player: {error}")
            return False
