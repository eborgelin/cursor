# NIS2 Kommun Demo

Demoapp för NIS2 i en svensk kommun (den fiktiva *Storviks kommun*). All data är syntetisk.

## Innehåll

- Dashboards (Dashboard Studio): Start, Ledning (CISO), IT-drift (IT-chef), Incidenthantering och Incidentrapport.
- Detektioner (`NIS2 Larm - ...`) för varje steg i ransomware-scenariot. De är inte schemalagda.
- Rapporter (`NIS2 Rapport - ...`): efterlevnad av artikel 21, sårbarheter utanför SLA och rapporteringsstatus.
- Demodata som en lookup (`nis2_seed_events.csv.gz`). Den skrivs till ett index med `collect`.

## Förutsättningar

- Ett eventindex som heter `nis2_demo`. Appen skapar det inte.
  - Splunk Cloud: skapa det under *Settings > Indexes* eller med ACS: `acs indexes create --name nis2_demo --data-type event`.
  - Splunk Enterprise: skapa det under *Settings > Indexes*.
  - Vill du använda ett annat namn ändrar du makrona `nis2_index` och `nis2_index_name`.
- Användaren som laddar datan behöver skrivrätt till indexet, till exempel rollen `sc_admin` eller `admin`.

## Ladda demodata

1. Öppna appen och välj *Demokontroll > NIS2 Demo - Ladda demodata*. Tidsintervallet spelar ingen roll.
2. Cirka 45 000 händelser skrivs med tidsstämplar relativt nu. Upptäcktstiden (T0) blir kl. 02:14 i går i användarens tidszon.
3. Vänta ungefär en minut på indexeringen och öppna sedan *Start*.

Ladda om datan före varje demo så att rapporteringsklockorna (24 h, 72 h och 1 månad) stämmer med berättelsen. Varje laddning får ett nytt `demo_run`, och dashboards visar bara den senaste. Gamla laddningar försvinner när indexets lagringstid går ut. Du kan också rensa indexet (`| delete` kräver rollen `can_delete`).

## Ansvarsfriskrivning

Organisation, personer och IP-adresser (RFC 5737) är fiktiva. Kontrollera hänvisningarna till NIS2 och cybersäkerhetslagen och mottagarna (CERT-SE, tillsynsmyndighet och IMY) mot aktuella anvisningar innan materialet används i ett verkligt sammanhang.
