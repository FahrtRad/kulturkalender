import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import fetch_events as fe


class AdditionalSourceTests(unittest.TestCase):
    def test_configured_source_parsers(self):
        cases = [
            (
                "cocomo",
                """<li class="site-festival"><a class="site-festival-media" href="/ulm/events/rock"><img src="/rock.jpg"></a><div class="site-festival-body"><p class="site-festival-date"><time datetime="2027-01-09T20:00"></time></p><h3 class="site-festival-title"><a href="/ulm/events/rock">Rock Unlimited</a></h3><p class="site-event-label">Rock</p><p class="site-festival-meta">Cocomo Event</p></div></li>""",
                "Rock Unlimited",
                "2027-01-09",
            ),
            (
                "podium",
                """<div class="mod_eventlist"><div class="event"><time class="date" datetime="2026-12-31T19:00:00+01:00"></time><a href="/event">Birgit Süss</a><span class="genre">Kabarett</span><p class="subtitle">Programm</p></div></div>""",
                "Birgit Süss",
                "2026-12-31",
            ),
            (
                "esh",
                """<div class="esh-event-query"><p class="esh-beitrag-datum-ziel">Mittwoch, 30.12.2026</p><h4 class="wp-block-post-title"><a href="/event">Roadtrip</a></h4><span class="esh-event-query-kategorie">Erlebnis</span><p class="esh-beitrag-einleitung-ziel">Beschreibung</p><img class="wp-post-image" src="/esh.jpg"></div>""",
                "Roadtrip",
                "2026-12-30",
            ),
            (
                "putte",
                """<div class="kalender-card"><a class="link-block" href="/ausstellung/karst/"></a><div class="date-wrapper"><div class="title-4 programm">15.1.2027</div></div><div class="title-3 programm">karst</div><div class="kategorie">Ausstellung</div></div>""",
                "karst",
                "2027-01-15",
            ),
            (
                "ulmer_zelt",
                """<article class="mec-event-article"><div class="mec-start-date-label">Mai 27 2027</div><h3 class="mec-event-title"><a href="/notwist">The Notwist</a></h3><span class="mec-start-time">20:00</span><div class="mec-event-image"><img src="/notwist.jpg"></div><div class="mec-event-loc-place">Ulmer Zelt</div></article>""",
                "The Notwist",
                "2027-05-27",
            ),
            (
                "douala",
                """<div class="fusion-events-post"><span class="event-date">Donnerstag, 31.12</span><h4>NEW YEARS RAVE</h4><span class="event-category">Techno</span><div class="fusion-events-right"><a href="https://clubdouala.de/programm/2026/12/new-years-rave/">Zur Veranstaltung</a></div></div>""",
                "NEW YEARS RAVE",
                "2026-12-31",
            ),
            (
                "muffatwerk",
                """<div class="entry event"><a class="tile-link" href="/de/events/kauta-2027-01-15"><span class="visually-hidden">Kauta</span></a><div class="hover-out"><div class="entry-data center"><span class="supertitle">Verlegt auf 30.05.2027</span><br>Kauta</div><div class="entry-data right"><div class="circle"><span>Konzert</span></div></div></div><div class="hover-in"><div class="entry-data center">Ort: Ampere —Fr 15.01.<time datetime="19:00">19:00</time></div></div><div class="date">Fr 15.01 27</div><img src="/kauta.jpg"></div>""",
                "Kauta",
                "2027-05-30",
            ),
            (
                "feierwerk",
                """<div class="event-fullwidth-card"><div class="event-date-location">Fr. | 08.01. | Hansa 39</div><div class="event-collection-name"><h3>BLACK OPERA</h3></div><a class="event-content-overlay-link" href="/konzert-kulturprogramm/detail/08-01-2027_black-opera"></a><img class="fullwidth-event-image" src="/black.jpg"></div>""",
                "BLACK OPERA",
                "2027-01-08",
            ),
            (
                "festspielhaus",
                """<div class="eventItem"><a class="positioned" href="/eventkalender/test"><img data-src="/test.jpg"></a><div class="galleryText"><p class="galleryHeadline">Wiener Johann Strauß Konzert-Gala</p><p><span>Konzert</span><span>08. Jänner 2027</span></p><a class="button" title="08.01.2027" href="/eventkalender/test">Mehr</a></div></div>""",
                "Wiener Johann Strauß Konzert-Gala",
                "2027-01-08",
            ),
            (
                "kammgarn",
                """<div class="eventItem"><a class="positioned" href="/veranstaltungen/2026/12/luigi/"><div class="factsContainer"><span>Di 29.12</span><span class="font-XS">20.30</span><div class="color">Musik</div></div><div class="eventItemTitleContainer"><h2>Luigi e Fudelio & Friends</h2></div><img src="/luigi.jpg"></a></div>""",
                "Luigi e Fudelio & Friends",
                "2026-12-29",
            ),
        ]
        for name, html, title, start in cases:
            with self.subTest(source=name):
                source = next(source for source in fe.SOURCES if source.name == name)
                events = fe.PARSERS[source.parser](html, source)
                event = next((event for event in events if event["title"] == title), None)
                self.assertIsNotNone(event)
                self.assertEqual(event["start"], start)


if __name__ == "__main__":
    unittest.main()
