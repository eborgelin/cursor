#!/usr/bin/env python3
"""Build the Dashboard Studio (version 2) views and navigation for nis2_kommun_demo."""

import json
import os

APP = "nis2_kommun_demo"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", APP)
VIEWS = os.path.join(ROOT, "default", "data", "ui", "views")
NAV = os.path.join(ROOT, "default", "data", "ui", "nav")

GREEN, AMBER, ORANGE, RED, BLUE, GREY = "#65A637", "#F5A623", "#F58F39", "#D93F3C", "#5C9BD6", "#8B90A0"
L_GREEN, L_AMBER, L_RED, L_BLUE = "#2B9E44", "#D4820A", "#C0392B", "#2066C0"
CARD, STROKE, TEXT2 = "#1E2128", "#3D4456", "#A0A8B8"

E = "search `nis2_events`"
T0 = "`nis2_t0`"

SEV_COLORS = {"Kritisk": RED, "Hög": ORANGE, "Medel": "#E8D56A", "Låg": BLUE}
SEV_EVAL = 'eval Allvarlighet=case(severity="critical","Kritisk", severity="high","Hög", severity="medium","Medel", true(),"Låg")'

REPORT_STATUS_COLORS = [
    {"match": "Klar", "value": GREEN}, {"match": "Skickad i tid", "value": GREEN},
    {"match": "Skickad för sent", "value": ORANGE}, {"match": "Försenad", "value": RED},
    {"match": "Pågår", "value": AMBER}, {"match": "Planerad", "value": BLUE},
]

IOC_TABLE = """| makeresults format=csv data="Typ,Indikator,Beskrivning,MITRE
IP-adress,203.0.113.45,Angriparens inloggning (Entra ID och SSL-VPN),T1078 / T1133
IP-adress,198.51.100.77,Mottagare av exfiltrerad data,T1567.002
Domän,storvik-login.example,Falsk inloggningssida (nätfiske),T1566.002
Domän,storvik-lon.example,Avsändardomän för nätfiske,T1566.002
Domän,files-transfer.example,Extern molnlagring för exfiltrering,T1567.002
Fil,storlock.exe,Ransomware,T1486
Fil,rclone.exe,Verktyg för exfiltrering,T1567.002
Fil,AdFind.exe,Kartläggning av Active Directory,T1087.002
Fil,procdump64.exe,Dumpning av LSASS-minne,T1003.001
Konto,adm-support2,Skapat av angriparen och tillagt i Domain Admins,T1136.002
Konto,svc_backup,Tjänstekonto med knäckt lösenord (Kerberoasting),T1558.003
Filändelse,.storlock,Krypterade filer,T1486"
| table Typ Indikator Beskrivning MITRE"""

TIMELINE = (
    "| inputlookup nis2_mitre_chain "
    f"| eval t0={T0}, off=tonumber(off), _time=t0+off, Typ=\"Angrepp\", Händelse=description, Fas=phase, Teknik=technique_id.\" \".technique, Källa=data_source "
    f"| append [{E} sourcetype=nis2:case case_id=INC-0412 "
    "| where phase IN (\"Upptäckt\",\"Bedömning\",\"Rapportering\",\"Krisledning\") OR match(action, \"isoleras|spärrade|åter i drift|återställda\") "
    f"| eval t0={T0}, off=_time-t0, Typ=\"Respons\", Händelse=action, Fas=phase, Teknik=\"\", Källa=actor_role] "
    "| sort 0 _time "
    "| eval Tid=strftime(_time, \"%d/%m %H:%M\"), Relativt=`nis2_rel(off)` "
)


class Dash:
    def __init__(self, view_id, title, description, theme="dark", height=1200, time_input=True, label=None,
                 default_earliest="-15d@d"):
        self.id = view_id
        self.title = title
        self.description = description
        self.theme = theme
        self.label = label or title
        self.height = height
        self.time_input = time_input
        self.default_earliest = default_earliest
        self.data_sources = {}
        self.visualizations = {}
        self.structure = []
        self.n = 0

    def _id(self, prefix):
        self.n += 1
        return f"{prefix}_{self.n}"

    def ds(self, query, name=None):
        ds_id = self._id("ds")
        self.data_sources[ds_id] = {"type": "ds.search", "name": name or ds_id,
                                    "options": {"query": query.strip(), "enableSmartSources": True}}
        return ds_id

    def add(self, viz_type, x, y, w, h, title=None, query=None, options=None, context=None, description=None,
            ds_id=None):
        viz_id = self._id("viz")
        viz = {"type": viz_type, "options": options or {}}
        if title:
            viz["title"] = title
        if description:
            viz["description"] = description
        if context:
            viz["context"] = context
        if query is not None:
            ds_id = self.ds(query)
        if ds_id:
            viz["dataSources"] = {"primary": ds_id}
        self.visualizations[viz_id] = viz
        self.structure.append({"item": viz_id, "type": "block", "position": {"x": x, "y": y, "w": w, "h": h}})
        return viz_id

    def card(self, x, y, w, h):
        fill = CARD if self.theme == "dark" else "#FFFFFF"
        stroke = STROKE if self.theme == "dark" else "#E1E4EA"
        return self.add("splunk.rectangle", x, y, w, h, options={"fillColor": fill, "strokeColor": stroke,
                                                                 "strokeWidth": 1, "rx": 8})

    def md(self, x, y, w, h, text, size="default", color=None):
        opts = {"markdown": text, "fontSize": size}
        if color:
            opts["fontColor"] = color
        return self.add("splunk.markdown", x, y, w, h, options=opts)

    def single(self, x, y, w, h, title, query, unit=None, ranges=None, matches=None, under=None, color=None,
               font=None):
        opts = {"sparklineDisplay": "off", "trendDisplay": "off", "unitPosition": "after"}
        ctx = None
        if unit:
            opts["unit"] = unit
        if under:
            opts["underLabel"] = under
        if font:
            opts["majorFontSize"] = font
        if ranges:
            opts["majorColor"] = "> majorValue | rangeValue(majorColorConfig)"
            ctx = {"majorColorConfig": ranges}
        elif matches:
            opts["majorColor"] = "> majorValue | matchValue(majorColorConfig)"
            ctx = {"majorColorConfig": matches + [{"match": "*", "value": color or BLUE}]}
        elif color:
            opts["majorColor"] = color
        return self.add("splunk.singlevalue", x, y, w, h, title=title, query=query, options=opts, context=ctx)

    def table(self, x, y, w, h, title, query, colors=None, count=10, description=None, widths=None):
        opts = {"count": count, "showRowNumbers": False, "showInternalFields": False}
        ctx = {}
        widths = widths or {}
        scale = min(1.0, (w - 40) / max(1, sum(widths.values())))
        fmt = {column: {"width": int(px * scale)} for column, px in widths.items()}
        for i, (column, mapping) in enumerate((colors or {}).items()):
            key = f"colorConfig{i}"
            fmt.setdefault(column, {})["rowColors"] = f"> table | seriesByName(\"{column}\") | matchValue({key})"
            ctx[key] = mapping
        if fmt:
            opts["columnFormat"] = fmt
        return self.add("splunk.table", x, y, w, h, title=title, query=query, options=opts, context=ctx or None,
                        description=description)

    def chart(self, viz_type, x, y, w, h, title, query, options=None, description=None):
        base = {"legendDisplay": "bottom", "xAxisTitleVisibility": "hide", "yAxisTitleVisibility": "hide"}
        if viz_type in ("splunk.pie",):
            base = {}
        base.update(options or {})
        return self.add(viz_type, x, y, w, h, title=title, query=query, options=base, description=description)

    def definition(self):
        layout = {
            "type": "absolute",
            "options": {"width": 1440, "height": self.height, "display": "auto-scale",
                        "backgroundColor": "#0F1117" if self.theme == "dark" else "#F2F4F7"},
            "structure": self.structure,
        }
        d = {
            "title": self.title,
            "description": self.description,
            "dataSources": self.data_sources,
            "visualizations": self.visualizations,
            "inputs": {},
            "defaults": {"dataSources": {"ds.search": {"options": {"queryParameters": {}}}}},
            "layout": {"globalInputs": [], "layoutDefinitions": {"layout_1": layout},
                       "tabs": {"items": [{"layoutId": "layout_1", "label": "Översikt"}]}},
        }
        qp = d["defaults"]["dataSources"]["ds.search"]["options"]["queryParameters"]
        if self.time_input:
            d["inputs"]["input_time"] = {"type": "input.timerange", "title": "Tidsperiod",
                                         "options": {"token": "tr", "defaultValue": f"{self.default_earliest},now"}}
            d["layout"]["globalInputs"] = ["input_time"]
            qp.update({"earliest": "$tr.earliest$", "latest": "$tr.latest$"})
        else:
            qp.update({"earliest": self.default_earliest, "latest": "now"})
        return d

    def xml(self):
        body = json.dumps(self.definition(), ensure_ascii=False, indent=2)
        assert "]]>" not in body
        return (f'<dashboard version="2" theme="{self.theme}">\n'
                f"  <label>{self.label}</label>\n"
                f"  <description>{self.description}</description>\n"
                f"  <definition><![CDATA[\n{body}\n]]></definition>\n"
                '  <meta type="hiddenElements"><![CDATA[\n{"hideEdit": false, "hideOpenInSearch": false, "hideExport": false}\n]]></meta>\n'
                "</dashboard>\n")


def kpi_row(d, y, items, h=130, x0=20, width=1400, gap=20):
    n = len(items)
    w = (width - gap * (n - 1)) // n
    d.card(x0 - 10, y - 10, width + 20, h + 20)
    for i, item in enumerate(items):
        d.single(x0 + i * (w + gap), y, w, h, **item)


# ---------------------------------------------------------------------------
# Shared queries
# ---------------------------------------------------------------------------

Q_SIGNIFICANT_OPEN = (f"{E} sourcetype=nis2:case | stats latest(status) as status latest(nis2_significant) as sig by case_id "
                      "| where status!=\"Stängd\" AND sig=\"ja\" | stats count")
Q_72H = "| inputlookup nis2_demo_state | eval kvar=round((tonumber(t0)+72*3600-now())/3600) | fields kvar"
Q_MATURITY = "| inputlookup nis2_art21_controls | stats sum(maturity) as m sum(target) as t | eval v=round(100*m/t) | fields v"
Q_MFA = ("| inputlookup nis2_identities where account_type=\"person\" | stats count(eval(mfa_enrolled=\"ja\")) as ja count as n "
         "| eval v=round(100*ja/n) | fields v")
Q_CRIT_SLA = (f"{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open severity=critical | where days_open>sla_days | stats count")
Q_SERVICES_DOWN = (f"{E} sourcetype=nis2:service | stats latest(status) as s by service essential_service "
                   "| where s!=\"up\" {extra} | stats count")
Q_EXFIL = f"{E} sourcetype=nis2:fortigate dest_ip=\"198.51.100.77\" | stats sum(bytes_out) as b | eval gb=round(b/1024/1024/1024) | fields gb"
Q_REPORT = "search `nis2_report_status`"
Q_SUPPLIERS = ("| inputlookup nis2_suppliers where criticality=\"Hög\" | sort nis2_clause risk_class "
               "| eval nis2_clause=if(nis2_clause=\"ja\",\"Ja\",\"Nej\") "
               "| table supplier service nis2_clause incident_notification_sla risk_class last_review "
               "| rename supplier as Leverantör service as Tjänst nis2_clause as \"NIS2-klausul\" "
               "incident_notification_sla as \"Incidentrapportering\" risk_class as Riskklass last_review as \"Senaste granskning\"")
Q_CASE_CREATED = f"{E} sourcetype=nis2:case case_id=INC-0412 status=Ny"

YES_NO = [{"match": "Ja", "value": GREEN}, {"match": "Nej", "value": RED}]
RISK = [{"match": "Hög", "value": RED}, {"match": "Medel", "value": AMBER}, {"match": "Låg", "value": GREEN}]


def build_start():
    d = Dash("nis2_start", "Start – NIS2 i praktiken, Storviks kommun",
             "Demoscenario: från upptäckt till NIS2-rapportering. Fiktiv kommun och syntetisk data.",
             time_input=False, height=1610, label="Start")
    d.md(20, 10, 1400, 110,
         "# Storviks kommun – NIS2 i praktiken\n"
         "Natten mot i går kl. 02:14 larmade Splunk om massomdöpning av filer på Socialförvaltningens filservrar. "
         "Här följer vi incidenten från upptäckt till rapportering enligt NIS2 art. 23, och ser vad den säger om kommunens "
         "säkerhetsarbete enligt art. 21. *Fiktiv kommun och syntetisk data.*", size="large")
    kpi_row(d, 150, [
        dict(title="Pågående betydande incidenter", query=Q_SIGNIFICANT_OPEN,
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}], under="enligt NIS2 art. 23"),
        dict(title="Tid kvar till incidentanmälan", query=Q_72H, unit="h",
             ranges=[{"to": 12, "value": RED}, {"from": 12, "to": 36, "value": AMBER}, {"from": 36, "value": GREEN}],
             under="72 h efter upptäckt"),
        dict(title="Exfiltrerad data", query=Q_EXFIL, unit="GB", color=RED, under="till extern molnlagring"),
        dict(title="Samhällsviktiga tjänster ur drift", query=Q_SERVICES_DOWN.format(extra="AND essential_service=\"ja\""),
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}], under="senaste status"),
    ])
    d.table(20, 310, 1400, 900, "Händelseförlopp INC-0412: angrepp och respons",
            TIMELINE + "| table Tid Relativt Typ Fas Händelse Teknik",
            colors={"Typ": [{"match": "Angrepp", "value": RED}, {"match": "Respons", "value": GREEN}]}, count=25,
            widths={"Tid": 110, "Relativt": 90, "Typ": 90, "Fas": 170, "Händelse": 650, "Teknik": 290})
    roles = [
        ("CISO", "nis2_ledning", "Ledningsöversikt",
         "Är vi en betydande incident? Klarar vi tidsfristerna? Hur ser efterlevnaden av art. 21 ut och var finns risken?"),
        ("IT-chef", "nis2_itdrift", "IT-drift och cyberhygien",
         "Sårbarheter och patch-SLA, backup, MFA, EDR-täckning, tjänsternas tillgänglighet och leverantörer."),
        ("Incidentansvarig", "nis2_incident", "Incidenthantering",
         "Attackkedja enligt MITRE ATT&CK, åtgärdslogg, berörda system, indikatorer och rapporteringsklockor."),
        ("Rapport", "nis2_rapport", "NIS2-incidentrapport",
         "Underlag för tidig varning, incidentanmälan och slutrapport. Kan exporteras till PDF."),
    ]
    w = (1400 - 3 * 20) // 4
    for i, (role, view, name, text) in enumerate(roles):
        x = 20 + i * (w + 20)
        d.card(x, 1230, w, 200)
        d.md(x + 15, 1240, w - 30, 180, f"#### {role}\n**[{name} →](/app/{APP}/{view})**\n\n{text}")
    d.md(20, 1450, 1400, 140,
         "#### Inför demon\n"
         "1. Kör den sparade sökningen **NIS2 Demo - Ladda demodata** (menyn *Demokontroll*). Den laddar cirka 45 000 händelser "
         "med tidsstämplar relativt nu, och T0 hamnar kl. 02:14 i går.\n"
         "2. Börja här och följ rollerna från vänster till höger. Larmen under menyn *Detektioner* hittar varje steg i angreppet.\n"
         "3. Rapporteringsklockorna räknas mot den faktiska tiden. Ladda om datan före varje kundmöte.", color=TEXT2)
    return d


def build_ledning():
    d = Dash("nis2_ledning", "Ledningsöversikt (CISO) – NIS2",
             "Betydande incidenter, rapporteringsskyldighet, efterlevnad av NIS2 art. 21 och risk per förvaltning.",
             height=1480, label="Ledning (CISO)")
    d.md(20, 10, 1400, 60, "## Ledningsöversikt – NIS2\nFör CISO och kommunledning: läget just nu och hur väl kommunen lever upp till NIS2.",
         color=TEXT2)
    kpi_row(d, 90, [
        dict(title="Betydande incidenter (öppna)", query=Q_SIGNIFICANT_OPEN,
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}]),
        dict(title="Incidentanmälan (72 h)", query=Q_72H, unit="h kvar",
             ranges=[{"to": 12, "value": RED}, {"from": 12, "to": 36, "value": AMBER}, {"from": 36, "value": GREEN}]),
        dict(title="NIS2-mognad mot mål", query=Q_MATURITY, unit="%",
             ranges=[{"to": 60, "value": RED}, {"from": 60, "to": 80, "value": AMBER}, {"from": 80, "value": GREEN}]),
        dict(title="MFA-registrering", query=Q_MFA, unit="%",
             ranges=[{"to": 90, "value": RED}, {"from": 90, "to": 98, "value": AMBER}, {"from": 98, "value": GREEN}]),
        dict(title="Kritiska sårb. utanför SLA", query=Q_CRIT_SLA,
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}]),
        dict(title="Samhällsviktiga tj. ur drift", query=Q_SERVICES_DOWN.format(extra="AND essential_service=\"ja\""),
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}]),
    ])
    d.chart("splunk.bar", 20, 260, 840, 440, "Mognad per säkerhetsåtgärd (0–5) enligt NIS2 art. 20, 21 och 23",
            "| inputlookup nis2_art21_controls | eval Åtgärd=control_id.\" \".short_name "
            "| table Åtgärd maturity target | rename maturity as \"Nuvarande mognad\" target as \"Mål\"",
            options={"seriesColors": [AMBER, GREY], "yAxisMax": 5, "legendDisplay": "top"})
    d.table(880, 260, 540, 440, "Rapportering enligt NIS2 art. 23 och GDPR art. 33",
            Q_REPORT + " | table report_name mottagare Tidsfrist Läge Kvar "
                       "| rename report_name as Rapport mottagare as Mottagare",
            colors={"Läge": REPORT_STATUS_COLORS},
            widths={"Rapport": 170, "Mottagare": 95, "Tidsfrist": 115, "Läge": 95, "Kvar": 65})
    d.chart("splunk.column", 20, 720, 840, 340, "Hotbild: blockerade attacker och EDR-larm per dag",
            f"{E} (sourcetype=nis2:fortigate subtype=ips) OR sourcetype=nis2:edr "
            "| eval Typ=if(sourcetype=\"nis2:edr\",\"EDR-larm\",\"Blockerade attacker (IPS)\") "
            "| timechart span=1d count by Typ",
            options={"overlayFields": ["EDR-larm"], "showOverlayY2Axis": True, "seriesColors": [BLUE, RED],
                     "legendDisplay": "top"})
    d.table(880, 720, 540, 340, "Riskbild per förvaltning",
            "| inputlookup nis2_identities where account_type=\"person\" "
            "| stats count as Medarbetare avg(eval(if(training_completed=\"ja\",100,0))) as utb "
            "avg(eval(if(mfa_enrolled=\"ja\",100,0))) as mfa by department "
            f"| join type=left department [{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open severity IN (\"critical\",\"high\") "
            "| lookup nis2_assets asset as dest OUTPUT department | stats count as sarb by department] "
            "| fillnull value=0 sarb | eval risk=(100-utb)*0.6+(100-mfa)*0.8+min(sarb,30) "
            "| eval Riskklass=case(risk>=45,\"Hög\",risk>=28,\"Medel\",true(),\"Låg\") "
            "| eval Utbildning=round(utb).\" %\", MFA=round(mfa).\" %\" | sort - risk "
            "| table department Riskklass Utbildning MFA sarb "
            "| rename department as Förvaltning sarb as \"Allvarliga sårbarheter\"",
            colors={"Riskklass": RISK}, count=8,
            widths={"Förvaltning": 200, "Riskklass": 80, "Utbildning": 85, "MFA": 70, "Allvarliga sårbarheter": 105})
    d.chart("splunk.line", 20, 1080, 840, 380, "Tillgänglighet för samhällsviktiga tjänster (%)",
            f"{E} sourcetype=nis2:service essential_service=ja | timechart span=1h avg(availability) by service",
            options={"yAxisMax": 100, "yAxisMin": 0, "legendDisplay": "bottom", "lineWidth": 2})
    d.table(880, 1080, 540, 380, "Leveranskedjan (art. 21.2d): leverantörer med hög kritikalitet",
            Q_SUPPLIERS + " | fields - \"Senaste granskning\"",
            colors={"NIS2-klausul": YES_NO, "Riskklass": RISK}, count=9,
            widths={"Leverantör": 140, "Tjänst": 150, "NIS2-klausul": 85, "Incidentrapportering": 95, "Riskklass": 70})
    return d


def build_itdrift():
    d = Dash("nis2_itdrift", "IT-drift och cyberhygien (IT-chef) – NIS2",
             "Sårbarheter, patch-SLA, backup, MFA, EDR, tjänsternas tillgänglighet och leverantörer.", height=1880, label="IT-drift (IT-chef)")
    d.md(20, 10, 1400, 60, "## IT-drift och cyberhygien\nFör IT-chefen: tekniska åtgärder enligt NIS2 art. 21.2 c, e, g, i och j.",
         color=TEXT2)
    kpi_row(d, 90, [
        dict(title="Kritiska sårbarheter (öppna)",
             query=f"{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open severity=critical | stats count",
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "to": 5, "value": AMBER}, {"from": 5, "value": RED}]),
        dict(title="Patch-SLA uppfyllt", unit="%",
             query=f"{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open | stats count(eval(days_open<=sla_days)) as ok count as n "
                   "| eval v=round(100*ok/n) | fields v",
             ranges=[{"to": 80, "value": RED}, {"from": 80, "to": 95, "value": AMBER}, {"from": 95, "value": GREEN}]),
        dict(title="EDR-täckning servrar", unit="%",
             query="| inputlookup nis2_assets where category IN (\"Server\",\"OT-system\") edr_installed!=\"ej tillämpligt\" "
                   "| stats count(eval(edr_installed=\"ja\")) as ja count as n | eval v=round(100*ja/n) | fields v",
             ranges=[{"to": 90, "value": RED}, {"from": 90, "to": 100, "value": AMBER}, {"from": 100, "value": GREEN}]),
        dict(title="Senaste nattens backup",
             query=f"{E} sourcetype=nis2:backup job_name=\"Daglig*\" | stats latest(status) as s by job_name "
                   "| stats count(eval(s=\"Success\")) as ok count as n | eval v=ok.\" av \".n | fields v",
             matches=[{"match": "10 av 10", "value": GREEN}], color=RED, under="lyckade jobb"),
        dict(title="MFA-registrering", query=Q_MFA, unit="%",
             ranges=[{"to": 90, "value": RED}, {"from": 90, "to": 98, "value": AMBER}, {"from": 98, "value": GREEN}]),
        dict(title="Tjänster ur drift eller störda", query=Q_SERVICES_DOWN.format(extra=""),
             ranges=[{"to": 1, "value": GREEN}, {"from": 1, "value": RED}]),
    ])
    d.chart("splunk.column", 20, 260, 560, 360, "Öppna sårbarheter per veckoskanning",
            f"{E} sourcetype=nis2:vuln status=open | {SEV_EVAL} | eval Skanning=strftime(_time, \"%Y-%m-%d\") "
            "| chart count over Skanning by Allvarlighet | table Skanning Kritisk Hög Medel",
            options={"stackMode": "stacked", "seriesColorsByField": SEV_COLORS, "legendDisplay": "top"})
    d.table(600, 260, 820, 360, "Allvarliga sårbarheter på kritiska system (senaste skanning)",
            f"{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open severity IN (\"critical\",\"high\") "
            "| lookup nis2_assets asset as dest OUTPUT role criticality "
            "| where criticality=\"Hög\" OR severity=\"critical\" "
            f"| {SEV_EVAL} | eval SLA=if(days_open>sla_days,\"Utanför SLA\",\"Inom SLA\") | sort - cvss days_open "
            "| table dest cve signature cvss Allvarlighet days_open SLA "
            "| rename dest as Tillgång cve as CVE signature as Sårbarhet cvss as CVSS days_open as \"Dagar öppen\"",
            colors={"SLA": [{"match": "Utanför SLA", "value": RED}, {"match": "Inom SLA", "value": GREEN}],
                    "Allvarlighet": [{"match": k, "value": v} for k, v in SEV_COLORS.items()]}, count=6,
            widths={"Tillgång": 120, "CVE": 130, "Sårbarhet": 300, "CVSS": 55, "Allvarlighet": 85,
                    "Dagar öppen": 75, "SLA": 105})
    d.chart("splunk.column", 20, 640, 700, 340, "Backupjobb per natt",
            f"{E} sourcetype=nis2:backup job_name=\"Daglig*\" "
            "| eval Status=case(status=\"Success\",\"Lyckad\", status=\"Warning\",\"Varning\", true(),\"Misslyckad\") "
            "| timechart span=1d count by Status",
            options={"stackMode": "stacked", "seriesColorsByField": {"Lyckad": GREEN, "Varning": AMBER, "Misslyckad": RED},
                     "legendDisplay": "top"})
    d.chart("splunk.area", 740, 640, 680, 340, "Attacker mot SSL-VPN-portalen, blockerade av IPS",
            f"{E} sourcetype=nis2:fortigate subtype=ips | timechart span=1d count by attack limit=5 useother=f",
            options={"stackMode": "stacked", "legendDisplay": "bottom"})
    d.chart("splunk.bar", 20, 1000, 700, 380, "MFA och säkerhetsutbildning per förvaltning (%)",
            "| inputlookup nis2_identities where account_type=\"person\" "
            "| stats avg(eval(if(mfa_enrolled=\"ja\",100,0))) as MFA avg(eval(if(training_completed=\"ja\",100,0))) as Utbildning by department "
            "| eval MFA=round(MFA), Utbildning=round(Utbildning) | sort MFA | rename department as Förvaltning",
            options={"seriesColors": [BLUE, AMBER], "yAxisMax": 100, "legendDisplay": "top"})
    d.table(740, 1000, 680, 380, "Tjänster: status, nedtid och återställningsmål (RTO)",
            f"{E} sourcetype=nis2:service "
            "| stats latest(status) as s count(eval(status=\"down\")) as down avg(availability) as tillg by service essential_service rto_hours "
            "| eval Nedtid_h=round(down*0.25,1), Status=case(s=\"up\",\"I drift\", s=\"degraded\",\"Störd\", true(),\"Ur drift\") "
            "| eval \"Inom RTO\"=if(Nedtid_h<=rto_hours,\"Ja\",\"Nej\"), Tillgänglighet=round(tillg,1).\" %\", "
            "Samhällsviktig=if(essential_service=\"ja\",\"Ja\",\"Nej\") | sort - Nedtid_h "
            "| table service Samhällsviktig Status Tillgänglighet Nedtid_h rto_hours \"Inom RTO\" "
            "| rename service as Tjänst Nedtid_h as \"Nedtid (h)\" rto_hours as \"RTO (h)\"",
            colors={"Status": [{"match": "I drift", "value": GREEN}, {"match": "Störd", "value": AMBER},
                               {"match": "Ur drift", "value": RED}], "Inom RTO": YES_NO}, count=9,
            widths={"Tjänst": 200, "Samhällsviktig": 95, "Status": 70, "Tillgänglighet": 95, "Nedtid (h)": 70,
                    "RTO (h)": 60, "Inom RTO": 70})
    d.table(20, 1400, 1400, 460, "Servrar och nätverk: skydd, backup och sårbarheter (art. 21.2c och 21.2i)",
            "| inputlookup nis2_assets where category IN (\"Server\",\"OT-system\",\"Nätverk\") "
            f"| join type=left asset [{E} sourcetype=nis2:vuln scan_id=SCAN-W3 status=open | rename dest as asset "
            "| stats count(eval(severity=\"critical\")) as krit count(eval(severity=\"high\")) as hog by asset] "
            "| fillnull value=0 krit hog "
            "| eval EDR=case(edr_installed=\"ja\",\"Ja\", edr_installed=\"nej\",\"Nej\", true(),\"Ej tillämpligt\"), "
            "Samhällsviktig=if(essential_service=\"ja\",\"Ja\",\"Nej\") "
            "| sort - krit - hog | table asset role department criticality Samhällsviktig EDR backup_policy krit hog supplier "
            "| rename asset as Tillgång role as Roll department as Förvaltning criticality as Kritikalitet "
            "backup_policy as Backup krit as \"Kritiska sårb.\" hog as \"Höga sårb.\" supplier as Leverantör",
            colors={"EDR": YES_NO, "Kritikalitet": RISK}, count=10)
    return d


def build_incident():
    d = Dash("nis2_incident", "Incidenthantering (incidentansvarig) – INC-0412",
             "Ransomware på Socialförvaltningen: attackkedja, åtgärder, berörda system, indikatorer och NIS2-klockor.",
             time_input=False, height=3075, label="Incidenthantering")
    d.md(20, 10, 1400, 60,
         "## INC-0412 – Ransomware, Socialförvaltningen (SRV-FIL01/02)\n"
         "Allvarlighet: **Kritisk** · Klassning: **Betydande incident (NIS2 art. 23)** · Upptäckt av: Splunk-larm", color=TEXT2)
    kpi_row(d, 90, [
        dict(title="Upptäckt (T0)",
             query=f"| inputlookup nis2_demo_state | eval v=strftime(tonumber(t0), \"%d/%m %H:%M\") | fields v", color=BLUE),
        dict(title="Dröjtid före upptäckt", unit="h", color=RED,
             query=f"{Q_CASE_CREATED} | head 1 | eval v=round(dwell_min/60) | fields v", under="från nätfiske till larm"),
        dict(title="Tid till isolering", unit="min", color=GREEN,
             query=f"{E} sourcetype=nis2:case case_id=INC-0412 | eval t0={T0} | where phase=\"Begränsning\" "
                   "| stats min(_time) as f first(t0) as t0 | eval v=round((f-t0)/60) | fields v", under="efter larmet"),
        dict(title="Exfiltrerad data", query=Q_EXFIL, unit="GB", color=RED),
        dict(title="Krypterade filer", color=RED,
             query=f"{E} sourcetype=nis2:sysmon EventCode=11 action=renamed | stats sum(file_count) as v | fields v"),
        dict(title="Berörda system", color=AMBER,
             query=f"{E} `nis2_ioc_filter` | eval system=coalesce(src, dest) | search system=\"SRV-*\" OR system=\"PC-*\" OR system=\"FW-*\" "
                   "| stats dc(system) as v", under="servrar och klienter"),
    ])
    d.md(20, 255, 1400, 30, "#### Rapporteringsklockor enligt NIS2 art. 23 (räknas från T0)", color=TEXT2)
    clocks = [("Tidig varning (24 h)", "tidig_varning"), ("Incidentanmälan (72 h)", "incidentanmalan"),
              ("Slutrapport (1 månad)", "slutrapport"), ("Personuppgiftsincident IMY (72 h)", "imy")]
    w = (1400 - 3 * 20) // 4
    d.card(10, 285, 1420, 120)
    for i, (title, rtype) in enumerate(clocks):
        d.single(20 + i * (w + 20), 295, w, 100, title,
                 f"{Q_REPORT} | where report_type=\"{rtype}\" | fields Visning",
                 matches=[{"match": "Skickad i tid", "value": GREEN}, {"match": "Klar", "value": GREEN},
                          {"match": "Försenad", "value": RED}, {"match": "Skickad för sent", "value": ORANGE}],
                 color=AMBER, font=34)
    d.table(20, 425, 1400, 480, "Attackkedja enligt MITRE ATT&CK",
            "| inputlookup nis2_mitre_chain "
            f"| eval t0={T0}, off=tonumber(off), _time=t0+off, Tid=strftime(_time, \"%d/%m %H:%M\"), Relativt=`nis2_rel(off)` "
            "| sort 0 _time | table Tid Relativt phase tactic technique_id technique description data_source "
            "| rename phase as Fas tactic as Taktik technique_id as ID technique as Teknik description as Beskrivning data_source as Datakälla",
            count=11, widths={"Tid": 100, "Relativt": 85, "Fas": 150, "Taktik": 140, "ID": 90, "Teknik": 230,
                              "Beskrivning": 430, "Datakälla": 175})
    d.chart("splunk.column", 20, 925, 840, 340, "Angriparens aktivitet per datakälla (IOC-träffar per timme)",
            f"{E} `nis2_ioc_filter` earliest=-3d@d | `nis2_friendly_source` | timechart span=1h count by Datakälla",
            options={"stackMode": "stacked", "legendDisplay": "top"})
    d.chart("splunk.area", 880, 925, 540, 340, "Utgående data från SRV-FIL01 (GB per timme)",
            f"{E} sourcetype=nis2:fortigate type=traffic src=SRV-FIL01 earliest=-3d@d "
            "| eval GB=bytes_out/1024/1024/1024 | eval Mål=if(dest_ip=\"198.51.100.77\",\"198.51.100.77 (exfiltrering)\",\"Övrig trafik\") "
            "| timechart span=1h sum(GB) by Mål",
            options={"seriesColorsByField": {"198.51.100.77 (exfiltrering)": RED, "Övrig trafik": BLUE},
                     "legendDisplay": "top", "stackMode": "stacked"})
    d.table(20, 1285, 1400, 790, "Åtgärdslogg (incidentärende)",
            f"{E} sourcetype=nis2:case case_id=INC-0412 | eval t0={T0}, off=_time-t0 | sort 0 _time "
            "| eval Tid=strftime(_time, \"%d/%m %H:%M\"), Relativt=`nis2_rel(off)` "
            "| table Tid Relativt phase action actor actor_role status "
            "| rename phase as Fas action as Åtgärd actor as Utförd_av actor_role as Roll status as Status",
            count=15, widths={"Tid": 100, "Relativt": 85, "Fas": 130, "Åtgärd": 585, "Utförd_av": 150, "Roll": 180,
                              "Status": 170})
    d.table(20, 2095, 680, 460, "Berörda system",
            f"{E} `nis2_ioc_filter` | eval system=coalesce(src, dest) "
            "| search system=\"SRV-*\" OR system=\"PC-*\" OR system=\"FW-*\" "
            "| stats count as Händelser min(_time) as f max(_time) as l by system "
            "| lookup nis2_assets asset as system OUTPUT role criticality "
            "| eval \"Första\"=strftime(f, \"%d/%m %H:%M\"), Senaste=strftime(l, \"%d/%m %H:%M\") | sort f "
            "| table system role criticality \"Första\" Senaste Händelser "
            "| rename system as System role as Roll criticality as Kritikalitet",
            colors={"Kritikalitet": RISK}, count=10,
            widths={"System": 120, "Roll": 170, "Kritikalitet": 90, "Första": 100, "Senaste": 100, "Händelser": 80})
    d.table(20, 2575, 1400, 480, "Indikatorer (IOC) att dela med CERT-SE", IOC_TABLE, count=12,
            widths={"Typ": 140, "Indikator": 300, "Beskrivning": 800, "MITRE": 160})
    d.table(720, 2095, 700, 460, "Incidentärenden senaste 14 dagarna",
            f"{E} sourcetype=nis2:case | stats earliest(_time) as f latest(_time) as l latest(status) as Status "
            "first(severity) as Allvarlighet first(title) as Titel max(dwell_min) as mttd by case_id "
            "| eval \"MTTD (h)\"=round(mttd/60,1), Skapat=strftime(f, \"%d/%m\") | sort - f "
            "| table case_id Skapat Titel Allvarlighet Status \"MTTD (h)\" | rename case_id as Ärende",
            colors={"Allvarlighet": [{"match": "Kritisk", "value": RED}, {"match": "Medel", "value": AMBER},
                                     {"match": "Låg", "value": BLUE}]}, count=6,
            widths={"Ärende": 95, "Skapat": 65, "Titel": 285, "Allvarlighet": 85, "Status": 110, "MTTD (h)": 70})
    return d


def build_rapport(facts):
    d = Dash("nis2_rapport", "NIS2-incidentrapport – INC-0412",
             "Underlag för tidig varning, incidentanmälan och slutrapport enligt NIS2 art. 23. Exportera till PDF.",
             theme="light", time_input=False, height=3130, label="Incidentrapport")
    d.md(20, 10, 1400, 90,
         "# NIS2-incidentrapport – INC-0412\n"
         "**Storviks kommun** · Väsentlig verksamhetsutövare (offentlig förvaltning) · Klassning: **Betydande incident** · "
         "Rapportör: CISO · *Fiktivt demoscenario – syntetisk data*")
    d.table(20, 110, 680, 460, "1. Grunduppgifter",
            "| makeresults format=csv data=\"ordning,Fält,Värde\n"
            "1,Ärende,INC-0412\n2,Verksamhetsutövare,Storviks kommun\n3,Typ av incident,Ransomware med exfiltrering av data\n"
            "4,Upptäckt,-\n5,Initial åtkomst,-\n6,Misstänkt avsiktlig och olaglig handling,Ja\n"
            "7,Gränsöverskridande påverkan,Inga kända\n8,Berörda tjänster,Verksamhetssystem socialtjänst; filtjänster; e-tjänster (störda)\n"
            "9,Personuppgifter berörda,Ja (anmäld/anmäls till IMY)\n10,Aktuell status,-\" "
            f"| eval t0={T0} "
            f"| join type=left ordning [{Q_CASE_CREATED} | head 1 | eval ordning=5, ia=_time-dwell_min*60 | fields ordning ia] "
            f"| join type=left ordning [{E} sourcetype=nis2:case case_id=INC-0412 | head 1 | eval ordning=10 | fields ordning status] "
            "| eval Värde=case(ordning=4, strftime(t0, \"%Y-%m-%d %H:%M\"), ordning=5, strftime(ia, \"%Y-%m-%d %H:%M\"), "
            "ordning=10, status, true(), Värde) | sort ordning | table Fält Värde", count=10,
            widths={"Fält": 260, "Värde": 380})
    d.md(720, 110, 700, 460,
         "### 2. Sammanfattning\n"
         "Kl. 02:14 natten till i går larmade Splunk om massomdöpning av filer på Socialförvaltningens filservrar. Angreppet började "
         f"**{facts['dwell_h']} timmar tidigare** med ett riktat nätfiske mot {facts['recipients']} medarbetare. En medarbetare "
         "lämnade ut sina inloggningsuppgifter och godkände en MFA-förfrågan efter upprepade push-notiser.\n\n"
         "Angriparen loggade in via SSL-VPN, som saknade MFA. Hen kartlade domänen, knäckte lösenordet till ett tjänstekonto "
         "(Kerberoasting) och rörde sig till sex servrar. Därefter stoppades backuptjänsten och skuggkopior raderades. "
         f"**{facts['exfil_gb']} GB** kopierades ut och cirka **{facts['files']} filer** krypterades.\n\n"
         "Filservrarna isolerades **25 minuter** efter larmet. Kontona spärrades och angriparens adresser blockerades. "
         "Återställning sker från immutabel backupkopia. Tidig varning skickades till CERT-SE inom 24 timmar.")
    kpi_row(d, 600, [
        dict(title="Dröjtid före upptäckt", unit="h", color=L_RED,
             query=f"{Q_CASE_CREATED} | head 1 | eval v=round(dwell_min/60) | fields v"),
        dict(title="Tid till isolering", unit="min", color=L_GREEN,
             query=f"{E} sourcetype=nis2:case case_id=INC-0412 | eval t0={T0} | where phase=\"Begränsning\" "
                   "| stats min(_time) as f first(t0) as t0 | eval v=round((f-t0)/60) | fields v"),
        dict(title="Exfiltrerad data", query=Q_EXFIL, unit="GB", color=L_RED),
        dict(title="Krypterade filer", color=L_RED,
             query=f"{E} sourcetype=nis2:sysmon EventCode=11 action=renamed | stats sum(file_count) as v | fields v"),
        dict(title="Nedtid socialtjänstens system", unit="h", color=L_AMBER,
             query=f"{E} sourcetype=nis2:service service=\"Verksamhetssystem socialtjänst\" status=down "
                   "| stats count as c | eval v=round(c*0.25,1) | fields v", under="RTO 8 h"),
    ], h=110)
    d.table(20, 750, 1400, 340, "3. Rapportering enligt NIS2 art. 23 och GDPR art. 33",
            Q_REPORT + " | table report_name mottagare Tidsfrist Läge Kvar Senast_uppdaterad innehall "
                       "| rename report_name as Rapport mottagare as Mottagare Senast_uppdaterad as \"Senast uppdaterad\" innehall as Innehåll",
            colors={"Läge": [{"match": m["match"], "value": {GREEN: L_GREEN, AMBER: L_AMBER, RED: L_RED, BLUE: L_BLUE, ORANGE: "#C05C00"}[m["value"]]}
                             for m in REPORT_STATUS_COLORS]},
            widths={"Rapport": 220, "Mottagare": 120, "Tidsfrist": 130, "Läge": 120, "Kvar": 80, "Senast uppdaterad": 140,
                    "Innehåll": 590})
    d.table(20, 1110, 1400, 820, "4. Tidslinje",
            TIMELINE + "| table Tid Relativt Typ Fas Händelse Källa", count=25,
            widths={"Tid": 110, "Relativt": 90, "Typ": 90, "Fas": 170, "Händelse": 700, "Källa": 240},
            colors={"Typ": [{"match": "Angrepp", "value": L_RED}, {"match": "Respons", "value": L_GREEN}]})
    d.table(20, 1950, 1400, 220, "5. Påverkan på kommunens tjänster",
            f"{E} sourcetype=nis2:service | stats count(eval(status=\"down\")) as down count(eval(status=\"degraded\")) as deg "
            "latest(status) as s by service essential_service rto_hours "
            "| where down>0 OR deg>0 | eval \"Nedtid (h)\"=round(down*0.25,1), \"Störning (h)\"=round(deg*0.25,1), "
            "Status=case(s=\"up\",\"I drift\", s=\"degraded\",\"Störd\", true(),\"Ur drift\"), "
            "\"Inom RTO\"=if(down*0.25<=rto_hours,\"Ja\",\"Nej\"), Samhällsviktig=if(essential_service=\"ja\",\"Ja\",\"Nej\") "
            "| table service Samhällsviktig \"Nedtid (h)\" \"Störning (h)\" rto_hours \"Inom RTO\" Status "
            "| rename service as Tjänst rto_hours as \"RTO (h)\"",
            colors={"Inom RTO": [{"match": "Ja", "value": L_GREEN}, {"match": "Nej", "value": L_RED}]})
    d.table(20, 2190, 1400, 420, "6. Grundorsak och brister kopplade till NIS2 art. 21",
            "| inputlookup nis2_art21_controls where incident_gap=\"ja\" "
            "| table control_id control assessment planned_action owner due "
            "| rename control_id as Artikel control as Åtgärd assessment as \"Brist i incidenten\" "
            "planned_action as \"Planerad åtgärd\" owner as Ansvarig due as Klart", count=8,
            widths={"Artikel": 70, "Åtgärd": 200, "Brist i incidenten": 480, "Planerad åtgärd": 420, "Ansvarig": 140,
                    "Klart": 90})
    d.table(20, 2630, 680, 480, "7. Indikatorer (IOC)", IOC_TABLE + " | fields - MITRE", count=12,
            widths={"Typ": 110, "Indikator": 200, "Beskrivning": 330})
    d.md(720, 2630, 700, 480,
         "### 8. Lärdomar\n"
         "- **Detektion fungerade, triage gjorde det inte.** Ett EDR-larm om LSASS-åtkomst 28 h före krypteringen hanterades aldrig.\n"
         "- **MFA på alla externa ingångar.** VPN utan MFA gjorde stulna lösenord direkt användbara.\n"
         "- **Skydda backupen.** Den immutabla kopian räddade återställningen. Backupservern saknade EDR och var opatchad.\n"
         "- **Patcha internetexponerade system inom 7 dagar.** VPN och backup låg långt utanför SLA.\n"
         "- **Öva rapporteringen.** Tidig varning gick i tid tack vare färdiga mallar och data i Splunk.\n\n"
         "*Rapportmall baserad på NIS2 art. 23. Verifiera innehåll och mottagare mot CERT-SE:s och "
         "tillsynsmyndighetens aktuella anvisningar.*")
    return d


def nav_xml():
    larm = ["NIS2 Larm - Massomdöpning av filer (ransomware)", "NIS2 Larm - MFA-trötthet (push-bombning)",
            "NIS2 Larm - Lyckad inloggning med hög risk från utlandet", "NIS2 Larm - Ny inkorgsregel från extern IP",
            "NIS2 Larm - VPN-inloggning utan MFA från utlandet", "NIS2 Larm - Kerberoasting (RC4-tjänstebiljetter)",
            "NIS2 Larm - Nytt konto i Domain Admins", "NIS2 Larm - Backup stoppad eller skuggkopior raderade",
            "NIS2 Larm - Avvikande utgående datavolym", "NIS2 Larm - Ohanterat EDR-larm äldre än 1 timme"]
    rapporter = ["NIS2 Rapport - Efterlevnad artikel 21", "NIS2 Rapport - Sårbarheter utanför SLA",
                 "NIS2 Rapport - Rapporteringsstatus INC-0412"]
    demo = ["NIS2 Demo - Ladda demodata", "NIS2 Demo - Status för demodata"]

    def saved(names):
        return "\n".join(f'    <saved name="{n}" />' for n in names)

    return ('<nav search_view="search" color="#0B3D91">\n'
            '  <view name="nis2_start" default="true" />\n'
            '  <view name="nis2_ledning" />\n'
            '  <view name="nis2_itdrift" />\n'
            '  <view name="nis2_incident" />\n'
            '  <view name="nis2_rapport" />\n'
            f'  <collection label="Detektioner">\n{saved(larm)}\n  </collection>\n'
            f'  <collection label="Rapporter">\n{saved(rapporter)}\n  </collection>\n'
            f'  <collection label="Demokontroll">\n{saved(demo)}\n  </collection>\n'
            '  <view name="search" />\n'
            '</nav>\n')


def main():
    import generate_data as g
    facts = {"dwell_h": g.DWELL_MIN // 60, "recipients": len(g.recips), "exfil_gb": round(g.EXFIL_GB),
             "files": f"{round(g.renamed, -3):,}".replace(",", " ")}
    os.makedirs(VIEWS, exist_ok=True)
    os.makedirs(NAV, exist_ok=True)
    for d in [build_start(), build_ledning(), build_itdrift(), build_incident(), build_rapport(facts)]:
        with open(os.path.join(VIEWS, f"{d.id}.xml"), "w", encoding="utf-8", newline="\n") as f:
            f.write(d.xml())
        print(f"{d.id}: {len(d.visualizations)} visualizations, {len(d.data_sources)} searches")
    with open(os.path.join(NAV, "default.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(nav_xml())


if __name__ == "__main__":
    main()
