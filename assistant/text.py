"""Text helpers: tokenising, a light stemmer, stop words and the small synonym table.

Everything here is plain Python, so every retrieval decision can be explained.
"""
from __future__ import annotations

import re

# Words that carry no topic: question words, auxiliaries and very common office words.
STOP = set("""
a an the is are was were be been am do does did doing done can could may might will would shall should must
i me my mine we our us you your he she they them their it its this that these those there here
what which who whom whose when where why how whether if then than so also just only very
of in on at to for from by with about into over under per as or and not no any some each every
get gets got getting have has had having take takes taken give gives given need needs want wants
much many long more most less least big high low
am pm tell please know say said let ok okay yes
employee employees company tarangini softworks handbook policy policies rule rules
allowed allow allows eligible entitled entitle use used using paid
often after before only same regular staff everybody everyone permitted percent percentage provide provides provided offer offers another maximum minimum max min value money away during during within around approximately exactly really actually
""".split())

# Query word -> extra handbook words it can mean. The handbook is written once, so a small table is enough.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "wfh": ("work", "home", "hybrid"), "remote": ("home", "hybrid"), "remotely": ("home", "hybrid"),
    "hybrid": ("home",), "telecommute": ("home",),
    "resign": ("notice", "resignation"), "resigning": ("notice", "resignation"), "quit": ("notice", "resignation"),
    "quitting": ("notice", "resignation"), "terminate": ("notice",), "terminated": ("notice",), "fired": ("notice",),
    "vacation": ("earned", "leave"), "pto": ("leave",), "holiday": ("holidays", "public"), "vacations": ("earned", "leave"),
    "sick": ("sick",), "ill": ("sick",), "illness": ("sick",), "unwell": ("sick",), "fever": ("sick",),
    "doctor": ("medical", "certificate"), "mediclaim": ("health", "insurance"),
    "medical": ("health", "sick"), "hospital": ("health", "insurance"), "hospitalisation": ("health", "insurance"),
    "wedding": ("marriage",), "married": ("marriage",), "marry": ("marriage",), "honeymoon": ("marriage",),
    "death": ("bereavement",), "died": ("bereavement",), "dies": ("bereavement",), "funeral": ("bereavement",),
    "passed": ("bereavement",), "demise": ("bereavement",),
    "pregnant": ("maternity",), "pregnancy": ("maternity",), "delivery": ("maternity",), "baby": ("maternity", "paternity"),
    "father": ("parents", "paternity"), "mother": ("parents", "maternity"), "dad": ("parents", "paternity"), "mom": ("parents", "maternity"), "mum": ("parents", "maternity"), "son": ("children",), "daughter": ("children",), "brother": ("brothers",), "sister": ("sisters",), "dies": ("bereavement",), "dead": ("bereavement",), "friend": ("referral",), "friends": ("referral",), "serve": ("notice",), "serving": ("notice",), "stipend": ("allowance",), "present": ("gifts",), "vendor": ("gifts",), "monthly": ("month",), "newborn": ("maternity", "paternity"),
    "unpaid": ("without", "pay", "lwp"), "lop": ("without", "pay", "lwp"), "lwp": ("without", "pay"),
    "boss": ("manager",), "supervisor": ("manager",), "managers": ("manager",),
    "engineer": ("software",), "engineers": ("software",), "developer": ("software",), "developers": ("software",),
    "programmer": ("software",), "coder": ("software",), "sde": ("software",), "dev": ("software",),
    "computer": ("laptop",), "pc": ("laptop",), "notebook": ("laptop",), "ram": ("memory", "laptop"),
    "memory": ("laptop",), "gb": ("memory",),
    "phone": ("mobile",), "cellphone": ("mobile",), "smartphone": ("mobile",),
    "stipend": ("allowance",), "reimburse": ("claim", "reimbursed"), "reimbursement": ("claim", "reimbursed"),
    "refund": ("claim", "reimbursed"), "reimbursed": ("claim",),
    "wifi": ("internet",), "broadband": ("internet",),
    "taxi": ("travel",), "cab": ("travel",), "flight": ("flights", "travel"), "fly": ("flights", "travel"),
    "flying": ("flights", "travel"), "train": ("trains", "travel"), "airfare": ("flights",),
    "abroad": ("international", "outside"), "overseas": ("international", "outside"), "foreign": ("international",),
    "trip": ("travel",), "tour": ("travel",), "dollar": ("international",), "usd": ("international", "dollars"),
    "daily": ("daily",), "per-diem": ("daily", "allowance"), "perdiem": ("daily", "allowance"), "food": ("daily", "allowance"),
    "pf": ("provident", "fund"), "epf": ("provident", "fund"), "ctc": ("cost", "company"),
    "wage": ("salary",), "wages": ("salary",), "pay": ("salary",), "payday": ("salary", "paid"),
    "payslip": ("payslips",), "increment": ("performance", "review"), "appraisal": ("performance", "review"),
    "rating": ("performance", "review", "ratings"), "review": ("performance",),
    "refer": ("referral",), "referring": ("referral",), "referred": ("referral",),
    "confirmed": ("probation", "confirmed"), "confirmation": ("probation", "confirmed"),
    "joining": ("joining", "joins"), "joiner": ("joining", "joiners"), "joiners": ("joining", "joiners"),
    "new": ("joiner", "joining"), "intern": ("interns",), "interns": ("intern",),
    "grievance": ("grievance",), "complaint": ("grievance", "harassment", "complaints"), "complain": ("grievance",),
    "harassed": ("harassment",), "bullying": ("harassment",), "posh": ("harassment", "internal", "committee"),
    "fraud": ("reporting", "concerns"), "bribe": ("reporting", "gifts"), "whistleblower": ("reporting", "concerns"),
    "gift": ("gifts",), "present": ("gifts",), "gifts": ("gift",),
    "password": ("passwords",), "rotate": ("changed",), "length": ("characters",),
    "phishing": ("security", "incident"), "hack": ("security", "incident"),
    "damage": ("damaged",), "repair": ("damaged",),
    "buy": ("buying", "buyback"), "purchase": ("buying",), "sell": ("buying",),
    "course": ("certifications", "learning"), "courses": ("certifications", "learning"),
    "certification": ("certifications", "learning"), "training": ("learning", "mandatory"), "learn": ("learning",),
    "exam": ("certifications",), "mentor": ("mentors",), "buddy": ("buddies",),
    "transfer": ("internal", "move"), "internal": ("job", "moves"), "move": ("moves",), "promotion": ("job",),
    "relieving": ("relieving", "letter"), "experience": ("letter",), "settlement": ("settlement",),
    "fnf": ("full", "final", "settlement"), "gratuity": ("gratuity",),
    "tax": ("income", "tax"), "form16": ("form", "16"), "investment": ("income", "tax", "declarations"),
    "saturday": ("weekend", "weekly"), "sunday": ("weekend", "weekly"), "weekend": ("weekly", "offs", "compensatory"),
    "comp-off": ("compensatory",), "compoff": ("compensatory",),
    "night": ("night", "shift"), "shift": ("night",), "cab-home": ("cab",),
    "late": ("late",), "attendance": ("attendance",), "punch": ("attendance",), "swipe": ("attendance",),
    "hours": ("hours",), "timing": ("hours",), "timings": ("hours",), "shifts": ("shift",),
    "dress": ("dress",), "attire": ("dress",), "jeans": ("dress",), "clothes": ("dress",),
    "id": ("card",), "badge": ("card",), "visitor": ("visitors",), "guest": ("visitors",), "guests": ("visitors",),
    "meeting": ("meeting",), "desk": ("desks",), "pantry": ("pantry",), "tea": ("pantry",), "coffee": ("pantry",),
    "drill": ("fire",), "drills": ("fire",), "evacuation": ("fire",), "emergency": ("emergency",),
    "visa": ("visa",), "passport": ("visa",),
    "name": ("name",), "address": ("details",), "bank": ("bank",), "letter": ("letters",), "certificate": ("letters",),
    "paper": ("printing",), "print": ("printing",), "recycle": ("electronics",), "e-waste": ("electronics",),
    "carpool": ("getting", "work"), "bicycle": ("getting", "work", "cycle"), "commute": ("getting", "work"),
    "deputation": ("deputation",), "client": ("client",), "onsite": ("client", "site"), "site": ("client",),
    "exception": ("exceptions",), "promised": ("exceptions", "promise"), "verbally": ("exceptions", "promise"),
    "colleague": ("exceptions",), "law": ("law",), "legal": ("law",),
    "abbreviation": ("abbreviations",), "meaning": ("abbreviations",), "stands": ("abbreviations",), "stand": ("abbreviations",),
    "cl": ("casual",), "el": ("earned",), "sl": ("sick",), "casual": ("casual",), "earned": ("earned",),
    "encash": ("paid", "payout", "encashed"), "encashment": ("paid", "payout", "encashed"), "cashout": ("payout",),
    "carryover": ("carry", "forward"), "carried": ("carry", "forward"), "forward": ("carry",),
    "expire": ("lapse", "lapses"), "expires": ("lapse", "lapses"), "lapse": ("lapses",),
    "internet": ("internet",), "chair": ("chair", "desk"), "furniture": ("chair", "desk"),
    "parents": ("parents",), "parent": ("parents",), "inlaws": ("parents",), "spouse": ("spouse",),
    "wife": ("spouse",), "husband": ("spouse",), "kids": ("children",), "kid": ("children",), "child": ("children",),
    "dependents": ("spouse", "children"), "dependants": ("spouse", "children"), "family": ("spouse", "children"),
    "insured": ("insurance",), "cover": ("insurance",), "coverage": ("insurance",), "accident": ("accident",),
    "life": ("life",), "checkup": ("check-up",), "check-up": ("check",), "counselling": ("assistance", "programme"),
    "therapy": ("assistance", "programme"), "eap": ("assistance", "programme"), "stress": ("assistance", "wellbeing"),
    "disability": ("adjustments",), "disabled": ("adjustments",), "festival": ("religious", "observance"),
    "grandfather": ("grandparent",), "grandmother": ("grandparent",), "grandparent": ("grandparent",), "grandparents": ("grandparent",),
    "grandpa": ("grandparent",), "grandma": ("grandparent",), "absent": ("leave",), "absence": ("leave",), "off": ("leave",),
    "credited": ("paid", "salary"), "deposited": ("paid", "salary"), "credit": ("paid", "salary"),
    "dubai": ("india",), "usa": ("india",), "uk": ("india",), "singapore": ("india",),
    "london": ("india",), "america": ("india",), "europe": ("india",), "country": ("india",),
    "countries": ("india",), "stands": ("abbreviations",), "stand": ("abbreviations",), "everybody": ("everyone",),
    "moonlighting": ("outside", "freelancing"), "freelance": ("outside", "freelancing"), "freelancing": ("outside",),
    "row": ("stretch",), "consecutive": ("stretch",), "consecutively": ("stretch",), "continuous": ("stretch",), "together": ("stretch",),
    "limit": ("limit",), "cap": ("limit",), "ceiling": ("limit",), "newly": ("new", "joiners"),
    "diwali": ("floating",), "dussehra": ("floating",), "eid": ("floating",), "christmas": ("public",),
}

_NUM = re.compile(r"(?<=\d),(?=\d)")
_WORD = re.compile(r"[a-z0-9]+(?:[-&'][a-z0-9]+)*")
QUERY_TYPOS = {"rotat": "rotate", "passward": "password", "passwards": "passwords"}


def normalise(text: str) -> str:
    """Lower case, drop the rupee sign and commas inside numbers ('₹4,500' -> ' 4500')."""
    text = text.lower().replace("₹", " ")
    text = _NUM.sub("", text)
    return text.replace("’", "'")


def stem(word: str) -> str:
    """A light suffix stripper: leaves/leave -> leav, allowances/allowance -> allowanc."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix, repl in (("ies", "y"), ("ing", ""), ("ance", ""), ("ence", ""), ("ly", ""), ("es", ""), ("ed", ""), ("s", ""), ("e", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)] + repl
            break
    return word


def words(text: str) -> list[str]:
    """Raw lower-case words of a text (numbers stay as digits)."""
    return [w[:-2] if w.endswith("'s") else w for w in _WORD.findall(normalise(text))]


def tokens(text: str, drop_stop: bool = True) -> list[str]:
    """Stemmed tokens of a text, with stop words removed unless they are real topics."""
    out = []
    for w in words(text):
        if drop_stop and w in STOP:
            continue
        out.append(stem(w.replace("'s", "")))
    return out


def expand(word_list: list[str]) -> dict[str, set[str]]:
    """For each query word (stemmed), the set of stems that count as a match: itself plus its synonyms."""
    groups: dict[str, set[str]] = {}
    for w in word_list:
        w = QUERY_TYPOS.get(w, w)
        if w in STOP:
            continue
        group = {stem(w)}
        for extra in SYNONYMS.get(w, ()):
            group.add(stem(extra))
        groups[stem(w)] = groups.get(stem(w), set()) | group
    return groups
