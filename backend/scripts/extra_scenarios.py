"""Additional scenario groups imported cleanly by generate_training_data.py to broaden domain vocabulary."""

# This module keeps extra scenarios modular cleanly while remaining strictly synthetic.
from dataclasses import dataclass


@dataclass(frozen=True)
class ExtraScenario:
    scenario_group: str
    category: str
    priority: str
    variants: dict[str, tuple[tuple[str, str], ...]]


EXTRA_CATEGORY_SCENARIOS: tuple[ExtraScenario, ...] = (
    # Electrical extra breadth
    ExtraScenario("elec_x1", "Electrical", "MEDIUM", {
        "en": (("Corridor LED panel keeps dimming", "Overhead ceiling panel LED lights flicker dim and shut off intermittently during classes."),),
        "te": (("కారిడార్ ఎల్‌ఈడీ లైట్ ఆరిపోతోంది", "సీలింగ్ ఎల్‌ఈడీ ప్యానెల్ లైట్ మధ్యమధ్యలో ఆరి మళ్లీ వెలుగుతోంది."),),
        "te_rom": (("Corridor LED panel light flicker avthondi", "Overhead ceiling light maddhya lo off ayyi malli on avthondi."),),
        "mixed": (("Corridor LED light intermittent flicker", "Ceiling fixture current fluctuation laaga blink avthondi."),),
    }),
    ExtraScenario("elec_x2", "Electrical", "CRITICAL", {
        "en": (("Power plug sparking loudly near student bench", "Damaged extension board socket emitting hot sparks and acrid electrical smoke."),),
        "te": (("ప్లగ్ బోర్డ్ నుండి మంటలు మరియు స్పార్క్స్", "ఎక్స్‌టెన్షన్ పవర్ సాకెట్ నుండి తీవ్రమైన స్పార్క్స్ మరియు పొగ వస్తున్నాయి."),),
        "te_rom": (("Plug socket nundi electric sparks smoke", "Switchboard socket lo sparks vachi shock hazard kanipistondi."),),
        "mixed": (("Desk power socket lo heavy sparking", "Electrical wire burning smoke bayataki vasthondi immediate main off kavali."),),
    }),
    # IT & Internet extra breadth
    ExtraScenario("it_x1", "IT and Internet", "MEDIUM", {
        "en": (("Lab monitor flickers green lines", "Workstation LCD screen displays horizontal lines and goes blank over VGA port."),),
        "te": (("ల్యాబ్ మానిటర్ తెర కదులుతోంది", "కంప్యూటర్ స్క్రీన్ పై ఆకుపచ్చ గీతలు వచ్చి బొమ్మ పోతోంది."),),
        "te_rom": (("Lab computer monitor screen blank", "Workstation display green lines vachi signal pothondi."),),
        "mixed": (("Desktop monitor display flicker HDMI/VGA issue", "Screen cable adjust chesina black screen avthondi."),),
    }),
    ExtraScenario("it_x2", "IT and Internet", "HIGH", {
        "en": (("Entire lab Wi-Fi router down no internet", "All wireless access points and LAN wall ports show no DNS or internet connectivity."),),
        "te": (("మొత్తం ల్యాబ్ వైఫై నెట్ పనిచేయడం లేదు", "అన్ని కంప్యూటర్లు మరియు వైఫై రౌటర్లు ఇంటర్నెట్ కనెక్షన్ ఇవ్వడం లేదు."),),
        "te_rom": (("Motham lab internet router down", "Wi-Fi mariyu LAN cable internet assalu connect avvatledu all PCs offline."),),
        "mixed": (("Computer block Wi-Fi router completely offline", "No internet access across workstations students coding lab stopped."),),
    }),
    # Lab equipment extra breadth
    ExtraScenario("lab_x1", "Laboratory Equipment", "MEDIUM", {
        "en": (("Function generator frequency knob slips", "Waveform signal generator amplitude dial jumps wildly during circuit testing."),),
        "te": (("సిగ్నల్ జనరేటర్ నాబ్ సరిగ్గా లేదు", "ల్యాబ్ ఫంక్షన్ జనరేటర్ వోల్టేజ్ నాబ్ తిప్పినా రీడింగ్ సరిగ్గా రావడం లేదు."),),
        "te_rom": (("Function generator waveform reading wrong", "Bench electronics signal knob jump avthondi correct frequency ravatledu."),),
        "mixed": (("Lab signal generator dial faulty", "Oscilloscope test waveform steady ga ravatledu."),),
    }),
    ExtraScenario("lab_x2", "Laboratory Equipment", "HIGH", {
        "en": (("Microscope illumination bulb dead across bench", "Halogen stage lamp inside microbiology microscopes stopped lighting specimens."),),
        "te": (("మైక్రోస్కోప్ లైట్ వెలగడం లేదు", "బయాలజీ ల్యాబ్ మైక్రోస్కోప్ కింద బల్బ్ వెలగక స్లైడ్ కనిపించడం లేదు."),),
        "te_rom": (("Lab microscope bulb off aindi", "Stage illumination light ravatledu specimen observe cheyataniki ledu."),),
        "mixed": (("Bio lab microscope lamp dead", "Multiple microscopes lo halogen bulb work avvatledu lab exam stuck."),),
    }),
    # Water supply extra breadth
    ExtraScenario("water_x1", "Water Supply", "MEDIUM", {
        "en": (("Restroom washbasin tap dripping steadily", "Tap spindle washer worn causing constant drinking and sink water trickle."),),
        "te": (("వాష్‌బేసిన్ కుళాయి నీరు కారుతోంది", "కుళాయి తిప్పి మూసినా నీరు బొట్లుగా కారుతూ వృథా అవుతోంది."),),
        "te_rom": (("Washbasin tap tight chesina drip avthondi", "Sink tap lo water nonstop drop avthondi washer change cheyali."),),
        "mixed": (("Sink faucet leaking steadily", "Water tap completely off chesina kuda leak aagatledu."),),
    }),
    ExtraScenario("water_x2", "Water Supply", "HIGH", {
        "en": (("Overhead tank dry zero drinking water", "Drinking water coolers and washroom overhead supply completely empty since 9 AM."),),
        "te": (("తాగునీరు మరియు వాష్‌రూమ్‌లలో నీరు లేదు", "ట్యాంకు ఖాళీ అవ్వడంతో తాగునీటి కూలర్లలో చుక్క నీరు రావడం లేదు."),),
        "te_rom": (("Water coolers lo assalu drinking water ledu", "Block water tank dry ayyi taps and coolers lo zero supply undi."),),
        "mixed": (("Campus water cooler & taps dry", "No drinking water available on entire wing immediate supply kavali."),),
    }),
    # Cleanliness extra breadth
    ExtraScenario("clean_x1", "Cleanliness and Sanitation", "HIGH", {
        "en": (("Toilet stall choked overflowing dirty water", "Washroom drainage pipe completely blocked causing foul sewage water smell across corridor."),),
        "te": (("టాయిలెట్ డ్రైనేజీ మూసుకుపోయి వాసన", "వాష్‌రూమ్ పైపు బ్లాక్ అయి మురికి నీరు మరియు భరించలేని వాసన వస్తోంది."),),
        "te_rom": (("Toilet drain block ayyi dirty water stink", "Washroom floor meeda foul sewage smell heavy ga vasthondi."),),
        "mixed": (("Restroom drain blocked heavy foul odor", "Housekeeping sanitization and drain plunger urgent ga kavali."),),
    }),
    ExtraScenario("clean_x2", "Cleanliness and Sanitation", "LOW", {
        "en": (("Dusty chalk ledge needs light wipe", "Fine chalk dust settled lightly around rear corner sill."),),
        "te": (("కిటికీ అంచుపై కొద్దిగా దుమ్ము", "వెనుక కిటికీ అంచుపై కొంచెం సుద్ద పొడి మరియు దుమ్ము ఉంది."),),
        "te_rom": (("Window sill meda konchem dust", "Back corner dust wipe chesthe clean ga untundi."),),
        "mixed": (("Back window sill slightly dusty", "Minor dusting during routine sweep would clean it."),),
    }),
    # Classroom Furniture extra breadth
    ExtraScenario("furn_x1", "Classroom Furniture", "HIGH", {
        "en": (("Two wooden desks collapsed under weight", "Corridor row bench joints snapped completely leaving sharp iron brackets exposed."),),
        "te": (("బెంచీ చెక్క విరిగి ఇనుప అంచు బయటపడింది", "క్లాస్‌రూమ్ బెంచీ కీళ్లు విరిగి ఇనుప రాడ్ బయటకు వచ్చింది."),),
        "te_rom": (("Student desk wooden top virigipoyindi", "Bench frame weld crack ayyi iron bracket sharp ga bayataki vachindi."),),
        "mixed": (("Bench wooden plank broken iron edge sharp", "Students sit avvataniki ledu urgent furniture repair kavali."),),
    }),
    ExtraScenario("furn_x2", "Classroom Furniture", "LOW", {
        "en": (("Loose backrest screw on seminar chair", "Seat 11 backrest plastic shell wiggles slightly because rear screw needs tightening."),),
        "te": (("కుర్చీ వెనుక స్క్రూ వదులుగా ఉంది", "సెమినార్ హాల్ సీట్ 11 వెనుక భాగం కొంచెం కదులుతోంది."),),
        "te_rom": (("Seminar chair back screw loose undi", "Seat 11 backrest konchem shake avthondi."),),
        "mixed": (("Seminar chair 11 backrest screw loose", "Minor Allen key tightening fixes it completely."),),
    }),
    # Infrastructure extra breadth
    ExtraScenario("infra_x1", "Infrastructure", "MEDIUM", {
        "en": (("Window sliding track jammed bent", "Aluminum sliding classroom window frame bent preventing ventilation opening."),),
        "te": (("కిటికీ స్లైడింగ్ పట్టా వంగింది", "క్లాస్‌రూమ్ అల్యూమినియం కిటికీ పట్టా వంగి తెరుచుకోవడం లేదు."),),
        "te_rom": (("Classroom sliding window track jam aindi", "Window glass frame bend ayyi air ventilation ki open avvatledu."),),
        "mixed": (("Aluminum sliding window frame jammed", "Corridor window stuck completely shut repair needed."),),
    }),
    ExtraScenario("infra_x2", "Infrastructure", "CRITICAL", {
        "en": (("Roof plaster falling near doorway", "Cracked concrete soffit beam dropping heavy plaster chunks above entrance."),),
        "te": (("ద్వారం పైన సిమెంట్ పైకప్పు ఊడి పడుతోంది", "బీమ్ సిమెంట్ పగిలి పెద్ద ముక్కలు ప్రవేశ ద్వారం వద్ద పడుతున్నాయి."),),
        "te_rom": (("Entrance ceiling plaster collapse hazard", "Roof concrete beam crack ayyi pedda pieces kindha paduthunnayi."),),
        "mixed": (("Doorway ceiling beam crack and falling plaster", "Severe structural collapse danger immediately cordon corridor."),),
    }),
    # Canteen extra breadth
    ExtraScenario("cant_x1", "Canteen", "HIGH", {
        "en": (("Unsanitary cockroaches near canteen counter", "Observed pests around food serving trays and unwashed floor sink drain."),),
        "te": (("క్యాంటీన్‌లో పరిశుభ్రత లోపం మరియు పురుగులు", "ఆహార కౌంటర్ దగ్గర అపరిశుభ్రంగా ఉండి పురుగులు తిరుగుతున్నాయి."),),
        "te_rom": (("Canteen food counter deggara hygiene ledu", "Serving trays pakkana insects and dirty sink drain kanipistunnayi."),),
        "mixed": (("Canteen food counter unhygienic pests", "Food quality and sanitation inspection immediately kavali."),),
    }),
    ExtraScenario("cant_x2", "Canteen", "LOW", {
        "en": (("Dining hall wall menu board light dim", "Small display bulb over tea stall menu looks dim."),),
        "te": (("క్యాంటీన్ మెనూ లైటు తక్కువగా ఉంది", "టీ స్టాల్ బోర్డు పైన చిన్న బల్బ్ మసకగా ఉంది."),),
        "te_rom": (("Tea counter menu board bulb dim", "Menu light konchem dull ga undi."),),
        "mixed": (("Tea stall menu display bulb dim", "Minor visibility issue at break counter."),),
    }),
    # Hostel extra breadth
    ExtraScenario("host_x1", "Hostel", "HIGH", {
        "en": (("Hostel corridor roof water flooding dorms", "Blocked balcony rainwater pipe pushing water inside hostel sleeping rooms."),),
        "te": (("హాస్టల్ గదులలోకి వర్షపు నీరు వస్తోంది", "బాల్కనీ పైపు మూసుకుపోయి హాస్టల్ గదుల లోపలికి నీరు వస్తోంది."),),
        "te_rom": (("Hostel dorm room loki water vasthondi", "Balcony rain pipe block ayyi beds near floor wet aindi."),),
        "mixed": (("Hostel room flooding from balcony drain", "Dormitory rooms wet ayyayi urgent plumbing and drying kavali."),),
    }),
    ExtraScenario("host_x2", "Hostel", "CRITICAL", {
        "en": (("Dorm bathroom hot water wire sparking", "Submerged heating coil wire sparks inside hostel bathroom causing shock risk."),),
        "te": (("హాస్టల్ బాత్‌రూమ్ హీటర్ వైర్ స్పార్క్", "హాస్టల్ స్నానపు గది హీటర్ వైరు నుండి స్పార్క్స్ మరియు షాక్ ప్రమాదం ఉంది."),),
        "te_rom": (("Hostel geyser wire sparks and shock", "Bathroom water heater cable nundi fire sparks vasthunnayi danger."),),
        "mixed": (("Dorm bathroom water heater short circuit shock", "Immediate electrical disconnection needed fire risk."),),
    }),
    # Library extra breadth
    ExtraScenario("lib_x1", "Library", "MEDIUM", {
        "en": (("Barcode scanner failing at issue desk", "Circulation laser scanner fails to read student ID cards smoothly."),),
        "te": (("లైబ్రరీ బార్‌కోడ్ స్కానర్ పనిచేయడం లేదు", "పుస్తకాల ఇష్యూ కౌంటర్ వద్ద స్కానర్ ఐడీ కార్డులు రీడ్ చేయడం లేదు."),),
        "te_rom": (("Library issue counter scanner fail avthondi", "Book barcode scan chesetappudu red beam read avvatledu."),),
        "mixed": (("Library circulation barcode scanner glitch", "Students ID card scan slow ayyi queue line peruguthondi."),),
    }),
    ExtraScenario("lib_x2", "Library", "HIGH", {
        "en": (("Library power cut backup UPS dead", "Quiet study reading room pitch dark after grid dip because library backup tripped."),),
        "te": (("లైబ్రరీలో కరెంట్ పోయి చీకటిగా ఉంది", "ప్రధాన విద్యుత్ పోయినప్పుడు లైబ్రరీ బ్యాకప్ ఆన్ అవ్వలేదు."),),
        "te_rom": (("Library reading room UPS backup off aindi", "Power cut lo full study hall dark aindi."),),
        "mixed": (("Central library emergency lighting UPS failed", "Evening reading zone completely dark examine prep halted."),),
    }),
    # Safety & Security extra breadth
    ExtraScenario("safe_x1", "Safety and Security", "CRITICAL", {
        "en": (("Stalking and threatening behavior near hostel gate", "Two strangers threatened students outside parking exit; security patrol absent."),),
        "te": (("హాస్టల్ గేటు దగ్గర బెదిరింపులు", "గుర్తుతెలియని వ్యక్తులు విద్యార్థులను వెంబడించి బెదిరించారు."),),
        "te_rom": (("Hostel parking gate lo threatening harassment", "Strangers students ni follow ayyi threaten chesaru urgent security kavali."),),
        "mixed": (("Urgent stalking and threat near gate", "Immediate campus security patrol intervention required."),),
    }),
    ExtraScenario("safe_x2", "Safety and Security", "LOW", {
        "en": (("Visitor pass register desk sign loose", "Sign sticker on security check post desk curling slightly."),),
        "te": (("సెక్యూరిటీ డెస్క్ స్టిక్కర్ ఊడింది", "గేట్ వద్ద సందర్శకుల పట్టిక స్టిక్కర్ అంచు ఊడింది."),),
        "te_rom": (("Security desk visitor sign curling", "Gate post table label sticker konchem oodindi."),),
        "mixed": (("Security gate visitor sign sticker peeling", "Small tape re-stick needed on front desk."),),
    }),
    # Other extra breadth
    ExtraScenario("oth_x1", "Other", "MEDIUM", {
        "en": (("Campus courier parcel locker latch stiff", "Student parcel dropbox steel door hinge squeaks and binds."),),
        "te": (("పార్శిల్ లాకర్ తలుపు పట్టేసింది", "విద్యార్థుల పోస్టల్ లాకర్ తలుపు తెరవడం కష్టంగా ఉంది."),),
        "te_rom": (("Campus parcel locker door jam", "Courier dropbox latch open cheyadaniki tight ga undi."),),
        "mixed": (("Student parcel dropbox latch tight", "Admin office hallway locker lock lube kavali."),),
    }),
    ExtraScenario("oth_x2", "Other", "LOW", {
        "en": (("Notice glass showcase key misplaced", "Department corridor display case sliding glass needs spare latch alignment."),),
        "te": (("నోటీసు అద్దాల పెట్టె తాళం కదలట్లేదు", "కారిడార్ నోటీసు గ్లాసు కేసు కొంచెం సర్దాలి."),),
        "te_rom": (("Notice showcase sliding glass loose", "Corridor display cabinet latch konchem adjust cheyali."),),
        "mixed": (("Corridor display glass cabinet small alignment", "Routine admin facility upkeep item."),),
    }),
)
