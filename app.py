from flask import (Flask, render_template, request, redirect, session, make_response, jsonify)
from flask_mysqldb import MySQL

import cloudinary
import cloudinary.uploader

import re
import calendar
from datetime import date
import ssl
import os
import base64
import uuid
import hashlib
import requests

from groq import Groq
from dotenv import load_dotenv


# =========================================================
# SSL
# =========================================================

ssl._create_default_https_context = ssl._create_unverified_context


# =========================================================
# LOAD ENVIRONMENT VARIABLES
# =========================================================

load_dotenv()


# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "VERIFYIN_SECRET_KEY",
    "change-this-secret-key"
)


# =========================================================
# GROQ
# =========================================================

client = Groq(
    api_key=os.environ.get("GROQ_API_KEY")
)


# =========================================================
# MYSQL
# =========================================================

app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = os.environ.get(
    "MYSQL_PASSWORD"
)
app.config["MYSQL_DB"] = "verifyin"

mysql = MySQL(app)


# =========================================================
# ANONYMOUS VISITOR TRACKING
# =========================================================

VISITOR_COOKIE_NAME = "verifyin_visitor_id"


def ensure_visitor_table():
    """
    Creates the anonymous visitor table if it does not already exist.

    No name, email, phone number, or account is stored.
    One browser receives one random anonymous ID.
    """

    cur = mysql.connection.cursor()

    try:

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS website_visitors (
                id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                visitor_id VARCHAR(64) NOT NULL UNIQUE,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        mysql.connection.commit()

    finally:

        cur.close()


def register_anonymous_visitor():
    """
    Returns an anonymous browser ID and whether a new cookie is required.
    """

    ensure_visitor_table()

    visitor_id = request.cookies.get(
        VISITOR_COOKIE_NAME
    )

    new_visitor = False

    if not visitor_id:

        visitor_id = uuid.uuid4().hex
        new_visitor = True

        cur = mysql.connection.cursor()

        try:

            cur.execute(
                """
                INSERT IGNORE INTO website_visitors
                (visitor_id)
                VALUES (%s)
                """,
                (visitor_id,)
            )

            mysql.connection.commit()

        finally:

            cur.close()

    return visitor_id, new_visitor


# =========================================================
# CLOUDINARY
# =========================================================

cloudinary.config(
    cloud_name=os.environ.get(
        "CLOUDINARY_CLOUD_NAME"
    ),
    api_key=os.environ.get(
        "CLOUDINARY_API_KEY"
    ),
    api_secret=os.environ.get(
        "CLOUDINARY_API_SECRET"
    )
)


# =========================================================
# UPLOAD SETTINGS
# =========================================================

UPLOAD_DIR = os.path.join(
    "static",
    "uploads"
)

os.makedirs(
    UPLOAD_DIR,
    exist_ok=True
)

ALLOWED_EXTENSIONS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
}


# =========================================================
# MONTHS
# =========================================================

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12
}


# =========================================================
# RISKY INGREDIENTS
# =========================================================

RISKY_INGREDIENTS = {

    "sodium benzoate": {
        "code": "INS 211",
        "risk": "High",
        "banned_in": [],
        "aliases": ["e211"],
        "note": (
            "May trigger allergic reactions in sensitive individuals; "
            "restricted combination with ascorbic acid."
        )
    },

    "monosodium glutamate": {
        "code": "INS 621",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["msg"],
        "note": (
            "Flavor enhancer; some individuals report sensitivity "
            "reactions such as headache or flushing."
        )
    },

    "potassium bromate": {
        "code": "INS 924",
        "risk": "High",
        "banned_in": [
            "EU",
            "UK",
            "Canada",
            "China",
            "Brazil"
        ],
        "aliases": ["e924"],
        "note": (
            "Banned as a food additive in several countries; "
            "linked to carcinogenic potential in animal studies."
        )
    },

    "aspartame": {
        "code": "INS 951",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e951"],
        "note": (
            "Artificial sweetener; not recommended for individuals "
            "with phenylketonuria."
        )
    },

    "sodium nitrite": {
        "code": "INS 250",
        "risk": "High",
        "banned_in": [],
        "aliases": ["e250"],
        "note": (
            "Preservative in processed meats; linked to nitrosamine "
            "formation with prolonged high intake."
        )
    },

    "trans fat": {
        "code": "TFA",
        "risk": "High",
        "banned_in": [
            "USA",
            "EU",
            "UK",
            "Canada"
        ],
        "aliases": [
            "trans-fat",
            "trans fats"
        ],
        "note": (
            "Raises LDL cholesterol; linked to cardiovascular risk "
            "with regular consumption."
        )
    },

    "bha": {
        "code": "INS 320",
        "risk": "Moderate",
        "banned_in": [
            "EU (restricted)",
            "Japan"
        ],
        "aliases": [
            "butylated hydroxyanisole",
            "e320"
        ],
        "note": (
            "Butylated hydroxyanisole, a preservative classified as a "
            "possible human carcinogen by some regulatory bodies."
        )
    },

    "azodicarbonamide": {
        "code": "INS 927a",
        "risk": "High",
        "banned_in": [
            "EU",
            "UK",
            "Australia"
        ],
        "aliases": ["e927a"],
        "note": (
            "Dough conditioner/bleaching agent; breaks down into "
            "compounds linked to respiratory issues."
        )
    },

    "brominated vegetable oil": {
        "code": "BVO",
        "risk": "High",
        "banned_in": [
            "EU",
            "UK",
            "Japan",
            "India"
        ],
        "aliases": ["bvo"],
        "note": (
            "Emulsifier once common in citrus-flavored drinks; bromine "
            "can accumulate in body fat with regular consumption."
        )
    },

    "titanium dioxide": {
        "code": "INS 171",
        "risk": "Moderate",
        "banned_in": ["EU"],
        "aliases": ["e171"],
        "note": (
            "Whitening agent banned as a food additive in the EU."
        )
    },

    "ponceau 4r": {
        "code": "INS 124",
        "risk": "Moderate",
        "banned_in": ["USA"],
        "aliases": ["e124"],
        "note": (
            "Red azo dye restricted or banned in some countries."
        )
    },

    "carmoisine": {
        "code": "INS 122",
        "risk": "Moderate",
        "banned_in": [
            "USA",
            "Japan"
        ],
        "aliases": [
            "azorubine",
            "e122"
        ],
        "note": (
            "Red azo dye associated with hyperactivity concerns "
            "in some studies."
        )
    },

    "amaranth": {
        "code": "INS 123",
        "risk": "High",
        "banned_in": [
            "USA",
            "Russia"
        ],
        "aliases": ["e123"],
        "note": (
            "Red azo dye banned in some countries over safety concerns."
        )
    },

    "allura red": {
        "code": "INS 129",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "red 40",
            "red #40",
            "fd&c red 40",
            "e129"
        ],
        "note": (
            "Synthetic red dye associated with hyperactivity concerns "
            "in some studies."
        )
    },

    "brilliant blue fcf": {
        "code": "INS 133",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "blue 1",
            "fd&c blue 1",
            "e133"
        ],
        "note": (
            "Synthetic blue dye associated with allergic reactions "
            "in sensitive individuals."
        )
    },

    "quinoline yellow": {
        "code": "INS 104",
        "risk": "Moderate",
        "banned_in": [
            "USA",
            "Australia",
            "Japan"
        ],
        "aliases": ["e104"],
        "note": (
            "Synthetic yellow dye linked to hypersensitivity reactions."
        )
    },

    "fast green fcf": {
        "code": "INS 143",
        "risk": "Moderate",
        "banned_in": [
            "EU",
            "Canada",
            "Japan"
        ],
        "aliases": [
            "green 3",
            "fd&c green 3",
            "e143"
        ],
        "note": (
            "Green synthetic dye restricted in several countries."
        )
    },

    "indigo carmine": {
        "code": "INS 132",
        "risk": "Moderate",
        "banned_in": ["Norway"],
        "aliases": [
            "indigotine",
            "blue 2",
            "fd&c blue 2",
            "e132"
        ],
        "note": (
            "Blue synthetic dye associated with allergic reactions "
            "in sensitive individuals."
        )
    },

    "tartrazine": {
        "code": "INS 102",
        "risk": "Moderate",
        "banned_in": [
            "Norway",
            "Austria"
        ],
        "aliases": [
            "yellow 5",
            "fd&c yellow 5",
            "e102"
        ],
        "note": (
            "Synthetic yellow dye linked to hypersensitivity reactions."
        )
    },

    "sunset yellow": {
        "code": "INS 110",
        "risk": "Moderate",
        "banned_in": [
            "Norway",
            "Finland"
        ],
        "aliases": [
            "yellow 6",
            "fd&c yellow 6",
            "e110"
        ],
        "note": (
            "Synthetic dye associated with hyperactivity concerns."
        )
    },

    "erythrosine": {
        "code": "INS 127",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "red 3",
            "fd&c red 3",
            "e127"
        ],
        "note": (
            "Artificial red colour requiring regulatory attention."
        )
    },

    "red 2g": {
        "code": "INS 128",
        "risk": "High",
        "banned_in": [
            "EU",
            "Australia"
        ],
        "aliases": ["e128"],
        "note": (
            "Red azo dye banned in several countries."
        )
    },

    "patent blue v": {
        "code": "INS 131",
        "risk": "Moderate",
        "banned_in": [
            "USA",
            "Australia"
        ],
        "aliases": ["e131"],
        "note": (
            "Blue dye associated with allergic reactions "
            "in sensitive individuals."
        )
    },

    "green s": {
        "code": "INS 142",
        "risk": "Moderate",
        "banned_in": [
            "USA",
            "Japan",
            "Canada"
        ],
        "aliases": ["e142"],
        "note": (
            "Green synthetic dye restricted in several countries."
        )
    },

    "brilliant black bn": {
        "code": "INS 151",
        "risk": "Moderate",
        "banned_in": [
            "USA",
            "Canada",
            "Norway"
        ],
        "aliases": ["e151"],
        "note": (
            "Black synthetic dye linked to hypersensitivity reactions."
        )
    },

    "chocolate brown ht": {
        "code": "INS 155",
        "risk": "Moderate",
        "banned_in": ["Australia"],
        "aliases": [
            "brown ht",
            "e155"
        ],
        "note": (
            "Brown synthetic dye restricted in some countries."
        )
    },

    "carmine": {
        "code": "INS 120",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "cochineal",
            "e120"
        ],
        "note": (
            "Insect-derived red colorant and known allergen."
        )
    },

    "sulphur dioxide": {
        "code": "INS 220",
        "risk": "High",
        "banned_in": [],
        "aliases": [
            "sulfur dioxide",
            "e220"
        ],
        "note": (
            "Can trigger asthma attacks in sensitive individuals."
        )
    },

    "sodium metabisulphite": {
        "code": "INS 223",
        "risk": "High",
        "banned_in": [],
        "aliases": [
            "sodium metabisulfite",
            "e223"
        ],
        "note": (
            "Sulphite preservative that may trigger severe reactions "
            "in sensitive individuals."
        )
    },

    "potassium metabisulphite": {
        "code": "INS 224",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "potassium metabisulfite",
            "e224"
        ],
        "note": (
            "Sulphite preservative that may trigger asthma reactions."
        )
    },

    "sodium nitrate": {
        "code": "INS 251",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e251"],
        "note": (
            "Curing agent with concerns about nitrosamine formation."
        )
    },

    "potassium nitrite": {
        "code": "INS 249",
        "risk": "High",
        "banned_in": [],
        "aliases": ["e249"],
        "note": (
            "Curing agent associated with nitrosamine formation concerns."
        )
    },

    "calcium propionate": {
        "code": "INS 282",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e282"],
        "note": (
            "Mold inhibitor; evidence of behavioral effects remains limited."
        )
    },

    "bht": {
        "code": "INS 321",
        "risk": "Moderate",
        "banned_in": ["Japan"],
        "aliases": [
            "butylated hydroxytoluene",
            "e321"
        ],
        "note": (
            "Antioxidant restricted in some countries."
        )
    },

    "tbhq": {
        "code": "INS 319",
        "risk": "Moderate",
        "banned_in": ["Japan"],
        "aliases": [
            "tertiary butylhydroquinone",
            "e319"
        ],
        "note": (
            "Antioxidant with potential effects at high doses."
        )
    },

    "carrageenan": {
        "code": "INS 407",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e407"],
        "note": (
            "Food-grade carrageenan safety remains debated."
        )
    },

    "polysorbate 80": {
        "code": "INS 433",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e433"],
        "note": (
            "Some research suggests possible effects on gut microbiome."
        )
    },

    "sodium stearoyl lactylate": {
        "code": "INS 481",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e481"],
        "note": (
            "Generally considered low risk."
        )
    },

    "propylene glycol": {
        "code": "INS 1520",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e1520"],
        "note": (
            "High intake may affect sensitive individuals."
        )
    },

    "acesulfame potassium": {
        "code": "INS 950",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "acesulfame k",
            "ace-k",
            "e950"
        ],
        "note": (
            "Artificial sweetener considered safe within regulatory limits."
        )
    },

    "cyclamate": {
        "code": "INS 952",
        "risk": "High",
        "banned_in": ["USA"],
        "aliases": [
            "sodium cyclamate",
            "e952"
        ],
        "note": (
            "Artificial sweetener banned in some countries."
        )
    },

    "saccharin": {
        "code": "INS 954",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e954"],
        "note": (
            "Artificial sweetener with historical safety concerns."
        )
    },

    "sucralose": {
        "code": "INS 955",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e955"],
        "note": (
            "Generally considered safe within recommended limits."
        )
    },

    "disodium guanylate": {
        "code": "INS 627",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e627"],
        "note": (
            "Flavor enhancer that may be relevant for individuals with gout."
        )
    },

    "disodium inosinate": {
        "code": "INS 631",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e631"],
        "note": (
            "Flavor enhancer containing purines."
        )
    },

    "silicon dioxide": {
        "code": "INS 551",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e551"],
        "note": (
            "Anticaking agent generally considered low risk."
        )
    },

    "calcium disodium edta": {
        "code": "INS 385",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "edta",
            "e385"
        ],
        "note": (
            "High intake may interfere with mineral absorption."
        )
    },

    "sorbic acid": {
        "code": "INS 200",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e200"],
        "note": (
            "Preservative generally considered safe within permitted limits."
        )
    },

    "potassium sorbate": {
        "code": "INS 202",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e202"],
        "note": (
            "Common preservative used to inhibit mould and yeast."
        )
    },

    "calcium sorbate": {
        "code": "INS 203",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e203"],
        "note": (
            "Preservative used to inhibit mould and microbial growth."
        )
    },

    "propionic acid": {
        "code": "INS 280",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e280"],
        "note": (
            "Common preservative used in bakery products."
        )
    },

    "sodium propionate": {
        "code": "INS 281",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e281"],
        "note": (
            "Preservative commonly used to prevent mould."
        )
    },

    "methyl paraben": {
        "code": "INS 218",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": [
            "methylparaben",
            "e218"
        ],
        "note": (
            "Preservative that may require intake limits."
        )
    },

    "disodium ribonucleotides": {
        "code": "INS 635",
        "risk": "Low",
        "banned_in": [],
        "aliases": [
            "e635",
            "flavour enhancer 635"
        ],
        "note": (
            "Flavour enhancer often used with monosodium glutamate."
        )
    },

    "monopotassium glutamate": {
        "code": "INS 622",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e622"],
        "note": (
            "Glutamate-based flavour enhancer."
        )
    },

    "calcium diglutamate": {
        "code": "INS 623",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e623"],
        "note": (
            "Flavour enhancer derived from glutamic acid."
        )
    },

    "magnesium diglutamate": {
        "code": "INS 625",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e625"],
        "note": (
            "Glutamate-based flavour enhancer."
        )
    },

    "sorbitol": {
        "code": "INS 420",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e420"],
        "note": (
            "Sugar alcohol; excessive intake may cause digestive discomfort."
        )
    },

    "xylitol": {
        "code": "INS 967",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e967"],
        "note": (
            "Sugar alcohol; excessive intake may cause digestive discomfort."
        )
    },

    "erythritol": {
        "code": "INS 968",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e968"],
        "note": (
            "Sugar alcohol used as a low-calorie sweetener."
        )
    },

    "maltitol": {
        "code": "INS 965",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e965"],
        "note": (
            "Sugar alcohol that may cause digestive discomfort in high amounts."
        )
    },

    "isomalt": {
        "code": "INS 953",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e953"],
        "note": (
            "Sugar alcohol commonly used in sugar-free products."
        )
    },

    "lecithin": {
        "code": "INS 322",
        "risk": "Low",
        "banned_in": [],
        "aliases": [
            "e322",
            "soya lecithin",
            "soy lecithin"
        ],
        "note": (
            "Common emulsifier generally considered low risk."
        )
    },

    "mono and diglycerides": {
        "code": "INS 471",
        "risk": "Low",
        "banned_in": [],
        "aliases": [
            "e471",
            "mono- and diglycerides"
        ],
        "note": (
            "Common food emulsifier."
        )
    },

    "glycerol": {
        "code": "INS 422",
        "risk": "Low",
        "banned_in": [],
        "aliases": [
            "glycerin",
            "glycerine",
            "e422"
        ],
        "note": (
            "Humectant used to retain moisture."
        )
    },

    "guar gum": {
        "code": "INS 412",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e412"],
        "note": (
            "Thickening and stabilising agent."
        )
    },

    "xanthan gum": {
        "code": "INS 415",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e415"],
        "note": (
            "Common thickening and stabilising agent."
        )
    },

    "carboxymethyl cellulose": {
        "code": "INS 466",
        "risk": "Low",
        "banned_in": [],
        "aliases": [
            "cellulose gum",
            "cmc",
            "e466"
        ],
        "note": (
            "Thickening and stabilising agent."
        )
    },

    "citric acid": {
        "code": "INS 330",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e330"],
        "note": (
            "Common acidity regulator."
        )
    },

    "phosphoric acid": {
        "code": "INS 338",
        "risk": "Moderate",
        "banned_in": [],
        "aliases": ["e338"],
        "note": (
            "Acidity regulator; excessive dietary intake may be a concern."
        )
    },

    "malic acid": {
        "code": "INS 296",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e296"],
        "note": (
            "Common acidity regulator."
        )
    },

    "lactic acid": {
        "code": "INS 270",
        "risk": "Low",
        "banned_in": [],
        "aliases": ["e270"],
        "note": (
            "Common acidity regulator and preservative."
        )
    }
}


# =========================================================
# INGREDIENT CHECK
# =========================================================

def check_ingredient_risks(ingredient_text):

    if not ingredient_text:
        return []

    text_lower = ingredient_text.lower().strip()

    if text_lower in (
        "not found",
        "not visible",
        "not clearly visible",
        ""
    ):
        return []

    matches = []
    matched_codes = set()

    def normalize_code(value):
        return re.sub(
            r"[\s\-_]+",
            "",
            value
        ).upper()

    for ingredient_name, info in RISKY_INGREDIENTS.items():

        code = info.get("code", "")
        aliases = info.get("aliases", [])

        normalized_code = normalize_code(code)

        found = False

        # -------------------------------------------------
        # MATCH INS CODE
        # -------------------------------------------------

        if normalized_code.startswith("INS"):

            number_part = normalized_code[3:]

            pattern = (
                r"(?<![A-Z0-9])"
                r"INS[\s\-_]*"
                + re.escape(number_part)
                + r"(?![A-Z0-9])"
            )

            if re.search(
                pattern,
                ingredient_text,
                re.IGNORECASE
            ):
                found = True

        # -------------------------------------------------
        # MATCH NAME
        # -------------------------------------------------

        if not found:

            name_pattern = (
                r"(?<![A-Z0-9])"
                + re.escape(ingredient_name)
                + r"(?![A-Z0-9])"
            )

            if re.search(
                name_pattern,
                ingredient_text,
                re.IGNORECASE
            ):
                found = True

        # -------------------------------------------------
        # MATCH ALIASES
        # -------------------------------------------------

        if not found:

            for alias in aliases:

                alias_pattern = (
                    r"(?<![A-Z0-9])"
                    + re.escape(alias)
                    + r"(?![A-Z0-9])"
                )

                if re.search(
                    alias_pattern,
                    ingredient_text,
                    re.IGNORECASE
                ):
                    found = True
                    break

        # -------------------------------------------------
        # ADD MATCH
        # -------------------------------------------------

        if found and normalized_code not in matched_codes:

            matched_codes.add(
                normalized_code
            )

            matches.append({

                "name": ingredient_name.title(),

                "code": info.get(
                    "code",
                    ""
                ),

                "risk": info.get(
                    "risk",
                    "Unknown"
                ),

                "banned_in": info.get(
                    "banned_in",
                    []
                ),

                "note": info.get(
                    "note",
                    ""
                )
            })

    return matches


# =========================================================
# SAFETY SCORE
# =========================================================

def compute_safety_score(
    status,
    risky_matches
):

    score = 100

    if status == "EXPIRED":

        score -= 50

    elif status == "UNKNOWN":

        score -= 15

    for item in risky_matches:

        if item["risk"] == "High":

            score -= 20

        elif item["risk"] == "Moderate":

            score -= 10

        elif item["risk"] == "Low":

            score -= 5

    return max(
        0,
        min(
            100,
            score
        )
    )


# =========================================================
# DATE HELPERS
# =========================================================

def is_plausible_year(year):

    return 2020 <= year <= 2035


def parse_indian_date(
    raw,
    is_expiry=False,
    mfg_date=None
):

    if not raw:
        return None, None

    if raw.strip().lower() in (
        "not found",
        "not visible",
        "",
        "not clearly visible"
    ):
        return None, None

    s = raw.strip().upper()

    # -----------------------------------------------------
    # RELATIVE EXPIRY
    # -----------------------------------------------------

    match = re.search(
        r"(\d{1,2})\s*(MONTHS?|M)\b",
        s
    )

    if (
        is_expiry
        and match
        and mfg_date is not None
    ):

        months_to_add = int(
            match.group(1)
        )

        total_month = (
            mfg_date.month - 1
            + months_to_add
        )

        year = (
            mfg_date.year
            + total_month // 12
        )

        month = (
            total_month % 12
        ) + 1

        day = min(
            mfg_date.day,
            calendar.monthrange(
                year,
                month
            )[1]
        )

        return (
            date(
                year,
                month,
                day
            ),
            "relative"
        )

    # -----------------------------------------------------
    # REMOVE CLOCK-LIKE TEXT
    # -----------------------------------------------------

    s = re.sub(
        r"\(\d{1,2}:\d{2}\)",
        "",
        s
    )

    s = s.replace(
        " ",
        ""
    )

    # -----------------------------------------------------
    # DD/MM/YYYY
    # -----------------------------------------------------

    match = re.search(
        r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})(?=\D|$)",
        s
    )

    if match:

        day = int(
            match.group(1)
        )

        month = int(
            match.group(2)
        )

        year_raw = match.group(3)

        year = (
            int(year_raw)
            if len(year_raw) == 4
            else 2000 + int(year_raw)
        )

        if not is_plausible_year(year):
            return None, None

        if not 1 <= month <= 12:
            return None, None

        try:

            return (
                date(
                    year,
                    month,
                    day
                ),
                "day"
            )

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # DD/MMM/YY
    # -----------------------------------------------------

    match = re.search(
        r"(\d{1,2})[/\-]([A-Z]{3,4})(?:[/\-](\d{2,4}))?(?=\D|$)",
        s
    )

    if (
        match
        and match.group(2).lower()[:3]
        in MONTHS
    ):

        day = int(
            match.group(1)
        )

        month = MONTHS[
            match.group(2).lower()[:3]
        ]

        if not match.group(3):
            return None, None

        year_raw = match.group(3)

        year = (
            int(year_raw)
            if len(year_raw) == 4
            else 2000 + int(year_raw)
        )

        if not is_plausible_year(year):
            return None, None

        try:

            return (
                date(
                    year,
                    month,
                    day
                ),
                "day"
            )

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # DDMMMYY
    # -----------------------------------------------------

    match = re.search(
        r"(\d{1,2})([A-Z]{3,4})(\d{2,4})(?=\D|$)",
        s
    )

    if (
        match
        and match.group(2).lower()[:3]
        in MONTHS
    ):

        day = int(
            match.group(1)
        )

        month = MONTHS[
            match.group(2).lower()[:3]
        ]

        year_raw = match.group(3)

        year = (
            int(year_raw)
            if len(year_raw) == 4
            else 2000 + int(year_raw)
        )

        if not is_plausible_year(year):
            return None, None

        try:

            return (
                date(
                    year,
                    month,
                    day
                ),
                "day"
            )

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # MMM:YY / MMM-YY / MMM.YY
    # -----------------------------------------------------

    match = re.search(
        r"([A-Z]{3,4})[:\-.]?(\d{2,4})(?=\D|$)",
        s
    )

    if (
        match
        and match.group(1).lower()[:3]
        in MONTHS
    ):

        month = MONTHS[
            match.group(1).lower()[:3]
        ]

        year_raw = match.group(2)

        year = (
            int(year_raw)
            if len(year_raw) == 4
            else 2000 + int(year_raw)
        )

        if not is_plausible_year(year):
            return None, None

        if is_expiry:

            day = calendar.monthrange(
                year,
                month
            )[1]

        else:

            day = 1

        return (
            date(
                year,
                month,
                day
            ),
            "month"
        )

    # -----------------------------------------------------
    # MMMYYYY
    # -----------------------------------------------------

    match = re.search(
        r"([A-Z]{3})(\d{4})(?=\D|$)",
        s
    )

    if (
        match
        and match.group(1).lower()
        in MONTHS
    ):

        month = MONTHS[
            match.group(1).lower()
        ]

        year = int(
            match.group(2)
        )

        if not is_plausible_year(year):
            return None, None

        if is_expiry:

            day = calendar.monthrange(
                year,
                month
            )[1]

        else:

            day = 1

        return (
            date(
                year,
                month,
                day
            ),
            "month"
        )

    return None, None


# =========================================================
# FILE CHECK
# =========================================================

def allowed_file(filename):

    return (
        "."
        in filename
        and filename.rsplit(
            ".",
            1
        )[-1].lower()
        in ALLOWED_EXTENSIONS
    )


# =========================================================
# EXTRACT INGREDIENTS
# =========================================================

def extract_ingredients_from_result(result):

    match = re.search(
        r"Ingredients:\s*(.*)",
        result,
        re.DOTALL | re.IGNORECASE
    )

    if not match:
        return "Not found"

    extracted = (
        match.group(1)
        .replace("*", "")
        .replace("`", "")
        .strip()
    )

    return (
        extracted
        if extracted
        else "Not found"
    )


# =========================================================
# GROQ VISION
# =========================================================

def call_vision_model(image_data):

    prompt_text = """
This is a photo that may or may not show an Indian packaged food or beverage product label.

FIRST, check carefully whether this image shows an actual food or beverage PRODUCT with printed or labelled product information.

If this is only a plastic cap, lid, closure, recycling symbol, plastic marking, embossed mold code, or surface without actual product information, respond exactly:

NO_PRODUCT_LABEL_DETECTED

Do not invent dates.

If a real product label is visible, extract:

Manufacturing Date
Expiry Date
Product Name
Brand
Ingredients

Important:

Many Indian labels print only month/year such as JAN:26.
Do not invent a day.

If dates appear under headers such as:

DATE OF PKG.
EXPIRY DATE

match the date to the correct header.

If no headers are visible and two dates are present,
the earlier date is normally manufacturing and the later date
is normally expiry.

If expiry says something like:

Best Before 6 Months from Date of Packaging

return that exact phrase.

Reply ONLY in this exact format:

Manufacturing Date: <date>
Manufacturing Date Precision: <day or month>
Expiry Date: <date>
Expiry Date Precision: <day, month, or relative>
Product Name: <specific product name>
Brand: <formal manufacturer/company name or Not clearly visible>
Ingredients: <comma separated ingredients or Not found>
"""

    response = client.chat.completions.create(

        model="qwen/qwen3.6-27b",

        reasoning_effort="none",

        reasoning_format="hidden",

        max_completion_tokens=700,

        messages=[

            {
                "role": "user",

                "content": [

                    {
                        "type": "image_url",

                        "image_url": {
                            "url": (
                                "data:image/jpeg;base64,"
                                + image_data
                            )
                        }
                    },

                    {
                        "type": "text",
                        "text": prompt_text
                    }
                ]
            }
        ]
    )

    content = (
        response
        .choices[0]
        .message
        .content
    )

    if content is None:

        raise ValueError(
            "Model returned empty content."
        )

    return content


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    visitor_id, new_visitor = (
        register_anonymous_visitor()
    )

    cur = mysql.connection.cursor()

    try:

        # Total successful product scans.
        cur.execute(
            "SELECT COUNT(*) FROM scans"
        )

        products_checked = cur.fetchone()[0]

        # Ingredient checks from both VerifyIN features:
        # 1. Product scans that successfully found ingredients.
        # 2. The separate manual ingredient-check page.
        cur.execute(
            """
            SELECT COUNT(*)
            FROM scans
            WHERE ingredients IS NOT NULL
              AND TRIM(ingredients) <> ''
              AND LOWER(TRIM(ingredients))
                  NOT IN (
                      'not found',
                      'not visible',
                      'not clearly visible'
                  )
            """
        )

        scan_ingredient_checks = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM ingredient_checks
            """
        )

        manual_ingredient_checks = cur.fetchone()[0]

        ingredient_checks = (
            scan_ingredient_checks
            + manual_ingredient_checks
        )

        # Existing complaint records.
        cur.execute(
            "SELECT COUNT(*) FROM complaints"
        )

        reports_submitted = cur.fetchone()[0]
        print("PRODUCTS:", products_checked)
        print("INGREDIENTS:", ingredient_checks)
        print("COMPLAINTS:", reports_submitted)

        # Unique anonymous browsers that have visited VerifyIN.
        cur.execute(
            """
            SELECT COUNT(*)
            FROM website_visitors
            """
        )

        people_reached = cur.fetchone()[0]

        # Keep the existing safety alert value available
        # for other templates or sections.
        cur.execute(
            """
            SELECT COUNT(*)
            FROM scans
            WHERE status = 'EXPIRED'
               OR risky_count > 0
            """
        )

        safety_alerts = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                product_name,
                image_url,
                status,
                created_at
            FROM scans
            ORDER BY created_at DESC
            LIMIT 4
            """
        )

        rows = cur.fetchall()

    finally:

        cur.close()

    recent_scans = []

    for row in rows:

        recent_scans.append({

            "product_name":
                row[0] or "Unknown product",

            "image_path": row[1],

            "status":
                row[2] or "UNKNOWN",

            "scanned_at": row[3]
        })

    response = make_response(
        render_template(
            "home.html",
            products_checked=products_checked,
            ingredient_checks=ingredient_checks,
            ingredients_reviewed=ingredient_checks,
            reports_submitted=reports_submitted,
            people_reached=people_reached,
            total_users=people_reached,
            safety_alerts=safety_alerts,
            recent_scans=recent_scans
        )
    )

    if new_visitor:

        response.set_cookie(
            VISITOR_COOKIE_NAME,
            visitor_id,
            max_age=60 * 60 * 24 * 365,
            httponly=True,
            samesite="Lax",
            secure=False
        )

    return response


# =========================================================
# REPORTS / SAFETY MAP
# =========================================================

@app.route("/reports")
def reports():

    cur = None

    try:

        cur = mysql.connection.cursor()

        # =====================================================
        # SCAN HISTORY
        # =====================================================

        cur.execute(
            """
            SELECT
                product_name,
                status,
                risk_score,
                created_at
            FROM scans
            ORDER BY created_at DESC
            LIMIT 15
            """
        )

        scan_rows = cur.fetchall()


        # =====================================================
        # INGREDIENT HISTORY
        # =====================================================

        cur.execute(
            """
            SELECT
                ingredients_text,
                source,
                risky_count,
                created_at
            FROM ingredient_checks
            ORDER BY created_at DESC
            LIMIT 15
            """
        )

        ingredient_rows = cur.fetchall()


        # =====================================================
        # COMPLAINT HISTORY
        # =====================================================

        cur.execute(
            """
            SELECT
                complaint_id,
                shop_name,
                product_name
            FROM complaints
            ORDER BY id DESC
            LIMIT 15
            """
        )

        complaint_rows = cur.fetchall()


        # =====================================================
        # SAFETY MAP
        #
        # IMPORTANT:
        # ONE MARKER = ONE COMPLAINT LOCATION
        #
        # We DO NOT:
        # - group by locality
        # - average coordinates
        # - use a locality centre
        #
        # Every complaint uses the exact latitude/longitude
        # that was stored when the complaint was submitted.
        # =====================================================

        cur.execute(
            """
            SELECT
                id,
                complaint_id,
                shop_name,
                location,
                product_name,
                status,
                created_at,
                latitude,
                longitude

            FROM complaints

            WHERE
                status IN (
                    'Pending',
                    'Under Review',
                    'Investigating',
                    'Escalated',
                    'Action Taken',
                    'Resolved'
                )

                AND latitude IS NOT NULL
                AND longitude IS NOT NULL

            ORDER BY created_at DESC
            """
        )

        alert_rows = cur.fetchall()

        print(
            "================================================"
        )
        print(
            "MAP COMPLAINT COUNT:",
            len(alert_rows)
        )
        print(
            "MAP ALERT ROWS:",
            alert_rows
        )
        print(
            "================================================"
        )


    except Exception as error:

        print(
            "=== REPORTS DATABASE ERROR ==="
        )

        print(
            repr(error)
        )

        return render_template(
            "reports.html",
            scan_history=[],
            ingredient_history=[],
            complaint_history=[],
            safety_alerts=[],
            error="Could not load the safety map."
        )


    finally:

        if cur:

            try:
                cur.close()
            except Exception:
                pass


    # =========================================================
    # FORMAT SCAN HISTORY
    # =========================================================

    scan_history = [

        {
            "product_name": row[0],
            "status": row[1],
            "risk_score": row[2],
            "created_at": row[3]
        }

        for row in scan_rows
    ]


    # =========================================================
    # FORMAT INGREDIENT HISTORY
    # =========================================================

    ingredient_history = [

        {
            "ingredients_text": row[0],
            "source": row[1],
            "risky_count": row[2],
            "created_at": row[3]
        }

        for row in ingredient_rows
    ]


    # =========================================================
    # FORMAT COMPLAINT HISTORY
    # =========================================================

    complaint_history = [

        {
            "complaint_id": row[0],
            "shop_name": row[1],
            "product_name": row[2]
        }

        for row in complaint_rows
    ]


    # =========================================================
    # CREATE MAP DATA
    # =========================================================

    safety_alerts = []


    for row in alert_rows:

        complaint_database_id = row[0]
        complaint_id = row[1]
        shop_name = row[2] or "Unknown shop"
        location = row[3] or "Location unavailable"
        product_name = row[4] or "Unknown product"
        status = row[5] or "Pending"
        created_at = row[6]
        latitude = row[7]
        longitude = row[8]


        # -----------------------------------------------------
        # MARKER TYPE / LEVEL
        # -----------------------------------------------------

        # One complaint = one marker.
        # The status is shown in the popup.

        if status == "Resolved":

            alert_level = "Resolved"

        elif status in (
            "Under Review",
            "Investigating",
            "Escalated",
            "Action Taken"
        ):

            alert_level = "Reviewed"

        else:

            alert_level = "Pending"


        safety_alerts.append({

            "database_id":
                complaint_database_id,

            "complaint_id":
                complaint_id,

            "shop_name":
                shop_name,

            "location":
                location,

            "product_name":
                product_name,

            "status":
                status,

            "alert_level":
                alert_level,

            "reported_at":
                (
                    created_at.strftime("%d %b %Y")
                    if created_at
                    else "Not available"
                ),

            # IMPORTANT:
            # USE STORED COMPLAINT COORDINATES DIRECTLY

            "latitude":
                float(latitude),

            "longitude":
                float(longitude)
        })


    # =========================================================
    # RENDER REPORTS PAGE
    # =========================================================

    return render_template(

        "reports.html",

        scan_history=scan_history,

        ingredient_history=ingredient_history,

        complaint_history=complaint_history,

        safety_alerts=safety_alerts
    )


# =========================================================
# INGREDIENT CHECK
# =========================================================

@app.route(
    "/ingredient-check",
    methods=["GET", "POST"]
)
def ingredient_check():

    prefill = request.args.get(
        "ingredients",
        ""
    ).strip()

    ingredients_raw = None
    risky_ingredients = None
    error = None

    if request.method == "POST":

        ingredients_raw = request.form.get(
            "ingredients",
            ""
        ).strip()

        photo = request.files.get("photo")

        if photo and photo.filename:

            if not allowed_file(photo.filename):

                error = (
                    "Unsupported file type. "
                    "Use jpg, jpeg, png, or webp."
                )

            else:

                try:

                    image_data = base64.b64encode(
                        photo.read()
                    ).decode()

                    vision_result = call_vision_model(
                        image_data
                    )

                    if (
                        vision_result.strip()
                        == "NO_PRODUCT_LABEL_DETECTED"
                    ):

                        error = (
                            "No ingredient list detected in this "
                            "image. Please photograph the panel "
                            "showing the ingredients, or paste "
                            "them manually."
                        )

                    else:

                        extracted = (
                            extract_ingredients_from_result(
                                vision_result
                            )
                        )

                        if (
                            not extracted
                            or extracted == "Not found"
                        ):

                            error = (
                                "Could not read an ingredient "
                                "list from this image. Please "
                                "paste the ingredients manually."
                            )

                        else:

                            ingredients_raw = extracted

                except Exception as e:

                    print(
                        "=== INGREDIENT IMAGE SCAN ERROR ==="
                    )

                    print(repr(e))

                    error = (
                        "Could not process this image right "
                        "now. Please paste the ingredient "
                        "list manually."
                    )

        if (
            not ingredients_raw
            and not error
        ):

            error = (
                "Please enter at least one ingredient "
                "or upload an ingredient image."
            )

        if (
            ingredients_raw
            and not error
        ):

            prefill = ingredients_raw

            try:

                risky_ingredients = (
                    check_ingredient_risks(
                        ingredients_raw
                    )
                )

            except Exception as e:

                print(
                    "=== INGREDIENT ANALYSIS ERROR ==="
                )

                print(repr(e))

                risky_ingredients = None

                error = (
                    "The ingredients could not be analyzed. "
                    "Please try again."
                )

        if (
            risky_ingredients is not None
            and ingredients_raw
            and not error
        ):

            cur = None

            try:

                cur = mysql.connection.cursor()

                cur.execute(
                    """
                    INSERT INTO ingredient_checks
                    (
                        ingredients_text,
                        source,
                        risky_count
                    )
                    VALUES (%s, %s, %s)
                    """,
                    (
                        ingredients_raw,
                        "manual",
                        len(risky_ingredients)
                    )
                )

                mysql.connection.commit()

            except Exception as e:

                print(
                    "=== INGREDIENT CHECK DATABASE ERROR ==="
                )

                print(repr(e))

                try:
                    mysql.connection.rollback()
                except Exception:
                    pass

                error = (
                    "Ingredients were analyzed successfully, "
                    "but the result could not be saved."
                )

            finally:

                if cur:

                    try:
                        cur.close()
                    except Exception:
                        pass

    return render_template(
        "ingredient_check.html",
        prefill=prefill,
        ingredients_raw=ingredients_raw,
        risky_ingredients=risky_ingredients,
        error=error
    )

# =========================================================
# CREATE / GET ANONYMOUS CONSUMER ID
# =========================================================

def get_anonymous_consumer_id():
    """
    Creates or retrieves an anonymous browser ID.

    No name, phone number, or email is collected.

    The ID is stored in a secure browser cookie and
    in the complaints table.
    """

    consumer_id = request.cookies.get(
        "verifyin_consumer_id"
    )

    if not consumer_id:

        consumer_id = (
            "CON-"
            + uuid.uuid4().hex
        )

    return consumer_id

# =========================================================
# COMPLAINT
# =========================================================

@app.route(
    "/complaint",
    methods=["GET", "POST"]
)
def complaint():

    # =====================================================
    # GET
    # =====================================================

    if request.method == "GET":

        return render_template(
            "complaint.html"
        )


    # =====================================================
    # FORM DATA
    # =====================================================

    shop_name = request.form.get(
        "shop_name",
        ""
    ).strip()

    location = request.form.get(
        "location",
        ""
    ).strip()

    latitude_raw = request.form.get(
        "latitude",
        ""
    ).strip()

    longitude_raw = request.form.get(
        "longitude",
        ""
    ).strip()


    # =====================================================
    # VALIDATE MAP LOCATION
    # =====================================================

    try:

        if not latitude_raw or not longitude_raw:

            return render_template(
                "complaint.html",
                error=(
                    "Please select the exact shop location "
                    "on the map before submitting."
                )
            )

        latitude = float(latitude_raw)
        longitude = float(longitude_raw)

    except ValueError:

        return render_template(
            "complaint.html",
            error=(
                "Invalid map coordinates. "
                "Please select the location again."
            )
        )


    # =====================================================
    # PRODUCT + COMPLAINT DATA
    # =====================================================

    product_name = request.form.get(
        "product_name",
        ""
    ).strip()

    complaint_description = request.form.get(
        "complaint_description",
        ""
    ).strip()

    expiry_date_raw = request.form.get(
        "expiry_date",
        ""
    ).strip()


    # =====================================================
    # REQUIRED FIELDS
    # =====================================================

    if (
        not shop_name
        or not location
        or not product_name
    ):

        return render_template(
            "complaint.html",
            error="Please fill in all required fields."
        )


    # =====================================================
    # NORMALIZE PRODUCT NAME
    # =====================================================

    normalized_product_name = re.sub(
        r"\s+",
        " ",
        product_name
    ).strip()

    if not normalized_product_name:

        return render_template(
            "complaint.html",
            error="Please enter a valid product name."
        )


    # =====================================================
    # PARSE EXPIRY DATE
    # =====================================================

    expiry_date = None

    if expiry_date_raw:

        try:

            expiry_date = date.fromisoformat(
                expiry_date_raw
            )

        except ValueError:

            return render_template(
                "complaint.html",
                error="Invalid expiry date."
            )


    # =====================================================
    # GET / CREATE ANONYMOUS CONSUMER ID
    # =====================================================

    consumer_id = get_anonymous_consumer_id()

    print(
        "ANONYMOUS CONSUMER ID:",
        consumer_id
    )


    # =====================================================
    # CHECK DUPLICATE COMPLAINT
    #
    # DUPLICATE ONLY IF:
    #
    # SAME CONSUMER
    # + SAME PRODUCT
    # + SAME SHOP
    # =====================================================

    cur = None
    duplicate = None

    try:

        cur = mysql.connection.cursor()

        cur.execute(
            """
            SELECT complaint_id
            FROM complaints
            WHERE
                consumer_id = %s

                AND LOWER(TRIM(product_name))
                    = LOWER(TRIM(%s))

                AND LOWER(TRIM(shop_name))
                    = LOWER(TRIM(%s))

            LIMIT 1
            """,
            (
                consumer_id,
                normalized_product_name,
                shop_name,
            )
        )

        duplicate = cur.fetchone()

    except Exception as error:

        print(
            "=== CONSUMER DUPLICATE CHECK ERROR ==="
        )

        print(
            repr(error)
        )

        return render_template(
            "complaint.html",
            error=(
                "Could not verify your previous complaints. "
                "Please try again."
            )
        )

    finally:

        if cur:

            try:
                cur.close()

            except Exception:
                pass


    # =====================================================
    # DUPLICATE FOUND
    # =====================================================

    if duplicate:

        existing_complaint_id = duplicate[0]

        print(
            "DUPLICATE CONSUMER COMPLAINT BLOCKED:",
            existing_complaint_id
        )

        return render_template(
            "complaint.html",
            error=(
                "You have already submitted a complaint "
                "for this product at this shop recently. "
                f"Complaint ID: {existing_complaint_id}"
            )
        )


    # =====================================================
    # CLOUDINARY PHOTO
    # =====================================================

    photo_url = None

    if "photo" in request.files:

        photo = request.files["photo"]

        if photo and photo.filename:

            # -------------------------------------------------
            # CHECK FILE TYPE
            # -------------------------------------------------

            if not allowed_file(
                photo.filename
            ):

                return render_template(
                    "complaint.html",
                    error=(
                        "Unsupported image type. "
                        "Use JPG, JPEG, PNG, or WEBP."
                    )
                )


            # -------------------------------------------------
            # UPLOAD TO CLOUDINARY
            # -------------------------------------------------

            try:

                upload_result = (
                    cloudinary.uploader.upload(
                        photo
                    )
                )

                photo_url = upload_result.get(
                    "secure_url"
                )

            except Exception as error:

                print(
                    "=== CLOUDINARY UPLOAD ERROR ==="
                )

                print(
                    repr(error)
                )

                return render_template(
                    "complaint.html",
                    error=(
                        "Could not upload the complaint photo. "
                        "Please try again."
                    )
                )


    # =====================================================
    # GENERATE COMPLAINT ID
    # =====================================================

    complaint_id = (
        "VRF-"
        + uuid.uuid4().hex[:10].upper()
    )


    # =====================================================
    # INSERT COMPLAINT
    # =====================================================

    cur = None

    try:

        cur = mysql.connection.cursor()

        print(
            "FORM LOCATION:",
            location
        )

        print(
            "FORM LATITUDE:",
            latitude
        )

        print(
            "FORM LONGITUDE:",
            longitude
        )


        cur.execute(
            """
            INSERT INTO complaints
            (
                complaint_id,
                consumer_id,
                shop_name,
                location,
                latitude,
                longitude,
                product_name,
                complaint_description,
                expiry_date,
                photo_url,
                status
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                complaint_id,
                consumer_id,
                shop_name,
                location,
                latitude,
                longitude,
                normalized_product_name,
                complaint_description,
                expiry_date,
                photo_url,
                "Pending"
            )
        )


        mysql.connection.commit()


        print(
            "================================================"
        )

        print(
            "COMPLAINT SUBMITTED:",
            complaint_id
        )

        print(
            "ANONYMOUS CONSUMER:",
            consumer_id
        )

        print(
            "PRODUCT:",
            normalized_product_name
        )

        print(
            "SHOP:",
            shop_name
        )

        print(
            "LOCATION:",
            location
        )

        print(
            "================================================"
        )


    except Exception as error:

        print(
            "=== COMPLAINT INSERT ERROR ==="
        )

        print(
            repr(error)
        )

        try:

            mysql.connection.rollback()

        except Exception:
            pass


        # -------------------------------------------------
        # OTHER DATABASE ERROR
        # -------------------------------------------------

        return render_template(
            "complaint.html",
            error=(
                "Could not submit complaint. "
                "Please try again."
            )
        )


    finally:

        if cur:

            try:

                cur.close()

            except Exception:
                pass


    # =====================================================
    # STORE COMPLAINT ID IN SESSION
    # =====================================================

    session[
        "submitted_complaint_id"
    ] = complaint_id


    # =====================================================
    # CREATE REDIRECT RESPONSE
    # =====================================================

    response = redirect(
        "/complaint-submitted"
    )


    # =====================================================
    # SAVE ANONYMOUS CONSUMER ID IN BROWSER COOKIE
    #
    # This allows the same browser to be recognized
    # when the user comes back later.
    #
    # =====================================================

    response.set_cookie(
        "verifyin_consumer_id",
        consumer_id,
        max_age=60 * 60 * 24 * 365,
        httponly=True,
        samesite="Lax",
        secure=False
    )


    # =====================================================
    # RETURN RESPONSE
    # =====================================================

    return response

# =========================================================
# COMPLAINT SUBMITTED
# =========================================================

@app.route("/complaint-submitted")
def complaint_submitted():

    complaint_id = session.pop(
        "submitted_complaint_id",
        None
    )

    # -----------------------------------------------------
    # IF USER DIRECTLY OPENS THIS PAGE
    # -----------------------------------------------------

    if not complaint_id:
        return redirect("/complaint")

    # -----------------------------------------------------
    # SHOW COMPLAINT ID
    # -----------------------------------------------------

    return render_template(
        "complaint_submitted.html",
        complaint_id=complaint_id
    )


# =========================================================
# COMPLAINT STATUS
# =========================================================

# =========================================================
# COMPLAINT STATUS / TRACKING
# =========================================================

@app.route(
    "/complaint-status",
    methods=["GET"]
)
def complaint_status():

    # =====================================================
    # GET COMPLAINT ID FROM URL
    # =====================================================

    complaint_id = request.args.get(
        "complaint_id",
        ""
    ).strip().upper()

    # =====================================================
    # NO ID ENTERED
    # =====================================================

    if not complaint_id:

        return render_template(
            "complaint_status.html",
            complaint_id="",
            result=None
        )

    # =====================================================
    # SEARCH DATABASE
    # =====================================================

    cur = None

    try:

        cur = mysql.connection.cursor()

        cur.execute(
            """
            SELECT
                complaint_id,
                shop_name,
                location,
                product_name,
                expiry_date,
                complaint_description,
                photo_url,
                status,
                created_at
            FROM complaints
            WHERE complaint_id = %s
            LIMIT 1
            """,
            (
                complaint_id,
            )
        )

        result = cur.fetchone()

    except Exception as error:

        print(
            "=== COMPLAINT STATUS ERROR ==="
        )

        print(
            repr(error)
        )

        return render_template(
            "complaint_status.html",
            complaint_id=complaint_id,
            result=None,
            error=(
                "Could not retrieve complaint status. "
                "Please try again."
            )
        )

    finally:

        if cur:

            try:
                cur.close()

            except Exception:
                pass

    # =====================================================
    # COMPLAINT NOT FOUND
    # =====================================================

    if not result:

        return render_template(
            "complaint_status.html",
            complaint_id=complaint_id,
            result=None,
            error=(
                "Complaint ID not found. "
                "Please check the ID and try again."
            )
        )

    # =====================================================
    # CONVERT MYSQL ROW TO DICTIONARY
    # =====================================================

    complaint_result = {
        "complaint_id": result[0],
        "shop_name": result[1],
        "location": result[2],
        "product_name": result[3],
        "expiry_date": result[4],
        "complaint_description": result[5],
        "photo_url": result[6],
        "status": result[7],
        "created_at": result[8]
    }

    # =====================================================
    # SHOW COMPLAINT
    # =====================================================

    return render_template(
        "complaint_status.html",
        complaint_id=complaint_id,
        result=complaint_result
    )

# =========================================================
# SCAN
# =========================================================

@app.route(
    "/scan",
    methods=["GET", "POST"]
)
def scan():

    # -----------------------------------------------------
    # GET
    # -----------------------------------------------------

    if request.method != "POST":

        return render_template(
            "scan.html"
        )

    # -----------------------------------------------------
    # PHOTO
    # -----------------------------------------------------

    photo = request.files.get(
        "photo"
    )

    if (
        not photo
        or photo.filename == ""
    ):

        return render_template(
            "scan.html",
            error="No photo uploaded."
        )

    # -----------------------------------------------------
    # FILE TYPE
    # -----------------------------------------------------

    if not allowed_file(
        photo.filename
    ):

        return render_template(
            "scan.html",
            error=(
                "Unsupported file type. "
                "Use jpg, jpeg, png, or webp."
            )
        )

    # -----------------------------------------------------
    # SAVE IMAGE
    # -----------------------------------------------------

    ext = photo.filename.rsplit(
        ".",
        1
    )[-1].lower()

    unique_name = (
        f"{uuid.uuid4().hex}.{ext}"
    )

    photo_path = os.path.join(
        UPLOAD_DIR,
        unique_name
    )

    photo.save(
        photo_path
    )

    scan_image_rel = (
        f"uploads/{unique_name}"
    )

    # -----------------------------------------------------
    # DEFAULT VALUES
    # -----------------------------------------------------

    mfg = "Not found"
    exp = "Not found"
    name = "Not visible"
    brand = "Not visible"
    ingredients_raw = "Not found"

    mfg_precision_hint = None
    exp_precision_hint = None

    # -----------------------------------------------------
    # AI SCAN
    # -----------------------------------------------------

    try:

        with open(
            photo_path,
            "rb"
        ) as file:

            image_data = (
                base64.b64encode(
                    file.read()
                ).decode()
            )

        result = call_vision_model(
            image_data
        )

        print(
            "=== RAW MODEL OUTPUT ==="
        )

        print(result)

        # -------------------------------------------------
        # NO PRODUCT
        # -------------------------------------------------

        if (
            result.strip()
            == "NO_PRODUCT_LABEL_DETECTED"
        ):

            try:
                os.remove(photo_path)
            except OSError:
                pass

            return render_template(
                "scan.html",
                error=(
                    "No product label detected. "
                    "Please photograph the back or side "
                    "panel showing product information."
                )
            )

        # -------------------------------------------------
        # PARSE AI RESPONSE
        # -------------------------------------------------

        for line in result.split("\n"):

            line = (
                line
                .replace("*", "")
                .replace("`", "")
                .strip()
            )

            if line.startswith(
                "Manufacturing Date Precision:"
            ):

                mfg_precision_hint = (
                    line
                    .split(":", 1)[1]
                    .strip()
                    .lower()
                )

            elif line.startswith(
                "Expiry Date Precision:"
            ):

                exp_precision_hint = (
                    line
                    .split(":", 1)[1]
                    .strip()
                    .lower()
                )

            elif line.startswith(
                "Manufacturing Date:"
            ):

                mfg = (
                    line
                    .split(":", 1)[1]
                    .strip()
                )

            elif line.startswith(
                "Expiry Date:"
            ):

                exp = (
                    line
                    .split(":", 1)[1]
                    .strip()
                )

            elif line.startswith(
                "Product Name:"
            ):

                name = (
                    line
                    .split(":", 1)[1]
                    .strip()
                )

            elif line.startswith(
                "Brand:"
            ):

                brand = (
                    line
                    .split(":", 1)[1]
                    .strip()
                )

        ingredients_raw = (
            extract_ingredients_from_result(
                result
            )
        )

    except Exception as error:

        print(
            "=== SCAN ERROR ==="
        )

        print(repr(error))

        try:
            os.remove(photo_path)
        except OSError:
            pass

        return render_template(
            "scan.html",
            error=(
                "Could not process the image. "
                "Please try again with a clearer photo."
            )
        )

    # =====================================================
    # DATE PARSING
    # =====================================================

    mfg_date, mfg_precision = (
        parse_indian_date(
            mfg,
            is_expiry=False
        )
    )

    exp_date, exp_precision = (
        parse_indian_date(
            exp,
            is_expiry=True,
            mfg_date=mfg_date
        )
    )

    # =====================================================
    # DATE SANITY CHECK
    # =====================================================

    if (
        mfg_date
        and exp_date
        and exp_date < mfg_date
    ):

        mfg_date, exp_date = (
            exp_date,
            mfg_date
        )

        mfg_precision, exp_precision = (
            exp_precision,
            mfg_precision
        )

        mfg, exp = (
            exp,
            mfg
        )

    # =====================================================
    # MONTH PRECISION
    # =====================================================

    if (
        mfg_precision_hint == "month"
        and mfg_date
    ):

        mfg_date = date(
            mfg_date.year,
            mfg_date.month,
            1
        )

        mfg_precision = "month"

    if (
        exp_precision_hint == "month"
        and exp_date
    ):

        exp_date = date(
            exp_date.year,
            exp_date.month,
            calendar.monthrange(
                exp_date.year,
                exp_date.month
            )[1]
        )

        exp_precision = "month"

    # =====================================================
    # STATUS
    # =====================================================

    today = date.today()

    if exp_date is None:

        status = "UNKNOWN"

    elif exp_date >= today:

        status = "VALID"

    else:

        status = "EXPIRED"

    # =====================================================
    # PRECISION NOTE
    # =====================================================

    precision_note = None

    if exp_precision == "month":

        precision_note = (
            "Note: only month/year is printed on the label, "
            "so the last day of that month is used for expiry."
        )

    elif exp_precision == "relative":

        precision_note = (
            "Note: expiry was calculated from the manufacturing "
            "date and the printed shelf-life duration."
        )

    # =====================================================
    # INGREDIENT ANALYSIS
    # =====================================================

    risky_ingredients = (
        check_ingredient_risks(
            ingredients_raw
        )
    )

    safety_score = (
        compute_safety_score(
            status,
            risky_ingredients
        )
    )

    # =====================================================
    # SCORE GAUGE
    # =====================================================

    score_dash_offset = round(
        141 - (
            safety_score / 100 * 141
        ),
        1
    )

    # =====================================================
    # INGREDIENT COUNT
    # =====================================================

    if (
        ingredients_raw
        and ingredients_raw.lower()
        not in (
            "not found",
            "not visible",
            "not clearly visible",
            ""
        )
    ):

        ingredient_count = len(
            [
                ingredient
                for ingredient
                in ingredients_raw.split(",")
                if ingredient.strip()
            ]
        )

    else:

        ingredient_count = 0

    # =====================================================
    # DISPLAY DATES
    # =====================================================

    if mfg_date:

        mfg_display = (
            mfg_date.strftime(
                "%d %b %Y"
            )
        )

    else:

        mfg_display = mfg

    if (
        mfg_precision == "month"
        and mfg_date
    ):

        mfg_display = (
            mfg_date.strftime(
                "%b %Y"
            )
        )

    if exp_date:

        exp_display = (
            exp_date.strftime(
                "%d %b %Y"
            )
        )

    else:

        exp_display = exp

    if (
        exp_precision == "month"
        and exp_date
    ):

        exp_display = (
            exp_date.strftime(
                "%b %Y"
            )
        )

    # =====================================================
    # SAVE SCAN
    # =====================================================

    cur = None

    try:

        cur = mysql.connection.cursor()

        cur.execute(
            """
            INSERT INTO scans
            (
                product_name,
                manufacturing_date,
                expiry_date,
                status,
                risk_score,
                image_url,
                ingredients,
                ingredient_count,
                risky_count
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                name,
                mfg_display,
                exp_display,
                status,
                safety_score,
                scan_image_rel,
                ingredients_raw,
                ingredient_count,
                len(risky_ingredients)
            )
        )

        mysql.connection.commit()

    except Exception as error:

        print(
            "=== SCAN DATABASE ERROR ==="
        )

        print(repr(error))

        try:
            mysql.connection.rollback()
        except Exception:
            pass

    finally:

        if cur:

            try:
                cur.close()
            except Exception:
                pass

    # =====================================================
    # RENDER SCAN
    # =====================================================

    return render_template(

        "scan.html",

        scan_image=scan_image_rel,

        product_name=name,

        product_brand=brand,

        manufacturing_date=mfg_display,

        expiry_date=exp_display,

        expiry_date_iso=(
            exp_date.isoformat()
            if exp_date
            else ""
        ),

        status=status,

        precision_note=precision_note,

        ingredients_raw=ingredients_raw,

        risky_ingredients=risky_ingredients,

        safety_score=safety_score,

        score_dash_offset=score_dash_offset
    )


# =========================================================
# ADMIN CONFIGURATION
# =========================================================

ADMIN_USERNAME = os.environ.get(
    "VERIFYIN_ADMIN_USERNAME"
)

ADMIN_PASSWORD = os.environ.get(
    "VERIFYIN_ADMIN_PASSWORD"
)


# =========================================================
# ADMIN LOGIN
# =========================================================

@app.route(
    "/admin/login",
    methods=["GET", "POST"]
)
def admin_login():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if (
            username == ADMIN_USERNAME
            and password == ADMIN_PASSWORD
        ):

            session[
                "admin_logged_in"
            ] = True

            return redirect(
                "/admin"
            )

        return render_template(
            "admin_login.html",
            error=(
                "Invalid username or password."
            )
        )

    return render_template(
        "admin_login.html"
    )


# =========================================================
# ADMIN DASHBOARD
# =========================================================

# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin")
def admin_dashboard():

    if not session.get(
        "admin_logged_in"
    ):

        return redirect(
            "/admin/login"
        )

    cur = None

    rows = []

    repeat_rows = []

    try:

        cur = mysql.connection.cursor()

        # =====================================================
        # GET ALL COMPLAINTS
        # =====================================================

        cur.execute(
            """
            SELECT
                id,
                complaint_id,
                shop_name,
                location,
                product_name,
                complaint_description,
                expiry_date,
                photo_url,
                status,
                created_at
            FROM complaints
            ORDER BY created_at DESC
            """
        )

        rows = cur.fetchall()

        # =====================================================
        # REPEAT COMPLAINT AGGREGATION
        # =====================================================

        cur.execute(
            """
            SELECT
                shop_name,
                product_name,
                COUNT(*) AS complaint_count
            FROM complaints
            GROUP BY
                shop_name,
                product_name
            HAVING COUNT(*) >= 2
            ORDER BY
                complaint_count DESC
            """
        )

        repeat_rows = cur.fetchall()

    except Exception as error:

        print(
            "=== ADMIN DATABASE ERROR ==="
        )

        print(
            repr(error)
        )

        rows = []

        repeat_rows = []

    finally:

        if cur:

            try:

                cur.close()

            except Exception:

                pass


    # =========================================================
    # CONVERT COMPLAINT ROWS TO DICTIONARIES
    # =========================================================

    complaints = []

    for row in rows:

        complaints.append({

            "id": row[0],

            "complaint_id": row[1],

            "shop_name": row[2],

            "location": row[3],

            "product_name": row[4],

            "complaint_description": row[5],

            "expiry_date": row[6],

            "photo_url": row[7],

            "status": (
                row[8]
                or "Pending"
            ),

            "created_at": row[9]

        })


    # =========================================================
    # PROCESS REPEAT COMPLAINTS
    # =========================================================

    repeat_complaints = []

    for row in repeat_rows:

        shop_name = row[0]

        product_name = row[1]

        complaint_count = row[2]


        # -----------------------------------------------------
        # AUTOMATIC RISK LEVEL
        # -----------------------------------------------------

        if complaint_count == 2:

            risk_level = "Medium Risk"

        elif complaint_count <= 4:

            risk_level = "High Risk"

        else:

            risk_level = "Critical"


        repeat_complaints.append({

            "shop_name": shop_name,

            "product_name": product_name,

            "complaint_count": complaint_count,

            "risk_level": risk_level

        })
        print("=== REPEAT COMPLAINTS ===")
        print(repeat_complaints)



    # =========================================================
    # DASHBOARD STATISTICS
    # =========================================================

    total_complaints = len(
        complaints
    )


    pending_complaints = len(
        [
            complaint
            for complaint in complaints
            if complaint["status"] == "Pending"
        ]
    )


    under_review_complaints = len(
        [
            complaint
            for complaint in complaints
            if complaint["status"] == "Under Review"
        ]
    )


    investigating_complaints = len(
        [
            complaint
            for complaint in complaints
            if complaint["status"] == "Investigating"
        ]
    )


    resolved_complaints = len(
        [
            complaint
            for complaint in complaints
            if complaint["status"] == "Resolved"
        ]
    )


    # =========================================================
    # RENDER ADMIN DASHBOARD
    # =========================================================

    return render_template(

        "admin.html",

        complaints=complaints,

        repeat_complaints=repeat_complaints,

        total_complaints=total_complaints,

        pending_complaints=pending_complaints,

        under_review_complaints=
            under_review_complaints,

        investigating_complaints=
            investigating_complaints,

        resolved_complaints=
            resolved_complaints
    )
# =========================================================
# GENERATE FSSAI COMPLAINT DRAFT
# =========================================================

@app.route("/admin/generate-fssai-draft")
def generate_fssai_draft():

    if not session.get("admin_logged_in"):

        return redirect("/admin/login")


    shop_name = request.args.get(
        "shop_name",
        ""
    ).strip()


    product_name = request.args.get(
        "product_name",
        ""
    ).strip()


    if not shop_name or not product_name:

        return redirect("/admin")


    cur = None

    complaints = []


    try:

        cur = mysql.connection.cursor()


        # GET ALL MATCHING COMPLAINTS

        cur.execute(
            """
            SELECT
                complaint_id,
                shop_name,
                location,
                product_name,
                expiry_date,
                photo_url,
                created_at
            FROM complaints
            WHERE LOWER(TRIM(shop_name)) = LOWER(TRIM(%s))
            AND LOWER(TRIM(product_name)) = LOWER(TRIM(%s))
            ORDER BY created_at DESC
            """,
            (
                shop_name,
                product_name
            )
        )


        rows = cur.fetchall()


        for row in rows:

            complaints.append({

                "complaint_id": row[0],

                "shop_name": row[1],

                "location": row[2],

                "product_name": row[3],

                "expiry_date": row[4],

                "photo_url": row[5],

                "created_at": row[6]

            })


    except Exception as error:

        print(
            "=== FSSAI DRAFT ERROR ==="
        )

        print(
            repr(error)
        )

        return "Unable to generate FSSAI draft", 500


    finally:

        if cur:

            try:

                cur.close()

            except Exception:

                pass


    complaint_count = len(
        complaints
    )


    # CALCULATE RISK LEVEL

    if complaint_count >= 5:

        risk_level = "Critical Risk"

    elif complaint_count >= 3:

        risk_level = "High Risk"

    elif complaint_count >= 2:

        risk_level = "Medium Risk"

    else:

        risk_level = "Low Risk"


    # CREATE COMPLAINT ID LIST

    complaint_ids = [

        complaint["complaint_id"]

        for complaint in complaints

    ]


    return render_template(

        "fssai_draft.html",

        shop_name=shop_name,

        product_name=product_name,

        complaint_count=complaint_count,

        risk_level=risk_level,

        complaint_ids=complaint_ids,

        complaints=complaints
    )


# =========================================================
# UPDATE COMPLAINT STATUS
# =========================================================

@app.route(
    "/admin/update-complaint",
    methods=["POST"]
)
def update_complaint():

    if not session.get(
        "admin_logged_in"
    ):

        return redirect(
            "/admin/login"
        )

    complaint_id = request.form.get(
        "complaint_id",
        ""
    ).strip().upper()

    new_status = request.form.get(
        "status",
        ""
    ).strip()

    allowed_statuses = {
        "Pending",
        "Under Review",
        "Investigating",
        "Action Taken",
        "Resolved",
        "Rejected"
    }

    if new_status not in allowed_statuses:

        return redirect(
            "/admin"
        )

    if not complaint_id:

        return redirect(
            "/admin"
        )

    cur = None

    try:

        cur = mysql.connection.cursor()

        cur.execute(
            """
            UPDATE complaints
            SET status = %s
            WHERE complaint_id = %s
            """,
            (
                new_status,
                complaint_id
            )
        )

        mysql.connection.commit()

    except Exception as error:

        print(
            "=== UPDATE COMPLAINT ERROR ==="
        )

        print(repr(error))

        try:
            mysql.connection.rollback()
        except Exception:
            pass

    finally:

        if cur:

            try:
                cur.close()
            except Exception:
                pass

    return redirect(
        "/admin"
    )


# =========================================================
# ADMIN LOGOUT
# =========================================================

@app.route("/admin/logout")
def admin_logout():

    session.pop(
        "admin_logged_in",
        None
    )

    return redirect(
        "/admin/login"
    )

# =========================================================
# LOCATION SEARCH
# =========================================================

# =========================================================
# SEARCH SHOP / LOCATION
# =========================================================

# =========================================================
# SEARCH SHOP / LOCATION
# =========================================================

@app.route("/search-location")
def search_location():

    shop_name = request.args.get(
        "shop",
        ""
    ).strip()

    location = request.args.get(
        "location",
        ""
    ).strip()


    print("\n")
    print("=" * 80)
    print("SHOP SEARCH:", shop_name)
    print("LOCATION SEARCH:", location)
    print("=" * 80)


    # =====================================================
    # VALIDATION
    # =====================================================

    if not shop_name and not location:

        print(
            "ERROR: Shop name and location are empty."
        )

        return jsonify([])


    # =====================================================
    # BUILD SEARCH QUERIES
    # =====================================================

    search_queries = []


    # -----------------------------------------------------
    # QUERY 1
    # Exact shop + complete address
    # -----------------------------------------------------

    if shop_name and location:

        search_queries.append(
            f"{shop_name}, {location}, India"
        )


    # -----------------------------------------------------
    # QUERY 2
    # Complete address only
    # -----------------------------------------------------

    if location:

        search_queries.append(
            f"{location}, India"
        )


    # -----------------------------------------------------
    # SPLIT ADDRESS INTO PARTS
    # -----------------------------------------------------

    location_parts = [

        part.strip()

        for part in location.split(",")

        if part.strip()

    ]


    print(
        "LOCATION PARTS:",
        location_parts
    )


    # =====================================================
    # EXTRACT IMPORTANT LOCALITY INFORMATION
    # =====================================================

    state_name = "Maharashtra"

    city_name = ""
    locality_name = ""


    for part in location_parts:

        part_lower = part.lower()


        # -------------------------------------------------
        # CITY
        # -------------------------------------------------

        if part_lower in [
            "kalyan",
            "dombivli",
            "bhiwandi",
            "thane",
            "mumbai"
        ]:

            city_name = part


        # -------------------------------------------------
        # LOCALITY
        # -------------------------------------------------

        if part_lower in [
            "khadakpada",
            "gandhar nagar",
            "ambivali"
        ]:

            locality_name = part


    # -----------------------------------------------------
    # If locality was not detected,
    # use the third-last / nearby address component
    # -----------------------------------------------------

    if not locality_name:

        if len(location_parts) >= 3:

            possible_locality = (
                location_parts[-3]
            )

            if len(possible_locality) >= 3:

                locality_name = (
                    possible_locality
                )


    print(
        "DETECTED CITY:",
        city_name
    )

    print(
        "DETECTED LOCALITY:",
        locality_name
    )


    # =====================================================
    # QUERY 3
    # Locality + city + state
    # =====================================================

    if (
        locality_name
        and
        city_name
    ):

        search_queries.append(

            f"{locality_name}, "
            f"{city_name}, "
            f"{state_name}, India"

        )


    # =====================================================
    # QUERY 4
    # City + state
    # =====================================================

    if city_name:

        search_queries.append(

            f"{city_name}, "
            f"{state_name}, India"

        )


    # =====================================================
    # QUERY 5
    # SHOP + LOCALITY + CITY
    # =====================================================

    if (
        shop_name
        and
        locality_name
        and
        city_name
    ):

        search_queries.append(

            f"{shop_name}, "
            f"{locality_name}, "
            f"{city_name}, "
            f"{state_name}, India"

        )


    # =====================================================
    # REMOVE DUPLICATE QUERIES
    # =====================================================

    search_queries = list(
        dict.fromkeys(
            search_queries
        )
    )


    print(
        "SEARCH QUERIES:",
        search_queries
    )


    # =====================================================
    # SEARCH NOMINATIM
    # =====================================================

    try:

        all_results = []


        for search_query in search_queries:

            print("\n")
            print(
                "NOMINATIM QUERY:",
                search_query
            )


            response = requests.get(

                "https://nominatim.openstreetmap.org/search",

                params={

                    "q":
                        search_query,

                    "format":
                        "json",

                    "limit":
                        10,

                    "addressdetails":
                        1,

                    "countrycodes":
                        "in"

                },

                headers={

                    "User-Agent":
                        "VerifyIN-FoodSafety/1.0"

                },

                timeout=15

            )


            print(
                "NOMINATIM STATUS:",
                response.status_code
            )


            response.raise_for_status()


            results = response.json()


            print(
                "RESULT COUNT:",
                len(results)
            )


            if results:

                all_results.extend(
                    results
                )


        # =================================================
        # REMOVE DUPLICATE COORDINATES
        # =================================================

        unique_results = []

        seen_coordinates = set()


        for result in all_results:

            latitude = result.get(
                "lat"
            )

            longitude = result.get(
                "lon"
            )


            if not latitude or not longitude:

                continue


            coordinate_key = (
                latitude,
                longitude
            )


            if coordinate_key in seen_coordinates:

                continue


            seen_coordinates.add(
                coordinate_key
            )


            unique_results.append(
                result
            )


        print(
            "\nUNIQUE RESULT COUNT:",
            len(unique_results)
        )


        # =================================================
        # FIRST PRIORITY:
        # FIND ACTUAL SHOP / STORE POI
        # =================================================

        shop_result = None


        normalized_shop = (
            shop_name
            .lower()
            .strip()
        )


        if normalized_shop:

            # Remove punctuation for comparison

            normalized_shop_clean = "".join(

                character

                for character
                in normalized_shop

                if character.isalnum()

            )


            for result in unique_results:

                result_name = str(

                    result.get(
                        "name",
                        ""
                    )

                ).lower().strip()


                result_display = str(

                    result.get(
                        "display_name",
                        ""
                    )

                ).lower()


                result_name_clean = "".join(

                    character

                    for character
                    in result_name

                    if character.isalnum()

                )


                # -----------------------------------------
                # Exact / partial shop name match
                # -----------------------------------------

                if (

                    result_name_clean
                    and

                    (
                        result_name_clean
                        ==
                        normalized_shop_clean

                        or

                        normalized_shop_clean
                        in
                        result_name_clean

                        or

                        result_name_clean
                        in
                        normalized_shop_clean
                    )

                ):

                    shop_result = result

                    break


                # -----------------------------------------
                # Shop name inside display name
                # -----------------------------------------

                if (

                    normalized_shop_clean
                    and

                    normalized_shop_clean
                    in
                    "".join(

                        character

                        for character
                        in result_display

                        if character.isalnum()

                    )

                ):

                    shop_result = result

                    break


        # =================================================
        # ACTUAL SHOP FOUND
        # =================================================

        if shop_result:

            print(
                "\nEXACT SHOP RESULT FOUND:"
            )

            print(
                shop_result
            )


            return jsonify(
                [
                    shop_result
                ]
            )


        # =================================================
        # SHOP NOT FOUND
        #
        # IMPORTANT:
        # Do NOT pretend a locality is the shop.
        # Return the best locality only so JavaScript
        # can move the map near the address.
        # =================================================

        location_result = None


        # -------------------------------------------------
        # Prefer locality / neighbourhood
        # -------------------------------------------------

        preferred_types = [

            "neighbourhood",
            "quarter",
            "suburb",
            "village",
            "town",
            "city"

        ]


        for preferred_type in preferred_types:

            for result in unique_results:

                result_type = str(

                    result.get(
                        "type",
                        ""
                    )

                ).lower()


                if result_type == preferred_type:

                    location_result = result

                    break


            if location_result:

                break


        # =================================================
        # FALLBACK:
        # ANY RESULT WITH VALID COORDINATES
        # =================================================

        if location_result is None:

            for result in unique_results:

                if (

                    result.get("lat")
                    and
                    result.get("lon")

                ):

                    location_result = result

                    break


        # =================================================
        # NOTHING FOUND
        # =================================================

        if location_result is None:

            print(
                "\nNO LOCATION FOUND"
            )

            print(
                "=" * 80
            )

            return jsonify([])


        # =================================================
        # RETURN LOCALITY
        # =================================================

        print(
            "\nEXACT SHOP NOT FOUND."
        )

        print(
            "BEST LOCALITY RESULT:",
            location_result
        )


        print(
            "=" * 80
        )


        return jsonify(
            [
                location_result
            ]
        )


    # =====================================================
    # ERROR HANDLING
    # =====================================================

    except requests.exceptions.RequestException as error:

        print(
            "\nNOMINATIM REQUEST ERROR:",
            repr(error)
        )

        print(
            "=" * 80
        )

        return jsonify([])


    except Exception as error:

        print(
            "\nLOCATION SEARCH ERROR:",
            repr(error)
        )

        print(
            "=" * 80
        )

        return jsonify([])

    
# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    print(
        "========================================"
    )

    print(
        "VerifyIN server starting..."
    )

    print(
        f"Admin username: {ADMIN_USERNAME}"
    )

    print(
        "========================================"
    )

    app.run(
        debug=True,
        use_reloader=False,
        host="0.0.0.0",
        port=8000
    )