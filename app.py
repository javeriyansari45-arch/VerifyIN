from flask import (Flask, render_template, request, redirect, session, make_response, jsonify)
from flask_mysqldb import MySQL
from ingredient_lookup import analyze_ingredients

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

    return analyze_ingredients(
        ingredient_text,
        mysql.connection
    )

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

        model="qwen/qwen3.8-27b",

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
# SEARCH LOCATION
# =========================================================

@app.route(
    "/search-location",
    methods=["GET"]
)
def search_location():

    import re
    import time
    import requests

    shop_name = request.args.get(
        "shop",
        ""
    ).strip()

    location_text = request.args.get(
        "location",
        ""
    ).strip()

    if not shop_name and not location_text:

        return jsonify({
            "error":
                "Please enter a shop name or location.",
            "_verifyin_match_type":
                "rejected",
            "_verifyin_confidence":
                0
        }), 400

    # =========================================================
    # NORMALIZATION
    # =========================================================

    def normalize(value):

        value = str(value or "").lower()

        value = re.sub(
            r"[^a-z0-9]+",
            " ",
            value
        )

        value = re.sub(
            r"\s+",
            " ",
            value
        ).strip()

        return value

    def tokens(value):

        ignored = {
            "shop",
            "shopno",
            "shopnumber",
            "no",
            "number",
            "road",
            "rd",
            "street",
            "st",
            "lane",
            "ln",
            "maharashtra",
            "india",
            "east",
            "west",
            "north",
            "south",
            "near",
            "nearby",
            "by",
            "old",
            "new",
            "phase",
            "block",
            "sector",
            "area",
            "roadside"
        }

        return {
            word
            for word in normalize(value).split()
            if len(word) >= 3
            and word not in ignored
        }

    def extract_postcode(value):

        match = re.search(
            r"\b([1-9][0-9]{5})\b",
            str(value or "")
        )

        if match:
            return match.group(1)

        return ""

    postcode = extract_postcode(
        location_text
    )

    normalized_shop = normalize(
        shop_name
    )

    shop_tokens = tokens(
        shop_name
    )

    # =========================================================
    # ADDRESS HELPERS
    # =========================================================

    def get_address(result):

        address = result.get(
            "address",
            {}
        )

        if isinstance(address, dict):
            return address

        return {}

    def get_postcode(result):

        address = get_address(
            result
        )

        value = address.get(
            "postcode",
            ""
        )

        if value:
            return str(value).strip()

        return extract_postcode(
            result.get(
                "display_name",
                ""
            )
        )

    def result_city(result):

        address = get_address(
            result
        )

        for key in [
            "city",
            "town",
            "municipality",
            "village",
            "city_district",
            "state_district"
        ]:

            value = address.get(
                key,
                ""
            )

            if value:
                return normalize(
                    value
                )

        return ""

    def result_localities(result):

        address = get_address(
            result
        )

        values = []

        for key in [
            "suburb",
            "neighbourhood",
            "quarter",
            "residential",
            "village",
            "town",
            "city_district",
            "municipality"
        ]:

            value = address.get(
                key,
                ""
            )

            if value:
                values.append(
                    normalize(value)
                )

        return values

    def result_road(result):

        address = get_address(
            result
        )

        return normalize(
            address.get(
                "road",
                ""
            )
        )

    def result_building(result):

        address = get_address(
            result
        )

        for key in [
            "building",
            "house_number"
        ]:

            value = address.get(
                key,
                ""
            )

            if value:
                return normalize(
                    value
                )

        return ""

    def result_text(result):

        address = get_address(
            result
        )

        values = [
            result.get(
                "name",
                ""
            ),
            result.get(
                "display_name",
                ""
            ),
            address.get(
                "shop",
                ""
            ),
            address.get(
                "brand",
                ""
            ),
            address.get(
                "building",
                ""
            ),
            address.get(
                "road",
                ""
            ),
            address.get(
                "suburb",
                ""
            ),
            address.get(
                "neighbourhood",
                ""
            ),
            address.get(
                "city",
                ""
            ),
            address.get(
                "town",
                ""
            ),
            address.get(
                "village",
                ""
            )
        ]

        return normalize(
            " ".join(
                str(value)
                for value in values
                if value
            )
        )

    def result_type(result):

        return normalize(
            result.get(
                "type",
                ""
            )
        )

    def result_class(result):

        return normalize(
            result.get(
                "class",
                ""
            )
        )

    def is_poi(result):

        r_type = result_type(
            result
        )

        r_class = result_class(
            result
        )

        poi_types = {
            "shop",
            "retail",
            "supermarket",
            "convenience",
            "bakery",
            "restaurant",
            "cafe",
            "fast_food",
            "market",
            "mall",
            "department_store",
            "clothes",
            "beauty",
            "pharmacy",
            "butcher",
            "electronics"
        }

        poi_classes = {
            "shop",
            "amenity",
            "tourism",
            "office"
        }

        return (
            r_type in poi_types
            or
            r_class in poi_classes
        )

    # =========================================================
    # MAHARASHTRA VALIDATION
    # =========================================================

    def explicit_non_maharashtra(
        value
    ):

        text = normalize(
            value
        )

        non_maharashtra_states = {
            "haryana",
            "delhi",
            "uttar pradesh",
            "uttarakhand",
            "rajasthan",
            "gujarat",
            "madhya pradesh",
            "goa",
            "karnataka",
            "telangana",
            "andhra pradesh",
            "tamil nadu",
            "kerala",
            "west bengal",
            "odisha",
            "bihar",
            "jharkhand",
            "chhattisgarh",
            "punjab",
            "himachal pradesh",
            "assam",
            "jammu and kashmir",
            "ladakh",
            "sikkim",
            "tripura",
            "meghalaya",
            "manipur",
            "mizoram",
            "nagaland",
            "arunachal pradesh"
        }

        for state in non_maharashtra_states:

            if state in text:
                return True

        return False

    def is_maharashtra(result):

        address = get_address(
            result
        )

        country_code = normalize(
            address.get(
                "country_code",
                ""
            )
        )

        state = normalize(
            address.get(
                "state",
                ""
            )
        )

        display_name = normalize(
            result.get(
                "display_name",
                ""
            )
        )

        if (
            country_code
            and
            country_code != "in"
        ):
            return False

        if "maharashtra" in state:
            return True

        if "maharashtra" in display_name:
            return True

        return False

    if explicit_non_maharashtra(
        location_text
    ):

        return jsonify({
            "error":
                "The entered address is outside Maharashtra.",
            "_verifyin_match_type":
                "rejected",
            "_verifyin_confidence":
                0
        })

    # =========================================================
    # NOMINATIM
    # =========================================================

    search_url = (
        "https://nominatim.openstreetmap.org/search"
    )

    headers = {
        "User-Agent":
            "VerifyIN-Food-Safety-App/1.0"
            " (food safety verification project)"
    }

    def run_search(params):

        request_params = {
            **params,

            "format":
                "jsonv2",

            "addressdetails":
                1,

            "namedetails":
                1,

            "accept-language":
                "en",

            "countrycodes":
                "in"
        }

        try:

            response = requests.get(
                search_url,
                params=request_params,
                headers=headers,
                timeout=15
            )

            print(
                "Nominatim status:",
                response.status_code
            )

            print(
                "Nominatim URL:",
                response.url
            )

            if response.status_code != 200:

                print(
                    "Nominatim response:",
                    response.text[:500]
                )

                return []

            content_type = (
                response.headers
                .get(
                    "Content-Type",
                    ""
                )
                .lower()
            )

            if "json" not in content_type:

                print(
                    "Nominatim returned non-JSON:",
                    content_type
                )

                print(
                    "Raw response:",
                    response.text[:500]
                )

                return []

            try:

                data = response.json()

            except ValueError as error:

                print(
                    "Nominatim JSON error:",
                    error
                )

                print(
                    "Raw response:",
                    response.text[:500]
                )

                return []

            if not isinstance(
                data,
                list
            ):
                return []

            print(
                "Nominatim results:",
                len(data)
            )

            for index, item in enumerate(
                data[:10],
                start=1
            ):

                print(
                    f"RESULT {index}:",
                    item.get(
                        "display_name",
                        ""
                    ),
                    "| lat:",
                    item.get(
                        "lat"
                    ),
                    "| lon:",
                    item.get(
                        "lon"
                    ),
                    "| type:",
                    item.get(
                        "type"
                    ),
                    "| class:",
                    item.get(
                        "class"
                    ),
                    "| address:",
                    item.get(
                        "address",
                        {}
                    )
                )

            return data

        except requests.exceptions.RequestException as error:

            print(
                "Nominatim request error:",
                error
            )

            return []

    # =========================================================
    # RESULT COLLECTION
    # =========================================================

    shop_results = []
    area_results = []

    seen_shop_coordinates = set()
    seen_area_coordinates = set()

    def add_shop_results(results):

        for result in results:

            if not is_maharashtra(
                result
            ):
                continue

            lat = result.get(
                "lat"
            )

            lon = result.get(
                "lon"
            )

            if not lat or not lon:
                continue

            try:

                key = (
                    round(
                        float(lat),
                        6
                    ),
                    round(
                        float(lon),
                        6
                    )
                )

            except (
                TypeError,
                ValueError
            ):

                continue

            if key in seen_shop_coordinates:
                continue

            seen_shop_coordinates.add(
                key
            )

            shop_results.append(
                result
            )

    def add_area_results(results):

        for result in results:

            if not is_maharashtra(
                result
            ):
                continue

            lat = result.get(
                "lat"
            )

            lon = result.get(
                "lon"
            )

            if not lat or not lon:
                continue

            try:

                key = (
                    round(
                        float(lat),
                        6
                    ),
                    round(
                        float(lon),
                        6
                    )
                )

            except (
                TypeError,
                ValueError
            ):

                continue

            if key in seen_area_coordinates:
                continue

            seen_area_coordinates.add(
                key
            )

            area_results.append(
                result
            )

    # =========================================================
    # CLEAN ADDRESS
    # =========================================================

    clean_location = location_text

    clean_location = re.sub(
        r",?\s*Maharashtra\s*",
        ", ",
        clean_location,
        flags=re.IGNORECASE
    )

    clean_location = re.sub(
        r",?\s*India\s*$",
        "",
        clean_location,
        flags=re.IGNORECASE
    )

    clean_location = re.sub(
        r",\s*,+",
        ", ",
        clean_location
    )

    clean_location = re.sub(
        r"\s+",
        " ",
        clean_location
    ).strip(" ,")

    location_parts = [
        part.strip()
        for part in clean_location.split(",")
        if part.strip()
    ]

    # =========================================================
    # STAGE 1 — EXACT SHOP SEARCH
    # =========================================================

    shop_queries = []

    if shop_name and location_text:

        shop_queries.append({
            "q":
                f"{shop_name}, "
                f"{clean_location}, "
                "Maharashtra, India",

            "layer":
                "poi",

            "limit":
                10
        })

    if shop_name and postcode:

        shop_queries.append({
            "amenity":
                shop_name,

            "postalcode":
                postcode,

            "state":
                "Maharashtra",

            "country":
                "India",

            "layer":
                "poi",

            "limit":
                10
        })

    if shop_name:

        shop_queries.append({
            "q":
                f"{shop_name}, "
                "Maharashtra, India",

            "layer":
                "poi",

            "limit":
                10
        })

    for index, params in enumerate(
        shop_queries
    ):

        results = run_search(
            params
        )

        add_shop_results(
            results
        )

        if index < len(
            shop_queries
        ) - 1:

            time.sleep(
                1.1
            )

    # =========================================================
    # SHOP SCORING
    # =========================================================

    def calculate_shop_score(
        result
    ):

        address = get_address(
            result
        )

        full_text = result_text(
            result
        )

        result_name = normalize(
            result.get(
                "name",
                ""
            )
        )

        result_shop = normalize(
            address.get(
                "shop",
                ""
            )
        )

        result_brand = normalize(
            address.get(
                "brand",
                ""
            )
        )

        possible_names = [
            result_name,
            result_shop,
            result_brand
        ]

        score = 0

        shop_exact = False
        shop_partial = False

        if normalized_shop:

            for name in possible_names:

                if not name:
                    continue

                if name == normalized_shop:

                    shop_exact = True

                    break

                if (
                    normalized_shop in name
                    or
                    name in normalized_shop
                ):

                    shop_partial = True

            if shop_exact:

                score += 30

            elif shop_partial:

                score += 24

            elif shop_tokens:

                matched = sum(
                    1
                    for token
                    in shop_tokens
                    if token in full_text
                )

                ratio = (
                    matched
                    /
                    len(shop_tokens)
                )

                if ratio >= 0.80:

                    score += 20

                elif ratio >= 0.60:

                    score += 12

                elif ratio >= 0.40:

                    score += 6

        # -----------------------------------------------------
        # PIN
        # -----------------------------------------------------

        result_postcode = get_postcode(
            result
        )

        postcode_match = False

        if postcode:

            if result_postcode == postcode:

                score += 25

                postcode_match = True

            elif result_postcode:

                score -= 30

        # -----------------------------------------------------
        # CITY
        # -----------------------------------------------------

        result_city_name = result_city(
            result
        )

        city_match = False

        if result_city_name:

            city_tokens = tokens(
                result_city_name
            )

            location_words = tokens(
                clean_location
            )

            if city_tokens & location_words:

                city_match = True

                score += 15

        # -----------------------------------------------------
        # LOCALITY
        # -----------------------------------------------------

        locality_text = normalize(
            " ".join(
                result_localities(
                    result
                )
            )
        )

        location_tokens = tokens(
            clean_location
        )

        locality_matches = sum(
            1
            for token in location_tokens
            if token in locality_text
        )

        if location_tokens:

            locality_ratio = (
                locality_matches
                /
                len(location_tokens)
            )

            if locality_ratio >= 0.50:

                score += 15

            elif locality_ratio >= 0.25:

                score += 8

        # -----------------------------------------------------
        # ROAD
        # -----------------------------------------------------

        road = result_road(
            result
        )

        road_tokens = tokens(
            road
        )

        location_road_tokens = tokens(
            clean_location
        )

        road_match = bool(
            road_tokens
            &
            location_road_tokens
        )

        if road_match:

            score += 10

        # -----------------------------------------------------
        # POI
        # -----------------------------------------------------

        poi = is_poi(
            result
        )

        if poi:

            if result_type(
                result
            ) in {
                "shop",
                "retail",
                "supermarket",
                "convenience"
            }:

                score += 5

            elif result_class(
                result
            ) in {
                "shop",
                "amenity"
            }:

                score += 3

        if result_type(
            result
        ) in {
            "postcode",
            "county",
            "state",
            "country"
        }:

            score -= 40

        score = max(
            0,
            min(
                100,
                score
            )
        )

        return {
            "score":
                int(score),

            "shop_exact":
                shop_exact,

            "shop_partial":
                shop_partial,

            "postcode_match":
                postcode_match,

            "city_match":
                city_match,

            "road_match":
                road_match,

            "is_poi":
                poi,

            "type":
                result_type(
                    result
                ),

            "class":
                result_class(
                    result
                )
        }

    scored_shop_results = []

    for result in shop_results:

        scoring = calculate_shop_score(
            result
        )

        result[
            "_verifyin_score"
        ] = scoring[
            "score"
        ]

        result[
            "_verifyin_scoring"
        ] = scoring

        scored_shop_results.append(
            result
        )

        print(
            "SHOP SCORE:",
            scoring["score"],
            "|",
            result.get(
                "display_name",
                ""
            )
        )

        print(
            "SHOP DETAILS:",
            scoring
        )

    scored_shop_results.sort(
        key=lambda result:
            result.get(
                "_verifyin_score",
                0
            ),
        reverse=True
    )

    # =========================================================
    # EXACT SHOP VERIFICATION
    # =========================================================

    if scored_shop_results:

        best_shop = (
            scored_shop_results[0]
        )

        best_shop_score = int(
            best_shop.get(
                "_verifyin_score",
                0
            )
        )

        shop_scoring = (
            best_shop.get(
                "_verifyin_scoring",
                {}
            )
        )

        exact_shop_candidate = (
            best_shop_score >= 80
            and
            shop_scoring.get(
                "shop_exact",
                False
            )
            and
            shop_scoring.get(
                "postcode_match",
                not bool(postcode)
            )
            and
            shop_scoring.get(
                "is_poi",
                False
            )
        )

        if exact_shop_candidate:

            response = {

                "lat":
                    best_shop.get(
                        "lat"
                    ),

                "lon":
                    best_shop.get(
                        "lon"
                    ),

                "display_name":
                    best_shop.get(
                        "display_name",
                        ""
                    ),

                "name":
                    best_shop.get(
                        "name",
                        ""
                    ),

                "address":
                    best_shop.get(
                        "address",
                        {}
                    ),

                "_verifyin_match_type":
                    "exact",

                "_verifyin_confidence":
                    best_shop_score,

                "_verifyin_message":
                    "Exact shop location verified."
            }

            print(
                "VERIFYIN FINAL:",
                "exact",
                best_shop_score,
                "|",
                best_shop.get(
                    "display_name",
                    ""
                )
            )

            return jsonify([
                response
            ])

    # =========================================================
    # STAGE 2 — AREA FALLBACK
    # =========================================================

    area_queries = []

    # ---------------------------------------------------------
    # REMOVE NOISE FROM ADDRESS
    # ---------------------------------------------------------

    ignored_area_parts = {
        "maharashtra",
        "india",
        "east",
        "west",
        "north",
        "south",
        "old",
        "new",
        "near",
        "nearby",
        "by",
        "shop",
        "shop no",
        "shop number",
        "building"
    }

    meaningful_parts = []

    for part in location_parts:

        normalized_part = normalize(
            part
        )

        if not normalized_part:
            continue

        if normalized_part in ignored_area_parts:
            continue

        if re.fullmatch(
            r"[0-9 ]+",
            normalized_part
        ):
            continue

        if len(
            tokens(part)
        ) == 0:
            continue

        meaningful_parts.append(
            part
        )

    # ---------------------------------------------------------
    # IDENTIFY CITY / DISTRICT
    # ---------------------------------------------------------

    city_candidates = []

    known_maharashtra_city_words = {
        "mumbai",
        "thane",
        "palghar",
        "navi mumbai",
        "kalyan",
        "dombivli",
        "bhiwandi",
        "vasai",
        "virar",
        "pune",
        "nashik",
        "nagpur",
        "aurangabad",
        "chhatrapati sambhajinagar",
        "kolhapur",
        "satara",
        "sangli",
        "solapur",
        "jalgaon",
        "akola",
        "amravati",
        "ahmednagar",
        "ahilyanagar",
        "ratnagiri",
        "sindhudurg",
        "dhule",
        "nandurbar",
        "latur",
        "beed",
        "parbhani",
        "hingoli",
        "nanded",
        "washim",
        "yavatmal",
        "wardha",
        "buldhana",
        "gondia",
        "bhandara",
        "chandrapur",
        "gadchiroli",
        "raigad"
    }

    for part in meaningful_parts:

        normalized_part = normalize(
            part
        )

        if normalized_part in known_maharashtra_city_words:

            city_candidates.append(
                part
            )

    # ---------------------------------------------------------
    # PRIORITY 1 — LOCALITY + CITY
    # ---------------------------------------------------------

    for part in meaningful_parts:

        normalized_part = normalize(
            part
        )

        if normalized_part in {
            normalize(city)
            for city in city_candidates
        }:

            continue

        if len(
            tokens(part)
        ) < 1:

            continue

        for city in city_candidates:

            area_queries.append({
                "q":
                    f"{part}, "
                    f"{city}, "
                    "Maharashtra, India",

                "layer":
                    "address",

                "limit":
                    10
            })

    # ---------------------------------------------------------
    # PRIORITY 2 — ROAD + CITY
    # ---------------------------------------------------------

    for part in meaningful_parts:

        normalized_part = normalize(
            part
        )

        is_road = (
            "road" in normalized_part
            or
            normalized_part.endswith(
                " rd"
            )
        )

        if not is_road:
            continue

        if city_candidates:

            for city in city_candidates:

                area_queries.append({
                    "q":
                        f"{part}, "
                        f"{city}, "
                        "Maharashtra, India",

                    "layer":
                        "address",

                    "limit":
                        10
                })

        else:

            area_queries.append({
                "q":
                    f"{part}, "
                    "Maharashtra, India",

                "layer":
                    "address",

                "limit":
                    10
            })

    # ---------------------------------------------------------
    # PRIORITY 3 — COMBINATIONS
    # ---------------------------------------------------------

    if len(
        meaningful_parts
    ) >= 2:

        for count in [
            2,
            3
        ]:

            if len(
                meaningful_parts
            ) < count:

                continue

            combination = ", ".join(
                meaningful_parts[
                    -count:
                ]
            )

            area_queries.append({
                "q":
                    f"{combination}, "
                    "Maharashtra, India",

                "layer":
                    "address",

                "limit":
                    10
            })

    # ---------------------------------------------------------
    # PRIORITY 4 — CITY / DISTRICT
    # ---------------------------------------------------------

    for city in city_candidates:

        area_queries.append({
            "q":
                f"{city}, "
                "Maharashtra, India",

            "layer":
                "address",

            "limit":
                10
        })

    # ---------------------------------------------------------
    # PRIORITY 5 — FULL LOCATION
    # ---------------------------------------------------------

    if clean_location:

        area_queries.append({
            "q":
                f"{clean_location}, "
                "Maharashtra, India",

            "layer":
                "address",

            "limit":
                10
        })

    # ---------------------------------------------------------
    # PRIORITY 6 — POSTCODE
    # ---------------------------------------------------------

    if postcode:

        area_queries.append({
            "postalcode":
                postcode,

            "state":
                "Maharashtra",

            "country":
                "India",

            "layer":
                "address",

            "limit":
                10
        })

    # ---------------------------------------------------------
    # REMOVE DUPLICATE QUERIES
    # ---------------------------------------------------------

    unique_area_queries = []

    seen_queries = set()

    for query in area_queries:

        query_key = tuple(
            sorted(
                (
                    str(key),
                    str(value)
                )
                for key, value
                in query.items()
            )
        )

        if query_key in seen_queries:
            continue

        seen_queries.add(
            query_key
        )

        unique_area_queries.append(
            query
        )

    area_queries = (
        unique_area_queries
    )

    # =========================================================
    # RUN AREA SEARCHES
    # =========================================================

    for index, params in enumerate(
        area_queries
    ):

        results = run_search(
            params
        )

        add_area_results(
            results
        )

        if index < len(
            area_queries
        ) - 1:

            time.sleep(
                1.1
            )

    # =========================================================
    # AREA VALIDATION
    # =========================================================

    def is_useful_area(result):

        r_type = result_type(
            result
        )

        useful_types = {
            "city",
            "town",
            "village",
            "suburb",
            "neighbourhood",
            "quarter",
            "residential",
            "administrative",
            "road"
        }

        return (
            r_type in useful_types
        )

    # =========================================================
    # AREA SCORING
    # =========================================================

    def calculate_area_score(
        result
    ):

        if not is_useful_area(
            result
        ):

            return {
                "score":
                    0,

                "city_points":
                    0,

                "locality_points":
                    0,

                "road_points":
                    0,

                "postcode_points":
                    0,

                "building_points":
                    0,

                "type":
                    result_type(
                        result
                    )
            }

        score = 0

        details = {
            "city": 0,
            "locality": 0,
            "road": 0,
            "postcode": 0,
            "building": 0,
            "type":
                result_type(
                    result
                )
        }

        city_name = result_city(
            result
        )

        locality_values = (
            result_localities(
                result
            )
        )

        locality_text = normalize(
            " ".join(
                locality_values
            )
        )

        road = result_road(
            result
        )

        result_postcode = get_postcode(
            result
        )

        normalized_parts = [
            normalize(part)
            for part in meaningful_parts
        ]

        normalized_parts = [
            part
            for part in normalized_parts
            if part
        ]

        # -----------------------------------------------------
        # CITY
        # -----------------------------------------------------

        if city_name:

            city_tokens = tokens(
                city_name
            )

            matched_city = False

            for part in normalized_parts:

                part_tokens = tokens(
                    part
                )

                if not part_tokens:
                    continue

                if (
                    city_tokens
                    &
                    part_tokens
                ):

                    matched_city = True

                    break

            if matched_city:

                details["city"] = 25

                score += 25

        # -----------------------------------------------------
        # LOCALITY
        # -----------------------------------------------------

        locality_matches = 0

        for part in normalized_parts:

            part_tokens = tokens(
                part
            )

            if not part_tokens:
                continue

            matched = sum(
                1
                for token
                in part_tokens
                if token in locality_text
            )

            if matched == len(
                part_tokens
            ):

                locality_matches += 1

        if locality_matches >= 2:

            details["locality"] = 30

            score += 30

        elif locality_matches == 1:

            details["locality"] = 20

            score += 20

        # -----------------------------------------------------
        # ROAD
        # -----------------------------------------------------

        road_tokens = tokens(
            road
        )

        location_road_tokens = tokens(
            clean_location
        )

        if (
            road_tokens
            &
            location_road_tokens
        ):

            details["road"] = 15

            score += 15

        # -----------------------------------------------------
        # PIN
        # -----------------------------------------------------

        if postcode:

            if result_postcode == postcode:

                details["postcode"] = 15

                score += 15

            elif result_postcode:

                score -= 20

        # -----------------------------------------------------
        # BUILDING
        # -----------------------------------------------------

        building = result_building(
            result
        )

        if building:

            building_tokens = tokens(
                building
            )

            location_tokens_for_building = tokens(
                clean_location
            )

            if (
                building_tokens
                &
                location_tokens_for_building
            ):

                details["building"] = 5

                score += 5

        # -----------------------------------------------------
        # TYPE
        # -----------------------------------------------------

        r_type = result_type(
            result
        )

        if r_type in {
            "suburb",
            "neighbourhood",
            "quarter",
            "town",
            "city",
            "village",
            "residential"
        }:

            score += 10

        if r_type == "administrative":

            if details["city"] == 0:

                score -= 10

        if r_type in {
            "postcode",
            "county",
            "state",
            "country"
        }:

            score -= 30

        # -----------------------------------------------------
        # POI PROTECTION
        # -----------------------------------------------------

        if is_poi(result):

            if details["locality"] < 20:

                score -= 10

        score = max(
            0,
            min(
                100,
                score
            )
        )

        return {
            "score":
                int(score),

            "city_points":
                details["city"],

            "locality_points":
                details["locality"],

            "road_points":
                details["road"],

            "postcode_points":
                details["postcode"],

            "building_points":
                details["building"],

            "type":
                r_type
        }

    scored_area_results = []

    for result in area_results:

        scoring = calculate_area_score(
            result
        )

        result[
            "_verifyin_area_score"
        ] = scoring[
            "score"
        ]

        result[
            "_verifyin_area_scoring"
        ] = scoring

        scored_area_results.append(
            result
        )

        print(
            "AREA SCORE:",
            scoring["score"],
            "|",
            result.get(
                "display_name",
                ""
            )
        )

        print(
            "AREA DETAILS:",
            scoring
        )

    scored_area_results.sort(
        key=lambda result:
            result.get(
                "_verifyin_area_score",
                0
            ),
        reverse=True
    )

    # =========================================================
    # AREA RESULT
    # =========================================================

    if scored_area_results:

        best_area = (
            scored_area_results[0]
        )

        area_score = int(
            best_area.get(
                "_verifyin_area_score",
                0
            )
        )

        area_scoring = (
            best_area.get(
                "_verifyin_area_scoring",
                {}
            )
        )

        valid_area = (
            area_score >= 25
            and
            (
                area_scoring.get(
                    "city_points",
                    0
                ) > 0
                or
                area_scoring.get(
                    "locality_points",
                    0
                ) > 0
                or
                area_scoring.get(
                    "road_points",
                    0
                ) > 0
            )
        )

        if valid_area:

            response = {

                "lat":
                    best_area.get(
                        "lat"
                    ),

                "lon":
                    best_area.get(
                        "lon"
                    ),

                "display_name":
                    best_area.get(
                        "display_name",
                        ""
                    ),

                "name":
                    best_area.get(
                        "name",
                        ""
                    ),

                "address":
                    best_area.get(
                        "address",
                        {}
                    ),

                "_verifyin_match_type":
                    "area",

                "_verifyin_confidence":
                    area_score,

                "_verifyin_message":
                    (
                        "Nearby area found. "
                        "The exact shop could not "
                        "be verified automatically. "
                        "Please click the exact shop "
                        "location on the map before "
                        "submitting."
                    )
            }

            print(
                "VERIFYIN FINAL:",
                "area",
                area_score,
                "|",
                best_area.get(
                    "display_name",
                    ""
                )
            )

            return jsonify([
                response
            ])

    # =========================================================
    # MANUAL LOCATION
    # =========================================================

    response = {

        "lat":
            None,

        "lon":
            None,

        "display_name":
            "",

        "name":
            shop_name,

        "address":
            {},

        "_verifyin_match_type":
            "manual",

        "_verifyin_confidence":
            0,

        "_verifyin_message":
            (
                "The exact shop and nearby "
                "area could not be reliably "
                "identified. Please click the "
                "exact shop location on the map."
            )
    }

    print(
        "VERIFYIN FINAL:",
        "manual",
        0
    )

    return jsonify([
        response
    ])

    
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