#!/usr/bin/env python3
import hashlib
import json
import re
import sys
import time
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib import robotparser
from urllib.parse import unquote, urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

USER_AGENT = "Kulturkalender/1.0 (+https://github.com/FahrtRad/kulturkalender)"
BROWSER_USER_AGENT = "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
HEADERS = {"User-Agent": USER_AGENT}
BROWSER_HEADERS = {"User-Agent": BROWSER_USER_AGENT}
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "data" / "events.json"


@dataclass(frozen=True)
class Source:
    name: str
    region: str
    url: str
    parser: str
    delay: float = 0.0
    browser: bool = False
    fetch_url: str | None = None


SOURCES = (
    Source("allgaeu", "Allgäu", "https://www.allgaeu.de/kultur/veranstaltungen", "allgaeu"),
    Source("kempten", "Kempten", "https://www.kempten-erleben.de/events", "kempten"),
    Source("memmingen", "Memmingen", "https://www.memmingen.de/veranstaltungen.html", "memmingen"),
    Source("mewo", "Memmingen", "https://www.mewo-kunsthalle.de/kalender.html", "mewo"),
    Source("kaufbeuren", "Kaufbeuren", "https://www.kaufbeuren-tourismus.de/veranstaltungskalender", "kaufbeuren"),
    Source("kub", "Bregenz", "https://www.kunsthaus-bregenz.at/kalender", "kub"),
    Source("kunsthalle_kempten", "Kempten", "https://www.kunsthalle-kempten.de/", "kunsthalle_kempten"),
    Source("badstube_wangen", "Wangen im Allgäu", "https://www.wangen.de/buerger/leben-in-wangen/kunst-und-kultur/staedtische-galerie-in-der-badstube", "badstube_wangen"),
    Source("vaudeville", "Lindau", "https://www.adticket.de/Club-Vaudeville.html", "reservix", browser=True),
    Source("kqa", "Kempten", "https://kulturquartier-allgaeu.de/programm/aktuell", "kqa"),
    Source("backstage", "München", "https://www.muenchen.de/veranstaltungen/veranstaltungsorte/backstage", "muenchen"),
    Source("roxy", "Ulm/Neu-Ulm", "https://www.roxy.ulm.de/programm/programm.php", "roxy"),
    Source("kinokempten", "Kempten", "https://www.kino.de/kinoprogramm/stadt/kempten/kino/colosseum-center-kempten/", "kino_de_api", fetch_url="https://kntkapi.apps.stroeermb.de/api/cinema/1904/"),
    Source("cineplex", "Memmingen", "https://www.kino.de/kinoprogramm/stadt/memmingen/kino/cineplex-memmingen/", "kino_de_api", fetch_url="https://kntkapi.apps.stroeermb.de/api/cinema/1320/"),
    Source("parktheater", "Lindau", "https://www.cinema.de/kino/kinoprogramm/lindau/parktheater-und-studio", "cinema_de"),
    Source("ulm", "Ulm/Neu-Ulm", "https://veranstaltungen.ulm.de/", "ulm", 5.0, fetch_url="https://veranstaltungen.ulm.de/leoonline/portals/ulm/veranstaltungen/suche/rubrik/Kultur"),
    Source("augsburg", "Augsburg", "https://www.augsburg-city.de/events-kultur/veranstaltungskalender/", "augsburg"),
    Source("muenchen", "München", "https://www.muenchen.de/veranstaltungen/event/termine-der-woche", "muenchen"),
    Source("lindau", "Lindau", "https://www.lindau.de/veranstaltungen/", "lindau"),
    Source("lindau_kultur", "Lindau", "https://kultur.lindau.de/", "lindau_kultur"),
)


def clean_text(value):
    return " ".join((value or "").split())


def parse_date_range(text):
    text = clean_text(text)
    full_dates = list(re.finditer(r"\d{1,2}\.\d{1,2}\.\d{4}", text))
    if len(full_dates) >= 2 and re.search(r"[–-]", text[full_dates[0].end():full_dates[1].start()]):
        day1, month1, year1 = map(int, full_dates[0].group().split("."))
        day2, month2, year2 = map(int, full_dates[1].group().split("."))
        return date(year1, month1, day1), date(year2, month2, day2)
    short_range = re.search(
        r"(\d{1,2})\.(\d{1,2})\.\s*[–-]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})",
        text,
    )
    if short_range:
        day1, month1, day2, month2, year2 = map(int, short_range.groups())
        end = date(year2, month2, day2)
        start = date(year2, month1, day1)
        if start > end:
            start = date(year2 - 1, month1, day1)
        return start, end
    iso = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if iso:
        return date.fromisoformat(iso.group(1)), None
    single = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if single:
        day, month, year = map(int, single.groups())
        return date(year, month, day), None
    return None, None


def parse_time(text):
    match = re.search(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?", clean_text(text))
    if not match:
        return None
    return f"{int(match.group(1)):02d}:{match.group(2)}"


def parse_iso_date(value):
    value = clean_text(value)
    if not value:
        return None, None
    if re.match(r"^\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value[:10]), parse_time(value)
    start, end = parse_date_range(value)
    return start, end


def contains_word(text, word):
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


def has_music_reference(text):
    return any(word in text for word in ("konzert", "klassik", "jazz", "blasmusik", "musik", "piano", "song", "musiker", "instrument", "orchester", "kammermusik", "gesang", "gitarre", "blues", "electro", "techno", "disco", "garage", "boogie", "indie", "turntable", "beatbox")) or any(contains_word(text, word) for word in ("rock", "pop", "dj", "band", "chor", "punk"))


def normalize_category(*values):
    text = " ".join(clean_text(value) for value in values if value).lower()
    if any(word in text for word in ("film", "kino")):
        return "Film"
    if any(word in text for word in ("ausstellung", "museum", "galerie", "kunst", "foto")):
        return "Ausstellung"
    if any(word in text for word in ("theater", "bühne", "musical", "opera", "komödie", "kabarett", "comedy", "lesung", "literatur")):
        return "Theater"
    if has_music_reference(text):
        return "Konzert"
    if any(word in text for word in ("festival", "fest", "markt", "jahrmarkt")):
        return "Festival"
    return "Sonstiges"


def normalize_event_category(category, title, description=""):
    event_category = normalize_category(category, title)
    if event_category != "Sonstiges":
        return event_category
    description_text = clean_text(description).lower()
    if re.search(r"\b(theater|bühne|schauspiel|komödie|kabarett|lesung|oper|musical|stück)\b", description_text):
        return "Sonstiges"
    return "Konzert" if has_music_reference(description_text) else "Sonstiges"


def venue_event_category(source, title, category="", description=""):
    if source.name == "backstage" and re.search(r"\bwrestling\b", title, re.IGNORECASE):
        return "Sonstiges"
    normalized = normalize_category(title, category, description)
    if normalized != "Sonstiges":
        return normalized
    if source.name in {"vaudeville", "backstage"}:
        return "Konzert"
    return normalized


CHURCH_PATTERN = re.compile(r"kirche|kirchlich|gottesdienst|predigt|taizé|taize|andacht|gebet|religion|glauben", re.IGNORECASE)


def is_church_event(event):
    text = " ".join(str(event.get(key) or "") for key in ("title", "category", "location", "description"))
    return bool(CHURCH_PATTERN.search(text))


def make_event(source, title, start, url, *, end=None, time_value=None, location="", category="", description="", image="", preserve_category=False):
    title = clean_text(title)
    if not title or start is None:
        return None
    url = urljoin(source.url, clean_text(url) or source.url)
    image = clean_text(image)
    if preserve_category:
        event_category = category or normalize_category(category, title)
    else:
        event_category = normalize_event_category(category, title, description)
    event_id = hashlib.sha1(f"{source.name}|{url}|{start.isoformat()}|{time_value or ''}|{title}".encode()).hexdigest()[:20]
    event = {
        "id": event_id,
        "title": title,
        "start": start.isoformat(),
        "end": end.isoformat() if end else None,
        "time": time_value or None,
        "location": clean_text(location) or None,
        "category": event_category,
        "region": source.region,
        "source": source.name,
        "url": url,
        "description": clean_text(description)[:500] or None,
    }
    if image:
        event["image"] = urljoin(source.url, image)
    return None if is_church_event(event) else event


def extract_image(container, selector="img[src]"):
    image = container.select_one(selector) if container else None
    return image["src"] if image else ""


def parse_allgaeu(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select("li.listItem"):
        title = item.select_one(".listItem__title__text")
        date_element = item.select_one(".listItem__date__date")
        link = item.select_one("a.listItem__cta[href]")
        if not title or not date_element or not link:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        category = item.select_one(".listItem__category--event")
        location = item.select_one(".listItem__subline")
        description = item.select_one(".listItem__description")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"],
            end=end,
            location=location.get_text(" ", strip=True) if location else "",
            category=category.get_text(" ", strip=True) if category else "",
            description=description.get_text(" ", strip=True) if description else "",
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


def parse_kempten(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for card in soup.select("article.card"):
        title = card.select_one("h4")
        date_element = card.select_one(".card-date")
        link = card.select_one("a.card-link[href]")
        if not title or not date_element or not link:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        location = card.select_one(".card-body .typo-text p")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"],
            end=end,
            location=location.get_text(" ", strip=True) if location else "",
            image=extract_image(card),
        )
        if event:
            events.append(event)
    return events


def parse_ulm(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".leo_eventlist_event"):
        title = item.select_one(".leo_eventlist_description h2 a[href]")
        time_element = item.select_one(".leo_eventlist_time")
        if not title or not time_element:
            continue
        start, end = parse_date_range(time_element.get_text(" ", strip=True))
        venue = item.select_one(".leo_eventlist_venue")
        description = item.select_one(".leo_eventlist_description")
        title_text = title.get_text(" ", strip=True)
        description_text = description.get_text(" ", strip=True) if description else ""
        category = "Kultur" if "/Kultur/" in title["href"] else ""
        event_category = normalize_category(category, title_text, description_text)
        image = extract_image(item, ".leo_eventlist_image img[src]")
        event = make_event(
            source,
            title_text,
            start,
            title["href"],
            end=end,
            time_value=parse_time(time_element.get_text(" ", strip=True)),
            location=venue.get_text(" ", strip=True) if venue else "",
            category=event_category,
            preserve_category=True,
            image=image.replace("width=135", "width=582") if image else "",
        )
        if event:
            events.append(event)
    return events


def parse_augsburg(html, source):
    soup = BeautifulSoup(html, "html.parser")
    calendar = soup.select_one(".events-calendar[data-events]")
    if not calendar:
        return []
    items = json.loads(calendar["data-events"])
    events = []
    for item in items:
        start, end = parse_date_range(item.get("startDateTime") or item.get("startDate") or "")
        event = make_event(
            source,
            item.get("name", ""),
            start,
            item.get("permalink", ""),
            end=end,
            time_value=parse_time(item.get("startDateTime") or item.get("timeFormatted") or ""),
            location=item.get("location", ""),
            category=item.get("categoryName", ""),
            description=item.get("description", ""),
        )
        if event:
            events.append(event)
    return events


def parse_muenchen(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".m-event-list-item"):
        title_element = item.select_one("[itemprop=name]")
        start_element = item.select_one("time[itemprop=startDate][datetime]")
        if not title_element or not start_element:
            continue
        start = date.fromisoformat(start_element["datetime"][:10])
        end_element = item.select_one("time[itemprop=endDate][datetime]")
        end = date.fromisoformat(end_element["datetime"][:10]) if end_element else None
        title = re.sub(r"^\d{1,2}\.\d{1,2}\.\d{4},\s*", "", clean_text(title_element.get_text(" ", strip=True)))
        time_element = item.select_one(".m-event-list-item__detail time[datetime]")
        location = item.select_one("[itemprop=location]")
        category = item.select_one(".m-event-list-item__category")
        category_text = category.get_text(" ", strip=True) if category else ""
        link = item.select_one(".m-event-list-item__headline a[href]")
        event = make_event(
            source,
            title,
            start,
            link["href"] if link else source.url,
            end=end,
            time_value=parse_time(time_element["datetime"]) if time_element else None,
            location=location.get_text(" ", strip=True) if location else "",
            category=venue_event_category(source, title, category_text),
            preserve_category=source.name == "backstage",
        )
        if event:
            events.append(event)
    return events


def parse_lindau(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".event-teaser"):
        title = item.select_one(".teaser-title")
        date_element = item.select_one("time.teaser-date[datetime]")
        link = item.select_one("a[href*='/veranstaltungen/'][href]")
        if not title or not date_element or not link:
            continue
        start, time_value = parse_iso_date(date_element["datetime"])
        category = item.select_one(".teaser-inner > span")
        location_icon = item.select_one("i.fa-map-marker-alt")
        time_icon = item.select_one("i.fa-clock")
        description = item.select_one(".teaser-body")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"],
            time_value=time_value or parse_time(item.get_text(" ", strip=True)),
            location=location_icon.parent.get_text(" ", strip=True) if location_icon else "",
            category=category.get_text(" ", strip=True) if category else "",
            description=description.get_text(" ", strip=True) if description else "",
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


def parse_lindau_kultur(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".teaser-entry"):
        title = item.select_one("h3")
        link = item.select_one("a.teaser-link[href]")
        date_element = item.select_one(".teaser-content .row span.mr-2")
        if not title or not link or not date_element:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        description = item.select_one(".teaser-content p")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"],
            end=end,
            description=description.get_text(" ", strip=True) if description else "",
        )
        if event:
            events.append(event)
    return events


def parse_memmingen(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for card in soup.select("article.event-card"):
        title = card.select_one(".event-card-title a[href]")
        calendar_link = card.select_one('a[href^="data:text/calendar"]')
        if not title or not calendar_link:
            continue
        calendar = unquote(calendar_link["href"])
        start_match = re.search(r"DTSTART[^:]*:(\d{8})T(\d{6})", calendar)
        end_match = re.search(r"DTEND[^:]*:(\d{8})T(\d{6})", calendar)
        if not start_match:
            continue
        start = datetime.strptime(start_match.group(1), "%Y%m%d").date()
        start_time = f"{start_match.group(2)[:2]}:{start_match.group(2)[2:4]}"
        end = datetime.strptime(end_match.group(1), "%Y%m%d").date() if end_match else None
        if start == date(start.year, 1, 1) and end == date(start.year, 12, 31) and start_time == "00:00":
            continue
        category = card.select_one(".event-category .event-card-fact-label-categorie")
        address = card.select_one(".event-card-address")
        summary = card.select_one(".event-card-summary")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            title["href"],
            end=end,
            time_value=start_time if start_time != "00:00" else None,
            location=address.get_text(" ", strip=True) if address else "",
            category=category.get_text(" ", strip=True) if category else "",
            description=summary.get_text(" ", strip=True) if summary else "",
            image=extract_image(card),
        )
        if event:
            events.append(event)
    return events


def parse_kaufbeuren(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".kft-event"):
        title = item.select_one(".kft-event-title")
        date_element = item.select_one(".kft-event-date")
        link = item.select_one("a.kft-event-link[href]")
        if not title or not date_element or not link:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        time_element = item.select_one(".kft-event-time")
        category = item.select_one(".kft-cat-badge")
        location = item.select_one(".kft-event-ort span")
        description = item.select_one(".kft-event-teaser")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"],
            end=end,
            time_value=parse_time(time_element.get_text(" ", strip=True)) if time_element else None,
            location=location.get_text(" ", strip=True) if location else "",
            category=category.get_text(" ", strip=True) if category else "",
            description=description.get_text(" ", strip=True) if description else "",
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


def parse_reservix(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select("a.c-list-item-event"):
        title = item.select_one(".c-list-item-event__headline")
        time_element = item.select_one("time[datetime]")
        if not title or not time_element:
            continue
        start, time_value = parse_iso_date(time_element["datetime"])
        venue = item.select_one(".c-list-item-event__venue-name")
        city = item.select_one(".c-list-item-event__city")
        location = " ".join(clean_text(value) for value in (venue.get_text(" ", strip=True) if venue else "", city.get_text(" ", strip=True) if city else "") if value)
        subtitle = item.select_one(".c-list-item-event__subtitle")
        title_text = title.get_text(" ", strip=True)
        description_text = subtitle.get_text(" ", strip=True) if subtitle else ""
        event = make_event(
            source,
            title_text,
            start,
            item["href"],
            time_value=time_value,
            location=location,
            category=venue_event_category(source, title_text, description=description_text),
            preserve_category=True,
            description=description_text,
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


KQA_CONCERT_PATTERN = re.compile(
    r"\b(konzert\w*|musik\w*|musikalisch\w*|band|sax|gitarre|gesang|songwriter|songs?|blues|jazz|rock|punk|electro|techno|disco|garage|boogie|indie|new\s*wave|turntables?|dj)\b",
    re.IGNORECASE,
)
KQA_NON_CONCERT_PATTERN = re.compile(r"comedy|open stage|poetry|quiz|spieleabend|djembe", re.IGNORECASE)


def kqa_concert_category(title, text):
    if KQA_NON_CONCERT_PATTERN.search(title) or normalize_category(title) != "Sonstiges":
        return None
    return "Konzert" if KQA_CONCERT_PATTERN.search(f"{title} {text}") else None


def parse_kqa(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".events-info"):
        title = item.select_one("h3 a[href]")
        date_element = item.select_one(".events-info-date")
        if not title or not date_element:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        location = item.select_one(".events-info-location")
        description = item.select_one(".events-info-text")
        container = item.find_parent("li")
        image = container.select_one(".events-pic img[src]") if container else None
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            title["href"],
            end=end,
            time_value=parse_time(location.get_text(" ", strip=True)) if location else None,
            location=location.get_text(" ", strip=True) if location else "",
            description=description.get_text(" ", strip=True) if description else "",
            image=image["src"] if image else "",
            preserve_category=True,
        )
        if event:
            events.append(event)
    return events


def roxy_event_url(source, href):
    match = re.search(r"[?&]vid=(\d+)", href)
    return urljoin(source.url, f"?vid={match.group(1)}" if match else href)


def roxy_months(today):
    current = date(today.year, today.month, 1)
    months = []
    for offset in range(-1, 13):
        index = current.year * 12 + current.month - 1 + offset
        months.append(date(index // 12, index % 12 + 1, 1))
    return months


def parse_roxy(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for container in soup.select(".kalausgabe"):
        date_element = container.select_one("[data-event-date]")
        if not date_element:
            continue
        try:
            start = datetime.strptime(date_element["data-event-date"], "%d.%m.%Y").date()
        except (KeyError, TypeError, ValueError):
            continue
        for item in container.find_all("div", class_="veranstaltung", recursive=False):
            link = item.select_one(".text a[href]")
            title_element = item.select_one(".titel")
            if not link or not title_element:
                continue
            support = title_element.select_one(".supportband")
            if support:
                support.extract()
            category = item.select_one(".reihe")
            description = item.select_one(".beschreibung")
            details = item.select_one(".zusatz")
            event = make_event(
                source,
                title_element.get_text(" ", strip=True),
                start,
                roxy_event_url(source, link["href"]),
                time_value=parse_time(details.get_text(" ", strip=True)) if details else None,
                location="ROXY Ulm",
                category=category.get_text(" ", strip=True) if category else "",
                description=description.get_text(" ", strip=True) if description else "",
            )
            if event:
                events.append(event)
    if events:
        return events
    for item in soup.select(".slidertext"):
        container = item.find_parent("li")
        link = container.find("a", href=True) if container else None
        date_element = item.select_one(".slidertext_datum")
        title_element = item.select_one(".slidertext_titel")
        if not link or not date_element or not title_element:
            continue
        date_text = clean_text(date_element.get_text(" ", strip=True))
        start, end = parse_date_range(date_text)
        category = date_text.split("|")[-1].strip() if "|" in date_text else ""
        subtitle = item.select_one(".slidertext_subtitel")
        event = make_event(
            source,
            title_element.get_text(" ", strip=True),
            start,
            link["href"],
            end=end,
            location="ROXY Ulm",
            category=category,
            description=subtitle.get_text(" ", strip=True) if subtitle else "",
            image=extract_image(container),
        )
        if event:
            events.append(event)
    return events


def parse_kino_de_api(html, source):
    data = json.loads(html)
    movies = {str(movie["id"]): movie for movie in data.get("movies", [])}
    events = []
    for show in data.get("showtimes", []):
        movie = movies.get(str(show.get("movie", {}).get("id")))
        if not movie or not show.get("showtime"):
            continue
        local = datetime.fromisoformat(show["showtime"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Berlin"))
        address = data.get("address", {})
        city = address.get("city", {})
        location = " ".join(clean_text(value) for value in (address.get("street_address"), address.get("postal_code"), city.get("name")) if value)
        event = make_event(
            source,
            movie.get("title", ""),
            local.date(),
            source.url,
            time_value=local.strftime("%H:%M"),
            location=location,
            category="Film",
            description=movie.get("summary", ""),
            image=(movie.get("media") or {}).get("poster_url", ""),
        )
        if event:
            events.append(event)
    return events


def parse_cinema_de(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for wrapper in soup.select(".theater-wrapper"):
        theater_link = wrapper.select_one(".theater-header a")
        theater = theater_link.get_text(" ", strip=True) if theater_link else ""
        for item in wrapper.select(".screenings-by-theater"):
            movie = item.select_one(".movie")
            if not movie:
                continue
            for time_element in item.select(".screening-time span[title]"):
                date_text = clean_text(time_element["title"]).replace("Vorstellung am", "").strip()
                start, end = parse_date_range(date_text)
                event = make_event(
                    source,
                    movie.get_text(" ", strip=True),
                    start,
                    source.url,
                    end=end,
                    time_value=parse_time(time_element.get_text(" ", strip=True)),
                    location=theater,
                    category="Film",
                )
                if event:
                    events.append(event)
    return events


def parse_mewo_time(text):
    text = re.sub(r"\d{1,2}\.\d{1,2}\.\d{4}", "", clean_text(text))
    range_match = re.search(r"(\d{1,2})(?:[.:](\d{2}))?\s*[–-]\s*\d{1,2}(?:[.:]\d{2})?", text)
    if range_match:
        hour = int(range_match.group(1))
        minute = int(range_match.group(2) or 0)
        return f"{hour:02d}:{minute:02d}"
    matches = []
    for match in re.finditer(r"(\d{1,2})(?:[.:](\d{2}))?\s*Uhr", text):
        matches.append((match.start(), match.group(1), match.group(2)))
    for match in re.finditer(r"(\d{1,2})[.:](\d{2})", text):
        matches.append((match.start(), match.group(1), match.group(2)))
    if not matches:
        return None
    _, hour, minute = min(matches)
    return f"{int(hour):02d}:{int(minute or 0):02d}"


def parse_mewo(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for row in soup.select("table.table tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        date_element = cells[0].select_one(".h5")
        content = cells[1]
        headings = content.select(".h4")
        if not date_element or not headings:
            continue
        start, end = parse_date_range(date_element.get_text(" ", strip=True))
        if len(headings) > 1:
            category = headings[0].get_text(" ", strip=True)
            title = headings[-1].get_text(" ", strip=True)
        else:
            category = headings[0].get_text(" ", strip=True)
            bold = content.find("b")
            title = bold.get_text(" ", strip=True) if bold else category
        link = content.find("a", href=True)
        event = make_event(
            source,
            title,
            start,
            link["href"] if link else source.url,
            end=end,
            time_value=parse_mewo_time(date_element.get_text(" ", strip=True)),
            category=category,
            description=content.get_text(" ", strip=True),
        )
        if event:
            events.append(event)
    return events


def parse_kub(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".event-wrapper"):
        title = item.select_one(".event-title")
        date_element = item.select_one(".event-date[data-start]")
        link = item.find("a", href=True)
        if not title or not date_element:
            continue
        start = date.fromisoformat(date_element["data-start"][:10])
        end = date.fromisoformat(date_element["data-end"][:10]) if date_element.get("data-end") else None
        time_element = item.select_one(".event-time .startTime[content]")
        venue = item.select_one(".event-venue [property=name]")
        description = item.select_one(".event-description")
        event = make_event(
            source,
            title.get_text(" ", strip=True),
            start,
            link["href"] if link else source.url,
            end=end,
            time_value=time_element["content"] if time_element else None,
            location=venue.get_text(" ", strip=True) if venue else "Kunsthaus Bregenz",
            description=description.get_text(" ", strip=True) if description else "",
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


def parse_kunsthalle_kempten(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for item in soup.select(".kachel-teaser-item"):
        heading = item.select_one(".kachel-teaser-text h4")
        if not heading:
            continue
        text = clean_text(heading.get_text(" ", strip=True))
        start, end = parse_date_range(text)
        if not start:
            continue
        title = text.split("▪", 1)[1].strip() if "▪" in text else text
        link = item.find("a", href=True)
        description = item.select_one(".kachel-teaser-text p")
        event = make_event(
            source,
            title,
            start,
            link["href"] if link else source.url,
            end=end,
            location="Kunsthalle Kempten",
            category="Ausstellung",
            description=description.get_text(" ", strip=True) if description else "",
            image=extract_image(item),
        )
        if event:
            events.append(event)
    return events


def parse_badstube_wangen(html, source):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for row in soup.select("table.ce-table tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        start, end = parse_date_range(cells[0].get_text(" ", strip=True))
        title = clean_text(cells[1].get_text(" ", strip=True))
        if not start or not title:
            continue
        event = make_event(
            source,
            title,
            start,
            source.url,
            end=end,
            location="Städtische Galerie in der Badstube",
            category="Ausstellung",
        )
        if event:
            events.append(event)
    return events


PARSERS = {
    "allgaeu": parse_allgaeu,
    "kempten": parse_kempten,
    "memmingen": parse_memmingen,
    "mewo": parse_mewo,
    "kaufbeuren": parse_kaufbeuren,
    "kub": parse_kub,
    "kunsthalle_kempten": parse_kunsthalle_kempten,
    "badstube_wangen": parse_badstube_wangen,
    "reservix": parse_reservix,
    "kqa": parse_kqa,
    "roxy": parse_roxy,
    "kino_de_api": parse_kino_de_api,
    "cinema_de": parse_cinema_de,
    "ulm": parse_ulm,
    "augsburg": parse_augsburg,
    "muenchen": parse_muenchen,
    "lindau": parse_lindau,
    "lindau_kultur": parse_lindau_kultur,
}


def fetch_html(session, source):
    request_url = source.fetch_url or source.url
    headers = BROWSER_HEADERS if source.browser else HEADERS
    user_agent = BROWSER_USER_AGENT if source.browser else USER_AGENT
    if source.delay:
        time.sleep(source.delay)
    robots_response = session.get(urljoin(request_url, "/robots.txt"), headers=headers, timeout=30)
    if robots_response.status_code == 404:
        allowed = True
    else:
        robots_response.raise_for_status()
        robots = robotparser.RobotFileParser()
        robots.parse(robots_response.text.splitlines())
        allowed = robots.can_fetch(user_agent, request_url)
    if not allowed:
        raise RuntimeError(f"robots.txt disallows {request_url}")
    if source.delay:
        time.sleep(source.delay)
    response = session.get(request_url, headers=headers, timeout=60)
    response.raise_for_status()
    return response.text


def enrich_kqa_events(session, events, source):
    for event in events:
        if event.get("category") != "Sonstiges":
            continue
        detail_source = replace(source, url=event["url"], fetch_url=event["url"])
        try:
            html = fetch_html(session, detail_source)
        except Exception as error:
            print(f"kqa detail {event['url']}: ERROR {error}", file=sys.stderr)
            continue
        soup = BeautifulSoup(html, "html.parser")
        info = soup.select_one("main.content .event-info") or soup.select_one(".event-info")
        if not info:
            continue
        category = kqa_concert_category(event["title"], info.get_text(" ", strip=True))
        if category:
            event["category"] = category
    return events


def collect_roxy_events(session, source, today):
    events = []
    for month in roxy_months(today):
        url = urljoin(source.url, f"?m={month.month}&j={month.year}")
        month_source = replace(source, url=url, fetch_url=url)
        html = fetch_html(session, month_source)
        events.extend(parse_roxy(html, month_source))
    return events


def collect_events(session, sources=SOURCES, today=None):
    today = today or datetime.now(ZoneInfo("Europe/Berlin")).date()
    fresh = []
    failed = []
    succeeded = []
    for source in sources:
        try:
            if source.parser == "roxy":
                events = collect_roxy_events(session, source, today)
            else:
                html = fetch_html(session, source)
                events = PARSERS[source.parser](html, source)
            if source.parser == "kqa":
                events = enrich_kqa_events(session, events, source)
            fresh.extend(events)
            succeeded.append(source.name)
            print(f"{source.name}: {len(events)} events")
        except Exception as error:
            failed.append(source.name)
            print(f"{source.name}: ERROR {error}", file=sys.stderr)
    return fresh, failed, succeeded


def event_is_current(event, today):
    try:
        start = date.fromisoformat(event["start"])
        end = date.fromisoformat(event.get("end") or event["start"])
    except (KeyError, TypeError, ValueError):
        return False
    return end >= today and start <= today + timedelta(days=365)


def merge_events(existing, fresh, failed_sources, today):
    roxy_existing = {
        (event.get("source"), event.get("url")): event
        for event in existing
        if event.get("source") == "roxy"
    }
    for event in fresh:
        if event.get("source") != "roxy":
            continue
        previous = roxy_existing.get((event.get("source"), event.get("url")))
        if previous:
            for key in ("description", "image"):
                if not event.get(key) and previous.get(key):
                    event[key] = previous[key]
    by_id = {event["id"]: event for event in fresh}
    for event in existing:
        if event.get("source") in failed_sources and event_is_current(event, today):
            by_id.setdefault(event["id"], event)
    events = [event for event in by_id.values() if event_is_current(event, today) and not is_church_event(event)]
    events.sort(key=lambda event: (event["start"], event.get("time") or "23:59", event["title"]))
    return events


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    today = datetime.now(ZoneInfo("Europe/Berlin")).date()
    existing = {"events": []}
    if output.exists():
        existing = json.loads(output.read_text(encoding="utf-8"))
    with requests.Session() as session:
        fresh, failed, succeeded = collect_events(session, today=today)
    if not succeeded:
        print("No source could be fetched; existing data was not changed.", file=sys.stderr)
        return 1
    events = merge_events(existing.get("events", []), fresh, failed, today)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "events": events,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(events)} events to {output}")
    if failed:
        print(f"Failed sources: {', '.join(failed)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
