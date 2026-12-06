
import unittest

from animal import Animal
from player import Player

import tempfile
from pathlib import Path
from wilddex_manager import WildDexManager
from sighting import Sighting

import requests
from unittest.mock import patch, Mock
from inaturalistAPI import fetch_observations, search_species, find_animals

# check that animal objects store and return the expected details
class TestAnimal(unittest.TestCase):

    def test_animal_attributes(self):
        # create an animal
        animal = Animal(
            1,
            "Quokka",
            "Setonix brachyurus",
            "species"
        )

        # check the animal's attributes
        self.assertEqual(animal.id, 1)
        self.assertEqual(animal.name, "Quokka")
        self.assertEqual(animal.scientific_name, "Setonix brachyurus")
        self.assertEqual(animal.rank, "species")

    def test_animal_get_info(self):
        animal = Animal(
            1,
            "Quokka",
            "Setonix brachyurus",
            "species"
        )

        expected = "1, Quokka, Setonix brachyurus, species"

        self.assertEqual(animal.get_info(), expected)


# check starting values, xp and discovery rewards
class TestPlayer(unittest.TestCase):

    def test_player_creation(self):
        # create a new player
        player = Player("Explorer")

        self.assertEqual(player.username, "Explorer")
        self.assertEqual(player.xp, 0)
        self.assertEqual(player.level, 1)
        self.assertEqual(player.discovered_species, set())

    # check that ranks change when the player reaches a milestone
    def test_player_rank(self):
        player = Player("Explorer")
        self.assertEqual(player.get_rank(), "Beginner Explorer")
        player.gain_xp(400)
        self.assertEqual(player.get_rank(), "Experienced Naturalist")

    def test_gain_xp(self):
        player = Player("Explorer")

        player.gain_xp(50)

        self.assertEqual(player.xp, 50)
        self.assertEqual(player.level, 1)

    # check that leftover xp carries over after levelling up
    def test_level_up(self):
        player = Player("Explorer")

        player.gain_xp(120)

        self.assertEqual(player.level, 2)
        self.assertEqual(player.xp, 20)

    def test_new_species_discovery(self):
        player = Player("Explorer")
        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")

        player.discover_animal(animal)

        self.assertEqual(player.xp, 50)
        self.assertIn(1, player.discovered_species)

    # check that repeat discoveries award less xp without duplicating species
    def test_repeat_species_discovery(self):
        player = Player("Explorer")
        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")

        player.discover_animal(animal)
        player.discover_animal(animal)

        self.assertEqual(player.xp, 60)
        self.assertEqual(len(player.discovered_species), 1)


# test sighting management without touching the real collection
class TestWildDexManager(unittest.TestCase):

    def setUp(self):
        # create a temporary folder for test data
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "sightings.json"

        # bypass init so the manager does not load the real sightings file
        self.manager = WildDexManager.__new__(WildDexManager)
        self.manager.sightings = []
        self.manager.file_path = self.file_path

        # create a test animal and sighting
        self.animal = Animal(
            1, "Quokka", "Setonix brachyurus", "species"
        )

        self.sighting = Sighting(
            1,
            self.animal,
            "quokka.jpg",
            "2026-11-22",
            -31.995,
            115.54,
            "Test sighting"
        )

    def tearDown(self):
        # delete temporary test files
        self.temp_dir.cleanup()

    def test_add_sighting(self):
        self.manager.add_sighting(self.sighting)

        self.assertEqual(len(self.manager.sightings), 1)
        self.assertEqual(self.manager.sightings[0].animal.name, "Quokka")

    def test_save_and_load(self):
        self.manager.add_sighting(self.sighting)

        # create another manager using the same test file
        new_manager = WildDexManager.__new__(WildDexManager)
        new_manager.sightings = []
        new_manager.file_path = self.file_path

        new_manager.load_sightings()

        self.assertEqual(len(new_manager.sightings), 1)
        self.assertEqual(new_manager.sightings[0].animal.name, "Quokka")

    # check that the selected location and its coordinates survive saving and loading
    def test_location_persistence(self):
        self.sighting.location = "Rottnest Island"
        self.assertTrue(self.manager.add_sighting(self.sighting))
        self.manager.load_sightings()
        saved = self.manager.sightings[0]
        self.assertEqual(saved.location, "Rottnest Island")
        self.assertEqual(saved.latitude, -31.995)
        self.assertEqual(saved.longitude, 115.54)

    # keep the animal group available for collection statistics and achievements
    def test_group_persistence(self):
        self.animal.group = "Mammals"
        self.assertTrue(self.manager.add_sighting(self.sighting))
        self.manager.load_sightings()
        self.assertEqual(self.manager.sightings[0].animal.group, "Mammals")

    # check that editing notes does not change the original discovery
    def test_edit_notes(self):
        self.assertTrue(self.manager.add_sighting(self.sighting))
        self.assertTrue(self.manager.edit_sighting(1, {"notes": "Near the beach"}))
        self.manager.load_sightings()
        saved = self.manager.sightings[0]
        self.assertEqual(saved.notes, "Near the beach")
        self.assertEqual(saved.animal.id, 1)
        self.assertEqual(saved.animal.name, "Quokka")
        self.assertEqual(saved.date, "2026-11-22")
        self.assertEqual(saved.latitude, -31.995)
        self.assertEqual(saved.longitude, 115.54)

    # allow the player to remove their notes without deleting the sighting
    def test_clear_notes(self):
        self.assertTrue(self.manager.add_sighting(self.sighting))
        self.assertTrue(self.manager.edit_sighting(1, {"notes": ""}))
        self.manager.load_sightings()
        self.assertEqual(self.manager.sightings[0].notes, "")

    def test_duplicate_id(self):
        self.manager.add_sighting(self.sighting)
        self.manager.add_sighting(self.sighting)

        self.assertEqual(len(self.manager.sightings), 1)

    def test_edit_sighting(self):
        self.manager.add_sighting(self.sighting)

        result = self.manager.edit_sighting(
            1, {"animal_name": "Updated Quokka"}
        )

        self.assertTrue(result)
        self.assertEqual(
            self.manager.sightings[0].animal.name,
            "Updated Quokka"
        )

    def test_delete_sighting(self):
        self.manager.add_sighting(self.sighting)

        result = self.manager.delete_sighting(1)

        self.assertTrue(result)
        self.assertEqual(len(self.manager.sightings), 0)

    def test_delete_nonexistent_sighting(self):
        result = self.manager.delete_sighting(999)

        self.assertFalse(result)
        self.assertEqual(len(self.manager.sightings), 0)


    # check that a named location can be saved without coordinates
    def test_sighting_without_coordinates(self):
        self.sighting.latitude = None
        self.sighting.longitude = None
        self.sighting.location = "Yanchep National Park"
        self.assertTrue(self.manager.add_sighting(self.sighting))
        self.manager.load_sightings()
        self.assertEqual(self.manager.sightings[0].location, "Yanchep National Park")
        self.assertIsNone(self.manager.sightings[0].latitude)

    # reject sightings that have neither coordinates nor a named location
    def test_missing_location(self):
        self.sighting.latitude = None
        self.sighting.longitude = None
        self.assertFalse(self.manager.add_sighting(self.sighting))

    def test_invalid_latitude(self):
        self.sighting.latitude = 200

        result = self.manager.add_sighting(self.sighting)

        self.assertFalse(result)
        self.assertEqual(len(self.manager.sightings), 0)

    def test_invalid_date(self):
        self.sighting.date = "2026-99-99"

        result = self.manager.add_sighting(self.sighting)

        self.assertFalse(result)
        self.assertEqual(len(self.manager.sightings), 0)

    def test_empty_animal_name(self):
        self.sighting.animal.name = ""

        result = self.manager.add_sighting(self.sighting)

        self.assertFalse(result)
        self.assertEqual(len(self.manager.sightings), 0)


    # check that a failed edit restores the original latitude
    def test_edit_invalid_latitude(self):
        self.manager.add_sighting(self.sighting)

        result = self.manager.edit_sighting(
            1, {"latitude": 200}
        )

        self.assertFalse(result)
        self.assertEqual(
            self.manager.sightings[0].latitude,
            -31.995
        )

    # check that an invalid date does not overwrite the original
    def test_edit_invalid_date(self):
        self.manager.add_sighting(self.sighting)

        result = self.manager.edit_sighting(
            1, {"date": "2026-99-99"}
        )

        self.assertFalse(result)
        self.assertEqual(
            self.manager.sightings[0].date,
            "2026-11-22"
        )

    # check that a blank name does not overwrite the original
    def test_edit_empty_animal_name(self):
        self.manager.add_sighting(self.sighting)

        result = self.manager.edit_sighting(
            1, {"animal_name": ""}
        )

        self.assertFalse(result)
        self.assertEqual(
            self.manager.sightings[0].animal.name,
            "Quokka"
        )


# simulate api responses so tests do not rely on a live connection
class TestINaturalistAPI(unittest.TestCase):

    def setUp(self):
        # sample api response for testing
        self.sample_data = {
            "results": [
                {
                    "species_guess": "Quokka",
                    "taxon": {
                        "id": 1,
                        "name": "Setonix brachyurus",
                        "rank": "species"
                    },
                    "geojson": {
                        "coordinates": [115.54, -31.995]
                    },
                    "photos": [
                        {
                            "url": "https://example.com/square.jpg"
                        }
                    ],
                    "user": {
                        "login": "test_user"
                    },
                    "observed_on": "2026-11-22",
                    "place_guess": "Rottnest Island"
                }
            ]
        }

    @patch("inaturalistAPI.requests.get")
    def test_fetch_observations(self, mock_get):
        # simulate a successful api response
        mock_response = Mock()
        mock_response.json.return_value = self.sample_data
        mock_get.return_value = mock_response

        observations = fetch_observations()

        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0].animal.name, "Quokka")
        self.assertEqual(observations[0].observer, "test_user")

    @patch("inaturalistAPI.requests.get")
    def test_api_connection_failure(self, mock_get):
        # simulate a failed connection
        mock_get.side_effect = requests.exceptions.ConnectionError(
            "Connection failed"
        )

        observations = fetch_observations()

        self.assertEqual(observations, [])

    @patch("inaturalistAPI.requests.get")
    def test_missing_species(self, mock_get):
        # simulate an observation without a species name
        data = {
            "results": [
                {
                    "species_guess": None,
                    "taxon": None,
                    "geojson": None
                }
            ]
        }

        mock_response = Mock()
        mock_response.json.return_value = data
        mock_get.return_value = mock_response

        observations = fetch_observations()

        self.assertEqual(len(observations), 0)

    # simulate a species search and check the returned animal details
    @patch("inaturalistAPI.requests.get")
    def test_find_animals(self, mock_get):
        mock_get.return_value.json.return_value = {
            "results": [{
                "id": 1,
                "name": "Setonix brachyurus",
                "preferred_common_name": "Quokka",
                "rank": "species",
                "iconic_taxon_name": "Mammalia"
            }]
        }
        animals = find_animals("quokka")
        self.assertEqual(len(animals), 1)
        self.assertIsInstance(animals[0], Animal)
        self.assertEqual(animals[0].id, 1)
        self.assertEqual(animals[0].name, "Quokka")
        self.assertEqual(animals[0].scientific_name, "Setonix brachyurus")
        self.assertEqual(animals[0].group, "Mammals")

    # make sure a failed species search does not crash the app
    @patch("inaturalistAPI.requests.get")
    def test_find_animals_connection_failure(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")
        self.assertEqual(find_animals("quokka"), [])

    # check that a search with no matches returns an empty list
    @patch("inaturalistAPI.requests.get")
    def test_find_animals_no_results(self, mock_get):
        mock_get.return_value.json.return_value = {"results": []}
        self.assertEqual(find_animals("unknown animal"), [])

    def test_search_species(self):
        # create a sample observation
        from observation import Observation

        animal = Animal(
            1,
            "Quokka",
            "Setonix brachyurus",
            "species"
        )

        observation = Observation(
            animal,
            "test_user",
            "2026-11-22",
            "Rottnest Island",
            -31.995,
            115.54,
            []
        )

        observations = [observation, observation]

        # search should ignore capitalisation and spaces
        count = search_species(observations, "  QUOKKA  ")

        self.assertEqual(count, 2)
        self.assertEqual(
            search_species(observations, "Kangaroo"),
            0
        )


# check how the app handles corrupted files and failed saves
class TestJSONReliability(unittest.TestCase):

    def setUp(self):
        # use temporary files to protect real player data
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_failed_player_save(self):
        from player_manager import PlayerManager

        manager = PlayerManager.__new__(PlayerManager)
        manager.player = Player("Explorer")

        # invalid destination causes saving to fail
        manager.file_path = self.folder / "missing" / "player.json"

        result = manager.save_player()

        self.assertFalse(result)

    def test_corrupted_player_json(self):
        from player_manager import PlayerManager

        file_path = self.folder / "player.json"
        file_path.write_text("{invalid json")

        manager = PlayerManager.__new__(PlayerManager)
        manager.file_path = file_path

        player = manager.load_player()

        # corrupted data should return a default player
        self.assertEqual(player.username, "Explorer")
        self.assertEqual(player.xp, 0)
        self.assertEqual(player.level, 1)

    def test_corrupted_sightings_json(self):
        file_path = self.folder / "sightings.json"
        file_path.write_text("{invalid json")

        manager = WildDexManager.__new__(WildDexManager)
        manager.file_path = file_path
        manager.sightings = []

        manager.load_sightings()

        # corrupted data should not create sightings
        self.assertEqual(manager.sightings, [])


# check the date assigned by the actual sighting registration function
class TestSightingRegistration(unittest.TestCase):

    def test_automatic_sighting_date(self):
        from datetime import date
        from main import add_sighting

        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")
        manager = Mock()
        manager.sightings = []
        # stop after capturing the sighting so no player data is changed
        manager.add_sighting.return_value = False
        player_manager = Mock()
        today = date.today().isoformat()

        # simulate the location selection, notes and confirmation
        with patch("main.clear_screen"), patch("main.pause"), \
                patch("main.select_menu", return_value="predefined"), \
                patch("main.choose_location", return_value=("Rottnest Island", -31.995, 115.54, 7)), \
                patch("builtins.input", return_value="Test notes"), \
                patch("main.questionary.confirm") as confirm:
            confirm.return_value.ask.return_value = True
            add_sighting(manager, player_manager, animal)

        manager.add_sighting.assert_called_once()
        saved = manager.add_sighting.call_args[0][0]
        self.assertEqual(saved.date, today)
        self.assertEqual(saved.location, "Rottnest Island")
        self.assertEqual(saved.notes, "Test notes")


# test offline storage without touching the players actual cache
class TestWildlifeCache(unittest.TestCase):

    def setUp(self):
        from observation import Observation
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "wildlife_cache.json"
        cache_patch = patch("wildlife_cache.CACHE_PATH", self.path)
        cache_patch.start()
        self.addCleanup(cache_patch.stop)
        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")
        animal.group = "Mammals"
        self.observation = Observation(animal, "observer", "2026-12-05",
                                       "Rottnest Island", -31.995, 115.54, [])

    def test_cache_round_trip(self):
        from wildlife_cache import cache_observations, load_observations
        self.assertTrue(cache_observations("Rottnest Island", [self.observation]))
        observations, downloaded = load_observations("Rottnest Island")
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0].animal.name, "Quokka")
        self.assertEqual(observations[0].animal.group, "Mammals")
        self.assertEqual(observations[0].latitude, -31.995)
        self.assertTrue(observations[0].offline)

    def test_cache_separate_locations(self):
        from wildlife_cache import cache_observations, cached_locations
        cache_observations("Rottnest Island", [self.observation])
        cache_observations("Yanchep", [self.observation])
        self.assertEqual(cached_locations(), ["Rottnest Island", "Yanchep"])

    def test_offline_species_search(self):
        from wildlife_cache import cache_observations, search_cached_animals
        cache_observations("Rottnest Island", [self.observation, self.observation])
        self.assertEqual(len(search_cached_animals("QUOKKA", [])), 1)
        self.assertEqual(len(search_cached_animals("brachyurus", [])), 1)
        self.assertEqual(search_cached_animals("unknown", []), [])

    def test_missing_cache(self):
        from wildlife_cache import cached_locations, load_observations
        self.assertEqual(cached_locations(), [])
        self.assertEqual(load_observations("Rottnest Island")[0], [])

    def test_corrupted_cache(self):
        from wildlife_cache import cached_locations
        self.path.write_text("{broken json")
        self.assertEqual(cached_locations(), [])

    def test_offline_search_saved_sightings(self):
        from wildlife_cache import search_cached_animals
        sighting = Mock()
        sighting.animal = self.observation.animal
        self.assertEqual(search_cached_animals("quokka", [sighting])[0].id, 1)


class TestManualCoordinates(unittest.TestCase):

    def test_manual_sighting_coordinates(self):
        from main import add_sighting
        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")
        manager = Mock()
        manager.sightings = []
        manager.add_sighting.return_value = False
        with patch("main.clear_screen"), patch("main.pause"), \
                patch("main.select_menu", return_value="manual"), \
                patch("builtins.input", side_effect=["Rottnest", "-31.99", "115.54", "Notes"]), \
                patch("main.questionary.confirm") as confirm:
            confirm.return_value.ask.return_value = True
            add_sighting(manager, Mock(), animal)
        saved = manager.add_sighting.call_args[0][0]
        self.assertEqual(saved.latitude, -31.99)
        self.assertEqual(saved.longitude, 115.54)

    def test_invalid_manual_coordinates(self):
        from main import add_sighting
        manager = Mock()
        animal = Animal(1, "Quokka", "Setonix brachyurus", "species")
        with patch("main.clear_screen"), patch("main.pause"), \
                patch("main.select_menu", return_value="manual"), \
                patch("builtins.input", side_effect=["Rottnest", "91", "115.54"]):
            add_sighting(manager, Mock(), animal)
        manager.add_sighting.assert_not_called()


if __name__ == "__main__":
    unittest.main()
