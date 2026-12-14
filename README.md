# NIS2 i praktiken – Splunk-demo för en svensk kommun

Splunk-appen `nis2_kommun_demo` är en komplett demomiljö för kundpresentationer. Den följer en ransomware-incident i den fiktiva **Storviks kommun** från första nätfiskemejlet till rapporteringen enligt NIS2 artikel 23, och visar vad incidenten säger om kommunens säkerhetsarbete enligt artikel 21.

Appen är på svenska, innehåller bara syntetisk data och klarar Splunk AppInspect med taggarna `cloud`, `private_app`, `private_victoria` och `private_classic` (0 fel, en varning om de fiktiva IP-adresserna).

## Innehåll

| Del | Beskrivning |
| --- | --- |
| Start | Berättelsen på en sida: läget, händelseförloppet och ingångar per roll |
| Ledning (CISO) | Betydande incident, rapporteringsklockor, mognad per NIS2-åtgärd, hotbild, risk per förvaltning, samhällsviktiga tjänster och leverantörer |
| IT-drift (IT-chef) | Sårbarheter och patch-SLA, backup, EDR-täckning, MFA och utbildning, tjänsternas RTO, servrar |
| Incidenthantering | Attackkedja enligt MITRE ATT&CK, rapporteringsklockor, IOC-aktivitet, exfiltrering, åtgärdslogg, berörda system och IOC |
| Incidentrapport | Underlag för tidig varning, incidentanmälan och slutrapport (ljust tema, exporteras till PDF) |
| Detektioner | Tio sparade sökningar som hittar varje steg i angreppet (inte schemalagda) |
| Rapporter | Efterlevnad av artikel 21, sårbarheter utanför SLA, rapporteringsstatus |

Datan är cirka 45 000 händelser (12 MB) från tolv källor: Entra ID, e-postgateway, Microsoft 365, FortiGate, Windows Security, Sysmon, EDR, sårbarhetsskanner, backup, tjänsteövervakning, incidentärenden och NIS2-rapportering. Den ligger i appen som lookupen `nis2_seed_events.csv.gz`. Sökningen *NIS2 Demo - Ladda demodata* skriver den till ett index med tidsstämplar relativt nu, så demon fungerar oavsett dag.

## Scenariot

Tiderna är relativa till T0, när Splunk larmar kl. 02:14 natten till i går.

| Tid | Händelse | NIS2 |
| --- | --- | --- |
| T−42 h | Nätfiske med falskt lönebesked till 37 medarbetare på Socialförvaltningen. En medarbetare lämnar ut sina uppgifter och godkänner en MFA-push efter push-bombning. | 21.2g, 21.2j |
| T−41 h | Inkorgsregel döljer svar. Inloggning via SSL-VPN, som saknar MFA och har en opatchad FortiOS-sårbarhet. | 21.2e, 21.2j |
| T−40 h till T−30 h | Kartläggning med AdFind, Kerberoasting av `svc_backup`, lateral rörelse med PsExec, nytt konto i Domain Admins. | 21.2i |
| T−28 h | LSASS dumpas. EDR larmar (medel), men larmet hanteras inte. | 21.2b |
| T−9 h | Backuptjänsten stoppas och skuggkopior raderas. Backupservern saknar EDR. | 21.2c |
| T−6 h | 48 GB exfiltreras till extern molnlagring. | 21.2d |
| T−20 min | Ransomware krypterar cirka 180 000 filer på filservrarna. | |
| T0 | Splunk larmar. Isolering efter 25 min, konton spärrade efter 40 min, blockering efter 55 min. | 21.2b |
| T+3 h | CISO bedömer incidenten som betydande. Krisledningen sammankallas. | 20, 23 |
| T+19 h | Tidig varning till CERT-SE (frist 24 h). | 23 |
| T+21 h till T+36 h | Återställning från immutabel kopia. Socialtjänstens system i drift efter 28,5 h, filtjänster efter 36 h. | 21.2c |
| T+40 h | Anmälan av personuppgiftsincident till IMY (GDPR art. 33, frist 72 h). | |
| T+72 h, T+1 månad | Incidentanmälan och slutrapport (planerade). | 23 |

Rapporteringsklockorna räknas mot den faktiska tiden. Hur mycket som är klart beror alltså på när du visar demon. Klockan 09:00 dagen efter T0 är det 41 timmar kvar till incidentanmälan, och IMY-anmälan visas som pågående fram till kl. 18:14.

## Installera i Splunk Cloud

1. Skapa ett eventindex med namnet `nis2_demo`, under *Settings > Indexes > New Index* eller med ACS:

   ```bash
   acs indexes create --name nis2_demo --data-type event
   ```

2. Installera appen under *Apps > Manage Apps* med *Upload App* (eller *Install app from file*). Ladda upp `nis2_kommun_demo-1.0.0.tar.gz`. Splunk Cloud kör AppInspect automatiskt.
3. Ställ in din användares tidszon på *Europe/Stockholm* (*Preferences > Global > Time zone*). Annars hamnar T0 kl. 02:14 UTC.
4. Öppna appen och välj *Demokontroll > NIS2 Demo - Ladda demodata*. Vänta cirka en minut och öppna sedan *Start*.

Användaren behöver skrivrätt till indexet (`sc_admin` har det). Roller som ska visa demon behöver sökrätt till `nis2_demo`. Vill du använda ett annat indexnamn ändrar du makrona `nis2_index` och `nis2_index_name`. Appen innehåller inte `indexes.conf`, eftersom index i Splunk Cloud ska skapas via ACS eller gränssnittet.

## Installera i Splunk Enterprise

Installera tar-filen under *Apps > Manage Apps > Install app from file* eller med `splunk install app`. Skapa indexet `nis2_demo` och fortsätt från steg 3 ovan. En testlicens räcker.

## Demomanus (cirka 30 minuter)

**Förberedelse.** Ladda om datan samma dag som mötet. Öppna Splunk i webbläsaren med `/en-GB/` i adressen för 24-timmarsklocka.

1. **Start (3 min).** Läs upp ingressen. Visa nyckeltalen: en betydande incident, timmar kvar till incidentanmälan och exfiltrerad data. Gå igenom tidslinjen. Poängen är att angriparen var inne i 42 timmar och att varje steg syns i data som kommunen redan har.
2. **Ledning, CISO (7 min).** *Är vi en betydande incident, och klarar vi fristerna?* Visa rapporteringstabellen (art. 23) och mognaden per åtgärd. Mognaden ligger på 62 % av målet, och de svaga punkterna (MFA, leveranskedjan, sårbarhetshantering) är just de som angriparen utnyttjade. Visa riskbilden per förvaltning: Socialförvaltningen och Vård- och omsorgsförvaltningen har lägst utbildningsgrad och MFA-registrering. Avsluta med leverantörerna som saknar NIS2-klausul (art. 21.2d) och ledningens ansvar (art. 20).
3. **IT-drift, IT-chef (7 min).** *Var finns den tekniska skulden?* Kritiska sårbarheter på VPN och backupserver långt utanför SLA. EDR saknas på backupservern. Backupen misslyckas natten före T0 och efteråt (servern är isolerad). Visa MFA och utbildning per förvaltning och tjänsterna som inte klarade sitt RTO.
4. **Incidenthantering (8 min).** *Vad hände och vad gör vi nu?* Gå igenom attackkedjan enligt MITRE ATT&CK. Visa EDR-larmet 28 timmar före kryptering som ingen hanterade. Visa exfiltreringsgrafen och åtgärdsloggen med tider. Öppna en detektion under *Detektioner*, till exempel *Kerberoasting* eller *Ohanterat EDR-larm äldre än 1 timme*. Visa att samma sökning kan schemaläggas som larm. Avsluta med IOC-listan att dela med CERT-SE.
5. **Incidentrapport (5 min).** Rapporten sammanställs automatiskt från samma data: grunduppgifter, sammanfattning, rapporteringsstatus, tidslinje, påverkan på tjänster, brister kopplade till art. 21, IOC och lärdomar. Exportera till PDF via *Download*.

**Budskap att lämna.** NIS2 kräver att kommunen kan upptäcka, bedöma och rapportera inom 24 och 72 timmar, och visa ledningen att åtgärderna enligt art. 21 fungerar. Samma data och samma plattform ger svaren till alla tre rollerna.

## Introduktionspresentation

`docs/NIS2_demo_introduktion.pptx` (och `.pdf`) är en tolv bilder lång presentation som introducerar NIS2, rapporteringsklockan och scenariot före demon. Bilderna har talaranteckningar. Den byggs med `python3 tools/build_presentation.py` (kräver `python-pptx`).

## Bygga om appen

```bash
python3 tools/generate_data.py      # demodata och lookups (deterministiskt, seed 20261207)
python3 tools/build_dashboards.py   # Dashboard Studio-vyer och navigering
python3 tools/make_icons.py         # ikoner (kräver Pillow)
tools/package.sh                    # dist/nis2_kommun_demo-<version>.tar.gz
splunk-appinspect inspect dist/nis2_kommun_demo-1.0.0.tar.gz --mode precert --included-tags cloud
SPLUNK_PASSWORD=... python3 tools/validate_searches.py   # kör alla dashboardsökningar mot en instans
```

`tools/sync_local.sh` kopierar appen till en lokal Splunk-installation under utveckling.

## Förbehåll

Organisationen, personerna, domänerna (`*.example`) och IP-adresserna (RFC 5737) är fiktiva. Hänvisningarna till NIS2, den svenska cybersäkerhetslagen och mottagarna (CERT-SE, tillsynsmyndighet och IMY) bygger på direktivet och ska kontrolleras mot aktuella föreskrifter och anvisningar innan materialet används skarpt.
