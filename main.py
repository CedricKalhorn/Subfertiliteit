# fertidecision_app.py
# Streamlit proof-of-concept: FertiDecision (mannelijke subfertiliteit beslisondersteuning)
# Run: streamlit run fertidecision_app.py

from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

import streamlit as st


# -----------------------------
# Helpers / Models
# -----------------------------
@dataclass
class InputData:
    # Vrouw
    female_age: int
    cycle_regular: bool
    ovulation_confirmed: bool

    # Man
    male_age: int
    orchidopexy_history: bool
    semen_volume_ml: float
    sperm_concentration_million_ml: float  # million/ml
    motility_ab_percent: float             # % A+B motility
    fsh_u_l: float
    lh_u_l: float
    testosterone_nmol_l: float
    testis_volume_left_ml: float
    testis_volume_right_ml: float


@dataclass
class Recommendation:
    primary_pathway: str
    urgency: str
    rationale: List[str]
    red_flags: List[str]
    suggested_next_steps: List[str]
    estimated_success_bands: Dict[str, str]  # e.g., {"IUI": "Low", "IVF": "Moderate", ...}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def severity_score_male_factor(d: InputData) -> Tuple[float, Dict[str, float], List[str]]:
    """
    Simple KT-friendly scoring model (rule-based + weighted).
    Not a clinical guideline—just a transparent demo for the case.
    Returns:
      total_score in [0, 100]
      components dict
      notes list (for explanation)
    """
    notes = []
    comp = {}

    # Semen concentration severity
    # Typical ranges:
    #   > 15 million/ml: normal-ish
    #   5-15: mild/moderate
    #   1-5: severe
    #   <1: very severe
    c = d.sperm_concentration_million_ml
    if c >= 15:
        conc_score = 0
        notes.append("Concentratie is ≥ 15 mln/ml: geen duidelijke concentratie-beperking.")
    elif 5 <= c < 15:
        conc_score = 15
        notes.append("Concentratie 5–15 mln/ml: milde tot matige oligozoöspermie.")
    elif 1 <= c < 5:
        conc_score = 30
        notes.append("Concentratie 1–5 mln/ml: ernstige oligozoöspermie.")
    else:
        conc_score = 40
        notes.append("Concentratie < 1 mln/ml: zeer ernstige oligozoöspermie.")

    comp["concentratie"] = conc_score

    # Motility severity (A+B)
    m = d.motility_ab_percent
    if m >= 32:
        mot_score = 0
        notes.append("Motiliteit (A+B) ≥ 32%: geen duidelijke motiliteitsbeperking.")
    elif 20 <= m < 32:
        mot_score = 10
        notes.append("Motiliteit 20–32%: milde asthenozoöspermie.")
    elif 10 <= m < 20:
        mot_score = 20
        notes.append("Motiliteit 10–20%: matige asthenozoöspermie.")
    else:
        mot_score = 30
        notes.append("Motiliteit < 10%: ernstige asthenozoöspermie.")

    comp["motiliteit"] = mot_score

    # Volume: low volume can suggest collection issues/ejaculatory dysfunction/partial obstruction (demo-flag)
    v = d.semen_volume_ml
    if v < 1.5:
        vol_score = 10
        notes.append("Volume < 1.5 ml: kan passen bij suboptimale sample/ejaculatieprobleem (demo-flag).")
    else:
        vol_score = 0
        notes.append("Volume ≥ 1.5 ml: volume is niet duidelijk afwijkend.")

    comp["volume"] = vol_score

    # Endocrine / testicular function markers: high FSH + low-ish testosterone + small testes
    fsh = d.fsh_u_l
    t = d.testosterone_nmol_l
    testis_mean = (d.testis_volume_left_ml + d.testis_volume_right_ml) / 2.0

    # FSH
    if fsh <= 12.5:
        fsh_score = 0
        notes.append("FSH binnen referentie: geen sterke aanwijzing voor primair testiculair falen.")
    elif 12.5 < fsh <= 18:
        fsh_score = 15
        notes.append("FSH licht–matig verhoogd: aanwijzing voor verminderde spermatogenese.")
    else:
        fsh_score = 25
        notes.append("FSH sterk verhoogd: sterke aanwijzing voor primair testiculair falen / NOA-risico.")

    comp["FSH"] = fsh_score

    # Testosterone
    if t >= 8.0:
        t_score = 0
        notes.append("Testosteron ≥ 8.0 nmol/L: binnen/laag-normaal.")
    else:
        t_score = 10
        notes.append("Testosteron < 8.0 nmol/L: kan passen bij testiculaire dysfunctie (demo-flag).")

    comp["testosteron"] = t_score

    # Testis volume
    if testis_mean >= 15:
        tv_score = 0
        notes.append("Gemiddeld testisvolume ≥ 15 ml: niet duidelijk klein.")
    elif 12 <= testis_mean < 15:
        tv_score = 10
        notes.append("Gemiddeld testisvolume 12–15 ml: licht klein.")
    else:
        tv_score = 20
        notes.append("Gemiddeld testisvolume < 12 ml: klein; ondersteunt testiculaire factor.")

    comp["testisvolume"] = tv_score

    # History orchidopexy adds risk (demo)
    orch_score = 10 if d.orchidopexy_history else 0
    if d.orchidopexy_history:
        notes.append("Orchidopexie in voorgeschiedenis: verhoogt kans op verminderde fertiliteit (risicofactor).")
    comp["orchidopexie"] = orch_score

    # Aggregate
    total = conc_score + mot_score + vol_score + fsh_score + t_score + tv_score + orch_score
    total = clamp(total, 0, 100)

    return total, comp, notes


def make_recommendation(d: InputData) -> Recommendation:
    total, comp, notes = severity_score_male_factor(d)

    red_flags = []
    rationale = []

    # Core logic (transparent rules)
    # - If ovulation + regular cycle: female factor less likely, focus male.
    if d.cycle_regular and d.ovulation_confirmed:
        rationale.append("Ovulatie en cyclus lijken intact → focus op mannelijke factor.")
    else:
        rationale.append("Ovulatie/cyclus niet overtuigend → parallel vrouwelijke evaluatie meenemen.")

    rationale.extend(notes)

    # Red flags / considerations (non-exhaustive)
    if d.sperm_concentration_million_ml < 5:
        red_flags.append("Ernstig lage concentratie → IUI heeft doorgaans lage kans (demo).")
    if d.motility_ab_percent < 10:
        red_flags.append("Ernstig lage motiliteit → functionele beperking (demo).")
    if d.fsh_u_l > 12.5 and ((d.testis_volume_left_ml + d.testis_volume_right_ml) / 2) < 12:
        red_flags.append("FSH verhoogd + kleine testes → past bij primair testiculair falen / NOA-risico (demo).")
    if d.testosterone_nmol_l < 8.0:
        red_flags.append("Testosteron onder referentie → endocriene evaluatie/andrologie overwegen (demo).")

    # Decide pathway
    # Very rough mapping for a PoC:
    if total >= 70:
        primary = "ICSI (± chirurgische zaadwinning zoals TESE) + andrologische evaluatie"
        urgency = "Hoog (gericht doorpakken; geringe kans met expectatief/IUI)"
        bands = {"Expectatief": "Zeer laag", "IUI": "Zeer laag", "IVF": "Laag", "ICSI": "Meest kansrijk"}
        next_steps = [
            "Verwijs/overleg met fertiliteitsarts + andrologisch team.",
            "Overweeg genetische analyse afhankelijk van lokaal beleid (bij ernstige oligozoöspermie).",
            "Bespreek ICSI-traject en mogelijke TESE bij onvoldoende bruikbare zaadcellen in ejaculaat.",
            "Counseling: verwachtingen, slagingskans per cyclus, belasting en alternatieven."
        ]
    elif 45 <= total < 70:
        primary = "IVF/ICSI afhankelijk van totaalbeeld (neigt naar ICSI bij lage motiliteit/concentratie)"
        urgency = "Middel"
        bands = {"Expectatief": "Laag", "IUI": "Laag", "IVF": "Matig", "ICSI": "Matig–hoog"}
        next_steps = [
            "Herhaal semenanalyse (variatie is groot) en optimaliseer omstandigheden (abstinentie, koorts, etc.).",
            "Bespreek IVF vs ICSI op basis van labcapaciteit/indicaties.",
            "Overweeg aanvullende functionele testen in onderzoekssetting (DNA-fragmentatie) als relevant."
        ]
    elif 25 <= total < 45:
        primary = "IUI of IVF afhankelijk van duur kinderwens/leeftijd en overige factoren"
        urgency = "Laag–middel"
        bands = {"Expectatief": "Matig", "IUI": "Matig", "IVF": "Matig–hoog", "ICSI": "Hoog maar mogelijk niet nodig"}
        next_steps = [
            "Overweeg IUI bij redelijke parameters; monitor tijdslijn.",
            "Herhaal semenanalyse en bespreek leefstijl factoren.",
            "Evalueer ook vrouwelijke factoren (tubapathologie/uterus) volgens lokaal pad."
        ]
    else:
        primary = "Expectatief beleid of IUI (afhankelijk van totale context)"
        urgency = "Laag"
        bands = {"Expectatief": "Matig–hoog", "IUI": "Matig–hoog", "IVF": "Hoog", "ICSI": "Hoog (maar meestal niet nodig)"}
        next_steps = [
            "Optimaliseer timing en geef counseling.",
            "Overweeg basale fertiliteitswork-up als nog niet gedaan.",
        ]

    # Add: female age factor (simple counseling)
    if d.female_age >= 35:
        rationale.append("Vrouwelijke leeftijd ≥ 35 jaar → vaak sneller escaleren in traject (algemeen).")

    return Recommendation(
        primary_pathway=primary,
        urgency=urgency,
        rationale=rationale,
        red_flags=red_flags,
        suggested_next_steps=next_steps,
        estimated_success_bands=bands
    )


def format_case_summary(d: InputData) -> str:
    return (
        f"Vrouw: {d.female_age} jaar | cyclus regulier: {d.cycle_regular} | ovulatie bevestigd: {d.ovulation_confirmed}\n"
        f"Man: {d.male_age} jaar | orchidopexie: {d.orchidopexy_history}\n"
        f"Semen: volume {d.semen_volume_ml:.2f} ml | concentratie {d.sperm_concentration_million_ml:.2f} mln/ml | A+B motiliteit {d.motility_ab_percent:.1f}%\n"
        f"Hormonen: FSH {d.fsh_u_l:.1f} U/L | LH {d.lh_u_l:.1f} U/L | Testosteron {d.testosterone_nmol_l:.1f} nmol/L\n"
        f"Testisvolume: L {d.testis_volume_left_ml:.1f} ml | R {d.testis_volume_right_ml:.1f} ml"
    )


# -----------------------------
# Streamlit UI
# -----------------------------
st.set_page_config(page_title="FertiDecision (PoC)", layout="wide")

st.title("FertiDecision — beslisondersteunende app (Proof of Concept)")
st.caption("Educatieve demo voor case 3 fertiliteit. Geen medisch advies; transparante regelgebaseerde logica.")

with st.expander("🔎 Wat laat deze app zien (KT-waarde)?", expanded=False):
    st.markdown(
        """
- **Data-integratie** (semen + hormonen + voorgeschiedenis)  
- **Transparante beslislogica** (uitlegbaar)  
- **Output in klinische taal** + counseling ondersteuning  
- **Bewust ruimte voor validatie** (in verslag: hoe je dit klinisch zou toetsen)
        """
    )

colL, colR = st.columns([1, 1])

with colL:
    st.subheader("Invoer patiëntgegevens")

    st.markdown("**Vrouw**")
    female_age = st.number_input("Leeftijd vrouw (jaren)", min_value=16, max_value=55, value=27, step=1)
    cycle_regular = st.checkbox("Regelmatige cyclus (± 28–30 dagen)", value=True)
    ovulation_confirmed = st.checkbox("Ovulatie bevestigd (progesteron/ovulatietest/echo)", value=True)

    st.markdown("**Man**")
    male_age = st.number_input("Leeftijd man (jaren)", min_value=16, max_value=70, value=28, step=1)
    orchidopexy_history = st.checkbox("Voorgeschiedenis orchidopexie (niet-ingedaalde testis)", value=True)

    st.markdown("**Semenanalyse**")
    semen_volume_ml = st.number_input("Volume (ml)", min_value=0.1, max_value=10.0, value=1.5, step=0.1)
    sperm_concentration = st.number_input("Concentratie (miljoen/ml)", min_value=0.0, max_value=200.0, value=1.5, step=0.1)
    motility_ab = st.number_input("A+B motiliteit (%)", min_value=0.0, max_value=100.0, value=5.0, step=1.0)

    st.markdown("**Hormonen + testisvolume**")
    fsh = st.number_input("FSH (U/L)", min_value=0.0, max_value=80.0, value=18.0, step=0.5)
    lh = st.number_input("LH (U/L)", min_value=0.0, max_value=80.0, value=9.5, step=0.5)
    testosterone = st.number_input("Testosteron (nmol/L)", min_value=0.0, max_value=50.0, value=7.8, step=0.1)

    testis_L = st.number_input("Testisvolume links (ml)", min_value=0.0, max_value=40.0, value=10.0, step=0.5)
    testis_R = st.number_input("Testisvolume rechts (ml)", min_value=0.0, max_value=40.0, value=12.0, step=0.5)

    run = st.button("Genereer advies", type="primary")

with colR:
    st.subheader("Uitkomst & advies")

    if not run:
        st.info("Vul links de gegevens in en klik op **Genereer advies**.")
    else:
        data = InputData(
            female_age=int(female_age),
            cycle_regular=bool(cycle_regular),
            ovulation_confirmed=bool(ovulation_confirmed),
            male_age=int(male_age),
            orchidopexy_history=bool(orchidopexy_history),
            semen_volume_ml=float(semen_volume_ml),
            sperm_concentration_million_ml=float(sperm_concentration),
            motility_ab_percent=float(motility_ab),
            fsh_u_l=float(fsh),
            lh_u_l=float(lh),
            testosterone_nmol_l=float(testosterone),
            testis_volume_left_ml=float(testis_L),
            testis_volume_right_ml=float(testis_R),
        )

        rec = make_recommendation(data)
        score, comp, _notes = severity_score_male_factor(data)

        # Topline
        st.metric("Mannelijke-factor severity score (demo)", f"{score:.0f}/100")
        st.progress(int(score))

        st.markdown("### Primair advies")
        st.success(rec.primary_pathway)
        st.write(f"**Urgentie:** {rec.urgency}")

        # Bands
        st.markdown("### Kansbanden (kwalitatief, demo)")
        bcols = st.columns(4)
        keys = list(rec.estimated_success_bands.keys())
        for i, k in enumerate(keys[:4]):
            bcols[i].metric(k, rec.estimated_success_bands[k])

        # Explainability
        st.markdown("### Waarom dit advies?")
        with st.expander("Toon uitleg / rationale", expanded=True):
            for r in rec.rationale:
                st.write(f"• {r}")

        if rec.red_flags:
            st.markdown("### Aandachtspunten (flags)")
            for rf in rec.red_flags:
                st.warning(rf)

        st.markdown("### Aanbevolen vervolgstappen")
        for s in rec.suggested_next_steps:
            st.write(f"✅ {s}")

        st.markdown("### Componenten van de score (transparantie)")
        st.bar_chart(comp)

        st.markdown("### Case-samenvatting (kopieerbaar voor verslag/pitch)")
        st.code(format_case_summary(data))

        # Simple export-like text block
        st.markdown("### Counseling tekst (concept)")
        counseling = (
            "Op basis van de ingevoerde gegevens lijkt de subfertiliteit vooral verklaard te worden door een mannelijke factor. "
            "De semenanalyse laat een zeer lage concentratie en motiliteit zien. In dat scenario is de kans op succes met IUI meestal laag, "
            "en is een traject richting IVF/ICSI doorgaans het meest kansrijk. "
            "We bespreken daarbij ook de belasting van behandelingen, de te verwachten slagingskans per cyclus en eventuele aanvullende stappen "
            "(zoals herhaling van de semenanalyse en andrologische evaluatie)."
        )
        st.text_area("Concepttekst", counseling, height=140)

st.divider()
st.caption(
    "Tip voor je verslag: beschrijf validatie (retrospectieve dataset, vergelijking met artsenbesluit, calibration), "
    "risico’s (false reassurance/over-triage), UX (uitlegbaarheid), en MDR/klinische veiligheid (intended use, logging, human-in-the-loop)."
)
