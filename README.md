# Einsatzübergabe für Home Assistant

Bringt Alarme und ausrückende Fahrzeuge vom Monitor-PC einer Feuerwehr nach Home Assistant und zeigt, ob unterwegs alles läuft.

Gegenstück ist die Browser-Extension „Einsatzübergabe“. Sie liest auf dem Monitor-PC den EinsatzMonitor Web mit und meldet direkt im
eigenen Netz, ohne Internet und ohne weiteres Konto. Ohne die Extension hat diese Integration keine Funktion.

Dies ist kein Angebot der Feuersoftware GmbH und nicht mit ihr verbunden. **Kein Ersatz für Melder und Sirene.**

<!-- ha-marketplace:exclude-start -->
## Installieren

Home Assistant 2026.11 oder neuer:

1. **Einstellungen → Marketplace → Über Link hinzufügen** (Add from link), dort `Meeppoo/einsatzuebergabe-homeassistant` eintragen.
   Home Assistant fragt dafür nach einem GitHub-Konto.
2. „Einsatzübergabe“ öffnen und installieren.

Ältere Versionen ab 2026.7 mit HACS: HACS → Menü → Benutzerdefinierte Repositories, Typ „Integration“, dann Home Assistant neu starten.
<!-- ha-marketplace:exclude-end -->

## Einrichten

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Einsatzübergabe.** Die angezeigte Adresse kopieren und „OK“ drücken.
2. In der Extension (ab 0.6.0) unter „6. Home Assistant“ eintragen und „Test senden“ drücken. Sie meldet, ob der Test hier angekommen ist.
3. „An Home Assistant melden“ einschalten und speichern.

Die Adresse wirkt wie ein Passwort. Später zeigt sie **Neu konfigurieren** im Menü des Eintrags. Für jeden weiteren Monitor-PC einen
eigenen Eintrag anlegen.

## Entitäten

| Entität | Bedeutung |
| --- | --- |
| **Einsatz** (Ereignis) | `alarm`, `vehicle` (Fahrzeug rückt aus), `update`, `end`, `test` |
| Einsatz läuft | an, solange der Monitor einen laufenden Einsatz zeigt |
| Stichwort | des neuesten Einsatzes, mit Nummer, Beginn, Adresse und Fahrzeugen als Attributen |
| Ausgerückte Fahrzeuge | Anzahl in allen laufenden Einsätzen |
| **Verbindung** | aus, wenn 12 Minuten nichts kam: Monitor-PC, Browser oder Netz sind aus |
| Störung, Ursache der Störung | meldet die Extension selbst |
| EinsatzMonitor, Echtzeitverbindung des Monitors, Einsatzdokumentation | ob die einzelne Stelle arbeitet |
| Wartende Einsätze, Zuletzt übergeben | Übergabe an die Einsatzdokumentation |
| Monitor zuletzt gelesen, Letzte Meldung | Zeitpunkte |
| Einsätze anlegen, Fahrzeuge zuteilen | Schalter der Extension, hier nur angezeigt |
| Version der Extension, Update der Extension | |

Ohne Verbindung sind alle Angaben außer „Einsatz“, „Verbindung“ und „Letzte Meldung“ nicht verfügbar. So gilt kein alter Stand als aktuell.

## Automationen

In der Oberfläche den Auslöser **Ereignis empfangen** wählen, dazu die Entität „Einsatz“ und die Art. Als YAML (die Entitäten heißen je
nach Sprache der Installation anders):

```yaml
- alias: Licht und Durchsage bei Alarm
  triggers:
    - trigger: event.received
      target: { entity_id: event.einsatzubergabe_einsatz }
      options: { event_type: [alarm] }
  actions:
    - action: light.turn_on
      target: { area_id: fahrzeughalle }
    - action: notify.notify
      data:
        message: "Alarm: {{ state_attr('event.einsatzubergabe_einsatz', 'keyword') }}"

- alias: Monitor-PC meldet sich nicht
  triggers:
    - trigger: state
      entity_id: binary_sensor.einsatzubergabe_verbindung
      to: "off"
  actions:
    - action: notify.notify
      data: { message: "Vom Monitor-PC kommt nichts mehr. Alarme lösen hier nichts aus." }

- alias: Störung auf dem Weg
  triggers:
    - trigger: state
      entity_id: binary_sensor.einsatzubergabe_storung
      to: "on"
      for: "00:05:00"
  actions:
    - action: notify.notify
      data: { message: "Einsatzübergabe: {{ state_translated('sensor.einsatzubergabe_ursache_der_storung') }}" }
```

Attribute des Ereignisses: `keyword`, `number`, `started_at`, `address`, `rics`, `vehicles`, `vehicle` (bei `vehicle`), `reason` (bei `end`:
`ended` oder `cancelled`), `operation_id`.

Wer ein Tor bewegt, braucht eine Lichtschranke: Der Monitor meldet den Status eines Fahrzeugs, nicht, ob das Tor frei ist.

## Verhalten

- `alarm` kommt je Einsatz einmal und nur, wenn sein Beginn höchstens 15 Minuten her ist. Alles Spätere kommt als `update`.
- Läuft Home Assistant gerade nicht oder startet es neu, wiederholt die Extension die Meldung jede Minute.
- Der RIC-Filter der Extension gilt auch hier.

## Datenschutz

- Der Webhook nimmt nur Aufrufe aus dem eigenen Netz an. Mit `http://` sind sie unverschlüsselt.
- Die Einsatzadresse sendet die Extension nur mit einem eigenen Schalter. Im Verlauf von Home Assistant wird sie nicht gespeichert; Stichwort, Nummer
  und Fahrzeuge schon. Wer das nicht möchte, nimmt die Entitäten aus dem Recorder heraus.
- Namen von Personen, Besatzung und Freitext kommen nicht an.
- Die Diagnosedaten enthalten weder Einsätze noch die Webhook-Adresse.

## Entwickeln

`pip install pytest-homeassistant-custom-component ruff`, dann `pytest` und `ruff check .`. Version in `manifest.json` erhöhen und ein
Release mit demselben Tag (`v1.0.0`) veröffentlichen; erst das sehen die Installationen.

## Lizenz

[MIT](LICENSE)
