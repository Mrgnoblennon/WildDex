
import json
from pathlib import Path
import math
from datetime import date

from animal import Animal
from sighting import Sighting


# manage the user's saved sightings and keep changes in sync with the json file
class WildDexManager:
    def __init__(self, file_path=None):
        # store the user's wildlife sightings
        self.sightings = []

        # json file in the wilddex project folder
        self.file_path = Path(__file__).resolve().parent / "sightings.json"
        # use the selected save slot when a path is provided
        if file_path is not None:
            self.file_path = Path(file_path)

        # load previously saved sightings
        self.load_sightings()


    def validate_sighting(self, sighting):
        # check that the object is a sighting
        if not isinstance(sighting, Sighting):
            return False

        # check required animal information
        if not isinstance(sighting.animal, Animal):
            return False

        # make sure both animal names are strings and are not empty
        if not isinstance(sighting.animal.name, str):
            return False

        if not sighting.animal.name.strip():
            return False

        if not isinstance(sighting.animal.scientific_name, str):
            return False

        if not sighting.animal.scientific_name.strip():
            return False

        # check date format
        try:
            date.fromisoformat(sighting.date)
        except (ValueError, TypeError):
            return False

        # allow sightings without coordinates as long as the player provides a location
        if sighting.latitude is None and sighting.longitude is None:
            return isinstance(sighting.location, str) and bool(sighting.location.strip())

        # check coordinates
        try:
            latitude = float(sighting.latitude)
            longitude = float(sighting.longitude)
        except (ValueError, TypeError):
            return False

        # reject values such as infinity and nan before checking coordinate ranges
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            return False

        # latitude and longitude must fall within valid geographic ranges
        if not -90 <= latitude <= 90:
            return False

        if not -180 <= longitude <= 180:
            return False

        return True



    def add_sighting(self, sighting):
        # validate sighting information
        if not self.validate_sighting(sighting):
            print("Invalid sighting information.")
            return False

        # check for duplicate sighting ids
        for existing in self.sightings:
            if existing.sighting_id == sighting.sighting_id:
                print("A sighting with this ID already exists.")
                return False

        # add sighting to the collection
        self.sightings.append(sighting)

        # save updated collection
        if self.save_sightings():
            print("Sighting added successfully!")
            return True

        # restore the collection if saving fails
        self.sightings.remove(sighting)
        print("Sighting was not added.")
        return False

    def view_sightings(self):
        # check if there are any sightings
        if not self.sightings:
            print("No wildlife sightings recorded.")
            return

        # display each recorded sighting
        print("\n===== MY WILDLIFE SIGHTINGS =====")

        for sighting in self.sightings:
            print(sighting.get_info())

    

    def edit_sighting(self, sighting_id, updates):
        # find the sighting using its id
        for sighting in self.sightings:
            if sighting.sighting_id == sighting_id:

                # save original values in case validation or saving fails
                original = {
                    "animal_name": sighting.animal.name,
                    "scientific_name": sighting.animal.scientific_name,
                    "image": sighting.image,
                    "date": sighting.date,
                    "latitude": sighting.latitude,
                    "longitude": sighting.longitude,
                    "notes": sighting.notes,
                    "location": sighting.location
                }

                # only allow supported fields
                if not isinstance(updates, dict):
                    print("Invalid updates.")
                    return False

                # reject keys that are not part of the editable sighting details
                for field in updates:
                    if field not in original:
                        print("Invalid update field.")
                        return False

                # apply requested changes
                for field, value in updates.items():
                    if field == "animal_name":
                        sighting.animal.name = value

                    elif field == "scientific_name":
                        sighting.animal.scientific_name = value

                    # setattr updates a sighting attribute using the field name as a string
                    else:
                        setattr(sighting, field, value)

                # validate updated sighting
                if self.validate_sighting(sighting):
                    if self.save_sightings():
                        print("Sighting updated successfully!")
                        return True

                # restore original values if validation or saving fails
                sighting.animal.name = original["animal_name"]
                sighting.animal.scientific_name = original["scientific_name"]

                # restore the remaining sighting attributes using the original dictionary
                for field in (
                    "image", "date", "latitude", "longitude", "notes", "location"
                ):
                    setattr(sighting, field, original[field])

                print("Invalid changes or unable to save sighting.")
                return False

        print("Sighting not found.")
        return False


    
    def delete_sighting(self, sighting_id):
        # find the sighting using its id
        for sighting in self.sightings:
            if sighting.sighting_id == sighting_id:

                # remove sighting from the collection
                self.sightings.remove(sighting)

                # save the updated collection
                if self.save_sightings():
                    print("Sighting deleted successfully!")
                    return True

                # restore the sighting if saving fails
                self.sightings.append(sighting)
                print("Unable to delete sighting.")
                return False

        print("Sighting not found.")
        return False


    def save_sightings(self):
        # convert sighting objects into dictionaries
        data = []

        for sighting in self.sightings:
            data.append({
                "id": sighting.sighting_id,
                "animal_id": sighting.animal.id,
                "animal_name": sighting.animal.name,
                "scientific_name": sighting.animal.scientific_name,
                "rank": sighting.animal.rank,
                "group": getattr(sighting.animal, "group", "Unknown"),
                "image": sighting.image,
                "date": sighting.date,
                "latitude": sighting.latitude,
                "longitude": sighting.longitude,
                "notes": sighting.notes,
                "location": sighting.location
            })

        try:
            # write to a temporary file first
            temporary_file = self.file_path.with_suffix(".json.tmp")

            with open(temporary_file, "w") as file:
                json.dump(data, file, indent=4)

            # replace original only after writing succeeds
            temporary_file.replace(self.file_path)
            return True

        except (OSError, TypeError, ValueError) as error:
            print(f"Error saving sightings: {error}")
            return False

    def load_sightings(self):
        # check whether the json file exists
        if not self.file_path.exists():
            print("No saved sightings file found.")
            return

        try:
            with open(self.file_path, "r") as file:
                data = json.load(file)

            # make sure the saved data has the expected structure before rebuilding objects
            if not isinstance(data, list):
                raise ValueError("Sightings JSON must contain a list.")

            # build a separate list so a failed load does not replace the current collection
            loaded_sightings = []

            for item in data:
                # recreate the animal object
                animal = Animal(
                    item["animal_id"],
                    item["animal_name"],
                    item["scientific_name"],
                    item["rank"]
                )

                # restore the animal group if it was saved with the sighting
                animal.group = item.get("group", "Unknown")

                # recreate the sighting object
                sighting = Sighting(
                    item["id"],
                    animal,
                    item["image"],
                    item["date"],
                    item["latitude"],
                    item["longitude"],
                    # use empty strings if older sightings have no notes or location
                    item.get("notes", ""),
                    item.get("location", "")
                )

                loaded_sightings.append(sighting)

            # only replace the current collection once all saved objects have been recreated
            self.sightings = loaded_sightings
            print(f"Loaded {len(self.sightings)} saved sightings.")

        except (OSError, json.JSONDecodeError, KeyError,
                TypeError, ValueError) as error:
            print(f"Error loading sightings: {error}")

