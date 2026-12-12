# main terminal interface for wilddex
import os
import sys
import math
from datetime import date as date_type

import questionary
from questionary import Style, Separator

from animal import Animal
from sighting import Sighting
from wilddex_manager import WildDexManager
from player_manager import PlayerManager
from save_slots import slot_folder, seed_demo_players, load_slot, shared_sightings
from locations import LOCATIONS
from inaturalistAPI import fetch_observations, search_species, find_animals, generate_map
from wildlife_cache import cache_observations, cached_locations, load_observations, search_cached_animals
from conservation import get_conservation_status
from species_info import display_species_info


# only use colours if the terminal supports them and colours havent been disabled
USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ

# colour codes used throughout the app
SAGE = "\033[38;2;164;214;176m"
AMBER = "\033[38;2;227;199;140m"
BLUE = "\033[38;2;141;169;184m"
CORAL = "\033[38;2;225;139;128m"
RESET = "\033[0m"

# styling for the questionary menus
if USE_COLOR:
    MENU_STYLE = Style([
        ("qmark", "fg:#A4D6B0 bold"),
        ("question", "fg:#E3C78C bold"),
        ("pointer", "fg:#A4D6B0 bold"),
        ("highlighted", "fg:#A4D6B0 bold"),
        ("selected", "fg:#A4D6B0"),
        ("answer", "fg:#A4D6B0 bold"),
        ("separator", "fg:#718C7B"),
        ("instruction", "fg:#8DA9B8"),
        ("text", "fg:#E7E9DF"),
    ])
else:
    MENU_STYLE = None


# helper functions used throughout the app to keep the interface consistent and avoid repeating code
# add colour to text then reset it so the next text isnt affected
def colored(text, color):
    if USE_COLOR:
        return f"{color}{text}{RESET}"
    else:
        return str(text)


# clear the terminal using the command for the current operating system
def clear_screen():
    if os.name == "nt":
        os.system("cls")
    else:
        os.system("clear")


# wait for the user to press enter before going back
def pause():
    input("\nPress Enter to return...")


# print the main heading with a border
def heading(title):
    print("\n" + colored("=" * 54, SAGE))
    print(colored(f"  {title}", SAGE))
    print(colored("=" * 54, SAGE))
    print()


# print a smaller heading for each section
def section(title):
    print()
    print(colored(f"  {title.upper()}", AMBER))
    print(colored("  " + "-" * 50, BLUE))
    print()


# highlight the label so its easier to distinguish from the value
def detail(label, value):
    print(f"  {colored(label + ':', BLUE)} {value}")


# print a message with some indentation
def note(message):
    print(f"  {message}")


# reuse the same progress bar for xp and discovery goals
def progress_bar(current, maximum):
    filled = min(20, int(current / maximum * 20))
    bar = colored("█" * filled, SAGE) + colored("░" * (20 - filled), BLUE)
    note(f"{bar} {current}/{maximum}")


def select_menu(title, options):
    # create a menu that uses arrow keys and allows the user to go back
    back_value = "__wilddex_back__"
    # leave a gap between the menu heading and the first option
    choices = [Separator(" ")]
    # turn each label and value into a questionary choice
    for index, (label, value) in enumerate(options):
        # add space between the remaining options
        if index:
            choices.append(Separator(" "))
        if value is None:
            choice_value = back_value
        else:
            choice_value = value
        choices.append(questionary.Choice(
            title=label,
            value=choice_value,
        ))
    print()
    result = questionary.select(
        title, choices=choices, use_shortcuts=False,
        style=MENU_STYLE,
    ).ask()
    # return none if the user cancels or selects back
    if result in (None, back_value):
        return None
    else:
        return result


def choose_location(for_sighting=False):
    # allow the user to choose a state and then a location
    while True:
        clear_screen()
        heading("CHOOSE A STATE OR TERRITORY")
        if for_sighting:
            note("(Choose a sighting location using predefined coordinates, not live GPS.)")
        # use the state names from the locations dictionary
        state = select_menu(
            "Choose a state (select Back to return)",
            [(name, name) for name in LOCATIONS] + [("Back", None)],
        )
        if state is None:
            return None
        clear_screen()
        heading(state.upper())
        # only show locations within the selected state
        location = select_menu(
            "Choose a location (select Back to return)",
            [(name, name) for name in LOCATIONS[state]] + [("Back to states", None)],
        )
        if location is None:
            continue
        # get the coordinates and radius stored for this location
        latitude, longitude, radius = LOCATIONS[state][location]
        return location, latitude, longitude, radius


# show the details of an individual observation from the api
def view_observation_details(observation):
    clear_screen()
    heading("OBSERVATION DETAILS")
    section("Animal")
    detail("Animal", observation.animal.name)
    print(f"Scientific name: {observation.animal.scientific_name}")
    print(f"Taxonomic rank: {observation.animal.rank}")
    print(f"Animal ID: {observation.animal.id}")
    section("Observation details")
    print(f"Observer: {observation.observer}")
    print(f"Date: {observation.date or 'Unknown'}")
    print(f"Location: {observation.location or 'Unknown'}")
    print(f"Latitude: {observation.latitude}")
    print(f"Longitude: {observation.longitude}")
    section("Photographs")
    if observation.image_urls:
        
        # only show the first three photo links and number them from one
        for number, image_url in enumerate(observation.image_urls[:3], start=1):
            print(f"{number}. {image_url}")
    else:
        print("\nNo photographs available.")
    pause()


# show five observations at a time so the list isnt too long
def browse_observations(observations):
    if not observations:
        print("Retrieve wildlife observations first.")
        pause()
        return
    page, page_size = 0, 5
    while True:
        clear_screen()
        heading("BROWSE WILDLIFE OBSERVATIONS")
        start = page * page_size
        # get the observations that belong to the current page
        current = observations[start:start + page_size]
        # round up so any leftover observations get their own page
        total_pages = (len(observations) + page_size - 1) // page_size
        print(f"\nPage {page + 1}/{total_pages} | {len(observations)} observations\n")
        options = []
        # use the observation itself as the value so we can access its fields later
        for index, observation in enumerate(current, start=start + 1):
            label = f"{index}. {observation.animal.name} | {observation.date or 'Unknown date'}"
            options.append((label, observation))
        if page > 0:
            options.append(("← Previous page", "previous"))
        # only show next if there are more observations to display
        if start + page_size < len(observations):
            options.append(("Next page →", "next"))
        options.append(("Back", None))
        choice = select_menu("Choose an observation", options)
        if choice is None:
            return
        if choice == "previous":
            page -= 1
        elif choice == "next":
            page += 1
        else:
            view_observation_details(choice)


def wildlife_field_guide(observations, manager, player_manager):
    # allow the user to browse species and search, filter or sort them
    if not observations:
        clear_screen()
        heading("WILDLIFE FIELD GUIDE")
        note("Choose a location and retrieve observations first.")
        pause()
        return

    # use animal ids as keys so observations of the same species are grouped together
    species = {}
    for observation in observations:
        animal_id = observation.animal.id
        # create an empty list for an animal id if it doesnt exist yet
        if animal_id not in species:
            species[animal_id] = []
        species[animal_id].append(observation)

    # set the default search, filter, sort and page values
    search_term = ""
    group_filter = "All groups"
    sort_mode = "A-Z"
    page = 0
    page_size = 8

    while True:
        clear_screen()
        heading("WILDLIFE FIELD GUIDE")
        # get each animal group once and sort the groups for the menu
        available_groups = sorted({
            getattr(records[0].animal, "group", "Unknown") or "Unknown"
            for records in species.values()
        })
        # reset the filter if the selected group is no longer available
        if group_filter not in available_groups:
            group_filter = "All groups"

        # store the ids of species that match the search and filter
        visible_ids = []
        for animal_id, records in species.items():
            animal = records[0].animal
            # convert both names so the search isnt case sensitive
            name = (animal.name or "").casefold()
            scientific = (animal.scientific_name or "").casefold()
            # use unknown if the animal doesnt have a group or its empty
            group = getattr(animal, "group", "Unknown") or "Unknown"
            # skip the animal if neither name matches the search
            if search_term and search_term.casefold() not in name and search_term.casefold() not in scientific:
                continue
            # skip animals that arent in the selected group
            if group_filter != "All groups" and group != group_filter:
                continue
            visible_ids.append(animal_id)

        # sort the matching species based on the users selection
        if sort_mode == "Most observed":
            # use negative counts to put the highest counts first and names to sort ties
            visible_ids.sort(key=lambda ident: (-len(species[ident]), (species[ident][0].animal.name or "").casefold()))
        elif sort_mode == "Least observed":
            # use normal counts to put the lowest counts first and names to sort ties
            visible_ids.sort(key=lambda ident: (len(species[ident]), (species[ident][0].animal.name or "").casefold()))
        else:
            # sort by name and reverse the order if z-a is selected
            visible_ids.sort(key=lambda ident: (species[ident][0].animal.name or "").casefold(), reverse=sort_mode == "Z-A")

        # keep at least one page even if nothing matches
        total_pages = max(1, (len(visible_ids) + page_size - 1) // page_size)
        # make sure the page still exists after applying filters
        page = min(page, total_pages - 1)
        start = page * page_size
        section("Results")
        detail("Showing", f"{len(visible_ids)} of {len(species)} taxa")
        detail("Page", f"{page + 1}/{total_pages}")
        detail("Search", search_term or "None")
        detail("Group", group_filter)
        detail("Sort", sort_mode)
        print()

        options = []
        # only create choices for species on the current page
        for animal_id in visible_ids[start:start + page_size]:
            records = species[animal_id]
            animal = records[0].animal
            options.append((f"{animal.name} ({len(records)} observations)", animal_id))
        if not visible_ids:
            note("No matching species. Change or reset your filters.")
        if page > 0:
            options.append(("← Previous page", "__previous__"))
        if start + page_size < len(visible_ids):
            options.append(("Next page →", "__next__"))
        # add the search, filter and navigation options below the species
        options.extend([
            ("Search species", "__search__"),
            ("Filter animal group", "__group__"),
            ("Sort species", "__sort__"),
            ("Reset filters", "__reset__"),
            ("Back to Explore", None),
        ])
        selected = select_menu("Choose a species or refine results", options)
        if selected is None:
            return
        if selected == "__previous__":
            page -= 1
        elif selected == "__next__":
            page += 1
        # allow blank input to clear the search and go back to page one
        elif selected == "__search__":
            entered = questionary.text("Common or scientific name (blank clears search):", default=search_term).ask()
            if entered is not None:
                search_term = entered.strip()
                page = 0
        # only change the group if the user selected one
        elif selected == "__group__":
            group = select_menu("Choose animal group", [("All groups", "All groups")] + [(name, name) for name in available_groups] + [("Back", None)])
            if group is not None:
                group_filter = group
                page = 0
        # change the sort order and go back to page one
        elif selected == "__sort__":
            mode = select_menu("Sort field guide", [(name, name) for name in ("A-Z", "Z-A", "Most observed", "Least observed")] + [("Back", None)])
            if mode is not None:
                sort_mode = mode
                page = 0
        # reset the field guide to its default settings
        elif selected == "__reset__":
            search_term, group_filter, sort_mode, page = "", "All groups", "A-Z", 0
        else:
            # pass in all observations that belong to the selected animal id
            view_field_guide_species(species[selected], manager, player_manager)


def view_field_guide_species(observations, manager, player_manager):
    # show species details, conservation status and further information
    animal = observations[0].animal
    while True:
        clear_screen()
        heading("FIELD GUIDE - SPECIES PROFILE")
        section("Species identity")
        detail("Common name", animal.name)
        detail("Scientific name", animal.scientific_name)
        detail("Taxonomic rank", animal.rank)
        detail("iNaturalist taxon ID", animal.id)

        section("Observation data")
        detail("Observations in current results", len(observations))
        # get unique locations that arent empty and remove extra spaces
        locations = sorted({
            str(o.location).strip()
            for o in observations if o.location
        })
        detail("Recorded locations in results", len(locations))
        # show up to five locations and tell the user how many are left
        for location in locations[:5]:
            note(f"- {location}")
        if len(locations) > 5:
            note(f"... and {len(locations) - 5} more")

        section("Photographs")
        # get photo links from all observations without repeating links or changing their order
        photos = list(dict.fromkeys(
            url for o in observations for url in (o.image_urls or [])
        ))
        if photos:
            for url in photos[:3]:
                note(url)
        else:
            note("No photographs available.")

        section("Conservation information")
        # use the animal id to retrieve its conservation information
        offline = getattr(observations[0], "offline", False)
        listings = []
        if not offline:
            listings = get_conservation_status(animal.id)
        else:
            note("Offline data: live conservation information requires internet access.")
        if not listings:
            detail("Conservation listing", "Not available")
            note("This does not mean the species is safe.")
        else:
            # show each conservation listing and highlight relevant warnings
            for listing in listings:
                code = listing["code"]
                name = listing["name"]
                if listing["threatened"]:
                    note("!!! THREATENED SPECIES !!!")
                elif code == "NT":
                    note("! NEAR THREATENED !")
                elif code in ("EW", "EX"):
                    note("!!! EXTINCTION STATUS !!!")
                detail("Status", f"{name} ({code})")
                detail("Authority", listing["authority"])
                detail("Scope", listing["region"])
                print()

        section("Population")
        detail("Population trend", "Not available")

        section("Habitat and ecology")
        note("See More About This Species")

        section("Important note")
        note("Observation counts are not global population estimates.")
        print()
        selected = select_menu("Species options", [
            ("Browse observations for this species", "observations"),
            ("More About This Species", "information"),
            ("Record a Personal Sighting", "record"),
            ("Back to Field Guide", None),
        ])
        if selected is None:
            return
        if selected == "observations":
            browse_observations(observations)
        elif selected == "record":
            add_sighting(manager, player_manager, animal)
        elif selected == "information":
            clear_screen()
            if offline:
                note("Additional species information requires internet access.")
            else:
                display_species_info(animal)
            pause()


# show all saved sightings of a particular animal
def view_species_profile(animal_id, sightings):
    clear_screen()
    heading("SPECIES PROFILE")
    # find sightings that match the selected animal id
    species_sightings = []
    for sighting in sightings:
        if sighting.animal.id == animal_id:
            species_sightings.append(sighting)
    if not species_sightings:
        print("No saved sightings found for this species.")
        pause()
        return
    # get the animal details from the first matching sighting
    animal = species_sightings[0].animal
    section("Species identity")
    detail("Animal", animal.name)
    print(f"Scientific name: {animal.scientific_name}")
    print(f"Taxonomic rank: {animal.rank}")
    print(f"Animal ID: {animal.id}")
    print(f"Times recorded: {len(species_sightings)}")
    section("Sighting history")
    for number, sighting in enumerate(species_sightings, start=1):
        print(f"\nSighting {number}")
        print(f"Date: {sighting.date}")
        detail("Location", sighting.location or "Not recorded")
        if sighting.latitude is not None:
            detail("Coordinates", f"{sighting.latitude}, {sighting.longitude}")
        print(f"Notes: {sighting.notes or 'None'}")
        print("-" * 48)
    pause()


# show discovered species that are still in the saved collection
def view_discoveries(player, sightings):
    # use a dictionary to group discovered animals and count their sightings
    collection = {}
    for sighting in sightings:
        animal = sighting.animal
        # only include animals that the player has discovered
        if animal.id in player.discovered_species:
            if animal.id not in collection:
                collection[animal.id] = {"name": animal.name, "scientific_name": animal.scientific_name, "count": 0}
            # increase the count each time the same animal is found
            collection[animal.id]["count"] += 1
    while True:
        clear_screen()
        heading("MY DISCOVERED SPECIES")
        section("Discovery totals")
        detail("Lifetime species discovered", len(player.discovered_species))
        print(f"Species with saved sightings: {len(collection)}")
        if not collection:
            print("\nNo discovered species with saved sightings.")
            pause()
            return
        options = []
        for animal_id, species in collection.items():
            options.append((f"{species['name']} ({species['count']} sightings)", animal_id))
        options.append(("Back", None))
        choice = select_menu("Choose a species to view its history", options)
        if choice is None:
            return
        view_species_profile(choice, sightings)


# show statistics for the collection and player progress
def view_wildlife_statistics(player, sightings):
    clear_screen()
    heading("WILDLIFE STATISTICS")
    # use separate dictionaries to count sightings by animal and date
    species_counts = {}
    date_counts = {}
    for sighting in sightings:
        animal_id = sighting.animal.id
        if animal_id not in species_counts:
            species_counts[animal_id] = {"name": sighting.animal.name, "count": 0}
        species_counts[animal_id]["count"] += 1
        # start the count at zero if the date hasnt been added yet
        date_counts[sighting.date] = date_counts.get(sighting.date, 0) + 1
    section("Player")
    detail("Player", player.username)
    note(f"Level: {player.level} | XP: {player.xp}/100")
    section("Collection totals")
    note(f"Total saved sightings: {len(sightings)}")
    note(f"Unique species recorded: {len(species_counts)}")
    note(f"Lifetime species discovered: {len(player.discovered_species)}")
    if sightings:
        # sort the species from most sightings to least sightings
        ranked = sorted(species_counts.values(), key=lambda item: item["count"], reverse=True)
        section("Top 5 most recorded species")
        for number, species in enumerate(ranked[:5], start=1):
            note(f"{number}. {species['name']} - {species['count']} sightings")
        # find the date with the highest number of sightings
        busiest_date = max(date_counts, key=date_counts.get)
        section("Exploration activity")
        note(f"Most recorded animal: {ranked[0]['name']}")
        note(f"Busiest sighting date: {busiest_date}")
        note(f"Sightings on that date: {date_counts[busiest_date]}")
    else:
        note("No sightings available for statistics.")
    pause()


# allow the user to select a saved sighting and view its details
def view_sightings(manager):
    while True:
        clear_screen()
        heading("MY WILDLIFE SIGHTINGS")
        if not manager.sightings:
            print("\nNo wildlife sightings recorded yet.")
            pause()
            return
        options = [
            (f"#{s.sighting_id}  {s.animal.name} | {s.date}", s.sighting_id)
            for s in manager.sightings
        ]
        options.append(("Back", None))
        selected_id = select_menu("Select a sighting to view details", options)
        if selected_id is None:
            return
        # find the sighting using the selected id
        sighting = None
        for saved_sighting in manager.sightings:
            if saved_sighting.sighting_id == selected_id:
                sighting = saved_sighting
                break
        if sighting is not None:
            clear_screen()
            heading("MY SIGHTING DETAILS")
            section("Sighting identity")
            detail("ID", sighting.sighting_id)
            detail("Animal", sighting.animal.name)
            detail("Scientific name", sighting.animal.scientific_name)
            section("Sighting details")
            detail("Date", sighting.date)
            detail("Location", sighting.location or "Not recorded")
            if sighting.latitude is not None:
                detail("Coordinates", f"{sighting.latitude}, {sighting.longitude}")
            section("Additional information")
            # only show an image if one was saved with an older sighting
            if sighting.image:
                detail("Image", sighting.image)
            detail("Notes", sighting.notes or "None")
            pause()


def add_sighting(manager, player_manager, animal=None):
    clear_screen()
    heading("ADD WILDLIFE SIGHTING")
    # skip the search if the player already selected an animal in the field guide
    if animal is None:
        search = input("  Animal name: ").strip()
        if not search:
            return
        # let players search downloaded wildlife without waiting for an api request
        source = select_menu("Choose search source", [("Online species search", "online"), ("Offline species search", "offline"), ("Back", None)])
        if source is None:
            return
        animals = []
        if source == "online":
            animals = find_animals(search)
        if not animals:
            note("Searching downloaded wildlife and saved sightings.")
            animals = search_cached_animals(search, manager.sightings)
        if not animals:
            note("No matching animals found. Download wildlife data online first.")
            pause()
            return
        options = []
        for result in animals:
            options.append((f"{result.name} ({result.scientific_name})", result))
        options.append(("Back", None))
        animal = select_menu("Choose the animal you personally spotted", options)
        if animal is None:
            return
    detail("Animal", animal.name)

    # allow precise coordinates or the existing predefined locations
    location_mode = select_menu("Choose sighting location", [
        ("Select a predefined location", "predefined"),
        ("Enter coordinates manually", "manual"),
        ("Back", None),
    ])
    if location_mode is None:
        return
    if location_mode == "predefined":
        selected_location = choose_location(for_sighting=True)
        if selected_location is None:
            return
        location, latitude, longitude, radius = selected_location
    else:
        location = input("  Location name: ").strip()
        if not location:
            note("Please enter a location name.")
            pause()
            return
        # reject invalid coordinates before creating the sighting
        try:
            latitude = float(input("  Latitude: "))
            longitude = float(input("  Longitude: "))
            if not math.isfinite(latitude) or not math.isfinite(longitude):
                raise ValueError
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                raise ValueError
        except ValueError:
            note("Invalid coordinates. Latitude must be -90 to 90 and longitude -180 to 180.")
            pause()
            return
    clear_screen()
    heading("ADD WILDLIFE SIGHTING")
    detail("Animal", animal.name)
    detail("Location", location)
    detail("Coordinates", f"{latitude}, {longitude}")
    if location_mode == "predefined":
        note("(Approximate predefined coordinates, not live GPS.)")
    else:
        note("(Manually entered coordinates.)")
    # use todays date automatically so the discovery date cannot be changed
    sighting_date = date_type.today().isoformat()
    detail("Date", sighting_date)
    print()
    notes = input("  Notes (optional): ").strip()
    print()
    if not questionary.confirm("Save this sighting?", default=True).ask():
        return

    # find an unused sighting id and use the selected locations coordinates
    sighting_id = 1
    for saved in manager.sightings:
        if saved.sighting_id >= sighting_id:
            sighting_id = saved.sighting_id + 1
    sighting = Sighting(sighting_id, animal, "", sighting_date, latitude, longitude, notes, location)
    if manager.add_sighting(sighting):
        player = player_manager.player
        previous_xp = player.xp
        previous_level = player.level
        previous_rank = player.get_rank()
        previous_discoveries = player.discovered_species.copy()
        player.discover_animal(animal)
        # only celebrate the new progress once it has been saved
        if player_manager.save_player():
            if player.level > previous_level:
                heading("LEVEL UP!")
                note(f"Level {previous_level} -> {player.level}")
                if player.get_rank() != previous_rank:
                    note(f"New rank unlocked: {player.get_rank()}")
            progress_bar(player.xp, 100)
        else:
            player.xp = previous_xp
            player.level = previous_level
            player.discovered_species = previous_discoveries
            note("Sighting saved but player progress could not be saved.")
    pause()

# select a saved sighting to edit its notes
def choose_saved_sighting(manager, title):
    if not manager.sightings:
        print("\nNo saved sightings available.")
        pause()
        return None
    options = [(f"#{s.sighting_id}  {s.animal.name} | {s.date}", s.sighting_id) for s in manager.sightings]
    options.append(("Cancel", None))
    return select_menu(title, options)


# allow the user to edit notes without changing the original discovery
def edit_sighting(manager):
    clear_screen()
    heading("EDIT SIGHTING NOTES")
    sighting_id = choose_saved_sighting(manager, "Which sighting would you like to edit?")
    if sighting_id is None:
        return
    # find the sighting that matches the selected id
    selected = None
    for saved_sighting in manager.sightings:
        if saved_sighting.sighting_id == sighting_id:
            selected = saved_sighting
            break
    if selected is None:
        print("Sighting not found.")
        pause()
        return
    detail("Animal", selected.animal.name)
    detail("Date", selected.date)
    detail("Current notes", selected.notes or "None")
    print()
    # only allow notes to change so the original discovery stays intact
    notes = questionary.text("Edit notes (blank clears notes):",
                             default=selected.notes).ask()
    if notes is not None:
        if questionary.confirm("Save updated notes?", default=True).ask():
            manager.edit_sighting(sighting_id, {"notes": notes.strip()})
    pause()


# show the players details and collection totals
def view_player_profile(player, manager):
    clear_screen()
    heading("PLAYER PROFILE")
    section("Player")
    detail("Username", player.username)
    print(f"Level: {player.level}")
    detail("Rank", player.get_rank())
    progress_bar(player.xp, 100)
    section("Discovery statistics")
    print(f"Species Discovered: {len(player.discovered_species)}")
    print(f"Total Saved Sightings: {len(manager.sightings)}")
    pause()


# calculate challenges from existing player and sighting data without another save file
def view_achievements(player, sightings):
    clear_screen()
    heading("MY ACHIEVEMENTS")
    dates = set()
    birds = set()
    reptiles = set()
    for sighting in sightings:
        dates.add(sighting.date)
        group = getattr(sighting.animal, "group", "Unknown")
        if group == "Birds":
            birds.add(sighting.animal.id)
        elif group == "Reptiles":
            reptiles.add(sighting.animal.id)
    goals = [
        ("First Steps - record a sighting", len(sightings), 1),
        ("Species Collector - discover 10 species", len(player.discovered_species), 10),
        ("Dedicated Explorer - record 50 sightings", len(sightings), 50),
        ("Biodiversity Champion - discover 25 species", len(player.discovered_species), 25),
        ("Bird Watcher - discover 5 birds", len(birds), 5),
        ("First Reptile - discover a reptile", len(reptiles), 1),
        ("Regular Explorer - record sightings on 3 days", len(dates), 3),
        ("Wildlife Specialist - reach level 10", player.level, 10),
    ]
    for name, current, target in goals:
        section(name)
        progress_bar(current, target)
        if current >= target:
            note(colored("ACHIEVEMENT UNLOCKED", SAGE))
    pause()


# count unique saved animals by group rather than counting repeat sightings
def view_collection_groups(sightings):
    clear_screen()
    heading("COLLECTION BY ANIMAL GROUP")
    groups = {}
    seen = set()
    for sighting in sightings:
        animal = sighting.animal
        if animal.id not in seen:
            seen.add(animal.id)
            group = getattr(animal, "group", "Unknown")
            groups[group] = groups.get(group, 0) + 1
    if not seen:
        note("No saved species yet.")
    for group, count in groups.items():
        detail(group, count)
        progress_bar(count, len(seen))
    pause()


# allow the player to change their name without resetting progress
def change_username(player_manager):
    player = player_manager.player
    name = input("New username (blank to cancel): ").strip()
    if name:
        old_name = player.username
        player.username = name
        if not player_manager.save_player():
            player.username = old_name
            note("Unable to save username.")
        else:
            note("Username updated.")
        pause()


def explore_menu(observations, manager, player_manager):
    # keep the old observations if the user cancels or the api request fails
    while True:
        clear_screen()
        heading("EXPLORE WILDLIFE")
        if observations:
            detail("Selected location", getattr(observations[0], "selected_location", "Unknown"))
            if getattr(observations[0], "offline", False):
                detail("Data source", "Downloaded (offline)")
            else:
                detail("Data source", "Live API")
        else:
            detail("Selected location", "None selected")
        print(f"\nObservations currently loaded: {len(observations)}\n")
        choice = select_menu("Explore", [
            ("Choose Location & Retrieve Observations", "retrieve"),
            ("Explore Downloaded Locations (Offline)", "offline"),
            ("Wildlife Field Guide", "guide"),
            ("Browse Observations", "browse"),
            ("Generate Wildlife Map", "map"),
            ("Search for an Animal", "search"),
            ("Back to Main Menu", None),
        ])
        if choice is None:
            return observations
        # let the user choose a location and retrieve observations from the api
        if choice == "retrieve":
            selected_location = choose_location()
            if selected_location is None:
                continue
            name, latitude, longitude, radius = selected_location
            clear_screen()
            heading("RETRIEVE OBSERVATIONS")
            print(f"\nSearching for wildlife near {name}...\n")
            new_observations = fetch_observations(latitude, longitude, radius)
            # save successful downloads for later offline use
            if new_observations:
                if cache_observations(name, new_observations):
                    note("Wildlife data saved for offline use.")
            else:
                new_observations, downloaded = load_observations(name)
                if new_observations:
                    note(f"Using cached observations downloaded on {downloaded}.")
            # only replace the old observations if new ones were retrieved
            if new_observations:
                observations = new_observations
                for observation in observations:
                    observation.selected_location = name
                print(f"\nLocation: {name}")
                print(f"Retrieved {len(observations)} observations.")
            else:
                print("\nNo observations retrieved. Previous results kept.")
            pause()
        elif choice == "offline":
            # open a downloaded location without contacting the api
            options = []
            for name in cached_locations():
                options.append((name, name))
            if not options:
                note("No downloaded locations. Retrieve observations online first.")
                pause()
                continue
            options.append(("Back", None))
            name = select_menu("Choose a downloaded location", options)
            if name is not None:
                cached, downloaded = load_observations(name)
                if cached:
                    observations = cached
                    for observation in observations:
                        observation.selected_location = name
                    note(f"Offline data: {name} (downloaded {downloaded}).")
                    note("Photos and additional online information require internet access.")
                else:
                    note("Cached observations unavailable. Previous results kept.")
                pause()
        elif choice == "map":
            if observations:
                selected_location = getattr(observations[0], "selected_location", "Unknown")
            else:
                selected_location = "None selected"
            generate_map(observations, selected_location, player_sightings=shared_sightings(),
                         owner=player_manager.player.username,
                         active_slot=int(manager.file_path.parent.name.split("_")[-1]),
                         player=player_manager.player)
            pause()
        elif choice == "guide":
            wildlife_field_guide(observations, manager, player_manager)
        elif choice == "browse":
            browse_observations(observations)
        # search the observations already loaded instead of calling the api again
        elif choice == "search":
            clear_screen()
            heading("SEARCH FOR AN ANIMAL")
            if not observations:
                print("Retrieve observations first.")
            else:
                animal_name = input("\nEnter animal name: ").strip()
                if not animal_name:
                    print("Please enter an animal name.")
                else:
                    # count all matching observations before limiting the output
                    count = search_species(observations, animal_name)
                    print(f"\nMatching observations: {count}")
                    shown = 0
                    for observation in observations:
                        if observation.animal.name.lower() == animal_name.lower():
                            print("-" * 48)
                            print(f"Animal: {observation.animal.name}")
                            print(f"Scientific name: {observation.animal.scientific_name}")
                            print(f"Observer: {observation.observer}")
                            print(f"Date: {observation.date}")
                            print(f"Location: {observation.location}")
                            shown += 1
                            # stop after ten matches so the output isnt too long
                            if shown == 10:
                                break
                    if count > 10:
                        print(f"\nShowing 10 of {count} matching observations.")
            pause()


# call the relevant collection function until the user goes back
def collection_menu(manager, player_manager):
    while True:
        clear_screen()
        heading("MY COLLECTION")
        detail("Saved sightings", len(manager.sightings))
        choice = select_menu("Collection", [
            ("View My Sightings", "view"),
            ("View Sightings Map", "map"),
            ("Add a Sighting", "add"),
            ("Edit Sighting Notes", "edit"),
            ("Back to Main Menu", None),
        ])
        if choice is None:
            return
        if choice == "view":
            view_sightings(manager)
        elif choice == "map":
            # identify the active player by their save folder, even if usernames match
            active_slot = int(manager.file_path.parent.name.split("_")[-1])
            generate_map([], "Shared collection", personal=True,
                         player_sightings=shared_sightings(),
                         owner=player_manager.player.username, active_slot=active_slot,
                         player=player_manager.player)
            pause()
        elif choice == "add":
            add_sighting(manager, player_manager)
        elif choice == "edit":
            edit_sighting(manager)


# allow the user to view their progress and wildlife statistics
def progress_menu(manager, player_manager):
    while True:
        clear_screen()
        heading("MY PROGRESS")
        choice = select_menu("Progress", [
            ("View Player Profile", "profile"),
            ("My Achievements", "achievements"),
            ("Collection by Animal Group", "groups"),
            ("Change Username", "username"),
            ("View Discovered Species", "discoveries"),
            ("Wildlife Statistics", "statistics"),
            ("Back to Main Menu", None),
        ])
        if choice is None:
            return
        if choice == "profile":
            view_player_profile(player_manager.player, manager)
        elif choice == "achievements":
            view_achievements(player_manager.player, manager.sightings)
        elif choice == "groups":
            view_collection_groups(manager.sightings)
        elif choice == "username":
            change_username(player_manager)
        elif choice == "discoveries":
            view_discoveries(player_manager.player, manager.sightings)
        elif choice == "statistics":
            view_wildlife_statistics(player_manager.player, manager.sightings)


# start the app and keep showing the main menu until the user exits
def main():
    # prepare demo players and share downloaded observations between players
    try:
        seed_demo_players()
    except OSError as error:
        print(f"Unable to prepare demo saves: {error}")
        return
    observations = []
    while True:
        clear_screen()
        heading("WILDDEX - SELECT PLAYER")
        options = []
        for number in range(1, 4):
            folder = slot_folder(number)
            if (folder / "player.json").exists():
                saved_player, saved_manager = load_slot(number)
                label = f"Slot {number} - {saved_player.player.username} | Level {saved_player.player.level} | {len(saved_manager.sightings)} sightings"
            else:
                label = f"Slot {number} - Empty"
            options.append((label, number))
        options.append(("Exit WildDex", None))
        number = select_menu("Select player", options)
        if number is None:
            return
        player_manager, manager = load_slot(number)
        folder = slot_folder(number)
        # create a username and save folder for a new player
        if not (folder / "player.json").exists():
            username = input("  Choose a username: ").strip()
            if not username:
                continue
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                note(str(error))
                pause()
                continue
            player_manager.player.username = username
            if not player_manager.save_player():
                pause()
                continue
        # run the main menu using only the selected players managers
        while True:
            clear_screen()
            heading("WILDDEX - WILDLIFE DISCOVERY")
            print(f"\nWelcome, {player_manager.player.username}!")
            print(f"Level {player_manager.player.level} | {len(manager.sightings)} saved sightings\n")
            choice = select_menu("What would you like to do?", [
                ("Explore Wildlife", "explore"),
                ("My Collection", "collection"),
                ("My Progress", "progress"),
                ("Switch Player", "switch"),
                ("Exit WildDex", "exit"),
            ])
            if choice == "explore":
                # keep the updated observations when returning from the explore menu
                observations = explore_menu(observations, manager, player_manager)
            elif choice == "collection":
                collection_menu(manager, player_manager)
            elif choice == "progress":
                progress_menu(manager, player_manager)
            elif choice == "switch":
                break
            elif choice in ("exit", None):
                clear_screen()
                print("Thanks for exploring WildDex. Goodbye!")
                return
    

# only start the app if this file is run directly
if __name__ == "__main__":
    main()
