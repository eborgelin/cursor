#!/usr/bin/env python3
"""Build the introduction deck (PPTX) for the NIS2 municipality demo.

Usage: python3 tools/build_presentation.py   (requires python-pptx)
Writes docs/NIS2_demo_introduktion.pptx
"""

import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "NIS2_demo_introduktion.pptx")

NAVY = RGBColor(0x0B, 0x3D, 0x91)
DARK = RGBColor(0x0F, 0x1B, 0x33)
YELLOW = RGBColor(0xFE, 0xCC, 0x00)
INK = RGBColor(0x1F, 0x29, 0x37)
GREY = RGBColor(0x5B, 0x64, 0x72)
LIGHT = RGBColor(0xF2, 0xF4, 0xF7)
LINE = RGBColor(0xD5, 0xDA, 0xE1)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xC6, 0x28, 0x28)
AMBER = RGBColor(0xD9, 0x82, 0x00)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
PALE = RGBColor(0xC9, 0xD3, 0xE6)
FONT = "Arial"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
state = {"n": 0}


def text(slide, x, y, w, h, content, size=16, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         spacing=None, line=None):
    """content: str or list of paragraphs; a paragraph is str or list of (text, {bold,color,size}) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = anchor
    paragraphs = content if isinstance(content, list) else [content]
    for i, para in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing is not None:
            p.space_after = Pt(spacing)
        if line:
            p.line_spacing = line
        runs = para if isinstance(para, list) else [(para, {})]
        for t, fmt in runs:
            r = p.add_run()
            r.text = t
            r.font.name = FONT
            r.font.size = Pt(fmt.get("size", size))
            r.font.bold = fmt.get("bold", bold)
            r.font.color.rgb = fmt.get("color", color)
    return box


def rect(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    s.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    return s


def new_slide(title=None, dark=False, notes=None):
    state["n"] += 1
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = DARK if dark else WHITE
    if title:
        rect(s, 0.6, 0.55, 0.09, 0.62, fill=YELLOW)
        text(s, 0.85, 0.45, 11.8, 0.85, title, size=30, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    if not dark:
        text(s, 0.6, 7.03, 9, 0.3, "Storviks kommun · NIS2-demo · fiktiv kommun och syntetisk data", size=10, color=GREY)
        text(s, 12.0, 7.03, 0.75, 0.3, str(state["n"]), size=10, color=GREY, align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def card(slide, x, y, w, h, head, body, accent=NAVY, head_size=17, body_size=14):
    rect(slide, x, y, w, h, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.04)
    rect(slide, x, y + 0.12, 0.07, h - 0.24, fill=accent)
    text(slide, x + 0.25, y + 0.15, w - 0.45, 0.5, head, size=head_size, bold=True, color=accent)
    text(slide, x + 0.25, y + 0.72, w - 0.45, h - 0.85, body, size=body_size, color=INK, spacing=5)


def stat(slide, x, y, w, h, value, label, color=NAVY, sub=None):
    rect(slide, x, y, w, h, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.05)
    text(slide, x, y + 0.2, w, 0.95, value, size=44 if len(value) <= 6 else 32, bold=True, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, x + 0.15, y + 1.2, w - 0.3, 0.45, label, size=14, bold=True, color=INK, align=PP_ALIGN.CENTER)
    if sub:
        text(slide, x + 0.15, y + 1.62, w - 0.3, 0.6, sub, size=12, color=GREY, align=PP_ALIGN.CENTER)


# 1. Title ------------------------------------------------------------------
s = new_slide(dark=True, notes=(
    "Välkomna. Det här är en demo av hur Splunk hjälper en kommun att möta NIS2. Vi använder en fiktiv kommun, Storviks kommun, "
    "och en syntetisk men realistisk ransomware-incident. Allt vi visar kommer ur samma data."))
rect(s, 0.9, 2.2, 0.12, 1.55, fill=YELLOW)
text(s, 1.25, 2.05, 11, 1.0, "NIS2 i praktiken", size=54, bold=True, color=WHITE)
text(s, 1.25, 3.05, 11, 0.8, "Från larm till rapport: en incident i Storviks kommun", size=28, color=PALE)
text(s, 1.25, 4.5, 11, 0.5, "Splunk-demo för CISO, IT-chef och incidentansvarig", size=18, color=YELLOW, bold=True)
text(s, 1.25, 6.6, 11, 0.4, "Fiktiv kommun och syntetisk data. Alla namn, domäner och IP-adresser är påhittade.", size=12, color=PALE)

# 2. Agenda -----------------------------------------------------------------
s = new_slide("Upplägget i dag", notes=(
    "Först tio minuter om kraven och berättelsen, sedan själva demon i ungefär trettio minuter. "
    "Poängen är att ni ska känna igen er i scenariot innan vi visar tekniken."))
card(s, 0.6, 1.6, 3.9, 4.7, "Före demon", [
    "1. NIS2 på två minuter",
    "2. Rapporteringsklockan",
    "3. Storviks kommun och rollerna",
    "4. Scenariot: attacken och responsen",
    "5. Vad incidenten säger om art. 21"], body_size=17)
card(s, 4.7, 1.6, 3.9, 4.7, "Demon (cirka 30 min)", [
    "Start: berättelsen på en sida",
    "Ledning: CISO",
    "IT-drift: IT-chef",
    "Incidenthantering: incidentansvarig",
    "Incidentrapport: underlag till CERT-SE"], accent=GREEN, body_size=17)
card(s, 8.8, 1.6, 3.9, 4.7, "Det ni tar med er", [
    "Hur ledning, IT och SOC får svar ur samma data",
    "Hur 24- och 72-timmarsfristerna kan mötas",
    "Hur kommunens läge enligt art. 21 syns i siffror"], accent=AMBER, body_size=17)

# 3. NIS2 in two minutes -----------------------------------------------------
s = new_slide("NIS2 på två minuter", notes=(
    "NIS2 ställer krav på tre nivåer: styrning, åtgärder och rapportering. Kommuner ingår som offentlig förvaltning. "
    "Den som missar fristerna riskerar tillsyn och sanktioner. Verifiera detaljerna mot aktuell lagstiftning och anvisningar från tillsynsmyndigheten."))
card(s, 0.6, 1.6, 3.9, 4.6, "Art. 20: Styrning", [
    "Ledningen godkänner och följer upp åtgärderna.",
    "Ledningen ansvarar och måste själv utbildas.",
    [("Fråga: ", {"bold": True}), ("Kan vi visa ledningen läget i siffror?", {})]], body_size=17)
card(s, 4.7, 1.6, 3.9, 4.6, "Art. 21: Åtgärder", [
    "Tio områden, a till j:",
    "riskanalys, incidenthantering, kontinuitet och backup, leveranskedja, sårbarhetshantering, uppföljning, "
    "cyberhygien och utbildning, kryptering, åtkomstkontroll, MFA."], accent=GREEN, body_size=16)
card(s, 8.8, 1.6, 3.9, 4.6, "Art. 23: Rapportering", [
    [("24 timmar: ", {"bold": True}), ("tidig varning", {})],
    [("72 timmar: ", {"bold": True}), ("incidentanmälan", {})],
    [("1 månad: ", {"bold": True}), ("slutrapport", {})],
    "Gäller betydande incidenter. Mottagare är CERT-SE och tillsynsmyndigheten."], accent=RED, body_size=17)
text(s, 0.6, 6.4, 12.1, 0.5,
     "Kommuner omfattas som offentlig förvaltning. Kontrollera detaljer mot aktuell lagstiftning och myndigheternas anvisningar.",
     size=12, color=GREY)

# 4. Reporting clock ---------------------------------------------------------
s = new_slide("Rapporteringsklockan startar när vi upptäcker incidenten", notes=(
    "Klockan startar vid kännedom om en betydande incident, inte vid själva intrånget. Här har vi tre frister enligt NIS2 "
    "och en parallell frist enligt GDPR om personuppgifter berörs. I vår incident gäller båda."))
rect(s, 1.6, 3.35, 10.2, 0.08, fill=NAVY)
marks = [(1.7, "T0", "Upptäckt", NAVY), (5.0, "24 h", "Tidig varning", GREEN), (8.4, "72 h", "Incidentanmälan", AMBER),
         (11.7, "1 månad", "Slutrapport", RED)]
for x, big, small, col in marks:
    dot = rect(s, x - 0.22, 3.17, 0.44, 0.44, fill=col, shape=MSO_SHAPE.OVAL)
    text(s, x - 1.1, 2.1, 2.2, 0.7, big, size=30, bold=True, color=col, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x - 1.1, 2.75, 2.2, 0.4, small, size=15, bold=True, color=INK, align=PP_ALIGN.CENTER)
details = [(1.7, "Splunk larmar. Ledningen bedömer om incidenten är betydande."),
           (5.0, "Misstänkt orsak, om den kan vara olaglig eller avsiktlig, och om den påverkar andra länder."),
           (8.4, "Uppdaterad bedömning av allvarlighet, påverkan och indikatorer (IOC)."),
           (11.7, "Grundorsak, åtgärder och gränsöverskridande påverkan.")]
for x, d in details:
    text(s, x - 1.25, 3.85, 2.5, 1.3, d, size=13, color=GREY, align=PP_ALIGN.CENTER)
rect(s, 0.6, 5.35, 12.1, 1.35, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
text(s, 0.9, 5.45, 11.5, 1.2, [
    [("Parallellt, GDPR art. 33: ", {"bold": True, "color": NAVY}),
     ("om personuppgifter berörs ska personuppgiftsincidenten anmälas till IMY inom 72 timmar.", {})],
    [("I vår incident gäller båda. ", {"bold": True}), ("Därför följer demon fyra klockor, inte tre.", {})]],
     size=16, spacing=6, anchor=MSO_ANCHOR.MIDDLE)

# 5. Storvik -----------------------------------------------------------------
s = new_slide("Storviks kommun (fiktiv)", notes=(
    "Storvik är en typisk mellanstor kommun, byggd för demon. Fyra av nio tjänster är samhällsviktiga och har korta återställningskrav. "
    "Socialförvaltningen är den som drabbas, och den har också lägst utbildningsgrad."))
stat(s, 0.6, 1.55, 2.9, 2.15, "436", "medarbetare", sub="i åtta förvaltningar")
stat(s, 3.7, 1.55, 2.9, 2.15, "256", "enheter", sub="237 klienter, 15 servrar, 2 OT-system, 2 nätverk")
stat(s, 6.8, 1.55, 2.9, 2.15, "14", "leverantörer", sub="9 med hög kritikalitet")
stat(s, 9.9, 1.55, 2.8, 2.15, "4 av 9", "samhällsviktiga tjänster", color=RED, sub="med krav på snabb återställning")
card(s, 0.6, 3.95, 6.0, 2.85, "Samhällsviktiga tjänster (RTO)", [
    "Trygghetslarm i vård och omsorg: 1 h",
    "Dricksvatten, driftövervakning: 2 h",
    "E-tjänsteportalen: 4 h",
    "Verksamhetssystem socialtjänst: 8 h"], accent=RED, body_size=15)
card(s, 6.8, 3.95, 5.9, 2.85, "Utgångsläget före incidenten", [
    "Splunk samlar loggar från tolv källor.",
    "NIS2-mognad: 62 % av målnivån.",
    "MFA-registrering: 82 %. Utbildning: 71 %.",
    "Kritiska sårbarheter öppna längre än SLA i VPN och backup."], accent=AMBER, body_size=15)

# 6. Roles ------------------------------------------------------------------
s = new_slide("Tre roller, tre frågor, samma data", notes=(
    "Det här är poängen med plattformen: samma händelsedata ger olika vyer. Ledningen vill ha läget och riskerna, "
    "IT vill veta var den tekniska skulden finns, och incidentansvarig behöver ordning på kedjan, åtgärderna och rapporteringen."))
roles = [("CISO", "Ledning (CISO)", NAVY, [
    "Är det här en betydande incident?",
    "Klarar vi fristerna?",
    "Hur ligger vi till mot art. 21, och var är risken?"]),
    ("IT-chef", "IT-drift och cyberhygien", GREEN, [
        "Var finns den tekniska skulden?",
        "Hur står sig backup, MFA och EDR?",
        "Klarade tjänsterna sina återställningsmål?"]),
    ("Incidentansvarig", "Incidenthantering", RED, [
        "Vad hände, i vilken ordning?",
        "Vilka system är berörda?",
        "Vad har vi gjort, och vad ska rapporteras?"])]
for i, (role, view, col, qs) in enumerate(roles):
    x = 0.6 + i * 4.1
    rect(s, x, 1.6, 3.9, 0.9, fill=col, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
    text(s, x + 0.2, 1.62, 3.5, 0.5, role, size=22, bold=True, color=WHITE)
    text(s, x + 0.2, 2.07, 3.5, 0.4, "Vy: " + view, size=13, color=WHITE)
    rect(s, x, 2.6, 3.9, 3.4, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.04)
    text(s, x + 0.25, 2.85, 3.4, 3.0, qs, size=18, spacing=16)
text(s, 0.6, 6.25, 12.1, 0.5,
     "Dessutom en vy för incidentrapporten som underlag till CERT-SE och kommunledningen.", size=14, color=GREY)

# 7. The night ---------------------------------------------------------------
s = new_slide("Scenariot: natten till i går, kl. 02:14", notes=(
    "Så här ser det ut för jouren: ett larm om massomdöpning av filer. Det vi inte vet ännu är att angriparen varit inne i 42 timmar. "
    "Det är dröjtiden, och den är det som gör incidenten allvarlig."))
rect(s, 0.6, 1.6, 7.0, 5.0, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.03)
text(s, 0.9, 1.8, 6.4, 4.7, [
    [("Splunk-larm: ", {"bold": True, "color": RED}), ("massomdöpning av filer på SRV-FIL01 och SRV-FIL02, Socialförvaltningens filservrar.", {})],
    "Ransomware (storlock.exe) krypterar cirka 180 000 filer. Säkerhetsloggen rensas.",
    "Socialtjänstens verksamhetssystem och filtjänsterna går ner.",
    [("Det jouren inte vet än: ", {"bold": True}), ("angriparen har varit inne i 42 timmar, kopierat ut 48 GB data och sabbat backupen.", {})],
    [("Personuppgifter från socialtjänsten kan vara röjda.", {"bold": True, "color": RED})]],
     size=17, spacing=14)
stat(s, 7.9, 1.6, 2.35, 2.35, "42 h", "dröjtid", color=RED, sub="från nätfiske till larm")
stat(s, 10.4, 1.6, 2.3, 2.35, "48 GB", "exfiltrerat", color=RED, sub="till extern molnlagring")
stat(s, 7.9, 4.2, 2.35, 2.4, "~180 000", "krypterade filer", color=RED, sub="på två filservrar")
stat(s, 10.4, 4.2, 2.3, 2.4, "8", "berörda system", color=AMBER, sub="servrar och klienter")

# 8. Attack chain ------------------------------------------------------------
steps = [
    ("T−42 h", "Nätfiske", "Falskt lönebesked till 37 på Socialförvaltningen. En person anger sina uppgifter."),
    ("T−41,6 h", "MFA-trötthet", "14 push-förfrågningar på 18 minuter. Den sista godkänns."),
    ("T−41,2 h", "Inkorgsregel", "Döljer svar om lön och lösenord. 40 e-postobjekt läses."),
    ("T−40,7 h", "VPN utan MFA", "Inloggning via SSL-VPN. FortiOS är opatchad (CVE-2024-21762)."),
    ("T−40,1 h", "Spaning", "AdFind och nltest kartlägger domänen och administratörskonton."),
    ("T−39,4 h", "Kerberoasting", "Lösenordet till svc_backup knäcks offline."),
    ("T−30 h", "Lateral rörelse", "svc_backup loggar in på sex servrar. adm-support2 skapas och blir Domain Admin."),
    ("T−28 h", "LSASS-dump", "EDR larmar (medel), men larmet hanteras aldrig."),
    ("T−9 h", "Backup sabotage", "Backuptjänsten stoppas, skuggkopior raderas. Servern saknar EDR."),
    ("T−6 h", "Exfiltrering", "rclone kopierar 48 GB till extern molnlagring på fem timmar."),
    ("T−20 min", "Kryptering", "storlock.exe krypterar filservrarna. Säkerhetsloggen rensas."),
]
s = new_slide("Attacken: elva steg under 42 timmar", notes=(
    "Gå igenom kedjan i stora drag. Pekpinnarna: MFA-trötthet och VPN utan MFA, ett EDR-larm som aldrig triagerades, "
    "och att backupservern saknade EDR. Det är där kedjan kunde ha brutits. Varje steg finns som en detektion i appen."))
for i, (t, head, body) in enumerate(steps):
    col, row = divmod(i, 6)
    x = 0.6 + col * 6.15
    y = 1.5 + row * 0.9
    last = i == len(steps) - 1
    chip = RED if i >= 7 else NAVY
    rect(s, x, y, 1.15, 0.7, fill=chip, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.15)
    text(s, x, y, 1.15, 0.7, t, size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 1.3, y - 0.03, 4.7, 0.3, head, size=14, bold=True, color=INK)
    text(s, x + 1.3, y + 0.24, 4.75, 0.55, body, size=12, color=GREY)
text(s, 6.75, 6.05, 5.9, 0.7, [[("Blå: ", {"bold": True, "color": NAVY}), ("inträngning och förflyttning.  ", {}),
                               ("Röd: ", {"bold": True, "color": RED}), ("sabotage, stöld och skada.", {})]], size=12, color=GREY)

# 9. Response ----------------------------------------------------------------
resp = [
    ("T0", "Splunk larmar", NAVY, True),
    ("+25 min", "Filservrarna nätverksisoleras via EDR", GREEN, False),
    ("+55 min", "Tre konton spärrade, adresser blockerade, VPN stängt", GREEN, True),
    ("+3 h", "CISO bedömer: betydande incident", AMBER, False),
    ("+19 h", "Tidig varning till CERT-SE", AMBER, True),
    ("+28,5 h", "Socialtjänstens system i drift igen", GREEN, False),
    ("+36 h", "Filtjänsterna återställda", GREEN, True),
    ("+40 h", "Personuppgiftsincident anmäld till IMY", AMBER, False),
]
s = new_slide("Responsen: från larm till återställning", notes=(
    "Responsen gick bra på de flesta punkter: isolering efter 25 minuter, tidig varning inom 24 timmar, återställning från den immutabla kopian. "
    "Det som återstår är incidentanmälan inom 72 timmar och slutrapporten. Båda klockorna syns i demon."))
rect(s, 1.2, 4.0, 10.9, 0.07, fill=NAVY)
for i, (t, label, col, above) in enumerate(resp):
    x = 1.4 + i * 1.5
    rect(s, x - 0.17, 3.83, 0.34, 0.34, fill=col, shape=MSO_SHAPE.OVAL)
    if above:
        text(s, x - 1.45, 1.65, 2.9, 0.4, t, size=18, bold=True, color=col, align=PP_ALIGN.CENTER)
        text(s, x - 1.45, 2.1, 2.9, 1.6, label, size=14, color=INK, align=PP_ALIGN.CENTER)
    else:
        text(s, x - 1.45, 4.4, 2.9, 0.4, t, size=18, bold=True, color=col, align=PP_ALIGN.CENTER)
        text(s, x - 1.45, 4.85, 2.9, 1.6, label, size=14, color=INK, align=PP_ALIGN.CENTER)
text(s, 0.6, 6.4, 12.1, 0.5, [[("Återstår: ", {"bold": True, "color": RED}),
                               ("incidentanmälan inom 72 timmar och slutrapport inom en månad.  ", {}),
                               ("Grön: ", {"bold": True, "color": GREEN}), ("åtgärd.  ", {}),
                               ("Gul: ", {"bold": True, "color": AMBER}), ("bedömning och rapportering.", {})]],
     size=13, color=GREY)

# 10. What it means for art. 21 ---------------------------------------------
s = new_slide("Vad incidenten säger om art. 21", notes=(
    "Det här är bryggan mellan incidenten och efterlevnaden. Samma händelse blir ett kvitto på var åtgärderna fungerar och var de brister. "
    "Det är det ledningen behöver för att prioritera, och det tillsynen frågar efter."))
rows = [
    ("21.2j", "MFA", "SSL-VPN saknade MFA. Push utan nummermatchning.", RED, "Brast"),
    ("21.2e", "Sårbarhetshantering", "Kritiska sårbarheter i VPN och backup öppna 41 till 63 dagar. SLA är 14.", RED, "Brast"),
    ("21.2b", "Incidenthantering", "Splunk-larmet och jouren fungerade. EDR-larmet 28 h före kryptering hanterades inte.", AMBER, "Delvis"),
    ("21.2c", "Kontinuitet och backup", "Den immutabla kopian räddade återställningen. Backupservern saknade EDR.", AMBER, "Delvis"),
    ("21.2g", "Cyberhygien och utbildning", "Utbildade: 71 %, på Socialförvaltningen 58 %.", RED, "Brast"),
    ("21.2d", "Leveranskedjan", "3 av 9 kritiska leverantörer saknar NIS2-klausul om incidentrapportering.", RED, "Brast"),
]
for i, (art, name, what, col, verdict) in enumerate(rows):
    y = 1.5 + i * 0.88
    rect(s, 0.6, y, 12.1, 0.78, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.1)
    text(s, 0.75, y, 0.95, 0.78, art, size=16, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 1.75, y, 3.0, 0.78, name, size=15, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 4.8, y, 6.2, 0.78, what, size=13, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    rect(s, 11.2, y + 0.18, 1.3, 0.42, fill=col, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.4)
    text(s, 11.2, y + 0.18, 1.3, 0.42, verdict, size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# 11. Demo route -------------------------------------------------------------
s = new_slide("Demons väg", notes=(
    "Här går vi över till demon. Starta på Start-vyn och följ rollerna från vänster till höger i menyn. "
    "Rapporteringsklockorna räknas mot den faktiska tiden, så siffrorna kan skilja sig något från bilderna."))
route = [("Start", "3 min", "Läget och händelseförloppet", NAVY),
         ("Ledning", "7 min", "Betydande incident, frister, mognad, risk, leverantörer", GREEN),
         ("IT-drift", "7 min", "Sårbarheter, backup, EDR, MFA, tjänster mot RTO", AMBER),
         ("Incident", "8 min", "Attackkedja, åtgärdslogg, IOC, detektioner", RED),
         ("Rapport", "5 min", "Underlag till CERT-SE, exportera till PDF", NAVY)]
for i, (name, mins, what, col) in enumerate(route):
    x = 0.6 + i * 2.46
    shp = rect(s, x, 2.1, 2.3, 1.2, fill=col, shape=MSO_SHAPE.PENTAGON)
    text(s, x + 0.12, 2.15, 1.85, 0.6, name, size=19, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.12, 2.65, 1.85, 0.5, mins, size=14, color=WHITE)
    text(s, x + 0.05, 3.5, 2.2, 1.6, what, size=14, color=INK)
rect(s, 0.6, 5.2, 12.1, 1.5, fill=LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
text(s, 0.9, 5.3, 11.5, 1.3, [
    [("Håll utkik efter: ", {"bold": True, "color": NAVY}), ("klockorna som tickar, det ohanterade EDR-larmet, och hur varje steg i attacken "
                                                         "finns som en detektion som kan bli ett larm.", {})],
    [("Ställ frågor när som helst. ", {"bold": True}), ("Datan är samma i alla vyer.", {})]], size=15, spacing=8,
     anchor=MSO_ANCHOR.MIDDLE)

# 12. Closing ----------------------------------------------------------------
s = new_slide(dark=True, notes=(
    "Avsluta med de tre budskapen och gå sedan över till demon. Påminn om att allt är fiktivt och att juridiska detaljer ska verifieras."))
rect(s, 0.9, 0.95, 0.12, 0.8, fill=YELLOW)
text(s, 1.25, 0.9, 11, 0.9, "Tre saker att ha i huvudet", size=40, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
msgs = [("1", "Upptäck", "Incidenten pågick i 42 timmar innan någon visste. Data som kommunen redan har kunde ha visat den tidigare."),
        ("2", "Bedöm och rapportera", "Klockorna på 24 och 72 timmar går från upptäckten. Förberedd data och färdiga mallar avgör om vi hinner."),
        ("3", "Visa att åtgärderna fungerar", "Art. 21 och art. 20 kräver bevis. Samma plattform ger ledningen siffrorna.")]
for i, (n, head, body) in enumerate(msgs):
    y = 2.3 + i * 1.35
    rect(s, 1.25, y, 0.85, 0.85, fill=YELLOW, shape=MSO_SHAPE.OVAL)
    text(s, 1.25, y, 0.85, 0.85, n, size=28, bold=True, color=DARK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.45, y - 0.05, 10, 0.5, head, size=24, bold=True, color=WHITE)
    text(s, 2.45, y + 0.45, 10, 0.8, body, size=16, color=PALE)
text(s, 1.25, 6.55, 11.5, 0.6,
     "Fiktiv kommun och syntetisk data. Verifiera lagreferenser och mottagare (CERT-SE, tillsynsmyndighet, IMY) mot aktuella anvisningar.",
     size=11, color=PALE)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print(os.path.abspath(OUT), len(prs.slides), "slides")
