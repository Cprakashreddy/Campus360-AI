"""Generate an untouched locked final evaluation set (never used during training or tuning).

Contains freshly authored English, Telugu script, Romanized Telugu, and code-mixed campus
complaints across all 12 categories and 4 priority levels for post-tuning unbiased evaluation.
Usage (from backend/):
    python -m scripts.generate_locked_eval
"""

import csv
from pathlib import Path

from app.core.config import BACKEND_DIR

OUT_PATH = BACKEND_DIR / "ml" / "datasets" / "locked_final_eval.csv"

# Completely distinct scenarios authored independently from train/val/test templates.
LOCKED_SCENARIOS: list[tuple[str, str, str, str, str]] = [
    # Electrical
    ("Flickering ballast in tutorial alcove", "Overhead fluorescent tube buzzes loudly near corner seats during morning classes.", "Electrical", "LOW", "en"),
    ("UPS battery beeping in control rack", "Backup UPS unit emits continuous overload beep whenever room projector runs.", "Electrical", "HIGH", "en"),
    ("Burnt insulation smell behind podium board", "Accompanied by faint sparks when toggling the main smart-board breaker.", "Electrical", "CRITICAL", "en"),
    ("స్విచ్ బోర్డు నుండి వేడి వస్తోంది", "లెక్చర్ హాల్ గోడపై ఉన్న పవర్ సాకెట్ తాకితే కాలిపోయేంత వేడిగా ఉంది.", "Electrical", "CRITICAL", "te"),
    ("Corridor exhaust fan jam ayindi", "Side hallway ceiling switch on chesina fan asalu tiragatledu.", "Electrical", "MEDIUM", "te_rom"),
    ("Main hall lo dimmer switch loose ga undi", "Stage left spotlight flickering avtundi and bulb heat ekkuva ayindi.", "Electrical", "MEDIUM", "mixed"),
    # IT and Internet
    ("Slow DNS resolution on lab terminals", "Browser pages take forty seconds to resolve campus portal assets.", "IT and Internet", "LOW", "en"),
    ("Smart podium touchscreen uncalibrated", "Stylus taps register three inches away from classroom display menus.", "IT and Internet", "MEDIUM", "en"),
    ("Floor switch stack offline before lab exam", "All forty workstations in coding block show unplugged Ethernet status.", "IT and Internet", "HIGH", "en"),
    ("కంప్యూటర్ ల్యాబ్‌లో వైఫై సిగ్నల్ రావడం లేదు", "మొత్తం సెక్షన్ విద్యార్థుల లాగిన్ ఆగిపోయింది మరియు రోటర్ ఆఫ్‌లో ఉంది.", "IT and Internet", "HIGH", "te"),
    ("Classroom lo projector VGA cable panicheyatledu", "Laptop connect chesina screen display no signal chupistondi.", "IT and Internet", "MEDIUM", "te_rom"),
    ("Lab lo network cable cut ayindi", "Rack back side ethernet port sparks lekunda disconnect avtundi.", "IT and Internet", "HIGH", "mixed"),
    # Laboratory Equipment
    ("Vernier caliper zero error minor adjustment", "Scale alignment needs routine calibration screw tightening before practicals.", "Laboratory Equipment", "LOW", "en"),
    ("Oscilloscope channel B probe distorted", "Waveform trace drifts continuously making signal period measurement inaccurate.", "Laboratory Equipment", "MEDIUM", "en"),
    ("Fume hood suction motor stopped", "Exhaust blower inside organic synthesis bay fails during acid ventilation.", "Laboratory Equipment", "CRITICAL", "en"),
    ("కెమిస్ట్రీ ల్యాబ్ గ్యాస్ వాల్వ్ లీక్ అవుతోంది", "బర్నర్ పైప్ దగ్గర గ్యాస్ వాసన తీవ్రంగా వస్తోంది వెంటనే తనిఖీ చేయాలి.", "Laboratory Equipment", "CRITICAL", "te"),
    ("Physics lab lo voltmeter needle stuck ayindi", "Meter zero reading daggaraki tirigi ravatledu.", "Laboratory Equipment", "MEDIUM", "te_rom"),
    ("Microbiology lab centrifuge lid lock work avvatledu", "Rotor spin start chestunte vibration ekkuva vastondi.", "Laboratory Equipment", "HIGH", "mixed"),
    # Water Supply
    ("Cooler drain tray slightly slow", "Excess water drains slowly from stainless drip grate near hallway cooler.", "Water Supply", "LOW", "en"),
    ("RO dispenser tap handle broken", "Drinking water spout turns freely without opening cold water flow.", "Water Supply", "MEDIUM", "en"),
    ("Overhead storage tank overflowing down staircase", "Continuous flood down third-floor landing creating slipping hazard near steps.", "Water Supply", "HIGH", "en"),
    ("తాగునీటి కూలర్ దగ్గర పైప్ పగిలి నీరు కారుతోంది", "హాలు అంతా నీరు నిండి విద్యార్థులు జారిపడే ప్రమాదం ఉంది.", "Water Supply", "HIGH", "te"),
    ("Second floor cooler lo cold water ravatledu", "Drinking tap press chesina asalu neellu ravatledu.", "Water Supply", "MEDIUM", "te_rom"),
    ("Bathroom overhead pipeline burst ayindi", "Continuous water leakage tho passage motham wet ayipoyindi.", "Water Supply", "HIGH", "mixed"),
    # Cleanliness and Sanitation
    ("Notice board paper scraps uncollected", "Shredded event flyers left beside corridor waste bin after yesterday session.", "Cleanliness and Sanitation", "LOW", "en"),
    ("Restroom floor wet and soap dispenser empty", "Liquid soap cartridges depleted across three cubicles and mopped grime remains.", "Cleanliness and Sanitation", "MEDIUM", "en"),
    ("Blocked sewage drain overflowing foul odor", "Stagnant murky water backing up outside ground-floor restroom entrance.", "Cleanliness and Sanitation", "HIGH", "en"),
    ("వాష్‌రూమ్ డ్రైన్ మూసుకుపోయి దుర్వాసన వస్తోంది", "లోపల నీరు నిలిచి విద్యార్థులు ఉపయోగించలేకపోతున్నారు.", "Cleanliness and Sanitation", "HIGH", "te"),
    ("Classroom benches dhooli ga unnayi", "Morning class mundu sweep cheyadam ledu and dustbin nindi poyindi.", "Cleanliness and Sanitation", "MEDIUM", "te_rom"),
    ("Corridor washbasin lo drain block ayindi", "Soap water outside overflow avtundi smell chala bad ga undi.", "Cleanliness and Sanitation", "MEDIUM", "mixed"),
    # Classroom Furniture
    ("Loose rubber cap on stool leg", "One lab drafting stool wobbles slightly due to missing plastic floor glide.", "Classroom Furniture", "LOW", "en"),
    ("Broken foldable tablet arm on desk", "Writing pad bracket snapped off lecture chair in fourth row.", "Classroom Furniture", "MEDIUM", "en"),
    ("Collapsed steel podium frame injuring knee edge", "Rusty welded desk leg buckled sharply leaving jagged metal shard sticking outward.", "Classroom Furniture", "HIGH", "en"),
    ("తరగతి గది బెంచ్ బోల్ట్ విరిగిపోయింది", "కూర్చున్న విద్యార్థులు పడిపోయే ప్రమాదం ఉంది బెంచ్ ఫ్రేమ్ వంగిపోయింది.", "Classroom Furniture", "HIGH", "te"),
    ("Third row chair back support virigipoyindi", "Wooden bench screw loose ayyi sound vastondi.", "Classroom Furniture", "MEDIUM", "te_rom"),
    ("Lecturer podium desk hinge broken ayindi", "Chalk drawer slide avvatledu and corner edge sharp ga undi.", "Classroom Furniture", "MEDIUM", "mixed"),
    # Infrastructure
    ("Peeling matte paint near notice wall", "Small patch of emulsion paint flaking behind student circular board.", "Infrastructure", "LOW", "en"),
    ("Main entrance door closer hydraulic leaking", "Heavy timber door slams loudly because overhead hydraulic arm lost oil.", "Infrastructure", "MEDIUM", "en"),
    ("Deep concrete plaster spalling ceiling beam", "Large chunks of roof plaster crumbling above back desks creating fall danger.", "Infrastructure", "CRITICAL", "en"),
    ("పైకప్పు ప్లాస్టర్ పెచ్చులు ఊడి కింద పడుతున్నాయి", "తరగతి గది మధ్యలో సిమెంట్ ముక్కలు పడి విద్యార్థులకు ప్రమాదంగా ఉంది.", "Infrastructure", "CRITICAL", "te"),
    ("Window glass frame lock panicheyatledu", "Heavy wind lo window rattle ayyi door latch break ayindi.", "Infrastructure", "MEDIUM", "te_rom"),
    ("Corridor ceiling tile sag avtundi", "Rainwater seepage valla wall cracks clear ga kanipistunnayi.", "Infrastructure", "HIGH", "mixed"),
    # Canteen
    ("Menu board chalk pricing smudged", "Daily snack rate board needs clearer price markers near token counter.", "Canteen", "LOW", "en"),
    ("Handwash tap near dining tables stuck", "Customer sink near canteen exit drips continuously without proper shutoff.", "Canteen", "MEDIUM", "en"),
    ("Under-cooked spoiled curry served at lunch", "Multiple students noticed sour smell in afternoon tray meal.", "Canteen", "HIGH", "en"),
    ("క్యాంటీన్ వంటగది దగ్గర గ్యాస్ సిలిండర్ వాసన వస్తోంది", "స్టవ్ కనెక్షన్ లీక్ అవుతున్నట్లు అనుమానం వెంటనే తనిఖీ చేయాలి.", "Canteen", "CRITICAL", "te"),
    ("Canteen drinking water glass stand neat ga ledu", "Dining tables clean cheyatledu and stale food smell vastondi.", "Canteen", "MEDIUM", "te_rom"),
    ("Mess tray washing area lo drainage overflow avtundi", "Canteen food billing counter daggariki water spread avtundi.", "Canteen", "HIGH", "mixed"),
    # Hostel
    ("Warden notice board pin missing", "Dormitory bulletin clip broke in B-wing ground foyer.", "Hostel", "LOW", "en"),
    ("Hostel room window mesh torn", "Mosquito screen ripped in second-floor east room allowing insects inside.", "Hostel", "MEDIUM", "en"),
    ("Hostel mess water boiler tripping earth leakage", "Geyser casing gives mild tingle when touched in hostel bathroom wing.", "Hostel", "CRITICAL", "en"),
    ("హాస్టల్ గదిలో సీలింగ్ ఫ్యాన్ వైర్లు బయటపడ్డాయి", "రాత్రి వేళలో స్పార్క్స్ వచ్చి కరెంట్ షాక్ ప్రమాదం ఉంది.", "Hostel", "CRITICAL", "te"),
    ("Hostel corridor lo street light work avvatledu", "Night time hostel gate nundi block ki velladaniki dark ga undi.", "Hostel", "HIGH", "te_rom"),
    ("Dormitory 305 lo mattress and locker lock broken ayindi", "Hostel bathroom tap kooda continuous drip avtundi.", "Hostel", "MEDIUM", "mixed"),
    # Library
    ("Silent reading zone signage faded", "Desk Quiet Study laminated sticker peeling off reference bay.", "Library", "LOW", "en"),
    ("OPAC catalog kiosk frozen on search screen", "Students cannot look up textbook shelf call numbers at central terminal.", "Library", "MEDIUM", "en"),
    ("Book return scanner offline delaying circulation", "Barcode reader fails to clear overdue student returns at circulation counter.", "Library", "HIGH", "en"),
    ("గ్రంథాలయ రీడింగ్ హాల్‌లో పుస్తకాల రాక్ వంగిపోయింది", "భారీ రిఫరెన్స్ పుస్తకాల బరువుతో షెల్ఫ్ పడిపోయే స్థితిలో ఉంది.", "Library", "HIGH", "te"),
    ("Library reading room lo study lamp and AC work avvatledu", "Digital library journal computer login error chupistondi.", "Library", "MEDIUM", "te_rom"),
    ("Reference section lo barcode book issue scanner fail ayindi", "E-library PC hang avtundi and study cubicles lo lights ledu.", "Library", "MEDIUM", "mixed"),
    # Safety and Security
    ("Perimeter gate reflective stripe faded", "Entry barrier warning tape needs fresh reflective strip at dusk.", "Safety and Security", "LOW", "en"),
    ("Broken CCTV camera housing near bike stand", "Dome camera tilted downward facing wall instead of parking lane.", "Safety and Security", "HIGH", "en"),
    ("Verbal harassment and intimidation near bus bay", "Unknown outsiders threatening students exiting evening library hours.", "Safety and Security", "CRITICAL", "en"),
    ("రాత్రిపూట హాస్టల్ మార్గంలో వేధింపులు మరియు బెదిరింపులు", "సెక్యూరిటీ గార్డు లేకపోవడంతో విద్యార్థులు భయాందోళనకు గురవుతున్నారు.", "Safety and Security", "CRITICAL", "te"),
    ("Main gate back road lo CCTV panicheyatledu and fire extinguisher expired", "Evening walk students ki unsafe ga undi urgent security patrol kavali.", "Safety and Security", "HIGH", "te_rom"),
    ("Parking exit lo unauthorized bike riders harassment chestunnaru", "Emergency alarm bell button response ravatledu immediate help kavali.", "Safety and Security", "CRITICAL", "mixed"),
    # Other
    ("Lost and found counter hours unclear", "Schedule poster on inquiry window outdated for semester break.", "Other", "LOW", "en"),
    ("Campus shuttle timetable missing at shelter", "Waiting bench lacks departure schedule placard.", "Other", "MEDIUM", "en"),
    ("Main notice board fallen blocking wheelchair ramp", "Heavy wooden display easel toppled across accessibility ramp at main entrance.", "Other", "HIGH", "en"),
    ("క్యాంపస్ బస్సు షెల్టర్ బోర్డు కింద పడి దారి మూసుకుపోయింది", "విద్యార్థుల రాకపోకలకు తీవ్ర అంతరాయం కలుగుతోంది.", "Other", "HIGH", "te"),
    ("Sports locker key counter daggara form desk arrangement ledu", "Student helpdesk inquiry counter empty ga undi evaru respond avvatledu.", "Other", "MEDIUM", "te_rom"),
    ("Campus cycle stand token slip machine paper out ayindi", "General inquiry counter window open chesi evaru leru.", "Other", "LOW", "mixed"),
]


def main() -> int:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "complaint_id",
                "title",
                "description",
                "category",
                "priority",
                "language",
                "scenario_group",
                "split",
                "data_source",
            ]
        )
        for idx, (title, desc, cat, prio, lang) in enumerate(LOCKED_SCENARIOS, start=1):
            writer.writerow(
                [
                    f"LOCKED-{idx:04d}",
                    title,
                    desc,
                    cat,
                    prio,
                    lang,
                    f"locked_sg_{idx:03d}",
                    "locked_final",
                    "synthetic_locked_final_eval",
                ]
            )
    print(f"Generated {len(LOCKED_SCENARIOS)} untouched locked final evaluation rows at {OUT_PATH}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
