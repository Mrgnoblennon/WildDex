
import requests
import folium
from folium.plugins import MarkerCluster
from html import escape
import math
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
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



# reuse the local map server for every generated map
map_server = None


def open_map(output_file):
    global map_server
    # serve only the generated folder and let the operating system choose a free port
    if map_server is None:
        handler = partial(SimpleHTTPRequestHandler, directory=str(output_file.parent))
        map_server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        # run the server in the background so the terminal menu stays usable
        server_thread = Thread(target=map_server.serve_forever, daemon=True)
        server_thread.start()

    port = map_server.server_address[1]
    map_url = f"http://127.0.0.1:{port}/{output_file.name}"
    print(f"Map available at {map_url}")
    if not webbrowser.open(map_url):
        print("Open the map url manually in your browser.")


def generate_map(observations, location="Wildlife observations", personal=False, sightings=None, player_sightings=None, owner=None, active_slot=None, player=None):
    # skip records without valid coordinates
    records = []
    # combine observations and personal sightings without changing either saved list
    entries = []
    for record in observations:
        entries.append((record, personal, owner, None))
    if not personal and sightings:
        for record in sightings:
            entries.append((record, True, None, None))
    # add each players saved sightings with their username and slot number
    if player_sightings:
        for number, username, saved in player_sightings:
            for record in saved:
                entries.append((record, True, username, number))
    for record, is_personal, username, number in entries:
        if record.latitude is None or record.longitude is None:
            continue
        if math.isfinite(record.latitude) and math.isfinite(record.longitude):
            if -90 <= record.latitude <= 90 and -180 <= record.longitude <= 180:
                records.append((record, is_personal, username, number))
    if not records:
        print("No records with coordinates to display.")
        return

    first = records[0][0]
    wildlife_map = folium.Map(
        location=[first.latitude, first.longitude],
        zoom_start=11,
        tiles="OpenStreetMap",
        control_scale=True
    )
    # style the generated leaflet interface without changing the map tiles
    styles = """
    <style>
    .wd-panel,.leaflet-control-layers,.leaflet-bar {
        background:#26354b!important;color:#fff!important;
        border:1px solid #ffffff!important;border-radius:12px!important;
        box-shadow:0 3px 8px #17223455!important;font-family:Arial,sans-serif;
    }
    .wd-panel {padding:12px 16px;box-sizing:border-box}
    .wd-brand {font-size:26px;font-weight:1000;font-style:italic;color:#a8d978;
        letter-spacing:1px;text-shadow:2px 3px #172234}
    .wd-heading {font-size:18px;font-weight:900;color:white}
    .wd-muted {font-size:11px;color:#dbe5f4}
    .wd-player {display:flex;align-items:center;gap:10px;margin:8px 0}
    .wd-level {background:#a8d978;color:#19221a;border:1px solid #ffffff;
        border-radius:9px;padding:5px 10px;text-align:center;font-weight:900}
    .wd-level strong {display:block;font-size:24px;line-height:1}
    .wd-xp {height:12px;background:#172234;border:1px solid #ffffff;border-radius:6px;overflow:hidden}
    .wd-xp span {display:block;height:100%;background:#79bd54}
    .wd-stat {display:inline-block;background:#394c66;border-radius:6px;padding:4px 8px;margin:3px 3px 0 0;font-weight:bold}
    .leaflet-control-layers {padding:8px!important;min-width:150px}
    .leaflet-control-layers label {display:block;background:#394c66;color:white;
        padding:5px 8px;margin:3px 0;border:1px solid #ffffff;border-radius:7px;
        font-weight:800;cursor:pointer;box-shadow:0 1px 2px #17223455}
    .leaflet-control-layers label:hover {background:#4c6380}
    .leaflet-control-layers input {accent-color:#79bd54}
    .leaflet-bar a {background:#394c66!important;color:white!important;border-color:#ffffff!important}
    .leaflet-popup-content-wrapper,.leaflet-popup-tip {background:#26354b!important;color:white!important}
    .leaflet-popup-content-wrapper {border:1px solid #ffffff;border-radius:12px;box-shadow:0 3px 8px #17223455}
    .leaflet-popup-content {margin:10px!important}
    .leaflet-container a.leaflet-popup-close-button {color:white!important}
    .wd-popup {width:250px;color:#fff;font-family:Arial,sans-serif}
    .wd-popup img {border:1px solid #ffffff;box-sizing:border-box}
    .wd-popup-tag {color:#a8d978;font-size:11px;font-weight:900;letter-spacing:1px;margin-bottom:6px}
    .wd-popup-name {background:#394c66;padding:8px;border-radius:7px;margin:6px 0}
    .wd-popup-name strong {font-size:22px;font-weight:900;font-style:italic;text-transform:uppercase}
    .wd-popup b {color:#a8d978}
    .wd-marker {background:none;border:none}
    .wd-pin {width:25px;height:25px;border:1px solid #ffffff;border-radius:50% 50% 50% 10%;
        transform:rotate(-45deg);box-shadow:-1px 2px 3px #0004;display:flex;align-items:center;justify-content:center}
    .wd-pin i {transform:rotate(45deg);color:white;font-size:14px;text-shadow:1px 1px #19221e}
    .marker-cluster {background:transparent!important;border:0!important;box-shadow:none!important}
    .marker-cluster div {background:#a8d978!important;border:1px solid #ffffff!important;color:#172234!important}
    .wd-cluster {background:transparent!important;border:none!important}
    .wd-cluster span {display:flex;align-items:center;justify-content:center;width:100%;height:100%;
        box-sizing:border-box;border:1px solid #ffffff;border-radius:50%;color:#fff;
        font-size:12px;font-weight:900;text-shadow:0 1px 2px #000;box-shadow:0 2px 4px #0004}
    .wd-hud {width:340px}
    .wd-legend hr {margin:6px 0!important}
    .wd-legend {line-height:1.45!important}
    .leaflet-control-layers-separator {margin:4px 0!important}
    /* keep the arcade buttons while using light cards against the map */
    .wd-panel,.leaflet-control-layers,.leaflet-popup-content-wrapper,.leaflet-popup-tip {
        background:#ffffff!important;color:#26354b!important;
        border-color:#cbd5e1!important;
    }
    .wd-brand {color:#26354b;text-shadow:1px 2px #a8d978}
    .wd-heading,.wd-popup {color:#26354b}
    .wd-muted,.wd-hud small {color:#52647a}
    .wd-stat {color:white}
    .wd-popup-tag,.wd-popup b {color:#52647a}
    .wd-popup-name {color:white}
    .leaflet-container a.leaflet-popup-close-button {color:#26354b!important}
    /* use pale green controls instead of dark button backgrounds */
    .wd-stat,.leaflet-control-layers label,.leaflet-bar a,.wd-popup-name {
        background:#e4f1d9!important;color:#243522!important;
        border-color:#b9d3a8!important;
    }
    .leaflet-control-layers label:hover,.leaflet-bar a:hover {background:#cde6ba!important}
    .wd-xp {background:#e5eadf;border-color:#d1ddc8}
    .wd-level {border-color:#8cbd69}
    .wd-notice {background:#edf6e5;color:#31572a;border:1px solid #b9d3a8;
        border-radius:7px;padding:8px;margin-top:8px;font-size:12px;font-weight:bold}
    .leaflet-control-layers-base,.leaflet-control-layers-separator {display:none}
    @media(max-width:650px) {
        .wd-hud {max-width:52%!important;padding:8px!important}
        .wd-brand {font-size:19px}
        .wd-heading {font-size:14px}
        .wd-legend {max-height:25vh;overflow:auto;font-size:11px!important}
        .leaflet-control-layers {min-width:100px;font-size:11px}
    }
    </style>
    """
    wildlife_map.get_root().header.add_child(folium.Element(styles))

    # keep a separate cluster for each animal group so it can be filtered
    clusters = {}
    colours = {"Birds": "blue", "Mammals": "green", "Reptiles": "orange",
               "Amphibians": "darkgreen", "Insects": "purple", "Fish": "cadetblue"}
    points = []
    for record, is_personal, username, number in records:
        animal = record.animal
        name = escape(str(animal.name))
        scientific = escape(str(animal.scientific_name))
        group = getattr(animal, "group", "Other")
        if group not in colours:
            group = "Other"
        # create a filter layer when the first animal in a group is found
        # keep personal sightings independently selectable on the combined map
        layer_name = group
        if is_personal and (not personal or player_sightings):
            layer_name = f"Slot {number} - {escape(str(username))}" if number is not None else "Personal sightings"
        # identify the currently selected players layer
        if number is not None and number == active_slot:
            layer_name += " (You)"
        if layer_name not in clusters:
            layer = folium.FeatureGroup(name=layer_name).add_to(wildlife_map)
            # match each cluster token to its player or animal group
            token_colours = {"Birds":"#38aadd", "Mammals":"#72af26", "Reptiles":"#f69730",
                             "Amphibians":"#547b35", "Insects":"#c54bad", "Fish":"#436978", "Other":"#777777"}
            token_colour = token_colours.get(group, "#777777")
            if number is not None:
                token_colour = {1:"#38aadd", 2:"#f69730", 3:"#c54bad"}[number]
            # keep clusters compact and separate nearby markers when zoomed in
            cluster_icon = """
            function(cluster) {
                var count = cluster.getChildCount();
                var size = count < 10 ? 24 : (count < 50 ? 29 : 34);
                return L.divIcon({
                    html: '<span style="background:COLOUR">' + count + '</span>',
                    className: 'wd-cluster',
                    iconSize: [size, size]
                });
            }
            """.replace("COLOUR", token_colour)
            clusters[layer_name] = MarkerCluster(
                icon_create_function=cluster_icon,
                max_cluster_radius=60,
                spiderfy_distance_multiplier=1.5,
                show_coverage_on_hover=False
            ).add_to(layer)
        place = escape(str(record.location or "Unknown"))
        recorded = escape(str(record.date or "Unknown"))
        photo = ""
        # personal sightings only show a photo if one was actually saved
        if is_personal:
            image = record.image
            extra = f"<b>Notes</b><br>{escape(str(record.notes or 'None'))}"
            if username:
                extra = f"<b>Player</b><br>{escape(str(username))}<br>" + extra
        else:
            image = record.image_urls[0] if record.image_urls else ""
            extra = f"<b>Observer</b><br>{escape(str(record.observer or 'Unknown'))}"
        if image and image.startswith(("https://", "http://")):
            photo = f'<img src="{escape(image, quote=True)}" style="width:100%;height:150px;object-fit:cover;border-radius:10px" onerror="this.style.display=\'none\'">'
        else:
            photo = '<div style="padding:18px;background:#e4ede5;border-radius:10px;text-align:center;color:#45614e">No photograph saved</div>'
        # present each wildlife record as an arcade discovery card
        popup = f"""
        <div class="wd-popup">
          <div class="wd-popup-tag">{"★ PERSONAL SIGHTING" if is_personal else "WILDLIFE OBSERVATION"}</div>
          {photo}
          <div class="wd-popup-name"><small>{escape(str(group))}</small><br>
          <strong>{name}</strong><br><em>{scientific}</em></div>
          <hr style="border:0;border-top:1px solid #dce7dd">
          <div style="line-height:1.5"><b>Location</b><br>{place}<br>
          <b>Date</b><br>{recorded}<br>{extra}<br>
          <b>Coordinates</b><br>{record.latitude:.5f}, {record.longitude:.5f}</div>
        </div>"""
        # use a different star colour for each player on the shared map
        marker_colour = colours.get(group, "gray")
        if number is not None:
            marker_colour = {1: "blue", 2: "orange", 3: "purple"}[number]
        # draw the same leaf and star symbols with a thicker arcade outline
        pin_colours = {"blue":"#38aadd", "green":"#72af26", "orange":"#f69730",
                       "darkgreen":"#547b35", "purple":"#c54bad", "cadetblue":"#436978", "gray":"#777777"}
        symbol = "star" if is_personal else "leaf"
        pin = f'<div class="wd-pin" style="background:{pin_colours[marker_colour]}"><i class="fa fa-{symbol}"></i></div>'
        folium.Marker(
            [record.latitude, record.longitude],
            tooltip=name,
            popup=folium.Popup(popup, max_width=290),
            icon=folium.DivIcon(html=pin, class_name="wd-marker", icon_size=(29, 29), icon_anchor=(14, 27))
        ).add_to(clusters[layer_name])
        points.append([record.latitude, record.longitude])

    # let the player show or hide animal groups from the map
    folium.LayerControl(position="topright", collapsed=False).add_to(wildlife_map)

    # fit the map around all records instead of only the first one
    if len(points) > 1:
        wildlife_map.fit_bounds(points, max_zoom=14)
    title = "Player sightings" if personal else "Wildlife observations"
    if personal and owner:
        title += f" — {escape(str(owner))} (Slot {active_slot})"
    source = "Shared collection" if personal else ("Downloaded data" if getattr(first, "offline", False) else "Live API data")
    if not personal and (sightings or player_sightings):
        source += " + personal sightings"
    # display the active players actual progress rather than fixed example values
    player_hud = ""
    if player is not None:
        own_count = 0
        for number, username, saved in player_sightings or []:
            if number == active_slot:
                own_count = len(saved)
        xp = max(0, min(100, player.xp))
        player_hud = f"""<div class="wd-player"><div class="wd-level"><strong>{player.level}</strong>LEVEL</div>
        <div style="flex:1"><b>{escape(str(player.username))}</b><br><small>{escape(player.get_rank())}</small>
        <div class="wd-xp"><span style="width:{xp}%"></span></div><small>{player.xp}/100 XP</small></div></div>
        <span class="wd-stat">{own_count} sightings</span><span class="wd-stat">{len(player.discovered_species)} discoveries</span>"""
    # explain how to load observations when only player sightings are available
    notice = ""
    if not personal and not observations:
        title = "Player sightings"
        source = "Personal sightings only"
        location = "No observation location selected"
        notice = '<div class="wd-notice">No wildlife observations loaded. Return to WildDex → Explore Wildlife and load live or downloaded observations, then generate the map again.</div>'
    banner = f"""
    <div class="wd-panel wd-hud" style="position:fixed;top:12px;left:50px;z-index:9999;max-width:45%">
    <div class="wd-brand">WILDDEX</div>
    <div class="wd-heading">{title}</div>
    {player_hud}
    {notice}
    <div style="font-size:13px;margin-top:5px">{escape(str(location))} · {len(records)} records · {source}</div>
    <div style="font-size:11px;margin-top:5px;color:#52647a">Click a marker to explore · Map tiles and photos require internet</div>
    </div>"""
    wildlife_map.get_root().html.add_child(folium.Element(banner))

    # explain the marker icons and animal group colours
    legend = """
    <div class="wd-panel wd-legend" style="position:fixed;bottom:35px;left:12px;z-index:9999;font-size:13px;line-height:1.7">
      <b>Map legend</b><br>
      <i class="fa fa-leaf"></i> iNaturalist observation<br>
      <i class="fa fa-star"></i> Personal sighting<br>
      <hr style="border:0;border-top:1px solid #dce7dd">
    """
    legend_colours = {"Birds": "#38aadd", "Mammals": "#72af26",
                      "Reptiles": "#f69730", "Amphibians": "#547b35",
                      "Insects": "#c54bad", "Fish": "#436978", "Other": "#777777"}
    for group, colour in legend_colours.items():
        if personal and player_sightings:
            continue
        legend += f'<span style="color:{colour}">&#9679;</span> {group}<br>'
    # show the player colours separately from the animal group colours
    if player_sightings:
        legend += "<hr><b>Player stars</b><br>"
        for number, username, saved in player_sightings:
            colour = {1: "#38aadd", 2: "#f69730", 3: "#c54bad"}[number]
            label = " (You)" if number == active_slot else ""
            legend += f'<span style="color:{colour}">&#9733;</span> Slot {number} - {escape(str(username))}{label}<br>'
    legend += '<small>Numbered circles group nearby records.</small></div>'
    wildlife_map.get_root().html.add_child(folium.Element(legend))

    # save each map separately and try opening it in the default browser
    try:
        output_folder = Path(__file__).resolve().parent / "generated"
        output_folder.mkdir(exist_ok=True)
        filename = "my_sightings_map.html" if personal else "wilddex_map.html"
        output_file = output_folder / filename
        wildlife_map.save(str(output_file))
        print(f"Map saved to {output_file}")
        open_map(output_file)
    except OSError as error:
        print(f"Unable to save or serve map: {error}")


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


