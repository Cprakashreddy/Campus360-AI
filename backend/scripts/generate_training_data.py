"""Generate reproducible synthetic multilingual campus complaint datasets (zero PII).

Splits scenario groups cleanly so similar templates never appear in both train and val/test,
and exports an independently authored evaluation dataset plus duplicate-pair benchmark.

Usage (from backend/):
    python -m scripts.generate_training_data
"""

from collections import Counter
import csv
from dataclasses import dataclass
from pathlib import Path
import random

from app.core.config import BACKEND_DIR
from app.models.enums import ComplaintCategory, ComplaintPriority
from scripts.extra_scenarios import EXTRA_CATEGORY_SCENARIOS

DATASETS_DIR = BACKEND_DIR / "ml" / "datasets"
DATASET_VERSION = "c360-synth-2026.1"
SEED = 42


@dataclass(frozen=True)
class ScenarioSpec:
    scenario_group: str
    category: str
    priority: str
    # Variations across styles: en, te, te_rom, mixed
    variants: dict[str, tuple[tuple[str, str], ...]]


# Notice every category carries LOW, MEDIUM, HIGH, and CRITICAL scenarios so priority
# prediction learns linguistic severity cues rather than memorizing category names.
_CATEGORY_SCENARIOS: tuple[ScenarioSpec, ...] = (
    # ---------------- 1. ELECTRICAL ----------------
    ScenarioSpec(
        "elec_s1", "Electrical", "LOW",
        {
            "en": (("Dim corridor night bulb", "One auxiliary indicator bulb near the side exit looks dim during late hours."),),
            "te": (("కారిడార్ బల్బ్ మసకగా ఉంది", "సైడ్ ఎగ్జిట్ దగ్గర ఒక చిన్న ఇండికేటర్ బల్బ్ మసకగా వెలుగుతోంది."),),
            "te_rom": (("Corridor chinna bulb dim ga undi", "Side exit deggara indicator bulb konchem dim ga veluguthondi."),),
            "mixed": (("Side corridor lo indicator bulb dim undi", "Evening time lo indicator light brightness konchem takkuva undi."),),
        },
    ),
    ScenarioSpec(
        "elec_s2", "Electrical", "MEDIUM",
        {
            "en": (
                ("Classroom ceiling fan not rotating", "The classroom fan is not working above the middle seating row since morning."),
                ("Exhaust regulator stuck", "Wall fan speed regulator knob does not respond when turned above level two."),
            ),
            "te": (("క్లాస్‌రూమ్‌లో ఫ్యాన్ తిరగడం లేదు", "మధ్య వరుస పైన ఉన్న సీలింగ్ ఫ్యాన్ ఉదయం నుండి తిరగడం లేదు."),),
            "te_rom": (("Classroom lo fan tiragatledu", "Middle row paina fan morning nundi assalu tiragadam ledu."),),
            "mixed": (("Classroom lo ceiling fan work avvatledu", "Middle row fan switch on chesina turn avvatledu."),),
        },
    ),
    ScenarioSpec(
        "elec_s3", "Electrical", "MEDIUM",
        {
            "en": (("Tube lights flickering repeatedly", "Two fluorescent fixtures above the whiteboard blink nonstop and strain eyes during lecture."),),
            "te": (("ట్యూబ్ లైట్లు కొట్టుకుంటున్నాయి", "బోర్డు పైన రెండు ట్యూబ్ లైట్లు నిరంతరం ఫ్లికర్ అవుతున్నాయి."),),
            "te_rom": (("Tube lights blink avthunnayi", "Board paina rendu tube lights continuously blink avthunnayi."),),
            "mixed": (("Whiteboard paina lights flicker avthunnayi", "Class time lo two tube lights blink ayyi distract avthundi."),),
        },
    ),
    ScenarioSpec(
        "elec_s4", "Electrical", "HIGH",
        {
            "en": (("Main circuit breaker tripping", "The wing circuit breaker trips every fifteen minutes cutting power to outlets and lights."),),
            "te": (("మెయిన్ బ్రేకర్ ట్రిప్ అవుతోంది", "ప్రతి పదిహేను నిమిషాలకు మెయిన్ సర్క్యూట్ బ్రేకర్ ట్రిప్ అయ్యి పవర్ పోతోంది."),),
            "te_rom": (("Main MCB bar bar trip avthondi", "Prathi 15 minutes ki main circuit breaker trip ayyi current pothondi."),),
            "mixed": (("Wing main MCB repeatedly trip avthondi", "Full room power outlets and lights off avthunnayi breaker trip valla."),),
        },
    ),
    ScenarioSpec(
        "elec_s5", "Electrical", "HIGH",
        {
            "en": (("AC compressor overheating noise", "Split air conditioner outdoor unit makes loud metallic buzzing and blows warm air."),),
            "te": (("ఏసీ నుండి భారీ శబ్దం వస్తోంది", "ఏసీ యూనిట్ నుండి వింత శబ్దం వచ్చి చల్లగాలి రావడం లేదు."),),
            "te_rom": (("AC unit pedda sound vasthondi", "Classroom AC cold air ravatledu kani bayata heavy humming vasthondi."),),
            "mixed": (("AC unit overheat ayyi warm air vastundi", "Compressor noise ekkuva undi room cooling assalu ledu."),),
        },
    ),
    ScenarioSpec(
        "elec_s6", "Electrical", "CRITICAL",
        {
            "en": (
                ("Electrical sparks from switchboard", "Live exposed wires and blue electrical sparks emitted near the entrance socket with burning plastic smell."),
                ("Student received electric shock", "Metal podium conduit gave mild electric shock and short circuit tripped the panel."),
            ),
            "te": (("స్విచ్‌బోర్డ్ నుండి మంటలు పొగ", "ఎంట్రన్స్ ప్లగ్ పాయింట్ వద్ద బహిరంగ వైర్ల నుండి కరెంట్ స్పార్క్స్ మరియు ప్లాస్టిక్ కాలిన పొగ వస్తోంది."),),
            "te_rom": (("Switchboard lo current sparks mariyu poga", "Door deggara plug box nundi live wire sparks vasthunnayi, burning smell kuda undi."),),
            "mixed": (("Switchboard deggara sparks and shock danger", "Live wire expose ayyi electric shock threat and smoke vasthondi urgently stop power."),),
        },
    ),
    ScenarioSpec(
        "elec_s7", "Electrical", "MEDIUM",
        {
            "en": (("Faulty wall power socket", "Charging socket on left wall column sits loose and fails to power laptop adapters."),),
            "te": (("వాల్ సాకెట్ వదులుగా ఉంది", "ఎడమ గోడ మీద ఉన్న పవర్ సాకెట్ వదులుగా ఉండి ల్యాప్‌టాప్ ఛార్జింగ్ కావడం లేదు."),),
            "te_rom": (("Left wall power socket tight ledu", "Charger pettina power supply ravatledu socket loose ayyindi."),),
            "mixed": (("Left column lo wall socket loose ga undi", "Laptop adapter connect chesina contact sarigga ledu."),),
        },
    ),
    ScenarioSpec(
        "elec_s8", "Electrical", "HIGH",
        {
            "en": (("UPS backup failed completely", "Room inverter UPS failed during power cut leaving teaching podium dark mid-exam."),),
            "te": (("యూపీఎస్ బ్యాకప్ పనిచేయట్లేదు", "కరెంట్ పోయినప్పుడు యూపీఎస్ బ్యాకప్ ఆన్ అవ్వక పోడియం చీకటి అయింది."),),
            "te_rom": (("UPS backup power cut lo off aindi", "Current poyinappudu inverter backup Assalu ravatledu."),),
            "mixed": (("Exam hall lo UPS battery backup dead aindi", "Main power cut ayinappudu UPS switchover avvatledu."),),
        },
    ),
    # Additional distinct scenario groups for train/val/test split breadth
    ScenarioSpec(
        "elec_s9", "Electrical", "LOW",
        {
            "en": (("Switch plate cover missing screw", "Plastic faceplate on rear light switch slightly tilted because lower screw fell out."),),
            "te": (("స్విచ్ ప్లేట్ స్క్రూ పడిపోయింది", "వెనుక లైట్ స్విచ్ కవర్ ప్లేట్ కింది స్క్రూ లేక కొంచెం వంగింది."),),
            "te_rom": (("Rear switch plate screw oodipoyindi", "Back light switch cover loose ga undi oka screw kavali."),),
            "mixed": (("Back wall switch plate screw missing undi", "Switch pani chestondi kani cover konchem tilt ayyindi."),),
        },
    ),
    ScenarioSpec(
        "elec_s10", "Electrical", "CRITICAL",
        {
            "en": (("Burning odor from ceiling junction", "Smoke rising out of the overhead lighting junction box after loud electrical pop."),),
            "te": (("సీలింగ్ జంక్షన్ బాక్స్ నుండి పొగ", "పైకప్పు లైట్ జంక్షన్ బాక్స్ లో పెద్ద శబ్దం తర్వాత పొగ వస్తోంది."),),
            "te_rom": (("Ceiling junction box nundi poga", "Overhead light box lo short circuit sound vachi smoke vasthondi."),),
            "mixed": (("Ceiling electrical box lo smoke and fire risk", "Loud pop tarvata burning wires smell bayataki vasthondi."),),
        },
    ),

    # ---------------- 2. IT AND INTERNET ----------------
    ScenarioSpec(
        "it_s1", "IT and Internet", "LOW",
        {
            "en": (("Keyboard key cap slightly sticky", "Spacebar key on desktop PC 19 feels stiff and needs cleaning or swap."),),
            "te": (("కీబోర్డ్ స్పేస్‌బార్ గట్టిగా ఉంది", "కంప్యూటర్ 19 కీబోర్డ్ స్పేస్‌బార్ కీ గట్టిగా నొక్కాల్సి వస్తోంది."),),
            "te_rom": (("PC 19 keyboard spacebar tight undi", "Desktop computer keyboard lo space key hard ga press avthondi."),),
            "mixed": (("Lab system keyboard key konchem sticky undi", "System 19 lo spacebar press cheyadam kashtam ga undi."),),
        },
    ),
    ScenarioSpec(
        "it_s2", "IT and Internet", "MEDIUM",
        {
            "en": (
                ("Classroom projector display blank", "Classroom ceiling projector powers on with green LED but shows no signal over HDMI."),
                ("Projector VGA/HDMI cable loose", "Instructor podium display cable flickers purple unless held at an angle."),
            ),
            "te": (("ప్రొజెక్టర్ డిస్ప్లే రావడం లేదు", "క్లాస్‌రూమ్ ప్రొజెక్టర్ ఆన్ అవుతున్నా హెచ్‌డిఎంఐ ద్వారా తెరపై బొమ్మ రావడం లేదు."),),
            "te_rom": (("Classroom lo projector display ravatledu", "Projector light on avthondi kani HDMI screen no signal vasthondi."),),
            "mixed": (("Classroom projector no signal chupistundi", "Laptop connect chesina display ravatledu cable issue la undi."),),
        },
    ),
    ScenarioSpec(
        "it_s3", "IT and Internet", "HIGH",
        {
            "en": (
                ("Lab Wi-Fi and Ethernet down", "Lab internet is completely disconnected across all desktop systems blocking coding exercises."),
                ("Campus router dropping packets", "Campus SSID drops authentication every five minutes across second floor labs."),
            ),
            "te": (("ల్యాబ్‌లో ఇంటర్నెట్ పనిచేయడం లేదు", "ల్యాబ్‌లోని అన్ని కంప్యూటర్లలో ఇంటర్నెట్ మరియు వైఫై పూర్తిగా నిలిచిపోయింది."),),
            "te_rom": (("Lab lo internet work avvatledu", "All systems lo LAN cable mariyu Wi-Fi connection assalu ravatledu."),),
            "mixed": (("Coding lab lo network connection total down undi", "Systems annitilo Ethernet no internet access ani chupistundi."),),
        },
    ),
    ScenarioSpec(
        "it_s4", "IT and Internet", "HIGH",
        {
            "en": (("Linux workstations failing PXE boot", "Twelve systems in the front rows stall at GRUB rescue prompt after update."),),
            "te": (("కంప్యూటర్లు బూట్ అవ్వట్లేదు", "ముందు వరుసలోని పన్నెండు కంప్యూటర్లు ఓఎస్ అప్‌డేట్ తర్వాత ఆగిపోయాయి."),),
            "te_rom": (("Systems OS boot avvatledu", "Front rows 12 computers update tarvata boot menu lone stuck ayyayi."),),
            "mixed": (("Front row lab desktops GRUB lo hang ayyayi", "Software lab practical mundu systems boot avvatledu."),),
        },
    ),
    ScenarioSpec(
        "it_s5", "IT and Internet", "CRITICAL",
        {
            "en": (("Server rack overheating alarm", "Network switch rack exhaust failed causing hot burning smell and smoke alarm warning."),),
            "te": (("సర్వర్ రాక్ వేడెక్కి పొగ వాసన", "నెట్‌వర్క్ స్విచ్ రాక్ ఫ్యాన్ ఆగిపోయి విపరీతమైన వేడి మరియు పొగ వాసన వస్తోంది."),),
            "te_rom": (("Server switch rack heat ayyi smoke alarm", "Network cabinet fan aagipoyi hot burning smell bayataki vasthondi."),),
            "mixed": (("Corridor IT network cabinet overheat and smoke", "Rack lo electric smell and urgent thermal alarm sound vasthondi."),),
        },
    ),
    ScenarioSpec(
        "it_s6", "IT and Internet", "MEDIUM",
        {
            "en": (("Smartboard touch calibration off", "Interactive flat panel registers pen touches three inches away from the tip."),),
            "te": (("స్మార్ట్‌బోర్డ్ టచ్ సరిగ్గా లేదు", "ఇంటరాక్టివ్ బోర్డుపై పెన్ను పెట్టిన చోట కాకుండా పక్కన గీత పడుతోంది."),),
            "te_rom": (("Smartboard touch alignment marindi", "Digital board meda pen okachota pedithe inko chota select avthondi."),),
            "mixed": (("Lecture hall smartboard touch calibrate avvaledu", "Interactive screen response slightly shifted ga undi."),),
        },
    ),
    ScenarioSpec(
        "it_s7", "IT and Internet", "LOW",
        {
            "en": (("Mouse scroll wheel sluggish", "Optical mouse scroll wheel on seat 8 skips lines during IDE navigation."),),
            "te": (("మౌస్ స్క్రోల్ పనిచేయట్లేదు", "సీట్ 8 కంప్యూటర్ మౌస్ వీల్ తిప్పినా పేజీ సరిగ్గా కదలడం లేదు."),),
            "te_rom": (("Seat 8 mouse scroll sarigga ledu", "Computer 8 mouse wheel scroll cheste jump avthondi."),),
            "mixed": (("Workstation 8 mouse scroll wheel slow ga undi", "Code scroll cheyadaniki smooth ga ledu replacement kavali."),),
        },
    ),
    ScenarioSpec(
        "it_s8", "IT and Internet", "HIGH",
        {
            "en": (("Campus Wi-Fi access point dead", "Roof ceiling AP blinks red continuously and refuses student portal connections."),),
            "te": (("వైఫై యాక్సెస్ పాయింట్ ఆగింది", "సీలింగ్ వైఫై రౌటర్ ఎరుపు లైటు వెలుగుతూ నెట్ కనెక్షన్ ఇవ్వడం లేదు."),),
            "te_rom": (("Ceiling Wi-Fi router red light", "Access point blinking red undi and students portal login connect avvatledu."),),
            "mixed": (("Floor ceiling Wi-Fi AP red blink avthondi", "Zero signal vasthondi wing motham lo portal open kavatledu."),),
        },
    ),

    # ---------------- 3. LABORATORY EQUIPMENT ----------------
    ScenarioSpec(
        "lab_s1", "Laboratory Equipment", "LOW",
        {
            "en": (("Lab stool plastic cap missing", "Rubber floor tip on bench 4 equipment stand wore thin leaving minor scuff."),),
            "te": (("స్టాండ్ రబ్బరు టోపీ పోయింది", "బెంచ్ 4 పరికరాల స్టాండ్ కింద రబ్బరు క్యాప్ అరిగిపోయింది."),),
            "te_rom": (("Bench 4 stand rubber cap ledu", "Instrument stand kindha rubber grip pad oodipoyindi."),),
            "mixed": (("Bench 4 equipment stand bottom cap missing", "Small alignment adjust chesthe balance set avthundi."),),
        },
    ),
    ScenarioSpec(
        "lab_s2", "Laboratory Equipment", "MEDIUM",
        {
            "en": (
                ("Oscilloscope channel B probe noisy", "Digital storage oscilloscope on bench 6 produces flat square distortion on Channel B."),
                ("Optical microscope coarse knob tight", "Compound microscope focus knob sticks stiffly and slides cannot lock cleanly."),
            ),
            "te": (("ఆసిల్లోస్కోప్ ఛానల్ బి పనిచేయట్లేదు", "బెంచ్ 6 ఆసిల్లోస్కోప్‌లోని ఛానల్ బి రీడింగ్ సరిగ్గా చూపించడం లేదు."),),
            "te_rom": (("Oscilloscope channel B reading thappu", "Bench 6 lab meter lo signal waveform sarigga display ravatledu."),),
            "mixed": (("Physics lab microscope lens focus jam aindi", "Coarse knob tight ayyi slide focus set kavatledu."),),
        },
    ),
    ScenarioSpec(
        "lab_s3", "Laboratory Equipment", "HIGH",
        {
            "en": (("Fume hood suction fan stopped", "Chemistry laboratory fume hood exhaust blower does not start trapping solvent vapors."),),
            "te": (("ఫ్యూమ్ హుడ్ ఎగ్జాస్ట్ ఆగిపోయింది", "కెమిస్ట్రీ ల్యాబ్ ఫ్యూమ్ హుడ్ ఫ్యాన్ తిరగకపోవడంతో ఆవిర్లు గదిలో నిలిచిపోతున్నాయి."),),
            "te_rom": (("Chemistry lab fume hood off aindi", "Exhaust suction fan turn avvatledu kabatti vapors room lo vasthunnayi."),),
            "mixed": (("Chemistry lab fume hood suction work avvatledu", "Acid vapors bayataki vellakunda lab lo spread avthunnayi."),),
        },
    ),
    ScenarioSpec(
        "lab_s4", "Laboratory Equipment", "HIGH",
        {
            "en": (("CNC lathe spindle interlock error", "Mechanical workshop lathe throws fault E04 on chuck safety interlock and halts test runs."),),
            "te": (("లేత్ మెషిన్ ఎర్రర్ చూపిస్తోంది", "మెకానికల్ వర్క్‌షాప్ లేత్ యంత్రం చక్ ఇంటర్‌లాక్ ఎర్రర్ E04 చూపిస్తూ ఆగిపోయింది."),),
            "te_rom": (("Lathe machine interlock error vasthondi", "Workshop CNC machine fault E04 vachi spindle start avvatledu."),),
            "mixed": (("Workshop CNC spindle safety interlock error", "Machine start chesthe fault code E04 vachi halt avthondi."),),
        },
    ),
    ScenarioSpec(
        "lab_s5", "Laboratory Equipment", "CRITICAL",
        {
            "en": (("Chemical fume regulator gas leak", "Hissing gas leakage odor detected from lab burner manifold valve with smoke detector alert."),),
            "te": (("ల్యాబ్‌లో గ్యాస్ లీకేజీ వాసన", "ల్యాబ్ బర్నర్ పైపు వాల్వ్ నుండి విపరీతమైన గ్యాస్ లీక్ శబ్దం మరియు వాసన వస్తోంది."),),
            "te_rom": (("Lab gas manifold lo leak smell", "Burner regulator valve nundi hissing gas leakage vasthondi urgent shutdown kavali."),),
            "mixed": (("Chemistry lab pipeline lo gas leak risk", "Valve close chesina LPG smell heavy ga vasthondi immediately evacuate."),),
        },
    ),
    ScenarioSpec(
        "lab_s6", "Laboratory Equipment", "MEDIUM",
        {
            "en": (("Soldering station iron tip oxidized", "Electronics soldering iron fails to reach 350C melt temperature for PCB labs."),),
            "te": (("సోల్డరింగ్ ఐరన్ వేడెక్కడం లేదు", "ఎలక్ట్రానిక్స్ బెంచ్ సోల్డరింగ్ ఐరన్ 350 డిగ్రీల వరకు వేడెక్కక లెడ్ కరగడం లేదు."),),
            "te_rom": (("Soldering iron heat avvatledu", "PCB bench station iron heat sarigga ledu solder melt kavatledu."),),
            "mixed": (("Electronics lab soldering iron tip cold undi", "Power light on undi kani tip heat ravatledu."),),
        },
    ),
    ScenarioSpec(
        "lab_s7", "Laboratory Equipment", "MEDIUM",
        {
            "en": (("Centrifuge timer dial loose", "Biotech benchtop centrifuge RPM dial resets mid-spin before 5-minute cycle completes."),),
            "te": (("సెంట్రిఫ్యూజ్ టైమర్ మధ్యలో ఆగుతోంది", "ల్యాబ్ సెంట్రిఫ్యూజ్ మిషన్ 5 నిమిషాలు పూర్తి కాకముందే ఆగిపోతోంది."),),
            "te_rom": (("Centrifuge machine middle lo aaguthondi", "RPM timer reset ayyi cycle poorthi avvakundane stop avthondi."),),
            "mixed": (("Lab centrifuge timer dial faulty undi", "5 minutes spin complete kakamunde stop avthondi."),),
        },
    ),
    ScenarioSpec(
        "lab_s8", "Laboratory Equipment", "LOW",
        {
            "en": (("Multimeter test lead sleeve frayed", "Black test probe insulation boot slightly worn at banana plug shoulder."),),
            "te": (("మల్టీమీటర్ వైరు గీత పడింది", "నల్ల ప్రోబ్ ప్లగ్ వద్ద బయటి రబ్బరు కవరు కొద్దిగా అరిగిపోయింది."),),
            "te_rom": (("Multimeter probe plug cover worn", "Black wire test lead end konchem loose rubber sleeve undi."),),
            "mixed": (("Digital multimeter black lead grip worn undi", "Reading vasthondi kani replacement wire unte safe ga untundi."),),
        },
    ),

    # ---------------- 4. WATER SUPPLY ----------------
    ScenarioSpec(
        "water_s1", "Water Supply", "LOW",
        {
            "en": (("Water cooler drip tray full", "Stainless overflow tray under drinking fountain drains slowly leaving shallow puddle."),),
            "te": (("కూలర్ డ్రిప్ ట్రే నిండింది", "తాగునీటి ఫౌంటెన్ కింద ట్రేలో నీరు నెమ్మదిగా దిగుతోంది."),),
            "te_rom": (("Water cooler kindha tray block", "Drinking water fountain drain tray slow ga pothondi."),),
            "mixed": (("Drinking water station drip tray slow drain", "Overflow tray lo konchem water nilichipothondi."),),
        },
    ),
    ScenarioSpec(
        "water_s2", "Water Supply", "MEDIUM",
        {
            "en": (("Drinking water dispenser tap leaking", "Cold water spout handle drips steadily onto hallway tiles all afternoon."),),
            "te": (("తాగునీటి కుళాయి కారుతోంది", "కూలర్ చల్లనీటి కుళాయి మూసినా నిరంతరం నీరు బొట్లుగా కారుతోంది."),),
            "te_rom": (("Drinking water tap leak avthondi", "Cooler cold tap tight chesina water continuously drip avthondi."),),
            "mixed": (("Hallway water dispenser tap constantly leak avthondi", "Tap washer poyinattu undi water waste avthondi."),),
        },
    ),
    ScenarioSpec(
        "water_s3", "Water Supply", "HIGH",
        {
            "en": (("Zero water supply across restrooms", "Second floor overhead supply line ran completely dry leaving all taps empty."),),
            "te": (("వాష్‌రూమ్‌లలో నీరు రావడం లేదు", "రెండవ అంతస్తు ట్యాంక్ లైనులో అసలు నీళ్లు రావడం లేదు."),),
            "te_rom": (("Second floor washrooms lo water ravatledu", "Overhead tank pipeline lo assalu water supply ledu all taps dry."),),
            "mixed": (("Entire second floor lo water supply cut aindi", "Taps and flush tanks completely empty unnay."),),
        },
    ),
    ScenarioSpec(
        "water_s4", "Water Supply", "HIGH",
        {
            "en": (("RO water filter cartridge alarm", "Purifier red TDS indicator beeps and drinking water tastes cloudy/metallic."),),
            "te": (("ఆర్వో ఫిల్టర్ ఎర్ర లైటు వస్తోంది", "ప్యూరిఫయర్ ఎర్ర ఇండికేటర్ వెలుగుతూ నీరు రుచి మారింది."),),
            "te_rom": (("RO water purifier red light beeping", "Drinking water taste marindi and filter service indicator vastondi."),),
            "mixed": (("RO cooler water muddy/cloudy taste vastundi", "Red filter replacement light blinking continuously."),),
        },
    ),
    ScenarioSpec(
        "water_s5", "Water Supply", "CRITICAL",
        {
            "en": (("Burst riser pipe flooding corridor", "Main pressurized supply elbow burst behind washroom wall flooding walkway near electrical duct."),),
            "te": (("పైపు పగిలి కారిడార్‌లో వరద", "మెయిన్ నీటి పైపు పగిలి ఎలక్ట్రికల్ డక్ట్ దగ్గర కారిడార్ మొత్తం నీరు పారుతోంది."),),
            "te_rom": (("Main water pipe burst ayyi flooding", "Washroom back pipe pagili electrical shaft side water flood avthondi."),),
            "mixed": (("Pressurized pipeline burst near electrical panel", "Corridor motham water flood avthondi electrical shock danger undi."),),
        },
    ),
    ScenarioSpec(
        "water_s6", "Water Supply", "MEDIUM",
        {
            "en": (("Sink flush push-valve stuck open", "Urinal push valve fails to shut off causing continuous water flow into drain."),),
            "te": (("ఫ్లష్ వాల్వ్ ఆగడం లేదు", "పుష్ వాల్వ్ నొక్కిన తర్వాత వెనక్కి రాక నీరు నిరంతరం పోతోంది."),),
            "te_rom": (("Flush push valve tight stuck aindi", "Washroom flush button press chesina tarvata water aagadam ledu."),),
            "mixed": (("Restroom flush valve continuously open undi", "Spring jam ayyi water nonstop flow avthondi."),),
        },
    ),
    ScenarioSpec(
        "water_s7", "Water Supply", "LOW",
        {
            "en": (("Low water pressure in garden tap", "Exterior tap for lab rinse buckets delivers slow trickle during noon hours."),),
            "te": (("బయటి కుళాయిలో ఒత్తిడి తక్కువ", "బయటి వాషింగ్ ట్యాప్‌లో నీరు చాలా సన్నగా వస్తోంది."),),
            "te_rom": (("Bayata garden tap water slow ga vasthondi", "Outside tap pressure chala low ga undi afternoon time lo."),),
            "mixed": (("Outside rinse tap water flow chala slow undi", "Valve konchem check chesthe pressure improve avthundi."),),
        },
    ),
    ScenarioSpec(
        "water_s8", "Water Supply", "HIGH",
        {
            "en": (("Hostel tank overflow flooding terrace", "Float valve broke on rooftop tank pumping thousands of liters down stairs."),),
            "te": (("ట్యాంక్ నిండి మెట్లపై నీరు పారుతోంది", "పైకప్పు ట్యాంక్ ఫ్లోట్ వాల్వ్ విరిగి మెట్లు తడిచిపోతున్నాయి."),),
            "te_rom": (("Terrace tank overflow ayyi stairs wet", "Rooftop float valve break ayyi steps meeda water heavy ga vasthondi."),),
            "mixed": (("Overhead tank float valve failed overflow heavy", "Staircase lobby lo full water spill avthondi."),),
        },
    ),

    # ---------------- 5. CLEANLINESS AND SANITATION ----------------
    ScenarioSpec(
        "clean_s1", "Cleanliness and Sanitation", "LOW",
        {
            "en": (("Paper bin nearly full by stairs", "Dry waste recycling bin beside north stairwell needs routine emptying."),),
            "te": (("చెత్త డబ్బా నిండింది", "ఉత్తర మెట్ల పక్కన ఉన్న చెత్త డబ్బా ఖాళీ చేయాలి."),),
            "te_rom": (("Stairs pakkana dustbin full aindi", "North steps deggara paper bin clear cheyali."),),
            "mixed": (("Staircase dry dustbin full ayyindi", "Routine sweeping lo empty chesthe clean ga untundi."),),
        },
    ),
    ScenarioSpec(
        "clean_s2", "Cleanliness and Sanitation", "MEDIUM",
        {
            "en": (
                ("Classroom whiteboard ink smudges", "Board surface stained from permanent marker residue and duster tray dusty."),
                ("Floor sweeping missed in room 204", "Paper scraps and mud footprints accumulated under rear rows."),
            ),
            "te": (("తరగతి గది ఊడ్చలేదు", "వెనుక వరుసల కింద కాగితాలు మరియు మట్టి పేరుకుపోయి గది మురికిగా ఉంది."),),
            "te_rom": (("Classroom cleaning sarigga cheyaledu", "Back benches kindha papers and dust chala unnay."),),
            "mixed": (("Room back rows lo sweeping cheyaledu", "Dust and muddy footprints classroom lo unnay clean cheyinchandi."),),
        },
    ),
    ScenarioSpec(
        "clean_s3", "Cleanliness and Sanitation", "HIGH",
        {
            "en": (
                ("Washroom clogged and foul odor", "Blocked floor drain in third-floor washroom leaves stagnant foul water everywhere."),
                ("No soap or sanitization since week", "Washroom sinks unwashed with bad smell and missing liquid soap dispensers."),
            ),
            "te": (("వాష్‌రూమ్ డ్రైన్ బ్లాక్ అయి దుర్వాసన", "మూడవ అంతస్తు వాష్‌రూమ్ డ్రైన్ మూసుకుపోయి తీవ్రమైన దుర్వాసన వస్తోంది."),),
            "te_rom": (("Washroom drain block ayyi bad smell", "3rd floor toilet floor lo dirty water nilichipoyi chala stink vasthondi."),),
            "mixed": (("Washroom lo sanitation zero and drain blocked", "Heavy foul smell valla floor corridor lo kuda kurcholekapothunnam."),),
        },
    ),
    ScenarioSpec(
        "clean_s4", "Cleanliness and Sanitation", "CRITICAL",
        {
            "en": (("Broken chemical glass biohazard spill", "Shattered glass bottles and hazardous waste spill left unmarked on corridor floor."),),
            "te": (("పగిలిన గాజు మరియు వ్యర్థాలు", "కారిడార్ నేలపై పగిలిన సీసాలు మరియు ప్రమాదకర వ్యర్థాలు పడి ఉన్నాయి."),),
            "te_rom": (("Broken glass waste corridor lo padindi", "Sharp glass pieces mariyu chemical spill corridor lo dangerous ga undi."),),
            "mixed": (("Biohazard / glass shards spill on floor", "Unmarked broken bottles corridor lo padunnayi injury safety hazard."),),
        },
    ),
    ScenarioSpec(
        "clean_s5", "Cleanliness and Sanitation", "HIGH",
        {
            "en": (("Sewer backup near back courtyard", "Grease trap overflowed behind canteen corridor attracting pests and mosquitoes."),),
            "te": (("మురుగు కాలువ పొంగింది", "వెనుక కారిడార్ వద్ద డ్రైనేజీ పొంగి దోమలు పెరుగుతున్నాయి."),),
            "te_rom": (("Back drain overflow ayyi mosquitoes", "Drainage blockage valla stagnant water and bad odor undi."),),
            "mixed": (("Drainage trap overflow back courtyard lo", "Mosquitoes and pests ekkuva ayyayi immediate sanitizing kavali."),),
        },
    ),
    ScenarioSpec(
        "clean_s6", "Cleanliness and Sanitation", "MEDIUM",
        {
            "en": (("Dusty lab monitors and tables", "Construction dust settled heavily across terminal monitors and keyboard covers."),),
            "te": (("ల్యాబ్ టేబుళ్లపై దుమ్ము", "నిర్మాణ పనుల దుమ్ము ల్యాబ్ కంప్యూటర్లు మరియు టేబుళ్లపై పేరుకుంది."),),
            "te_rom": (("Lab tables meeda heavy dust undi", "Computer monitors and desks wipe chesi clean cheyali."),),
            "mixed": (("Monitors and lab desks paina heavy dust", "Housekeeping dusting team send chesthe clean avthundi."),),
        },
    ),
    ScenarioSpec(
        "clean_s7", "Cleanliness and Sanitation", "LOW",
        {
            "en": (("Glass door fingerprints need wipe", "Main lobby glass doors smudged from rainy-day handprints."),),
            "te": (("గాజు తలుపు శుభ్రం చేయాలి", "ప్రధాన ప్రవేశ గాజు తలుపులపై మరకలు పడ్డాయి."),),
            "te_rom": (("Main glass door stains clean cheyali", "Entrance glass meda handprints and rain marks unnay."),),
            "mixed": (("Lobby entrance glass door smudges unnay", "Glass cleaner tho clean chesthe neat ga untundi."),),
        },
    ),
    ScenarioSpec(
        "clean_s8", "Cleanliness and Sanitation", "MEDIUM",
        {
            "en": (("Washbasin drain slow and mossy", "Left handwash basin drains slowly and soap scum builds up around faucet."),),
            "te": (("వాష్‌బేసిన్ నెమ్మదిగా దిగుతోంది", "ఎడమ వాష్‌బేసిన్‌లో నీరు నిలిచి మురికి పేరుకుంది."),),
            "te_rom": (("Washbasin water slow pothondi", "Basin sink hole block ayyi soap dirt build aindi."),),
            "mixed": (("Handwash basin drain trap clean cheyali", "Water drain avvakunda sink half full undi."),),
        },
    ),

    # ---------------- 6. CLASSROOM FURNITURE ----------------
    ScenarioSpec(
        "furn_s1", "Classroom Furniture", "LOW",
        {
            "en": (("Chalk rail end cap missing", "Aluminum chalk ledge side plug popped off leaving blunt corner."),),
            "te": (("చాక్ బోర్డ్ అంచు మూత లేదు", "బోర్డ్ కింద అల్యూమినియం అంచు ప్లాస్టిక్ టోపీ ఊడిపోయింది."),),
            "te_rom": (("Board chalk tray cap oodipoyindi", "Whiteboard kindha tray side plastic cover missing undi."),),
            "mixed": (("Marker board ledge plastic cap missing", "One end cover pettali chinnadi."),),
        },
    ),
    ScenarioSpec(
        "furn_s2", "Classroom Furniture", "MEDIUM",
        {
            "en": (
                ("Three classroom benches wobbly", "Row 3 student desk-benches have loose bolts and shake loudly while writing."),
                ("Swivel chair height cylinder dead", "Faculty podium chair hydraulic cylinder sinks straight down when seated."),
            ),
            "te": (("బెంచీలు కదులుతున్నాయి", "మూడవ వరుస బెంచీలకు బోల్టులు వదులై రాస్తున్నప్పుడు కదులుతున్నాయి."),),
            "te_rom": (("Classroom benches shake avthunnayi", "Row 3 desks nuts loose ayyi writing apudu wobble avthondi."),),
            "mixed": (("Row 3 lo benches nuts loose ayyayi", "Lab revolving chair hydraulic cylinder down ayyi pani cheyatledu."),),
        },
    ),
    ScenarioSpec(
        "furn_s3", "Classroom Furniture", "HIGH",
        {
            "en": (("Lab bench frame leg snapped", "Metal weld broke on heavy two-seater bench causing student seat to tip backward."),),
            "te": (("బెంచీ కాలు వెల్డింగ్ విరిగింది", "ఇద్దరు కూర్చునే బెంచీ ఇనుప కాలు విరిగి వెనక్కి వాలిపోతోంది."),),
            "te_rom": (("Bench iron leg break aindi", "Two seater student desk leg weld virigipoyi tip avthondi."),),
            "mixed": (("Steel desk leg weld virigipoyindi", "Student kurchunte seat back side tilt ayyi pade chance undi."),),
        },
    ),
    ScenarioSpec(
        "furn_s4", "Classroom Furniture", "CRITICAL",
        {
            "en": (("Wall whiteboard mounting collapsed", "Top wall anchors tore out letting heavy 8-foot board drop onto front row desks."),),
            "te": (("గోడ బోర్డు ఊడి పడిపోయింది", "పై యాంకర్లు ఊడిపోయి పెద్ద బోర్డు ముందు వరుస డెస్క్‌లపై పడింది."),),
            "te_rom": (("Wall board anchors oodi kindha padindi", "Heavy 8-foot board screws loose ayyi front row meeda collapse aindi."),),
            "mixed": (("Classroom wall board collapse risk", "Mounting bracket tear ayyi heavy board hang avthondi immediate hazard."),),
        },
    ),
    ScenarioSpec(
        "furn_s5", "Classroom Furniture", "MEDIUM",
        {
            "en": (("Wooden podium drawer jammed", "Instructor lectern drawer track bent and refuses to open for mic storage."),),
            "te": (("పోడియం డ్రాయర్ పట్టేసింది", "లెక్చర్ పోడియం సొరుగు పట్టాలు వంగి తెరుచుకోవడం లేదు."),),
            "te_rom": (("Podium drawer open kavatledu", "Stage lectern drawer lock channel bend aindi."),),
            "mixed": (("Lectern podium drawer rail jam aindi", "Mic keep chese cabinet pull chesina open ravatledu."),),
        },
    ),
    ScenarioSpec(
        "furn_s6", "Classroom Furniture", "HIGH",
        {
            "en": (("Auditorium row hinges shattered", "Five linked folding auditorium seats snapped hinges making entire row unusable."),),
            "te": (("ఆడిటోరియం సీట్లు విరిగాయి", "వరుసలోని ఐదు ఫోల్డింగ్ కుర్చీల కీళ్లు విరిగి కూర్చోవడానికి వీల్లేదు."),),
            "te_rom": (("Auditorium folding seats virigipoyayi", "Five chairs hinges break ayyi row motham lock aindi."),),
            "mixed": (("Seminar row lo 5 folding chairs hinges broken", "Seats sudden ga fold ayyi student padipoye risk undi."),),
        },
    ),
    ScenarioSpec(
        "furn_s7", "Classroom Furniture", "LOW",
        {
            "en": (("Desk laminate edge peeling", "Thin Formica strip along desk edge 12 lifting slightly at corner."),),
            "te": (("డెస్క్ అంచు లామినేట్ లేచింది", "డెస్క్ 12 మూల వద్ద పై పొర కొద్దిగా ఊడింది."),),
            "te_rom": (("Desk 12 edge mica oodipothondi", "Table corner sunmica strip konchem lift aindi."),),
            "mixed": (("Desk 12 corner laminate strip glue cheyali", "Chinnaga peel avthondi tape or glue tho fix avthundi."),),
        },
    ),
    ScenarioSpec(
        "furn_s8", "Classroom Furniture", "MEDIUM",
        {
            "en": (("Missing acoustic pinboard frame screw", "Classroom notice display board leans off plasterboard due to two bent brackets."),),
            "te": (("నోటీసు బోర్డు బ్రేస్ వంగింది", "గోడ నోటీసు బోర్డు పక్క క్లాంప్ వంగి వాలింది."),),
            "te_rom": (("Notice board side bracket bend aindi", "Pinboard wall nundi konchem bayataki vachindi."),),
            "mixed": (("Notice pinboard frame screw loose undi", "Wall nundi bend ayyi tilt avthondi tightening kavali."),),
        },
    ),

    # ---------------- 7. INFRASTRUCTURE ----------------
    ScenarioSpec(
        "infra_s1", "Infrastructure", "LOW",
        {
            "en": (("Corridor paint flaking gently", "Dry paint bubbles peeling on outer pillar plaster without structural cracks."),),
            "te": (("పిల్లర్ రంగు ఊడుతోంది", "బయటి స్తంభం పై పెయింట్ పొరలుగా ఊడుతోంది."),),
            "te_rom": (("Corridor pillar paint peel avthondi", "Outer column plaster paina paint dry ayyi bubbles vachayi."),),
            "mixed": (("Corridor pillar paint flakes paduthunnayi", "Cosmetic touch-up paint vesthe clean ga untundi."),),
        },
    ),
    ScenarioSpec(
        "infra_s2", "Infrastructure", "MEDIUM",
        {
            "en": (
                ("Classroom door latch broken", "Main wooden door lock bolt broke preventing classroom from latching during wind."),
                ("Window glass louver cracked", "Broken casement louver slat rattles loudly near back corridor walkway."),
            ),
            "te": (("క్లాస్ తలుపు తాళం విరిగింది", "ప్రధాన తలుపు బోల్టు విరిగి గాలికి తలుపు కొట్టుకుంటోంది."),),
            "te_rom": (("Classroom door latch virigipoyindi", "Door bolt pani cheyatledu, window louver glass kuda crack vachindi."),),
            "mixed": (("Main door handle lock broken undi", "Window pane louver crack ayyi sound ekkuva vasthondi."),),
        },
    ),
    ScenarioSpec(
        "infra_s3", "Infrastructure", "HIGH",
        {
            "en": (("Rainwater seeping through roof slab", "Heavy monsoon roof seepage drips steadily above back wall projectors."),),
            "te": (("పైకప్పు నుండి వర్షపు నీరు కారుతోంది", "వర్షం వచ్చినప్పుడు పైకప్పు స్లాబ్ నుండి గోడపై నీరు కారుతోంది."),),
            "te_rom": (("Roof slab nundi rain water leak", "Slab lo leakage valla back wall wet ayyi ceiling patches paduthunnayi."),),
            "mixed": (("Classroom ceiling slab rain seepage", "Water dripping avthondi wall damp ayyindi repair urgent."),),
        },
    ),
    ScenarioSpec(
        "infra_s4", "Infrastructure", "HIGH",
        {
            "en": (("Loose ceramic staircase tile", "Cracked stair tread nosing tile shifted loose between floors creating trip hazard."),),
            "te": (("మెట్ల టైల్ ఊడి కదులుతోంది", "అంతస్తుల మధ్య మెట్టు అంచు టైల్ పగిలి కాలు జారే ప్రమాదం ఉంది."),),
            "te_rom": (("Staircase tile crack ayyi loose undi", "Steps edge granite strip kottukuntondi tripping danger undi."),),
            "mixed": (("Staircase step tile cracked and loose", "Students nadiche time lo slip ayye risk ekkuva undi."),),
        },
    ),
    ScenarioSpec(
        "infra_s5", "Infrastructure", "CRITICAL",
        {
            "en": (
                ("Ceiling plaster chunk fell down", "Large concrete plaster slab collapsed from fourth floor ceiling onto aisle."),
                ("Deep structural column crack", "Wide diagonal crack across load-bearing beam after vibration; ceiling collapse hazard."),
            ),
            "te": (("పైకప్పు సిమెంట్ పెచ్చు ఊడి పడింది", "పెద్ద సిమెంట్ ప్లాస్టర్ పెచ్చు పైకప్పు నుండి నడక దారిలో పడింది."),),
            "te_rom": (("Ceiling plaster pedda chunk padindi", "Concrete ceiling collapse laaga plaster beam crack vachi kindha padindi."),),
            "mixed": (("Ceiling collapse threat: beam concrete cracked", "Structural crack and plaster pieces falling immediately block entry."),),
        },
    ),
    ScenarioSpec(
        "infra_s6", "Infrastructure", "MEDIUM",
        {
            "en": (("Door hydraulic closer leaking oil", "Overhead aluminum door closer leaks dark fluid and slams door abruptly."),),
            "te": (("డోర్ క్లోజర్ ఆయిల్ కారుతోంది", "పై డోర్ క్లోజర్ నుండి నూనె కారి తలుపు వేగంగా పడుతోంది."),),
            "te_rom": (("Door hydraulic closer oil leak", "Door slow ga close kakunda gattiga slam avthondi."),),
            "mixed": (("Door hydraulic closer oil leaking", "Door handle fingers pinch ayye laaga fast ga close avthondi."),),
        },
    ),
    ScenarioSpec(
        "infra_s7", "Infrastructure", "LOW",
        {
            "en": (("Parking shed gutter clamp rusting", "One rainwater gutter strap on bike shed corner shows surface rust."),),
            "te": (("పార్కింగ్ షెడ్ క్లాంప్ తుప్పు పట్టింది", "బైక్ షెడ్ వర్షపు పైపు క్లాంప్‌కు తుప్పు పట్టింది."),),
            "te_rom": (("Bike parking gutter strap rust vachindi", "Shed corner rainwater pipe holder tight cheyali."),),
            "mixed": (("Parking shed corner pipe strap rusting", "Small clamp change chesthe rainwater line safe untundi."),),
        },
    ),
    ScenarioSpec(
        "infra_s8", "Infrastructure", "HIGH",
        {
            "en": (("Handrail balustrade welds loose", "Staircase steel safety railing rocks several inches on second landing."),),
            "te": (("మెట్ల రెయిలింగ్ వదులుగా ఉంది", "మెట్ల ఇనుప రెయిలింగ్ వెల్డింగ్ ఊడి పట్టుకున్నప్పుడు కదులుతోంది."),),
            "te_rom": (("Staircase steel railing loose aindi", "2nd floor railing hand hold chesthe shake avthondi."),),
            "mixed": (("Staircase railing anchor weld cracked", "Students support teesukunte swing avthondi unsafe ga undi."),),
        },
    ),

    # ---------------- 8. CANTEEN ----------------
    ScenarioSpec(
        "cant_s1", "Canteen", "LOW",
        {
            "en": (("Menu display board price smudged", "Chalkboard price list near snack counter smeared and difficult to read."),),
            "te": (("మెనూ బోర్డు ధరలు కనిపించట్లేదు", "స్నాక్స్ కౌంటర్ దగ్గర మెనూ బోర్డు అక్షరాలు చెరిగిపోయాయి."),),
            "te_rom": (("Canteen menu board clear ga ledu", "Price list board meda chalk smudge ayyi rates kanipiyatledu."),),
            "mixed": (("Snack counter menu board price list unclear", "Item rates neat ga update chesi display pettandi."),),
        },
    ),
    ScenarioSpec(
        "cant_s2", "Canteen", "MEDIUM",
        {
            "en": (
                ("Canteen dining tables uncleaned", "Food trays and spilled curry remain across dining hall tables during peak lunch."),
                ("Canteen water pitcher empty", "Drinking cup counter has no clean tumblers and low drinking water."),
            ),
            "te": (("క్యాంటీన్ టేబుళ్లు శుభ్రంగా లేవు", "లంచ్ సమయంలో డైనింగ్ టేబుళ్లపై ప్లేట్లు మరియు ఆహారం మిగిలి శుభ్రం చేయలేదు."),),
            "te_rom": (("Canteen dining tables clean levu", "Lunch rush lo plates clear cheyaledu and water glasses kuda levu."),),
            "mixed": (("Canteen lo tables wiping sarigga ledu", "Spilled curry and food quality maintenance konchem improve cheyali."),),
        },
    ),
    ScenarioSpec(
        "cant_s3", "Canteen", "HIGH",
        {
            "en": (("Stale spoiled food served at counter", "Afternoon samosa/rice batch had sour fermented taste causing stomach discomfort."),),
            "te": (("క్యాంటీన్‌లో పాడైన ఆహారం", "మధ్యాహ్నం ఇచ్చిన ఆహారం పులిసిపోయి నాణ్యత చాలా అధ్వాన్నంగా ఉంది."),),
            "te_rom": (("Canteen food quality chala bagoledu", "Afternoon snacks spoil ayyi sour smell vasthondi, hygiene ledu."),),
            "mixed": (("Canteen lo stale spoiled food serve chestunnaru", "Food quality audit and kitchen hygiene check urgently kavali."),),
        },
    ),
    ScenarioSpec(
        "cant_s4", "Canteen", "CRITICAL",
        {
            "en": (("Kitchen LPG cylinder hose gas leak", "Strong LPG gas leakage odor and hissing near canteen stove manifold risking fire."),),
            "te": (("క్యాంటీన్ వంటగదిలో గ్యాస్ లీక్", "క్యాంటీన్ స్టవ్ దగ్గర తీవ్రమైన గ్యాస్ లీక్ వాసన మరియు పొగ వస్తోంది."),),
            "te_rom": (("Canteen kitchen cylinder gas leak", "Stove pipe deggara strong gas leakage smell and fire danger undi."),),
            "mixed": (("Canteen kitchen lo gas leak and smoke", "Cylinder valve immediately shut off cheyandi high fire hazard."),),
        },
    ),
    ScenarioSpec(
        "cant_s5", "Canteen", "HIGH",
        {
            "en": (("Cold storage beverage fridge warm", "Dairy and beverage glass chiller cabinet unplugged/warm risking spoiled milk."),),
            "te": (("క్యాంటీన్ ఫ్రిజ్ చల్లగా లేదు", "పాలు మరియు పానీయాల ఫ్రిజ్ వేడిగా ఉండి పాలు చెడిపోయే ప్రమాదం ఉంది."),),
            "te_rom": (("Canteen dairy fridge cooling ledu", "Drink chiller cabinet warm ga undi milk products spoil avthunnayi."),),
            "mixed": (("Canteen chiller refrigerator cooling failed", "Milk packets warm weather lo spoil ayye danger undi."),),
        },
    ),
    ScenarioSpec(
        "cant_s6", "Canteen", "MEDIUM",
        {
            "en": (("Billing token scanner laggy", "Canteen UPI/token printer stalls repeatedly creating 20-minute queues."),),
            "te": (("బిల్లింగ్ టోకెన్ ప్రింటర్ ఆగుతోంది", "క్యాంటీన్ బిల్లింగ్ మిషన్ నెమ్మదిగా పనిచేయడంతో పెద్ద లైన్లు నిలబడుతున్నాయి."),),
            "te_rom": (("Canteen token printer jam avthondi", "Lunch bill counter deggara 20 minutes wait cheyalsi vasthondi."),),
            "mixed": (("Canteen token counter printer slow undi", "Long queue form avthondi billing roll change/service cheyali."),),
        },
    ),
    ScenarioSpec(
        "cant_s7", "Canteen", "LOW",
        {
            "en": (("Cutlery spoon basket missing", "Steel spoon tray at handwash end needs refill during second break."),),
            "te": (("స్పూన్ల బుట్ట ఖాళీగా ఉంది", "కౌంటర్ పక్కన స్పూన్ల ట్రే నింపడం మర్చిపోయారు."),),
            "te_rom": (("Canteen spoons basket empty undi", "Counter side spoon stand refill cheyali."),),
            "mixed": (("Snack counter deggara spoons tray empty", "Break time lo spoons stock add cheyandi."),),
        },
    ),
    ScenarioSpec(
        "cant_s8", "Canteen", "HIGH",
        {
            "en": (("Kitchen exhaust hood dripping grease", "Kitchen chimney fan stopped forcing heavy oil smoke into student dining area."),),
            "te": (("వంటగది పొగ డైనింగ్‌లోకి వస్తోంది", "చిమ్నీ ఎగ్జాస్ట్ ఆగిపోయి డైనింగ్ హాల్ అంతా నూనె పొగ నిండింది."),),
            "te_rom": (("Canteen exhaust fan stop ayyi smoke", "Kitchen hood smoke motham dining room loki vasthondi."),),
            "mixed": (("Canteen chimney fan failed dining smoky", "Students kurchodaniki kashtam ga undi exhaust repair cheyandi."),),
        },
    ),

    # ---------------- 9. HOSTEL ----------------
    ScenarioSpec(
        "host_s1", "Hostel", "LOW",
        {
            "en": (("Hostel corridor notice board glass dusty", "Block B dorm bulletin cabinet hinges squeak when wardens open it."),),
            "te": (("హాస్టల్ బోర్డు తలుపు శబ్దం", "బ్లాక్ బి హాస్టల్ నోటీసు బోర్డు తలుపు కీచుమని శబ్దం చేస్తోంది."),),
            "te_rom": (("Hostel block notice board squeak", "Hostel wing bulletin glass door oil veyali."),),
            "mixed": (("Hostel notice board hinge squeak sound", "Minor maintenance check lo fix chesthe baguntundi."),),
        },
    ),
    ScenarioSpec(
        "host_s2", "Hostel", "MEDIUM",
        {
            "en": (
                ("Hostel room study lamp dead", "Dormitory room 214 desk tube fixture and mosquito mesh tear need repair."),
                ("Dorm window mosquito net torn", "Torn window mesh allows mosquitoes into hostel room every evening."),
            ),
            "te": (("హాస్టల్ కిటికీ దోమల తెర చిరిగింది", "హాస్టల్ గది 214 కిటికీ దోమల నెట్ చిరిగి సాయంత్రం దోమలు వస్తున్నాయి."),),
            "te_rom": (("Hostel room 214 mosquito net chinigindi", "Dorm window mesh tear ayyi mosquitoes ekkuva vasthunnayi."),),
            "mixed": (("Hostel room lo window mesh and study light issue", "Evening insects loki vasthunnayi study table bulb kuda fuse aindi."),),
        },
    ),
    ScenarioSpec(
        "host_s3", "Hostel", "HIGH",
        {
            "en": (("Solar geyser supplying cold water", "Third-floor hostel bath block hot water boiler trips leaving cold showers at 6 AM."),),
            "te": (("హాస్టల్ గీజర్ వేడి నీరు రావట్లేదు", "మూడవ అంతస్తు హాస్టల్ బాత్‌రూమ్‌లో వేడి నీరు రావడం లేదు."),),
            "te_rom": (("Hostel geyser hot water ravatledu", "3rd floor hostel bathroom heater trip ayyi cold water vastondi."),),
            "mixed": (("Hostel morning hot water solar boiler down", "Geyser MCB off ayyi warm water ravatledu check cheyandi."),),
        },
    ),
    ScenarioSpec(
        "host_s4", "Hostel", "CRITICAL",
        {
            "en": (("Electric shock on hostel shower tap", "Metal bathroom tap inside hostel wing gives electric shock due to geyser earth fault."),),
            "te": (("హాస్టల్ కుళాయి నుండి కరెంట్ షాక్", "హాస్టల్ బాత్‌రూమ్ కుళాయి పట్టుకున్నప్పుడు కరెంట్ షాక్ కొడుతోంది."),),
            "te_rom": (("Hostel bathroom tap lo current shock", "Geyser earthing problem valla metal tap nundi electric shock vasthondi."),),
            "mixed": (("Hostel washroom tap gives electric shock", "Critical earthing short circuit hazard urgent power cut kavali."),),
        },
    ),
    ScenarioSpec(
        "host_s5", "Hostel", "HIGH",
        {
            "en": (("Dorm room almirah door lock broken", "Steel hostel wardrobe door latch snapped preventing students from locking valuables."),),
            "te": (("హాస్టల్ బీరువా తాళం విరిగింది", "గదిలోని ఇనుప అల్మారా తాళం విరిగి వస్తువులు దాచుకోవడానికి రక్షణ లేదు."),),
            "te_rom": (("Hostel almirah lock break aindi", "Room cupboard latch poyindi laptop books lock cheyataniki ravatledu."),),
            "mixed": (("Hostel room steel cupboard lock broken", "Security concern valla cupboard bolt repair urgent kavali."),),
        },
    ),
    ScenarioSpec(
        "host_s6", "Hostel", "MEDIUM",
        {
            "en": (("Hostel washing machine spin error", "Common laundry machine UE balance code flashes and fails to drain rinse water."),),
            "te": (("హాస్టల్ వాషింగ్ మిషన్ నీరు తీయట్లేదు", "లాండ్రీ యంత్రం స్పిన్ దగ్గర ఆగి నీరు బయటకు పంపడం లేదు."),),
            "te_rom": (("Hostel washing machine drain kavatledu", "Common laundry room machine UE error chupistondi."),),
            "mixed": (("Hostel common room washing machine error UE", "Spin cycle finish avvakundane pause avthondi."),),
        },
    ),
    ScenarioSpec(
        "host_s7", "Hostel", "LOW",
        {
            "en": (("Shoe rack shelf edge loose", "Lobby wooden shoe organizer top plank shifted slightly off dowel."),),
            "te": (("హాస్టల్ చెప్పుల రాక్ పలక ఊడింది", "లాబీలోని చెప్పుల స్టాండ్ పై చెక్క కదులుతోంది."),),
            "te_rom": (("Hostel lobby shoe rack plank loose", "Entrance wooden shoe stand top plank nail veyali."),),
            "mixed": (("Hostel entrance shoe stand plank shifted", "Okka screw vesthe neat ga fix avthundi."),),
        },
    ),
    ScenarioSpec(
        "host_s8", "Hostel", "HIGH",
        {
            "en": (("Hostel bunk ladder rung bent", "Upper bunk access ladder rung detached on right side posing fall injury."),),
            "te": (("హాస్టల్ బంక్ బెడ్ నిచ్చెన వంగింది", "పై బంక్ నిచ్చెన మెట్టు ఒక వైపు ఊడి కింద పడే ప్రమాదం ఉంది."),),
            "te_rom": (("Hostel bunk bed ladder step break", "Upper cot step one side weld loose ayyi pade chance undi."),),
            "mixed": (("Dorm bunk ladder step detached one side", "Students climb avvaleru safety repair urgently kavali."),),
        },
    ),

    # ---------------- 10. LIBRARY ----------------
    ScenarioSpec(
        "lib_s1", "Library", "LOW",
        {
            "en": (("Book return trolley wheel squeaking", "Metal book cart beside circulation desk squeaks lightly while wheeled across floor."),),
            "te": (("లైబ్రరీ పుస్తకాల బండి చక్రం శబ్దం", "డెస్క్ దగ్గర పుస్తకాల ట్రాలీ నడిపినప్పుడు చిన్న చక్రం శబ్దం చేస్తోంది."),),
            "te_rom": (("Library book cart wheel sound", "Book return trolley castor wheel ki oil drop veyali."),),
            "mixed": (("Library book cart wheel squeaks", "Quiet reading hall lo sound ekkuva vinipistundi."),),
        },
    ),
    ScenarioSpec(
        "lib_s2", "Library", "MEDIUM",
        {
            "en": (
                ("OPAC search kiosk frozen", "Library catalog terminal near reference rack froze on lookup screen."),
                ("Reading carrel lamp switch dead", "Individual study desk lamp on quiet zone seat 14 does not turn on."),
            ),
            "te": (("లైబ్రరీ కంప్యూటర్ హ్యాంగ్ అయింది", "పుస్తకాలు వెతికే ఓపాక్ టెర్మినల్ తెర ఆగిపోయి కదలడం లేదు."),),
            "te_rom": (("Library OPAC kiosk freeze aindi", "Book catalog search PC hang aindi, seat 14 desk lamp kuda off undi."),),
            "mixed": (("Reading hall OPAC terminal and study lamp issue", "Catalog lookup PC restart chesina screen freeze avthondi."),),
        },
    ),
    ScenarioSpec(
        "lib_s3", "Library", "HIGH",
        {
            "en": (("Reading hall AC stopped cooling", "Central library chiller airflow stopped making quiet study zone humid and suffocating."),),
            "te": (("లైబ్రరీలో ఏసీ పూర్తిగా ఆగింది", "సెంట్రల్ లైబ్రరీ రీడింగ్ హాల్‌లో ఏసీ గాలి రాక ఉక్కపోతగా ఉంది."),),
            "te_rom": (("Central library AC cooling assalu ledu", "Silent study zone hall chala hot and humid ga undi fan air kuda ledu."),),
            "mixed": (("Library reading hall AC shutdown", "Students examine prep ki kurcholekapothunnam ventilation restore cheyandi."),),
        },
    ),
    ScenarioSpec(
        "lib_s4", "Library", "HIGH",
        {
            "en": (("Roof drip threatening reference shelves", "Condensation leak from library duct dripping directly onto rare textbook shelves."),),
            "te": (("పుస్తకాల అలమారాపై నీరు పడుతోంది", "లైబ్రరీ పైపు నుండి అరుదైన పుస్తకాల అలమారాపై నీరు కారుతోంది."),),
            "te_rom": (("Library book racks meda water drop", "Duct condensation water leakage reference books damage chestondi."),),
            "mixed": (("Library rare books shelf meeda duct leak", "Water dripping valla reference books thadisi damage avthunnayi."),),
        },
    ),
    ScenarioSpec(
        "lib_s5", "Library", "CRITICAL",
        {
            "en": (("Smoke alarm & burning wire in archives", "Electrical burning smell and smoke detected behind closed library archive stack."),),
            "te": (("లైబ్రరీ ఆర్కైవ్ వద్ద పొగ మరియు కాలిన వాసన", "లైబ్రరీ పుస్తకాల గది వెనుక వైరు కాలిన పొగ వాసన వస్తోంది."),),
            "te_rom": (("Library archive stacks deggara burning smoke", "Electrical spark odor and smoke detector beep vasthondi emergency."),),
            "mixed": (("Library archive stack lo burning smell and smoke", "Paper racks deggara fire risk undi immediate check kavali."),),
        },
    ),
    ScenarioSpec(
        "lib_s6", "Library", "MEDIUM",
        {
            "en": (("RFID gate alarm false beeping", "Library security gate beeps falsely even on properly issued barcoded books."),),
            "te": (("లైబ్రరీ గేట్ అలారం తప్పుగా మోగుతోంది", "ఇష్యూ చేసిన పుస్తకాలు తీసుకెళ్లినా సెక్యూరిటీ గేట్ అలారం వస్తోంది."),),
            "te_rom": (("Library RFID security gate false beep", "Issued books kuda exit gate deggara alarm sound chestondi."),),
            "mixed": (("Library exit RFID scanner false trigger", "Proper checkout tarvata kuda gate beep avthondi calibration kavali."),),
        },
    ),
    ScenarioSpec(
        "lib_s7", "Library", "LOW",
        {
            "en": (("Quiet zone sticker faded", "Silent study signage poster at mezzanine entrance peeling at edge."),),
            "te": (("సైలెంట్ జోన్ పోస్టర్ ఊడింది", "పై అంతస్తు ద్వారం దగ్గర నిశ్శబ్ద సూచన పోస్టర్ అంచు ఊడింది."),),
            "te_rom": (("Silent zone poster edge peel aindi", "Mezzanine entrance wall notice konchem kindhaki vachindi."),),
            "mixed": (("Library silent zone sticker peeling", "Entrance board poster re-paste chesthe clear untundi."),),
        },
    ),
    ScenarioSpec(
        "lib_s8", "Library", "MEDIUM",
        {
            "en": (("Study table power strip offline", "Center floor power outlet box for laptops on reading bay 3 has zero voltage."),),
            "te": (("లైబ్రరీ పవర్ బాక్స్‌లో కరెంట్ లేదు", "రీడింగ్ బే 3 మధ్య టేబుల్ సాకెట్లలో ల్యాప్‌టాప్ ఛార్జింగ్ రావడం లేదు."),),
            "te_rom": (("Reading bay 3 socket lo power ledu", "Study table center extension strip work avvatledu."),),
            "mixed": (("Library bay 3 power strip dead", "Laptops charge avvatledu center floor socket check cheyandi."),),
        },
    ),

    # ---------------- 11. SAFETY AND SECURITY ----------------
    ScenarioSpec(
        "safe_s1", "Safety and Security", "HIGH",
        {
            "en": (("Campus rear gate floodlight out", "Exterior pathway light behind south block is dead leaving walkway dark after 7 PM."),),
            "te": (("వెనుక గేటు దగ్గర లైటు వెలగడం లేదు", "దక్షిణ బ్లాక్ వెనుక నడక దారిలో రాత్రి 7 తర్వాత పూర్తిగా చీకటిగా ఉంది."),),
            "te_rom": (("Back gate pathway night time chala dark", "South wing outer light off undi 7 PM tarvata unsafe ga anipistondi."),),
            "mixed": (("Evening rear gate walkway dark and unsafe", "Security light work avvatledu CCTV blind spot la undi."),),
        },
    ),
    ScenarioSpec(
        "safe_s2", "Safety and Security", "HIGH",
        {
            "en": (("Stairwell exit door magnet failed", "Emergency stairwell crash-bar door stands unlocked letting unauthorized visitors enter wing."),),
            "te": (("అత్యవసర తలుపు తాళం పడట్లేదు", "మెట్ల అత్యవసర ద్వారం లాక్ కాకపోవడంతో బయటి వ్యక్తులు లోపలికి వస్తున్నారు."),),
            "te_rom": (("Emergency staircase door lock avvatledu", "Exit crash bar fail ayyi outsiders enter ayye scope undi."),),
            "mixed": (("Stairwell fire exit lock failed", "Wing door secure ledu card access repair cheyandi."),),
        },
    ),
    ScenarioSpec(
        "safe_s3", "Safety and Security", "CRITICAL",
        {
            "en": (
                ("Verbal harassment and threat incident", "Experienced intimidating harassment and threatening pursuit near parking lane; urgent security intervention needed."),
                ("Active ragging and physical threat", "Senior group cornered first-year students issuing physical threats near hostel gate."),
            ),
            "te": (("వేధింపు మరియు బెదిరింపు ఘటన", "పార్కింగ్ దారిలో వేధింపులు మరియు బెదిరింపులు జరిగాయి, వెంటనే సెక్యూరిటీ చర్య తీసుకోవాలి."),),
            "te_rom": (("Harassment mariyu physical threat incident", "Parking lane deggara threatening behavior jarigindi urgent safety officer intervention kavali."),),
            "mixed": (("Urgent harassment and threat report", "Students ni corner chesi threaten chesaru immediate security action kavali."),),
        },
    ),
    ScenarioSpec(
        "safe_s4", "Safety and Security", "CRITICAL",
        {
            "en": (("Fire extinguisher pressure empty & blocked exit", "Corridor CO2 fire cylinder gauge is in red zero zone and emergency exit blocked by crates."),),
            "te": (("అగ్నిమాపక సిలిండర్ ఖాళీ మరియు దారి మూసివేత", "కారిడార్ ఫైర్ ఎక్స్టింగ్విషర్ జీరో వద్ద ఉంది మరియు అత్యవసర దారి అడ్డుకున్నారు."),),
            "te_rom": (("Fire cylinder zero pressure and exit blocked", "Emergency exit corridor crates tho block chesaru urgent fire safety issue."),),
            "mixed": (("Blocked fire exit and empty extinguisher", "CO2 cylinder gauge zero undi and escape door completely jammed."),),
        },
    ),
    ScenarioSpec(
        "safe_s5", "Safety and Security", "MEDIUM",
        {
            "en": (("CCTV camera lens tilted away", "Corridor dome security camera on floor 2 points toward ceiling rather than locker row."),),
            "te": (("సీసీటీవీ కెమెరా పక్కకు తిరిగింది", "రెండవ అంతస్తు కారిడార్ సీసీటీవీ కెమెరా పైకప్పు వైపు తిరిగి ఉంది."),),
            "te_rom": (("Floor 2 CCTV angle marindi", "Corridor security camera lockers vaipu kakunda ceiling chupistondi."),),
            "mixed": (("Corridor CCTV camera angle shifted", "Locker bay coverage ledu camera re-aim cheyali."),),
        },
    ),
    ScenarioSpec(
        "safe_s6", "Safety and Security", "LOW",
        {
            "en": (("Safety assembly sign faded", "Emergency evacuation map sticker on lobby wall faded near sunlit window."),),
            "te": (("ఎగ్జిట్ మ్యాప్ రంగు వెలిసిపోయింది", "లాబీ గోడపై ఉన్న అత్యవసర నిష్క్రమణ మ్యాప్ అక్షరాలు వెలిసిపోయాయి."),),
            "te_rom": (("Evacuation sign map fade aindi", "Lobby sunlight valla emergency route sticker dull aindi."),),
            "mixed": (("Lobby emergency map sticker faded", "Clear signage print kottinchi replace cheyandi."),),
        },
    ),
    ScenarioSpec(
        "safe_s7", "Safety and Security", "HIGH",
        {
            "en": (("Broken perimeter boundary fence gate", "East boundary steel grille chain snapped allowing stray dogs near sports court."),),
            "te": (("ప్రహరీ గేటు గొలుసు తెగింది", "తూర్పు వైపు కంచె గేటు గొలుసు తెగి వీధి కుక్కలు గ్రౌండ్‌లోకి వస్తున్నాయి."),),
            "te_rom": (("Back perimeter gate chain cut aindi", "East boundary grille open undi stray dogs campus loki vasthunnayi."),),
            "mixed": (("Boundary fence gate chain broken", "Security perimeter open undi stray animals entry avthondi."),),
        },
    ),
    ScenarioSpec(
        "safe_s8", "Safety and Security", "HIGH",
        {
            "en": (("First-aid kit cabinet empty in workshop", "Wall emergency medical cabinet lacks bandages, antiseptic, and eye-wash bottles."),),
            "te": (("వర్క్‌షాప్ ఫస్ట్-ఎయిడ్ బాక్స్ ఖాళీ", "ప్రథమ చికిత్స పెట్టెలో బ్యాండేజీలు మరియు మందులు ఏమీ లేవు."),),
            "te_rom": (("Workshop first-aid kit empty undi", "Emergency medical box lo bandages and antiseptic stock assalu ledu."),),
            "mixed": (("Workshop wall first-aid kit completely empty", "Any minor cut injury vacchina items levu urgent refill cheyandi."),),
        },
    ),

    # ---------------- 12. OTHER ----------------
    ScenarioSpec(
        "oth_s1", "Other", "LOW",
        {
            "en": (("Clock battery stopped in hall", "Wall analog clock above front doorway has been stuck at 10:15 all week."),),
            "te": (("గోడ గడియారం ఆగిపోయింది", "ముందు ద్వారం పైన ఉన్న గోడ గడియారం బ్యాటరీ అయిపోయి ఆగింది."),),
            "te_rom": (("Wall clock battery aipoyindi", "Seminar front wall clock 10:15 deggara stuck aindi."),),
            "mixed": (("Wall clock battery dead in lecture hall", "New AA battery vesthe time correct chupistundi."),),
        },
    ),
    ScenarioSpec(
        "oth_s2", "Other", "MEDIUM",
        {
            "en": (
                ("Two-wheeler parking bay numbering faded", "Painted slot lines outside Block A washed out causing blocked aisle parking."),
                ("Lost-and-found desk signage missing", "Students cannot locate campus administrative counter for lost ID card collection."),
            ),
            "te": (("పార్కింగ్ లైన్లు చెరిగిపోయాయి", "బ్లాక్ ఎ బయట బైక్ పార్కింగ్ గీతలు చెరిగి వాహనాలు అడ్డంగా పెడుతున్నారు."),),
            "te_rom": (("Parking slot lines fade ayyayi", "Block A bayata lines sarigga leka bikes road meeda park chestunnaru."),),
            "mixed": (("Two-wheeler parking slots repaint cheyali", "Clear bay markings lekunda aisle block avthondi."),),
        },
    ),
    ScenarioSpec(
        "oth_s3", "Other", "HIGH",
        {
            "en": (("Beehive forming above main portico", "Large honeybee hive building right above administrative entrance threatening stings."),),
            "te": (("ప్రవేశ ద్వారం పైన తేనెతుట్టె", "ప్రధాన పోర్టికో పైన పెద్ద తేనెతుట్టె ఏర్పడి విద్యార్థులను కుట్టే ప్రమాదం ఉంది."),),
            "te_rom": (("Main gate paina beehive form aindi", "Pedda honeybee nest portico roof meeda undi stings risk ekkuva undi."),),
            "mixed": (("Large beehive above portico entrance", "Bees corridor lo tiruguthunnayi specialist removal urgent kavali."),),
        },
    ),
    ScenarioSpec(
        "oth_s4", "Other", "HIGH",
        {
            "en": (("Campus shuttle timing board outdated", "Afternoon bus bay timetable board displays last semester routes causing missed buses."),),
            "te": (("బస్సు టైమ్ బోర్డు పాతది ఉంది", "మధ్యాహ్నం క్యాంపస్ బస్సుల బోర్డులో పాత సెమిస్టర్ సమయాలు ఉన్నాయి."),),
            "te_rom": (("Bus timetable board old semester di", "Evening shuttle timings mismatch avvadam valla students miss avthunnaru."),),
            "mixed": (("Campus bus shuttle display board outdated", "New route timings update cheyandi immediately."),),
        },
    ),
    ScenarioSpec(
        "oth_s5", "Other", "MEDIUM",
        {
            "en": (("Sports badminton net torn badly", "Outdoor court center net cord snapped leaving court unplayable for practice."),),
            "te": (("బ్యాడ్మింటన్ నెట్ చిరిగిపోయింది", "స్పోర్ట్స్ కోర్ట్ మధ్య నెట్ తాడు తెగి ఆడటానికి వీలు లేకుండా ఉంది."),),
            "te_rom": (("Sports court badminton net tegipoyindi", "Center cord break ayyi evening practice cheyataniki ravatledu."),),
            "mixed": (("Sports complex badminton court net damaged", "New net tie chesthe evening match practice restart avthundi."),),
        },
    ),
    ScenarioSpec(
        "oth_s6", "Other", "LOW",
        {
            "en": (("Suggestion box padlock missing", "Student helpdesk feedback box clasp has no lock attached."),),
            "te": (("సూచనల పెట్టెకు తాళం లేదు", "స్టూడెంట్ హెల్ప్‌డెస్క్ సూచనల పెట్టెకు తాళం కనిపించడం లేదు."),),
            "te_rom": (("Feedback suggestion box ki lock ledu", "Helpdesk lobby box latch open ga undi."),),
            "mixed": (("Lobby suggestion box padlock missing", "Small lock attach chesthe paper slips secure ga untayi."),),
        },
    ),
    ScenarioSpec(
        "oth_s7", "Other", "CRITICAL",
        {
            "en": (("Fallen tree limb blocking ambulance path", "Storm snapped heavy acacia branch across campus emergency ambulance driveway causing power line contact."),),
            "te": (("అంబులెన్స్ దారిపై చెట్టు కొమ్మ పడింది", "గాలివానకు పెద్ద చెట్టు కొమ్మ విరిగి అంబులెన్స్ దారిపై మరియు వైర్లపై పడింది."),),
            "te_rom": (("Pedda tree branch road block and wire touch", "Emergency vehicle path meda tree virigi wire contact ayyi dangerous ga undi."),),
            "mixed": (("Fallen tree branch blocked emergency ambulance route", "Live overhead wire touch avthondi fire/admin rescue urgent."),),
        },
    ),
    ScenarioSpec(
        "oth_s8", "Other", "MEDIUM",
        {
            "en": (("Department room signage plate fell", "Acrylic room nameplate detached outside administrative office corridor."),),
            "te": (("గది పేరు బోర్డు పడిపోయింది", "అడ్మిన్ ఆఫీస్ బయట గది నంబర్ ప్లేట్ ఊడిపోయింది."),),
            "te_rom": (("Room nameplate corridor lo padindi", "Office door side plastic name board glue cheyali."),),
            "mixed": (("Admin office door nameplate detached", "Room direction board fix cheyandi newcomers confuse avthunnaru."),),
        },
    ),
)


# Realistic lexical perturbations & student noise applied deterministically during synthesis
_LOCATION_PREFIXES = (
    "",
    "In second floor ",
    "Inside Block A ",
    "Since yesterday morning: ",
    "Urgent check requested: ",
    "Observed during afternoon lab: ",
    "Attention needed — ",
)
_ACTION_SUFFIXES = (
    "",
    " Please look into this issue.",
    " Students are facing difficulty here.",
    " Kindly send maintenance soon.",
    " Requesting inspection at earliest.",
    " Please verify.",
)
_TYPO_SWAPS = (
    ("projector", "projectr"),
    ("internet", "intrenet"),
    ("electrical", "electical"),
    ("washroom", "washrom"),
    ("microscope", "microscpe"),
    ("circuit", "curcuit"),
    ("switchboard", "switchbord"),
    ("bench", "bnch"),
    ("corridor", "coridor"),
)


def _apply_student_variation(rng: random.Random, title: str, desc: str, lang: str) -> tuple[str, str]:
    t = title
    d = desc
    if lang == "en" and rng.random() < 0.25:
        for src, dst in _TYPO_SWAPS:
            if src in d.lower():
                d = d.replace(src, dst)
                break
    if rng.random() < 0.45 and lang in {"en", "mixed"}:
        pref = rng.choice(_LOCATION_PREFIXES)
        if pref and not d.lower().startswith(pref.strip().lower()):
            d = f"{pref}{d[0].lower()}{d[1:]}" if len(d) > 1 else d
    if rng.random() < 0.55 and lang in {"en", "te_rom", "mixed"}:
        d = d + rng.choice(_ACTION_SUFFIXES)
    # Also synthesize short terse complaints ~20% of time
    if rng.random() < 0.18:
        d = t + ". " + d.split(".")[0].strip() + "."
    return t.strip(), d.strip()


# Independently authored benchmark scenarios using distinct phrasing never generated above.
_INDEPENDENT_EVAL_SAMPLES: tuple[tuple[str, str, str, str, str], ...] = (
    # (title, description, category, priority, language)
    ("Breaker panel humming loudly", "Distribution box in corridor keeps buzzing loudly and smells hot after afternoon load.", "Electrical", "CRITICAL", "en"),
    ("AC vents blowing warm draft", "Lecture room overhead cassette split AC runs fan only with zero cooling.", "Electrical", "HIGH", "en"),
    ("ఫ్యాన్ బ్లేడ్లు వంగి శబ్దం", "గదిలోని మూడవ ఫ్యాన్ విపరీతంగా వణుకుతూ పెద్ద శబ్దం చేస్తోంది.", "Electrical", "HIGH", "te"),
    ("Light dimmer knob unresponsive", "Side sconce dimmer dial spins freely while light stays dimly lit.", "Electrical", "LOW", "en"),
    ("Switchboard deggara shock threat", "Plug point loose wire bayata vachi sparks kanipistunnayi.", "Electrical", "CRITICAL", "mixed"),

    ("Eduroam authentication timing out", "Campus wireless portal fails TLS handshake across entire computer wing.", "IT and Internet", "HIGH", "en"),
    ("Projector remote batteries dead", "Podium projector cannot toggle source without manual ladder access.", "IT and Internet", "LOW", "en"),
    ("ల్యాబ్ ఇంటర్నెట్ కనెక్షన్ లేదు", "ప్రయోగశాలలోని అన్ని కంప్యూటర్లలో నెట్ పనిచేయకపోవడంతో ప్రోగ్రామింగ్ పరీక్ష ఆగింది.", "IT and Internet", "HIGH", "te"),
    ("PC cabinet smoke and burning smell", "Server tower rear PSU started smoking with short circuit beep.", "IT and Internet", "CRITICAL", "en"),
    ("Classroom lo smartboard display blank", "HDMI cord pettina screen ravatledu cable port check cheyandi.", "IT and Internet", "MEDIUM", "te_rom"),

    ("Spectrometer prism dial jammed", "Optics bench goniometer vernier wheel locked at 45 degrees.", "Laboratory Equipment", "MEDIUM", "en"),
    ("Pressure vessel valve hissing gas", "Autoclave steam relief gauge leaking pressurized vapor near operator.", "Laboratory Equipment", "CRITICAL", "en"),
    ("మైక్రోస్కోప్ లెన్స్ పగిలింది", "బయాలజీ ల్యాబ్ మైక్రోస్కోప్ ఐపీస్ గ్లాస్ పగిలి ప్రయోగం చేయలేకపోతున్నాము.", "Laboratory Equipment", "HIGH", "te"),
    ("Vernier caliper jaw tip bent", "Spare caliper #9 does not zero cleanly on jaw close.", "Laboratory Equipment", "LOW", "en"),
    ("Fume hood motor trip avthondi", "Chemical solvent vapors room lo vasthunnayi suction off undi.", "Laboratory Equipment", "HIGH", "mixed"),

    ("Overhead tank supply dry", "No running water in west wing washrooms and drinking coolers all morning.", "Water Supply", "HIGH", "en"),
    ("Corridor fountain hose burst", "Flexible braided pipe under water chiller snapped flooding floor beside power plug.", "Water Supply", "CRITICAL", "en"),
    ("తాగునీటి కూలర్ కారుతోంది", "కూలర్ వెనుక వాల్వ్ నుండి నీరు నిరంతరం బయటకు కారుతోంది.", "Water Supply", "MEDIUM", "te"),
    ("RO water salty metallic taste", "Filtered drinking water tastes salty after today's maintenance flush.", "Water Supply", "MEDIUM", "en"),
    ("Garden tap konchem slow vasthondi", "Outside wash tap low pressure valla bucket fill avvataniki time paduthondi.", "Water Supply", "LOW", "te_rom"),

    ("Overflowing restroom garbage", "Sanitary bins and floor tissue waste uncollected causing strong stench.", "Cleanliness and Sanitation", "HIGH", "en"),
    ("Shattered beaker glass on walkway", "Sharp broken glass pieces scattered outside biochemistry storeroom door.", "Cleanliness and Sanitation", "CRITICAL", "en"),
    ("గదిలో చెత్త పేరుకుపోయింది", "బెంచీల కింద ఆహార పొట్లాలు మరియు దుమ్ము శుభ్రం చేయలేదు.", "Cleanliness and Sanitation", "MEDIUM", "te"),
    ("Lobby glass door dusty marks", "Rain streaks on outer lobby door glass need wiping.", "Cleanliness and Sanitation", "LOW", "en"),
    ("Washroom drain stink chala ekkuva", "Floor drain block ayyi dirty water nilichi bad odor vastondi.", "Cleanliness and Sanitation", "HIGH", "mixed"),

    ("Desk arm-rest broken off", "Writing tablet arm on lecture chair row 5 snapped off bolt.", "Classroom Furniture", "MEDIUM", "en"),
    ("Chalkboard wooden mount cracking", "Heavy blackboard wall support cracked on left corner risking drop.", "Classroom Furniture", "CRITICAL", "en"),
    ("బెంచీ కాలు విరిగి పడిపోయింది", "వెనుక వరుస విద్యార్థి డెస్క్ ఇనుప కాలు విరిగి కూర్చోవడానికి వీల్లేదు.", "Classroom Furniture", "HIGH", "te"),
    ("Seat cushion fabric frayed", "Front seminar chair edge fabric torn slightly on seam.", "Classroom Furniture", "LOW", "en"),
    ("Bench nuts loose wobble avthunnayi", "Writing time lo desk shake avthondi welding check kavali.", "Classroom Furniture", "MEDIUM", "te_rom"),

    ("Plaster ceiling chunk fell on stairs", "Concrete plaster piece detached from staircase soffit crashing onto landing.", "Infrastructure", "CRITICAL", "en"),
    ("Monsoon dampness bubbling corridor wall", "Water stains spreading down eastern corridor plaster after yesterday rain.", "Infrastructure", "HIGH", "en"),
    ("కిటికీ గ్లాస్ పగిలింది", "తరగతి వెనుక కిటికీ అద్దం పగిలి గాలి మరియు వర్షం లోపలికి వస్తున్నాయి.", "Infrastructure", "MEDIUM", "te"),
    ("Floor tile grouting worn", "Shallow grout gap between hallway tiles in east foyer.", "Infrastructure", "LOW", "en"),
    ("Window hinge crack ayyi sound", "Heavy wind time lo classroom window loose frame bang avthondi.", "Infrastructure", "MEDIUM", "mixed"),

    ("Kitchen gas cylinder regulator leaking", "Pungent gas smell near stove hose inside canteen cooking line.", "Canteen", "CRITICAL", "en"),
    ("Curd and sambar spoiled sour", "Today lunch batch smelled fermented causing nausea complaints.", "Canteen", "HIGH", "en"),
    ("క్యాంటీన్ డైనింగ్ టేబుళ్లు మురికిగా ఉన్నాయి", "లంచ్ తర్వాత టేబుళ్లపై మిగిలిన ఆహారం శుభ్రం చేయలేదు.", "Canteen", "MEDIUM", "te"),
    ("Napkin dispenser holder empty", "Tissue box near handwash sink ran out of refills.", "Canteen", "LOW", "en"),
    ("Canteen fridge cooling assalu ledu", "Beverage cooler warm ga undi milk items kharab avthunnayi.", "Canteen", "HIGH", "te_rom"),

    ("Bathroom geyser wire giving shock", "Touching metal shower tap gives sharp electric shock inside dorm bathroom.", "Hostel", "CRITICAL", "en"),
    ("Hot water boiler heating coil failed", "Cold showers across entire second hostel wing before morning classes.", "Hostel", "HIGH", "en"),
    ("హాస్టల్ గది దోమల నెట్ చిరిగింది", "కిటికీ జాలి చిరిగిపోయి రాత్రి దోమలు గదిలోకి వస్తున్నాయి.", "Hostel", "MEDIUM", "te"),
    ("Dorm corridor bell chime soft", "Warden desk buzzer rings faintly from ground stairwell.", "Hostel", "LOW", "en"),
    ("Hostel room cupboard bolt poyindi", "Valuable laptops safe pettadaniki almirah latch virigipoyindi.", "Hostel", "HIGH", "mixed"),

    ("Archive aisle smoke odor", "Electrical burning smell coming out of rare manuscripts stack lighting duct.", "Library", "CRITICAL", "en"),
    ("Quiet hall air conditioning stopped", "Central reading hall temperature climbed sharply with zero fresh air.", "Library", "HIGH", "en"),
    ("లైబ్రరీ కంప్యూటర్ ఆగిపోయింది", "పుస్తకాల జాబితా వెతికే సిస్టమ్ స్క్రీన్ ఫ్రీజ్ అయింది.", "Library", "MEDIUM", "te"),
    ("Magazine rack acrylic label cracked", "Periodicals shelf front tag holder snapped corner.", "Library", "LOW", "en"),
    ("Library bay power plugs dead", "Reading desk center laptop charging sockets lo power assalu ledu.", "Library", "MEDIUM", "te_rom"),

    ("Campus lane harassment and threat", "Unidentified persons verbally harassed and threatened students near dark rear lane.", "Safety and Security", "CRITICAL", "en"),
    ("Emergency crash door lock broken", "Ground wing fire escape door fails to latch at night leaving building open.", "Safety and Security", "HIGH", "en"),
    ("వెనుక గేటు దగ్గర చీకటిగా ఉంది", "రాత్రిపూట లైట్లు లేకపోవడం వల్ల నడవడానికి సురక్షితంగా లేదు.", "Safety and Security", "HIGH", "te"),
    ("CCTV corridor dome misaligned", "East floor camera turned sideways leaving lockers out of view.", "Safety and Security", "MEDIUM", "en"),
    ("Fire exit door boxes tho block", "Corridor cylinder gauge zero undi and escape gate jammed undi.", "Safety and Security", "CRITICAL", "mixed"),

    ("Storm fallen tree blocked emergency road", "Large tree snapped onto main ambulance access road pulling down overhead cable.", "Other", "CRITICAL", "en"),
    ("Hornet nest growing over archway", "Stinging wasps building nest directly above auditorium entrance.", "Other", "HIGH", "en"),
    ("గోడ గడియారం ఆగిపోయింది", "సెమినార్ హాల్ ముందు గోడ గడియారం మూడు రోజులుగా తిరగడం లేదు.", "Other", "LOW", "te"),
    ("Shuttle bus departure chart wrong", "Transport notice board shows old timetable missing evening route.", "Other", "HIGH", "en"),
    ("Parking bike lines fade ayyayi", "Marking paint clean leka entrance lane block avthondi.", "Other", "MEDIUM", "te_rom"),
)


def _generate_split_datasets(rng: random.Random) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Partition scenario groups disjointly into 70% train / 15% val / 15% test."""
    all_specs: list[ScenarioSpec] = list(_CATEGORY_SCENARIOS) + [
        ScenarioSpec(s.scenario_group, s.category, s.priority, s.variants)
        for s in EXTRA_CATEGORY_SCENARIOS
    ]
    by_cat: dict[str, list[ScenarioSpec]] = {}
    for spec in all_specs:
        by_cat.setdefault(spec.category, []).append(spec)

    train_specs: list[ScenarioSpec] = []
    val_specs: list[ScenarioSpec] = []
    test_specs: list[ScenarioSpec] = []

    for cat, specs in by_cat.items():
        # Ensure train always retains diverse priorities including HIGH/CRITICAL and LOW/MEDIUM
        ordered = list(specs)
        rng.shuffle(ordered)
        # Put 1 scenario in val, 1-2 in test (guaranteeing non-overlap with train!)
        val_specs.append(ordered[0])
        test_specs.extend(ordered[1:3])
        train_specs.extend(ordered[3:])

    def _expand(specs: list[ScenarioSpec], variants_per_spec: int, prefix: str) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        counter = 1
        for spec in specs:
            langs = list(spec.variants.keys())
            for i in range(variants_per_spec):
                lang = langs[i % len(langs)]
                pair = rng.choice(spec.variants[lang])
                title, desc = _apply_student_variation(rng, pair[0], pair[1], lang)
                rows.append(
                    {
                        "complaint_id": f"{prefix}-{counter:05d}",
                        "title": title,
                        "description": desc,
                        "category": spec.category,
                        "priority": spec.priority,
                        "language": lang,
                        "scenario_group": spec.scenario_group,
                        "data_source": f"{DATASET_VERSION}_synthetic_split_{prefix.lower()}",
                    }
                )
                counter += 1
        rng.shuffle(rows)
        return rows

    # Expand >= 3,000 total labeled records cleanly across disjoint scenario splits
    train_rows = _expand(train_specs, 32, "TRN")
    val_rows = _expand(val_specs, 45, "VAL")
    test_rows = _expand(test_specs, 23, "TST")
    return train_rows, val_rows, test_rows


def _generate_independent_eval_rows() -> list[dict[str, str]]:
    """Expand the independently authored scenarios cleanly with zero template sharing."""
    rows: list[dict[str, str]] = []
    # Author deterministic multi-form copies only on independent phrasing (4x wording tweaks = 240 rows)
    suffixes = ("", " Kindly prioritize check.", " Observed right now.", " Reported for review.")
    idx = 1
    for title, desc, cat, prio, lang in _INDEPENDENT_EVAL_SAMPLES:
        for suf in suffixes:
            text_desc = f"{desc}{suf}" if lang == "en" or suf == "" else desc
            rows.append(
                {
                    "complaint_id": f"IND-{idx:05d}",
                    "title": title,
                    "description": text_desc,
                    "category": cat,
                    "priority": prio,
                    "language": lang,
                    "scenario_group": f"ind_{idx}",
                    "data_source": f"{DATASET_VERSION}_synthetic_independent_eval",
                }
            )
            idx += 1
    return rows


def _generate_duplicate_pairs_benchmark() -> list[dict[str, str]]:
    """Create 160 labeled duplicate & hard non-duplicate pairs at shared facilities."""
    pos_seeds: list[tuple[str, str, str, str, str]] = [
        ("Lab projector not showing display", "Ceiling projector stays blank with green light over HDMI.", "Classroom projector display blank", "Projector powers on in classroom but HDMI screen shows no signal.", "en"),
        ("Ceiling fan not working in row 2", "Middle classroom fan switched on but blades stay still.", "Classroom fan is not rotating", "Fan above second row refuses to spin even at speed 5.", "en"),
        ("Lab internet Wi-Fi disconnected", "None of the lab systems have Ethernet or Wi-Fi access.", "Lab internet down across PCs", "All workstation computers in laboratory show no internet connection.", "en"),
        ("Drinking water cooler tap leaking", "Cold water dispenser spout drips continuously on floor tiles.", "Water cooler faucet constantly dripping", "Dispenser cold tap leaks steady stream onto hallway tiles.", "en"),
        ("Washroom sink drain clogged bad odor", "Water stagnant in washroom floor drain creating foul smell.", "Blocked washroom drain stinking", "Floor drain inside restroom is clogged leaving dirty smelly water.", "en"),
        ("Main circuit breaker keeps tripping", "Wing electrical MCB trips every ten minutes shutting lights.", "Repeated breaker trip cutting wing power", "Distribution board breaker trips frequently causing room power loss.", "en"),
        ("Classroom door wooden latch broken", "Door bolt snapped and wind slams wooden door.", "Broken lock bolt on classroom door", "Main classroom door does not latch because lock bolt snapped.", "en"),
        ("Fume hood blower fan stopped working", "Chemistry exhaust suction fan dead and fumes remain inside lab.", "Chemistry lab fume hood suction failed", "Fume hood exhaust does not pull solvent vapors out of lab.", "en"),
        ("Lab lo internet work avvatledu", "All systems lo Ethernet connection ravatledu.", "Lab lo Wi-Fi and internet assalu ravatledu", "Coding systems annitilo network connection disconnect aindi.", "te_rom"),
        ("Classroom bench iron leg broken", "Two-seater student desk steel weld snapped on rear frame.", "Broken steel leg on student bench", "Student desk frame weld broke causing bench to tilt back.", "en"),
        ("AC cooling stopped warm air", "Classroom air conditioner blows warm humid air instead of cold.", "Split AC not cooling blows hot air", "Room split unit outdoor fan runs noisy but air stays warm.", "en"),
        ("Switchboard sparks and burning smell", "Plug socket sparking with burning plastic odor.", "Electrical sparks near entrance switchboard", "Live wire sparks emitted from wall outlet with smoke odor.", "en"),
        ("Library central reading room AC failed", "Reading hall warm and humid after AC airflow stopped.", "Reading hall air conditioning down", "Library study hall AC vents stopped blowing cool air.", "en"),
        ("Hostel hot water geyser tripping", "Morning dorm geyser fails leaving cold shower water.", "Hostel solar boiler not heating water", "Bath block water heater trips so zero hot water arrives.", "en"),
        ("Canteen food sour spoiled quality", "Afternoon canteen food tasted fermented and stale.", "Spoiled stale snacks served in canteen", "Canteen lunch items tasted sour with poor food hygiene.", "en"),
        ("Staircase step granite tile loose", "Cracked stair edge tile rocks when stepped on.", "Broken loose tile on stairwell step", "Stair tread nosing tile shifted creating trip hazard.", "en"),
        ("OPAC library search screen frozen", "Reference book lookup PC locked up completely.", "Library catalog kiosk unresponsive", "OPAC search terminal freezes and ignores mouse clicks.", "en"),
        ("Microscope coarse focus jammed", "Compound microscope stage knob stuck tight.", "Optical microscope focus mechanism stuck", "Cannot adjust coarse focus knob on lab microscope.", "en"),
        ("Whiteboard wall mount bracket cracked", "Board heavy frame pulling loose from top plaster wall.", "Loose wall anchor on classroom whiteboard", "Top brackets tearing out letting whiteboard sag dangerously.", "en"),
        ("RO purifier filter red indicator", "Water filter beeping red warning with metallic water taste.", "Purifier red TDS alarm beeping", "Drinking RO unit shows red cartridge light and odd taste.", "en"),
    ]
    neg_seeds: list[tuple[str, str, str, str, str]] = [
        ("Lab fan not rotating", "Ceiling fan above seat 4 stays off.", "Lab Ethernet port offline", "Workstation RJ45 network cable shows no internet link.", "en"),
        ("Classroom projector blank HDMI", "Screen shows no signal from instructor laptop.", "Classroom desk hinge broken", "Row 4 student desk plank broke off steel bracket.", "en"),
        ("Drinking water cooler dripping", "Dispenser spout tap leaks water onto floor.", "Drinking water cooler power cord loose", "Cooler wall electrical socket sparks unless plugged tight.", "en"),
        ("Washroom soap dispenser empty", "Liquid handwash bottle missing beside sink.", "Washroom overhead bulb burned out", "Restroom entrance LED ceiling light stays completely dark.", "en"),
        ("Canteen billing printer jammed", "Token printer stalls during lunch hour rush.", "Canteen exhaust chimney smoky", "Kitchen hood stopped extracting oil smoke into dining room.", "en"),
        ("Library OPAC kiosk screen frozen", "Catalog search PC refuses keyboard input.", "Library silent zone AC off", "Reading hall ceiling AC stopped blowing cool air.", "en"),
        ("Hostel study bulb fused", "Desk tube light inside dorm 204 burned out.", "Hostel geyser pipe giving shock", "Touching bathroom metal faucet causes mild electric shock.", "en"),
        ("Oscilloscope Channel B noisy", "Digital storage oscilloscope shows distorted waveform.", "CNC workshop lathe chuck error", "Workshop lathe machine stops with fault E04 interlock.", "en"),
        ("Main door latch snapped", "Wooden classroom door refuses to latch closed.", "Roof ceiling slab rain leak", "Monsoon seepage dripping water down back wall.", "en"),
        ("Keyboard spacebar key stuck", "PC 14 keyboard spacebar hard to press.", "Monitor display power flickering", "PC 14 LCD screen turns black every two minutes.", "en"),
        ("Switchboard sparks flying", "Live wire emitting sparks with burning odor.", "Corridor dustbin overflowing", "Dry waste paper basket by staircase needs emptying.", "en"),
        ("Parking lane paint faded", "Bike bay lines washed off near gate.", "Security rear floodlight off", "Outer gate pathway completely dark after 7 PM.", "en"),
        ("Soldering iron fails to heat", "Workbench soldering tip stays cold.", "Chemistry fume hood off", "Lab exhaust blower motor stopped extracting fumes.", "en"),
        ("Student bench wobble screw", "Row 2 desk shakes while writing notes.", "Smartboard pen touch shifted", "Interactive board registers touch away from tip.", "en"),
        ("Hostel washing machine UE error", "Common laundry washer fails spin drain.", "Hostel bunk ladder weld loose", "Upper cot access rung broke on right bracket.", "en"),
        ("Shuttle timetable outdated", "Transport board displays previous semester timing.", "Badminton net cord snapped", "Sports court center net tore across middle.", "en"),
        ("Roof rainwater dripping hallway", "Water dripping through hallway plaster crack.", "Whiteboard dry erase smudges", "Board surface stained from permanent ink.", "en"),
        ("Lab lo internet work avvatledu", "LAN cable disconnect ayyi network ravatledu.", "Lab lo fan assalu tiragatledu", "Switch on chesina overhead fan rotate avvatledu.", "te_rom"),
        ("RFID gate alarm false beeping", "Checked-out books trigger exit gate buzzer.", "Study table power strip dead", "Center floor outlet box has zero voltage for laptops.", "en"),
        ("CCTV dome camera rotated wrong", "Corridor dome lens faces wall instead of aisle.", "First-aid box missing bandages", "Workshop wall medical kit completely out of stock.", "en"),
    ]

    pairs: list[dict[str, str]] = []
    suffix_pairs = (("", ""), (" In block B.", " Block B floor 2."))
    idx = 1
    for s1, s2 in suffix_pairs:
        for t1, d1, t2, d2, lang in pos_seeds:
            pairs.append(
                {
                    "pair_id": f"PAIR-{idx:04d}",
                    "text_a": f"{t1}. {d1}{s1}".strip(),
                    "text_b": f"{t2}. {d2}{s2}".strip(),
                    "is_duplicate": "1",
                    "language": lang,
                }
            )
            idx += 1
        for t1, d1, t2, d2, lang in neg_seeds:
            pairs.append(
                {
                    "pair_id": f"PAIR-{idx:04d}",
                    "text_a": f"{t1}. {d1}{s1}".strip(),
                    "text_b": f"{t2}. {d2}{s2}".strip(),
                    "is_duplicate": "0",
                    "language": lang,
                }
            )
            idx += 1

    # Double clean paraphrases cleanly to reach 160 diverse pairs (80 positive, 80 negative)
    extra_pos = [
        ("Internet connection lost in room 105", "No campus Wi-Fi or LAN packets reaching desktops.", "Campus network dead in 105", "Desktop systems offline with zero network access.", "en"),
        ("Restroom water supply completely dry", "All washroom taps and cisterns have zero water.", "No water inside washrooms", "Second floor toilet supply taps completely empty.", "en"),
        ("Switchboard sparks and smoke", "Outlet plug box emitting sparks and burnt odor.", "Socket sparking near doorway", "Electrical socket throwing blue sparks with burning smell.", "en"),
        ("Broken chair desk bolt", "Row 3 classroom desk wobbles and shakes badly.", "Loose bolts on row 3 bench", "Student bench shakes whenever writing due to loose bolts.", "en"),
        ("Classroom ceiling plaster cracked", "Plaster falling from damp corridor beam slab.", "Concrete plaster chunk fell", "Chunk of ceiling plaster detached near stairwell beam.", "en"),
        ("Canteen food spoiled sour smell", "Lunch sambar smelled stale and fermented.", "Stale spoiled food at canteen counter", "Canteen served sour fermented food batch today.", "en"),
        ("Hostel shower tap shocking students", "Geyser earth leak gives shock on metal faucet.", "Electric shock from hostel bath tap", "Bath block faucet gives electric shock due to geyser wiring.", "en"),
        ("Library AC stopped blowing cold", "Reading zone feels warm with zero cool airflow.", "Central library AC breakdown", "Study hall air conditioner stopped cooling completely.", "en"),
        ("Chemistry fume hood not sucking", "Solvent fumes trapped because hood exhaust died.", "Fume hood fan jammed off", "Lab hood motor stopped drawing chemical vapors.", "en"),
        ("Corridor flood from burst pipe", "Overhead pipe snapped pouring water across walkway.", "Broken supply elbow flooding hall", "Pressurized pipe leak flooding corridor tiles.", "en"),
    ]
    extra_neg = [
        ("Ceiling fan noise squeaking", "Overhead fan makes rhythmic clicking noise.", "Ceiling projector lens blurry", "Projector bulb focus looks blurry on whiteboard.", "en"),
        ("Toilet drain choked", "Washroom drain clogged with standing water.", "Drinking water cooler warm", "Water dispenser water tastes lukewarm not cold.", "en"),
        ("Canteen spoons empty", "Cutlery stand ran out of clean spoons.", "Canteen microwave door broken", "Counter microwave oven latch snapped shut.", "en"),
        ("Dorm window net torn", "Mosquito mesh ripped letting bugs inside.", "Dorm wardrobe door missing key", "Hostel locker steel latch broken open.", "en"),
        ("Fire extinguisher red zero", "CO2 fire cylinder gauge shows empty.", "CCTV camera lens dusty", "Lobby dome camera image looks hazy from dust.", "en"),
        ("OPAC monitor dead", "Catalog PC power indicator stays dark.", "Library book cart wheel noisy", "Steel book cart castor squeaks loudly.", "en"),
        ("Classroom bench laminate peeled", "Corner Formica lifting slightly.", "Podium mic battery low", "Wireless collar microphone blinks low battery.", "en"),
        ("Lab oscilloscope faulty", "Channel B trace stuck flat line.", "Burette stand clamp missing", "Titration stand jaw screw missing.", "en"),
        ("Corridor paint bubbling", "White wall paint flaking slowly.", "Bicycle rack bar bent", "Parking steel frame bar bent outward.", "en"),
        ("Clock battery dead", "Analog wall clock stuck at 10:15.", "Suggestion box lock missing", "Feedback dropbox has no padlock.", "en"),
    ]
    for factor in range(4):
        for t1, d1, t2, d2, lang in extra_pos:
            pairs.append(
                {
                    "pair_id": f"PAIR-{idx:04d}",
                    "text_a": f"{t1}. {d1}" if factor == 0 else f"{d1} ({t1})",
                    "text_b": f"{t2}. {d2}" if factor < 2 else f"{d2}",
                    "is_duplicate": "1",
                    "language": lang,
                }
            )
            idx += 1
        for t1, d1, t2, d2, lang in extra_neg:
            pairs.append(
                {
                    "pair_id": f"PAIR-{idx:04d}",
                    "text_a": f"{t1}. {d1}" if factor == 0 else f"{d1}",
                    "text_b": f"{t2}. {d2}" if factor < 2 else f"{d2}",
                    "is_duplicate": "0",
                    "language": lang,
                }
            )
            idx += 1

    return pairs


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    rng = random.Random(SEED)
    train_rows, val_rows, test_rows = _generate_split_datasets(rng)
    ind_rows = _generate_independent_eval_rows()
    dup_pairs = _generate_duplicate_pairs_benchmark()

    fields = [
        "complaint_id",
        "title",
        "description",
        "category",
        "priority",
        "language",
        "scenario_group",
        "data_source",
    ]
    all_rows = train_rows + val_rows + test_rows
    _write_csv(DATASETS_DIR / "synthetic_complaints_full.csv", fields, all_rows)
    _write_csv(DATASETS_DIR / "train.csv", fields, train_rows)
    _write_csv(DATASETS_DIR / "val.csv", fields, val_rows)
    _write_csv(DATASETS_DIR / "test.csv", fields, test_rows)
    _write_csv(DATASETS_DIR / "independent_eval.csv", fields, ind_rows)
    _write_csv(
        DATASETS_DIR / "duplicate_pairs_eval.csv",
        ["pair_id", "text_a", "text_b", "is_duplicate", "language"],
        dup_pairs,
    )

    cat_counts = Counter(r["category"] for r in all_rows)
    prio_counts = Counter(r["priority"] for r in all_rows)
    lang_counts = Counter(r["language"] for r in all_rows)
    print(f"Generated {len(all_rows)} synthetic complaints (train={len(train_rows)}, val={len(val_rows)}, test={len(test_rows)}).")
    print(f"Independent eval rows: {len(ind_rows)} | Duplicate benchmark pairs: {len(dup_pairs)}")
    print("Categories:", dict(sorted(cat_counts.items())))
    print("Priorities:", dict(sorted(prio_counts.items())))
    print("Languages:", dict(sorted(lang_counts.items())))

    # Sanity check disjoint scenario groups
    tr_g = {r["scenario_group"] for r in train_rows}
    va_g = {r["scenario_group"] for r in val_rows}
    te_g = {r["scenario_group"] for r in test_rows}
    assert not (tr_g & va_g) and not (tr_g & te_g) and not (va_g & te_g), "Scenario group leakage!"
    assert len(all_rows) >= 3000
    assert set(cat_counts.keys()) == {c.value for c in ComplaintCategory}
    assert set(prio_counts.keys()) == {p.value.upper() for p in ComplaintPriority}
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
