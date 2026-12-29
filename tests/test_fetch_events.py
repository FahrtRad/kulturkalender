import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import fetch_events as fe


SOURCE = fe.Source("test", "Testregion", "https://example.com/events", "test")


def test_event(source_name="test", title="Event", start="2027-01-01", end=None):
    source = fe.Source(source_name, "Testregion", "https://example.com/events", "test")
    return fe.make_event(
        source,
        title,
        date.fromisoformat(start),
        "https://example.com/event",
        end=date.fromisoformat(end) if end else None,
    )


class DateTests(unittest.TestCase):
    def test_german_date(self):
        self.assertEqual(fe.parse_date_range("29.12.2026"), (date(2026, 12, 29), None))

    def test_full_date_range(self):
        self.assertEqual(
            fe.parse_date_range("29.12.2026 – 03.01.2027"),
            (date(2026, 12, 29), date(2027, 1, 3)),
        )

    def test_date_range_with_times_and_weekday(self):
        self.assertEqual(
            fe.parse_date_range("Do. 03.12.2026, 18:30 Uhr - Sa. 30.01.2027, 14:00 Uhr"),
            (date(2026, 12, 3), date(2027, 1, 30)),
        )

    def test_short_date_range(self):
        self.assertEqual(
            fe.parse_date_range("27.02. – 07.04.2027"),
            (date(2027, 2, 27), date(2027, 4, 7)),
        )

    def test_short_range_year_rollover(self):
        self.assertEqual(
            fe.parse_date_range("31.12. – 02.01.2027"),
            (date(2026, 12, 31), date(2027, 1, 2)),
        )

    def test_iso_datetime(self):
        self.assertEqual(
            fe.parse_iso_date("2026-12-29T16:00:00+01:00"),
            (date(2026, 12, 29), "16:00"),
        )

    def test_parse_time(self):
        self.assertEqual(fe.parse_time("29.12.2026, 11:00 - 17:00 Uhr"), "11:00")

    def test_flexible_date_formats(self):
        start, end, time_value = fe.parse_flexible_date("Mai 27 2027")
        self.assertEqual((start, end, time_value), (date(2027, 5, 27), None, None))
        start, end, time_value = fe.parse_flexible_date(
            "Donnerstag, 31.12",
            "https://clubgoin.de/programm/2026/12/event/",
            "year_month",
        )
        self.assertEqual((start, end), (date(2026, 12, 31), None))
        start, end, time_value = fe.parse_flexible_date(
            "Do. | 31.12.",
            "https://www.feierwerk.de/detail/31-12-2026_event",
            "dmy",
        )
        self.assertEqual((start, end), (date(2026, 12, 31), None))

    def test_rescheduled_date_precedes_url(self):
        start, end, time_value = fe.parse_flexible_date(
            "Verlegt auf 14.03.27",
            "https://www.muffatwerk.de/de/events/kahraman-deniz-2027-02-14",
            "iso",
        )
        self.assertEqual(start, date(2027, 3, 14))
        self.assertIsNone(end)

    def test_invalid_date(self):
        self.assertEqual(fe.parse_date_range("bald"), (None, None))


class CategoryTests(unittest.TestCase):
    def test_concert_category(self):
        self.assertEqual(fe.normalize_category("Konzert"), "Konzert")

    def test_exhibition_category(self):
        self.assertEqual(fe.normalize_category("Kunst"), "Ausstellung")

    def test_fallback_category(self):
        self.assertEqual(fe.normalize_category("Sport"), "Sonstiges")

    def test_film_category_precedes_concert(self):
        self.assertEqual(fe.normalize_category("Film", "I Play Rocky"), "Film")

    def test_rockys_is_not_concert(self):
        self.assertEqual(fe.normalize_category("", "I Play Rocky"), "Sonstiges")

    def test_opera_artist_name_is_not_theater(self):
        self.assertEqual(fe.normalize_category("", "Silvester-Bash by Katzenclub & Black Opera"), "Sonstiges")
        self.assertEqual(fe.normalize_category("Oper", "La traviata"), "Theater")

    def test_music_description_fallback(self):
        self.assertEqual(
            fe.normalize_event_category("", "BERTA EPPLE", "Die drei Musiker spielen an ihren Instrumenten."),
            "Konzert",
        )
        self.assertEqual(fe.normalize_event_category("", "Club 80ies mit DJ Heiner"), "Konzert")

    def test_description_does_not_override_other_categories(self):
        self.assertEqual(
            fe.normalize_event_category("", "Feiertagsführung", "Einblicke ins Ausstellungskonzept"),
            "Sonstiges",
        )
        self.assertEqual(
            fe.normalize_event_category("", "Typen", "Das neue Masken-Beatbox-Stück aus Berlin."),
            "Sonstiges",
        )

    def test_music_keywords_require_word_boundaries(self):
        self.assertEqual(
            fe.normalize_event_category("Mensch & Gesellschaft", "Kinderwagen- und Tragetuch-Lauftreff", "Familienstützpunkt"),
            "Sonstiges",
        )
        self.assertEqual(
            fe.normalize_event_category("Vortrag", "punkt7 – 30 Minuten innehalten für die Nöte der Welt"),
            "Sonstiges",
        )
        self.assertEqual(
            fe.normalize_event_category("Gesundheit & Erholung", "Lauftreff Lindau", "Eichwaldstraße / Bahlsenbrücke"),
            "Sonstiges",
        )

    def test_kqa_concert_category(self):
        self.assertEqual(fe.kqa_concert_category("Urban Junior", "Gitarre, Punk und Blues"), "Konzert")
        self.assertEqual(fe.kqa_concert_category("WIR tanzen im Viereck", "Electro-Clash, Indie, NewWave, Turntables"), "Konzert")
        self.assertEqual(fe.kqa_concert_category("Nicole Johänntgen & Peter Finc", "Konzerten, Blues und Gitarre"), "Konzert")
        self.assertIsNone(fe.kqa_concert_category("KQA Quizabend", "Konzert und Musik"))
        self.assertIsNone(fe.kqa_concert_category("Spieleabend", "Holzspiele und Gesellschaftsspiele"))

    def test_venue_concert_fallback(self):
        vaudeville = fe.Source("vaudeville", "Lindau", "https://example.com", "reservix")
        backstage = fe.Source("backstage", "München", "https://example.com", "muenchen")
        self.assertEqual(fe.venue_event_category(vaudeville, "Music Band"), "Konzert")
        self.assertEqual(fe.venue_event_category(vaudeville, "Comedy Night", description="Comedy"), "Theater")
        self.assertEqual(fe.venue_event_category(vaudeville, "Shred Fest"), "Festival")
        self.assertEqual(fe.venue_event_category(backstage, "Music Band"), "Konzert")
        self.assertEqual(fe.venue_event_category(backstage, "Rock'n'Roll Wrestling Bash"), "Sonstiges")
        self.assertEqual(fe.venue_event_category(backstage, "Backstage Comedy Night"), "Theater")
        event = fe.make_event(backstage, "Rock'n'Roll Wrestling Bash", date(2027, 1, 1), "/event", category="Sonstiges", preserve_category=True)
        self.assertEqual(event["category"], "Sonstiges")


class ParserTests(unittest.TestCase):
    def test_allgaeu_parser(self):
        html = """
        <li class="listItem">
          <img src="/piano.jpg">
          <span class="listItem__category--event">Konzert</span>
          <h3 class="listItem__title__text">Piano Night</h3>
          <span class="listItem__subline">Theater — Kempten</span>
          <span class="listItem__date__date">29.12.2026</span>
          <a class="listItem__cta" href="/piano">Details</a>
        </li>
        """
        events = fe.parse_allgaeu(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Piano Night")
        self.assertEqual(events[0]["start"], "2026-12-29")
        self.assertEqual(events[0]["url"], "https://example.com/piano")
        self.assertEqual(events[0]["image"], "https://example.com/piano.jpg")
        self.assertEqual(events[0]["category"], "Konzert")

    def test_kempten_parser(self):
        html = """
        <article class="card">
          <a class="card-link" href="/genesis">
            <div class="card-date">27.02. – 07.04.2027</div>
            <h4>GENESIS</h4>
          </a>
        </article>
        """
        events = fe.parse_kempten(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start"], "2027-02-27")
        self.assertEqual(events[0]["end"], "2027-04-07")

    def test_ulm_parser(self):
        html = """
        <div class="leo_eventlist_event">
          <div class="leo_eventlist_image"><img src="https://leoevent.ulm.de/leoevent//FileBufferServlet?fileno=1&amp;width=135&amp;height=-1"></div>
          <div class="leo_eventlist_description">
            <h2><a href="https://veranstaltungen.ulm.de/event/Kultur/">VAN HOLZEN</a></h2>
            <p>Jahresabschlusskonzert 2026</p>
          </div>
          <div class="leo_eventlist_time">29.12.2026, 20:00 Uhr</div>
          <div class="leo_eventlist_venue">ROXY Ulm</div>
        </div>
        """
        events = fe.parse_ulm(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["time"], "20:00")
        self.assertEqual(events[0]["location"], "ROXY Ulm")
        self.assertEqual(events[0]["category"], "Konzert")
        self.assertEqual(events[0]["image"], "https://leoevent.ulm.de/leoevent//FileBufferServlet?fileno=1&width=582&height=-1")

    def test_augsburg_parser(self):
        data = json.dumps([{
            "name": "Vocaldente",
            "permalink": "https://www.augsburg-city.de/events/vocaldente/",
            "startDateTime": "2026-12-29 19:30",
            "categoryName": "Konzert",
            "location": "Kurhaus Göggingen",
        }])
        html = f'<div class="events-calendar" data-events=\'{data}\'></div>'
        events = fe.parse_augsburg(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Vocaldente")
        self.assertEqual(events[0]["time"], "19:30")

    def test_muenchen_parser(self):
        html = """
        <div class="m-event-list-item">
          <h3 class="m-event-list-item__headline" itemprop="name"><span>29.12.2026, Piano Night</span></h3>
          <time itemprop="startDate" datetime="2026-12-29T12:00:00Z"></time>
          <time itemprop="endDate" datetime="2027-01-08T12:00:00Z"></time>
          <p class="m-event-list-item__detail"><time datetime="29.12.2026 - 20:00:00"></time></p>
          <p itemprop="location">ROXY Ulm</p>
        </div>
        """
        events = fe.parse_muenchen(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Piano Night")
        self.assertEqual(events[0]["start"], "2026-12-29")
        self.assertEqual(events[0]["end"], "2027-01-08")
        self.assertEqual(events[0]["time"], "20:00")

    def test_lindau_parser(self):
        html = """
        <article class="event event-teaser">
          <time class="teaser-date" datetime="2026-12-29T16:00:00+01:00"></time>
          <div class="teaser-inner">
            <a href="https://www.lindau.de/veranstaltungen/alwinds/1798560000">
              <h2 class="teaser-title"><span>Alwind’s Lichterglanz</span></h2>
            </a>
            <span>Advent</span>
            <div><i class="fal fa-map-marker-alt"></i>Villa Alwind</div>
          </div>
        </article>
        """
        events = fe.parse_lindau(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Alwind’s Lichterglanz")
        self.assertEqual(events[0]["time"], "16:00")
        self.assertIn("Villa Alwind", events[0]["location"])

    def test_lindau_kultur_parser(self):
        html = """
        <div class="teaser-entry">
          <a class="teaser-link" href="https://kultur.lindau.de/events/wasihrwollt/1800991800"></a>
          <div class="teaser-content">
            <div class="row"><span class="mr-2">26.01.2027</span></div>
            <h3>WASIHRWOLLT</h3>
            <p>Theater</p>
          </div>
        </div>
        """
        events = fe.parse_lindau_kultur(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "WASIHRWOLLT")
        self.assertEqual(events[0]["start"], "2027-01-26")


    def test_memmingen_parser(self):
        html = """
        <article class="event-card">
          <h3 class="event-card-title"><a href="/veranstaltungen/detail/1.html">Silvesterkonzert</a></h3>
          <a href="data:text/calendar,DTSTART;TZID=Europe/Berlin:20261231T220000Z%0D%0ADTEND;TZID=Europe/Berlin:20270101T020000Z">Kalender</a>
          <div class="event-category"><span class="event-card-fact-label-categorie">Konzerte</span></div>
          <address class="event-card-address">Stadthalle, Memmingen</address>
        </article>
        <article class="event-card">
          <h3 class="event-card-title"><a href="/veranstaltungen/detail/2.html">Regelmäßiger Treff</a></h3>
          <a href="data:text/calendar,DTSTART;TZID=Europe/Berlin:20260101T000000Z%0D%0ADTEND;TZID=Europe/Berlin:20261231T000000Z">Kalender</a>
        </article>
        """
        events = fe.parse_memmingen(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Silvesterkonzert")
        self.assertEqual(events[0]["start"], "2026-12-31")
        self.assertEqual(events[0]["end"], "2027-01-01")
        self.assertEqual(events[0]["time"], "22:00")

    def test_kaufbeuren_parser(self):
        html = """
        <article class="kft-event">
          <a class="kft-event-link" href="/veranstaltungskalender?details=true&amp;id=48144">
            <span class="kft-cat-badge">Kunst &amp; Kultur</span>
            <span class="kft-event-date">29.12.2026</span>
            <span class="kft-event-time">20:00 Uhr</span>
            <h3 class="kft-event-title">Autorenlesung</h3>
            <p class="kft-event-ort"><span>Kloster Irsee</span></p>
          </a>
        </article>
        """
        events = fe.parse_kaufbeuren(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Autorenlesung")
        self.assertEqual(events[0]["start"], "2026-12-29")
        self.assertEqual(events[0]["time"], "20:00")
        self.assertEqual(events[0]["location"], "Kloster Irsee")


    def test_reservix_parser(self):
        html = """
        <a class="c-list-item-event" href="https://vaudeville.reservix.de/events/1">
          <h2 class="c-list-item-event__headline">John Leon &amp; Escalation</h2>
          <time datetime="2027-01-16T20:00:00"></time>
          <p class="c-list-item-event__venue-name">Club Vaudeville</p>
          <p class="c-list-item-event__city">Lindau</p>
        </a>
        """
        events = fe.parse_reservix(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start"], "2027-01-16")
        self.assertEqual(events[0]["time"], "20:00")
        self.assertEqual(events[0]["location"], "Club Vaudeville Lindau")

    def test_kqa_parser(self):
        html = """
        <li>
          <div class="events-pic"><img src="/images/spieleabend.jpg"></div>
          <div class="events-info">
            <div class="events-info-date">Di, 12.01.2027</div>
            <h3><a href="/spieleabend-2027-01-12">Spieleabend</a></h3>
            <div class="events-info-location">um 18:30 Uhr in Kempten</div>
          </div>
        </li>
        """
        events = fe.parse_kqa(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Spieleabend")
        self.assertEqual(events[0]["start"], "2027-01-12")
        self.assertEqual(events[0]["time"], "18:30")
        self.assertEqual(events[0]["image"], "https://example.com/images/spieleabend.jpg")

    def test_roxy_parser(self):
        html = """
        <li>
          <a href="/programm/programm.php?vid=5721">
            <img src="/roxy.jpg">
            <div class="slidertext">
              <div class="slidertext_datum">Do, 31.12.2026 | Konzert</div>
              <div class="slidertext_titel">ROXY Silvester Show</div>
            </div>
          </a>
        </li>
        """
        events = fe.parse_roxy(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "ROXY Silvester Show")
        self.assertEqual(events[0]["start"], "2026-12-31")
        self.assertEqual(events[0]["category"], "Konzert")
        self.assertEqual(events[0]["image"], "https://example.com/roxy.jpg")

    def test_configured_event_parser(self):
        html = """
        <article class="event-teaser">
          <time datetime="2027-01-12T19:00:00Z"></time>
          <a class="event__link" href="/event/5699/"></a>
          <span class="badge__category">Konzert</span>
          <h2 class="event__title">Example Band</h2>
          <p class="event__teaser">Live im Werk</p>
          <img src="/poster.jpg">
          <span class="event__location">Werkhalle</span>
          <div class="event-times">Einlass: 18:30 Uhr<br>Beginn: 19:00 Uhr</div>
        </article>
        """
        source = fe.Source("kaminwerk", "Memmingen", "https://www.kaminwerk.de/programm/", "kaminwerk")
        events = fe.parse_configured_events(html, source)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event["title"], "Example Band")
        self.assertEqual(event["start"], "2027-01-12")
        self.assertEqual(event["time"], "19:00")
        self.assertEqual(event["category"], "Konzert")
        self.assertEqual(event["location"], "Werkhalle")
        self.assertEqual(event["url"], "https://www.kaminwerk.de/event/5699/")
        self.assertEqual(event["image"], "https://www.kaminwerk.de/poster.jpg")

    def test_jsonld_event_parser(self):
        payload = [{
            "@type": "Event",
            "name": "A &amp; B",
            "startDate": "2027-01-20T20:00:00+01:00",
            "endDate": "2027-01-20T22:00:00+01:00",
            "url": "https://example.com/event",
            "description": "&lt;p&gt;Live Musik&lt;/p&gt;",
            "image": "https://example.com/poster.jpg",
            "location": {"name": "Club GoIn"},
        }]
        html = f'<script type="application/ld+json">{json.dumps(payload)}</script>'
        source = fe.Source("goin", "Obergünzburg", "https://clubgoin.de/", "jsonld")
        events = fe.parse_jsonld_events(html, source)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event["title"], "A & B")
        self.assertEqual(event["start"], "2027-01-20")
        self.assertEqual(event["end"], "2027-01-20")
        self.assertEqual(event["time"], "20:00")
        self.assertEqual(event["description"], "Live Musik")
        self.assertEqual(event["location"], "Club GoIn")

    def test_kino_de_api_parser(self):
        payload = json.dumps({
            "address": {"street_address": "Königstraße 3", "postal_code": "87435", "city": {"name": "Kempten"}},
            "movies": [{"id": "1", "title": "Film", "summary": "Summary", "media": {"poster_url": "https://smba.kino.de/poster.jpg"}}],
            "showtimes": [{"movie": {"id": "1"}, "showtime": "2026-12-29T12:15:00Z"}],
        })
        events = fe.parse_kino_de_api(payload, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start"], "2026-12-29")
        self.assertEqual(events[0]["time"], "13:15")
        self.assertEqual(events[0]["category"], "Film")
        self.assertEqual(events[0]["image"], "https://smba.kino.de/poster.jpg")

    def test_cinema_de_parser(self):
        html = """
        <div class="theater-wrapper">
          <div class="theater-header"><a>Parktheater und Studio</a></div>
          <div class="screenings-by-theater">
            <div class="movie">Lieblingsmenschen</div>
            <ul><li class="screening-time"><span class="cinde-tag" title="Vorstellung am 29.12.2026">17:00</span></li></ul>
          </div>
        </div>
        """
        events = fe.parse_cinema_de(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Lieblingsmenschen")
        self.assertEqual(events[0]["start"], "2026-12-29")
        self.assertEqual(events[0]["time"], "17:00")
        self.assertEqual(events[0]["location"], "Parktheater und Studio")


    def test_mewo_parser(self):
        html = """
        <table class="table"><tbody><tr>
          <td><p class="h5">2.1.2027<br>15 Uhr</p></td>
          <td><p class="h4">Führung</p><b>Alex Müller: Alexandraplatz</b><br>2 Euro</td>
        </tr></tbody></table>
        """
        events = fe.parse_mewo(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Alex Müller: Alexandraplatz")
        self.assertEqual(events[0]["start"], "2027-01-02")
        self.assertEqual(events[0]["time"], "15:00")
        self.assertEqual(events[0]["category"], "Sonstiges")

    def test_mewo_time_ranges(self):
        self.assertEqual(fe.parse_mewo_time("13–17 Uhr"), "13:00")
        self.assertEqual(fe.parse_mewo_time("10.30–12.30 und 14–16 Uhr"), "10:30")
        self.assertEqual(fe.parse_mewo_time("11 Uhr & 13.30 Uhr"), "11:00")

    def test_kub_parser(self):
        html = """
        <div class="event-wrapper">
          <div class="event-date" data-start="2027-01-01T00:00" data-end="2027-01-03"></div>
          <h2 class="event-title">Feiertagsführung | Neujahr</h2>
          <div class="event-venue"><span property="name">Kunsthaus Bregenz</span></div>
          <div class="event-time"><span class="startTime" content="16:00">16</span></div>
          <a href="/kalender/details/1">Details</a>
        </div>
        """
        events = fe.parse_kub(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Feiertagsführung | Neujahr")
        self.assertEqual(events[0]["start"], "2027-01-01")
        self.assertEqual(events[0]["end"], "2027-01-03")
        self.assertEqual(events[0]["time"], "16:00")
        self.assertEqual(events[0]["location"], "Kunsthaus Bregenz")


    def test_kunsthalle_kempten_parser(self):
        html = """
        <li class="kachel-teaser-item">
          <a href="/de/ausstellungen/2027/zeit-fuer-wunder">
            <div class="kachel-teaser-text">
              <h4>14.01. – 11.03.2027 ▪ Mitmachausstellung "Zeit für Wunder"</h4>
              <p>Eine Ausstellung von Wiebke Groß.</p>
            </div>
          </a>
        </li>
        """
        events = fe.parse_kunsthalle_kempten(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Mitmachausstellung \"Zeit für Wunder\"")
        self.assertEqual(events[0]["start"], "2027-01-14")
        self.assertEqual(events[0]["end"], "2027-03-11")
        self.assertEqual(events[0]["category"], "Ausstellung")

    def test_badstube_wangen_parser(self):
        html = """
        <table class="ce-table"><tbody><tr>
          <td>07.11.2026 - 14.02.2027</td>
          <td>Der Drogenhändler</td>
        </tr></tbody></table>
        """
        events = fe.parse_badstube_wangen(html, SOURCE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Der Drogenhändler")
        self.assertEqual(events[0]["start"], "2026-11-07")
        self.assertEqual(events[0]["end"], "2027-02-14")
        self.assertEqual(events[0]["location"], "Städtische Galerie in der Badstube")


class MergeTests(unittest.TestCase):
    def test_merge_deduplicates(self):
        event = test_event()
        events = fe.merge_events([], [event, event], [], date(2026, 12, 29))
        self.assertEqual(len(events), 1)

    def test_merge_drops_past_events(self):
        event = test_event(start="2026-01-01")
        events = fe.merge_events([], [event], [], date(2026, 12, 29))
        self.assertEqual(events, [])

    def test_merge_keeps_failed_source(self):
        event = test_event(source_name="ulm")
        events = fe.merge_events([event], [], ["ulm"], date(2026, 12, 29))
        self.assertEqual(len(events), 1)

    def test_merge_replaces_successful_source(self):
        old = test_event(source_name="ulm", title="Alt")
        new = test_event(source_name="ulm", title="Neu", start="2027-02-01")
        events = fe.merge_events([old], [new], [], date(2026, 12, 29))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Neu")

    def test_merge_keeps_multiday_event(self):
        event = test_event(source_name="ulm", start="2026-12-01", end="2027-01-31")
        events = fe.merge_events([event], [], ["ulm"], date(2026, 12, 29))
        self.assertEqual(len(events), 1)

    def test_merge_drops_far_future_events(self):
        event = test_event(start="2202-02-07")
        events = fe.merge_events([], [event], [], date(2026, 12, 29))
        self.assertEqual(events, [])

    def test_merge_removes_church_events(self):
        church = test_event(title="Konzert")
        church["title"] = "Taizégebet"
        church["location"] = "St. Peter und Paul"
        normal = test_event(title="Konzert")
        events = fe.merge_events([church], [normal], [], date(2026, 12, 29))
        self.assertEqual([event["title"] for event in events], ["Konzert"])


class ValidationTests(unittest.TestCase):
    def test_ulm_source_configuration(self):
        ulm = next(source for source in fe.SOURCES if source.name == "ulm")
        roxy = next(source for source in fe.SOURCES if source.name == "roxy")
        self.assertEqual(roxy.region, ulm.region)
        self.assertIn("/suche/rubrik/Kultur", ulm.fetch_url)

    def test_cancelled_event_is_rejected(self):
        self.assertIsNone(fe.make_event(SOURCE, "!! ABGESAGT !! Konzert", date(2027, 1, 1), "/event"))

    def test_missing_title_is_rejected(self):
        self.assertIsNone(fe.make_event(SOURCE, "", date(2027, 1, 1), "/event"))

    def test_relative_url_becomes_absolute(self):
        event = fe.make_event(SOURCE, "Event", date(2027, 1, 1), "/event")
        self.assertEqual(event["url"], "https://example.com/event")

    def test_same_day_showtimes_have_distinct_ids(self):
        first = fe.make_event(SOURCE, "Film", date(2027, 1, 1), "/event", time_value="18:00")
        second = fe.make_event(SOURCE, "Film", date(2027, 1, 1), "/event", time_value="20:00")
        self.assertNotEqual(first["id"], second["id"])

    def test_church_service_is_rejected(self):
        event = fe.make_event(SOURCE, "Taizégebet", date(2027, 1, 1), "/event", location="St. Peter und Paul", description="Gottesdienst")
        self.assertIsNone(event)

    def test_church_concert_is_rejected(self):
        event = fe.make_event(SOURCE, "Ensemble Barockin'", date(2027, 1, 1), "/event", location="Himmelfahrtskirche Sendling")
        self.assertIsNone(event)

    def test_church_street_is_not_rejected(self):
        event = fe.make_event(SOURCE, "Tapas Abend", date(2027, 1, 1), "/event", location="Emmi's Kitchen, Kirchgasse 1")
        self.assertIsNotNone(event)


if __name__ == "__main__":
    unittest.main()
