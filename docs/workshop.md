# Steam Workshop

[← zurück zum README](../README.de.md)

Workshop-Abos liegen in `steamapps/workshop/content/1118520/<ID>` und gehören Steam. paramod zeigt sie mit
Titel (öffentliche Steam-Web-API, ohne Key) und kann:
- **Seite öffnen:** Workshop-Seite im Steam-Client.
- **Abo kündigen (= löschen):** öffnet die Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam
  löscht die Dateien dann selbst. Im Spiel geht es auch: Hauptmenü → Mods → Mülleimer.
- **An/Aus:** nur im Spiel (Hauptmenü → Mods → Schalter). paramod erklärt das, statt Mist zu bauen.

Updates macht Steam selbst.

## Warum nicht mehr
Löscht oder verschiebt man den Ordner eines abonnierten Items, lädt Steam es beim nächsten Start einfach
neu. Kündigen kann man ein Abo nur eingeloggt im Steam-Client (oder im Spiel), dafür gibt es keine offene
Schnittstelle. Und wo das Spiel speichert, welche Mods im Menü ausgeschaltet sind, ist nicht dokumentiert.
Sobald das jemand am echten System herausfindet, kann paramod den Schalter direkt setzen.
