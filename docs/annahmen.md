# Annahmen & offene Punkte

[← zurück zum README](../README.md)

## Annahmen (bitte prüfen)
1. Steam-AppID **1118520**, und das Spiel läuft über **Proton** (laut Steam-Deck-Berichten, nicht offiziell).
2. Mods-Ordner im Prefix: `drive_c/users/steamuser/AppData/LocalLow/Paralives/Paralives`, so steht es im
   Steam-Forum. Gibt es nur `.../Paralives/Mods` (laut einem Community-Guide), wird der genommen.
3. Eine Mod ist ein `<Name>.mod`-Ordner direkt im Mods-Ordner. Beim Installieren hängt paramod `.mod` an,
   außer du gibst `--keep-name` an.
4. Workshop-Mods (`steamapps/workshop/content/1118520/<ID>`) verwaltet Steam. Steam lädt gelöschte Ordner
   abonnierter Items wieder herunter, deshalb löscht paramod dort nichts. An/Aus geht nur im Spiel.
5. Der Spielordner wird über `steamapps/appmanifest_1118520.acf` gefunden (Fallback `steamapps/common/Paralives`).
6. Der Configuration Manager wurde noch nicht im echten Spiel getestet.
7. Nexus: Spiel-Domain `paralives`, nxm-Links im Format `nxm://paralives/mods/<ID>/files/<ID>?key=…&expires=…`.
   Die Nexus-Anbindung ist gegen nachgebaute API-Antworten getestet, noch nicht gegen die echte API.
   Das gilt auch fürs Stöbern: Die GraphQL-Abfrage folgt dem Schema aus der offiziellen Nexus-App, live
   ausprobiert wurde sie noch nicht. Insbesondere die Namenssuche (Wildcard + Wortstamm) kann Feinschliff brauchen.
8. CurseForge: Paralives hat dort den Slug `paralives`, und die Sortier-Nummern der API stimmen (1 = Featured,
   2 = Beliebtheit, 3 = zuletzt aktualisiert, 4 = Name, 6 = Downloads, 11 = neu). Ebenfalls nur gegen Attrappen getestet.
9. Der nxm-Handler läuft über `xdg-mime` (Paket `xdg-utils`). Browser als Flatpak/Snap reichen den Link
   über das Desktop-Portal weiter, das sollte klappen, ist aber ungetestet.

## Noch nicht drin
- CurseForge-Fingerprint-Abgleich für Mods, die nicht über paramod kamen.
- Stöbern in der Tkinter-Notlösung (nur in der Qt-Oberfläche).
- Lange Mod-Beschreibungen und Dateiauswahl im Stöbern (bisher Kurzbeschreibung und neueste Datei).
- Workshop-Mods direkt an/aus schalten (Speicherort im Spiel unbekannt, siehe [Workshop](workshop.md)).
- Nexus-Login per SSO statt API-Key (braucht eine bei Nexus registrierte App, kommt bei einer öffentlichen Version).
- Drag & Drop in die GUI (mit Qt jetzt machbar, nur noch nicht gebaut).
