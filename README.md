# Kulturkalender

Mobile Web-App für Konzerte, Ausstellungen und Veranstaltungen im Allgäu, in Bregenz, Ulm/Neu-Ulm, Augsburg, München und Lindau. Die App ist statisch, ohne KI-Funktionalität ausgelegt und bietet einen Zeitraumfilter für Tage, Monate und Quartale. Zusätzlich zur freien Textsuche kann nach Veranstalter oder Spielstätte gefiltert werden.

## Lokal entwickeln

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_events.py
python -m unittest discover -s tests -v
python -m http.server 8000 --directory docs
```

Die App ist anschließend unter `http://127.0.0.1:8000` erreichbar. `scripts/fetch_events.py` schreibt die Termindaten nach `docs/data/events.json`.

## Quellen

- [Allgäu – Veranstaltungen](https://www.allgaeu.de/kultur/veranstaltungen)
- [Kempten – Veranstaltungen](https://www.kempten-erleben.de/events)
- [Memmingen – Veranstaltungen](https://www.memmingen.de/veranstaltungen.html)
- [MEWO Kunsthalle – Kalender](https://www.mewo-kunsthalle.de/kalender.html)
- [Kaufbeuren – Veranstaltungskalender](https://www.kaufbeuren-tourismus.de/veranstaltungskalender)
- [KUB Kunsthaus Bregenz – Kalender](https://www.kunsthaus-bregenz.at/kalender)
- [Kunsthalle Kempten – Ausstellungen](https://www.kunsthalle-kempten.de/)
- [Städtische Galerie in der Badstube Wangen](https://www.wangen.de/buerger/leben-in-wangen/kunst-und-kultur/staedtische-galerie-in-der-badstube)
- [Club Vaudeville – ADticket](https://www.adticket.de/Club-Vaudeville.html)
- [KQA – Programm](https://kulturquartier-allgaeu.de/programm/aktuell)
- [Backstage München – muenchen.de](https://www.muenchen.de/veranstaltungen/veranstaltungsorte/backstage)
- [ROXY Ulm – Startseite](https://www.roxy.ulm.de/)
- [Kino Kempten – kino.de](https://www.kino.de/kinoprogramm/stadt/kempten/kino/colosseum-center-kempten/)
- [Cineplex Memmingen – kino.de](https://www.kino.de/kinoprogramm/stadt/memmingen/kino/cineplex-memmingen/)
- [Parktheater Lindau – cinema.de](https://www.cinema.de/kino/kinoprogramm/lindau/parktheater-und-studio)
- [Ulm/Neu-Ulm – Veranstaltungskalender](https://veranstaltungen.ulm.de/)
- [Augsburg – Veranstaltungskalender](https://www.augsburg-city.de/events-kultur/veranstaltungskalender/)
- [München – Termine der Woche](https://www.muenchen.de/veranstaltungen/event/termine-der-woche)
- [Lindau – Veranstaltungen](https://www.lindau.de/veranstaltungen/)
- [Lindau – Kultur](https://kultur.lindau.de/)
- [GOIN Obergünzburg – Programm](https://clubgoin.de/programm-events/)
- [Kaminwerk Memmingen – Programm](https://www.kaminwerk.de/programm/)
- [Cocomo Ulm – Events](https://cocomo.one/ulm/events/)
- [Podium Kaufbeuren – Programm](https://podium-kaufbeuren.de/)
- [Edwin-Scharff-Haus Neu-Ulm – Events](https://edwin-scharff-haus.de/events/)
- [PUTTE Neu-Ulm – Programm](https://die-putte.de/programm/)
- [Ulmer Zelt – Programm](https://ulmerzelt.de/?page_id=4565)
- [Club Douala Ravensburg – Programm](https://clubdouala.de/)
- [Muffatwerk München – Gesamtprogramm](https://www.muffatwerk.de/de/events)
- [Feierwerk München – Kalender](https://www.feierwerk.de/konzert-kulturprogramm/kalender/)
- [Festspielhaus Bregenz – Eventkalender](https://www.festspielhausbregenz.com/eventkalender/)
- [Kammgarn Hard – Programm](https://www.kammgarn.at/)

Der Abfrager prüft vor jedem Abruf die `robots.txt`, respektiert die Crawl-Verzögerung für Ulm und behält bei teilweise ausgefallenen Quellen die zuletzt bekannten aktuellen Termine bei.

## GitHub Pages

Nach dem Merge in `main` unter **Settings → Pages → Build and deployment → Deploy from a branch** den Branch `main` und den Ordner `/docs` auswählen.

## Tägliche Aktualisierung

`.github/workflows/update-events.yml` startet täglich um 06:17 UTC sowie manuell. Der Workflow installiert die Abhängigkeiten, ruft die Quellen ab und committet geänderte Termindaten nach `docs/data/events.json`. Dafür muss GitHub Actions das Pushen auf `main` erlauben.

Die Termindaten sind öffentlich, da das Repository öffentlich ist. Es werden keine persönlichen Daten oder Zugangsdaten gespeichert.
