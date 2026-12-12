# retrieve educational species information from wikipedia

import requests
import textwrap
from urllib.parse import quote
from bs4 import BeautifulSoup
import re


def get_species_info(scientific_name):
    # fetch a wikipedia article using a scientific name.
    if not scientific_name:
        return None

    # replace spaces with underscores and encode the name so it can be used in a url
    page_title = quote(
        scientific_name.strip().replace(" ", "_"),
        safe=""
    )

    url = (
        "https://en.wikipedia.org/api/rest_v1/"
        f"page/summary/{page_title}"
    )

    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": (
                    "WildDex/1.0 "
                    "(educational wildlife discovery project)"
                ),
                "Accept": "application/json",
            },
            timeout=10
        )

        # return no information if wikipedia has no matching page
        if response.status_code == 404:
            return None

        response.raise_for_status()
        data = response.json()

        # avoid displaying disambiguation pages
        if data.get("type") != "standard":
            return None

        summary = data.get("extract")

        if not summary:
            return None

        # clean each overview paragraph while preserving paragraph breaks
        paragraphs = []
        for paragraph in summary.split("\n"):
            text = clean_article_text(paragraph)
            if text:
                paragraphs.append(text)
        summary = "\n".join(paragraphs)
        if not summary:
            return None

        # retrieve the original article link from the nested response dictionaries
        article_url = (
            data.get("content_urls", {})
                .get("desktop", {})
                .get("page")
        )

        # return the information needed by the species display
        return {
            "title": data.get("title", scientific_name),
            "description": data.get("description"),
            "summary": summary,
            "source": article_url or url,
        }

    except (requests.RequestException, ValueError, TypeError):
        return None


# wrap each paragraph separately and leave a gap between paragraphs
def print_article_paragraphs(text):
    for paragraph in text.split("\n"):
        if paragraph.strip():
            print(textwrap.fill(paragraph, width=76))
            print()


def display_species_info(animal):
    # display educational information about a species.
    print("\n" + "=" * 48)
    print("  MORE ABOUT THIS SPECIES")
    print("=" * 48)

    print(f"\nSpecies: {animal.name}")
    print(f"Scientific name: {animal.scientific_name}")

    # genus-level taxa and higher ranks are not
    # necessarily individual species.
    if animal.rank != "species":
        print(
            "\nThis taxon is not identified at species level."
        )
        print(
            "An exact species profile may not be available."
        )
        return

    print("\nRetrieving species information...")

    info = get_species_info(animal.scientific_name)

    if info is None:
        print("\nNo matching species article was found.")
        print("Try another species from the Field Guide.")
        return

    print(f"\nArticle: {info['title']}")

    if info["description"]:
        print(f"Description: {info['description']}")

    print("\nSPECIES OVERVIEW")
    print("-" * 48)

    # display the overview with the original paragraph breaks
    print_article_paragraphs(info["summary"])


    # retrieve the extra habitat and ecology sections separately from the summary
    ecology = get_ecological_info(animal.scientific_name)

    print("\nHABITAT AND DISTRIBUTION")
    print("-" * 48)
    print_article_paragraphs(
        ecology["habitat"] or
        "No dedicated habitat or distribution section available."
    )

    print("\nECOLOGY AND BEHAVIOUR")
    print("-" * 48)
    print_article_paragraphs(
        ecology["ecology"] or
        "No dedicated ecology section available."
    )

    print("\nPopulation trend: Not verified")
    print("Ecological role: Not separately verified")
    print("Major threats: Not separately verified")

    if ecology["source"]:
        print("\nEcological information source:")
        print(ecology["source"])

    print("\nSource:")
    print(info["source"])

    print(
        "\nNote: This is a general reference article, "
        "not an official conservation assessment."
    )


# remove raw web addresses and numbered citations from article text
def clean_article_text(text):
    text = re.sub(r"(?:https?://|www\.)[^\s<>]+", "", text)
    text = re.sub(r"\[\d+\]", "", text)
    return " ".join(text.split())


# use beautifulsoup to extract readable paragraphs from wikipedia html
def extract_section_text(html):
    soup = BeautifulSoup(html, "html.parser")

    # remove citations, scripts and styling before collecting paragraphs
    for element in soup.find_all(["sup", "style", "script"]):
        element.decompose()

    paragraphs = []
    for paragraph in soup.find_all("p"):
        # keep readable link text but remove raw web addresses
        text = clean_article_text(paragraph.get_text())
        if text:
            paragraphs.append(text)

    # preserve paragraph breaks for easier reading in the terminal
    return "\n".join(paragraphs)


def get_ecological_info(scientific_name):
    # start with empty values in case the article has no matching sections
    result = {
        "habitat": None,
        "ecology": None,
        "source": None,
    }

    if not scientific_name:
        return result

    api_url = "https://en.wikipedia.org/w/api.php"

    headers = {
        "User-Agent": "WildDex/1.0 (educational project)"
    }

    try:
        # request the list of article sections before retrieving their contents
        response = requests.get(
            api_url,
            params={
                "action": "parse",
                "page": scientific_name,
                "prop": "sections",
                "format": "json",
                "redirects": 1,
            },
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()

        data = response.json().get("parse", {})
        sections = data.get("sections", [])

        if not data:
            return result

        title = data.get("title", scientific_name)
        result["source"] = (
            "https://en.wikipedia.org/wiki/"
            + quote(title.replace(" ", "_"), safe="")
        )

        # group possible section headings by the type of information we want
        keywords = {
            "habitat": (
                "habitat", "distribution", "range"
            ),
            "ecology": (
                "ecology", "behaviour", "behavior",
                "diet", "feeding"
            ),
        }

        for section in sections:
            heading = section.get("line", "").lower()

            for category, terms in keywords.items():
                # skip categories that already have a matching section
                if result[category] is not None:
                    continue

                # check whether any of the category keywords appear in the section heading
                matching_section = False
                for term in terms:
                    if term in heading:
                        matching_section = True
                        break
                if not matching_section:
                    continue

                # request the html for the matching section using its index
                detail = requests.get(
                    api_url,
                    params={
                        "action": "parse",
                        "page": title,
                        "prop": "text",
                        "section": section["index"],
                        "format": "json",
                    },
                    headers=headers,
                    timeout=10,
                )
                detail.raise_for_status()

                # extract the section html from the nested api response
                html = (
                    detail.json()
                    .get("parse", {})
                    .get("text", {})
                    .get("*", "")
                )

                # extract and clean the article paragraphs
                text = extract_section_text(html)

                if text:
                    # store the first matching section for this category
                    result[category] = text

        return result

    except (requests.RequestException, ValueError, KeyError):
        return result
