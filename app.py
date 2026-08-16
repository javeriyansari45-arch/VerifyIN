from flask import Flask, render_template, request
from flask_mysqldb import MySQL
import cloudinary
import cloudinary.uploader
import re
import calendar
from datetime import date
import ssl
ssl._create_default_https_context = ssl._create_unverified_context
import os
from groq import Groq
import base64
import uuid
from dotenv import load_dotenv

load_dotenv()

# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

# =========================================================
# GROQ
# =========================================================

client = Groq(
    api_key=os.environ.get("GROQ_API_KEY")
)

# =========================================================
# MYSQL
# =========================================================

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = os.environ.get("MYSQL_PASSWORD")
app.config['MYSQL_DB'] = 'verifyin'

mysql = MySQL(app)

# =========================================================
# CLOUDINARY
# =========================================================

cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET")
)

# =========================================================
# UPLOAD SETTINGS
# =========================================================

UPLOAD_DIR = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {
    'jpg',
    'jpeg',
    'png',
    'webp'
}

# =========================================================
# MONTHS
# =========================================================

MONTHS = {
    'jan': 1,
    'feb': 2,
    'mar': 3,
    'apr': 4,
    'may': 5,
    'jun': 6,
    'jul': 7,
    'aug': 8,
    'sep': 9,
    'oct': 10,
    'nov': 11,
    'dec': 12
}

# =========================================================
# RISKY INGREDIENTS
# =========================================================

RISKY_INGREDIENTS = {

    "sodium benzoate": {
        "code": "INS 211",
        "risk": "High",
        "note": (
            "May trigger allergic reactions in sensitive individuals; "
            "restricted combination with ascorbic acid."
        )
    },

    "tartrazine": {
        "code": "INS 102",
        "risk": "Moderate",
        "note": (
            "Synthetic yellow dye linked to hypersensitivity reactions "
            "in some individuals, especially children."
        )
    },

    "monosodium glutamate": {
        "code": "INS 621",
        "risk": "Moderate",
        "note": (
            "Flavor enhancer; some individuals report sensitivity "
            "reactions such as headache or flushing."
        )
    },

    "potassium bromate": {
        "code": "INS 924",
        "risk": "High",
        "note": (
            "Banned as a food additive in several countries; "
            "linked to carcinogenic potential in animal studies."
        )
    },

    "aspartame": {
        "code": "INS 951",
        "risk": "Moderate",
        "note": (
            "Artificial sweetener; not recommended for individuals "
            "with phenylketonuria."
        )
    },

    "sunset yellow": {
        "code": "INS 110",
        "risk": "Moderate",
        "note": (
            "Synthetic dye associated with hyperactivity concerns "
            "in children in some studies."
        )
    },

    "sodium nitrite": {
        "code": "INS 250",
        "risk": "High",
        "note": (
            "Preservative in processed meats; linked to nitrosamine "
            "formation with prolonged high intake."
        )
    },

    "trans fat": {
        "code": "TFA",
        "risk": "High",
        "note": (
            "Raises LDL cholesterol; linked to cardiovascular risk "
            "with regular consumption."
        )
    }
}


# =========================================================
# INGREDIENT CHECK
# =========================================================

def check_ingredient_risks(ingredient_text):

    if not ingredient_text:
        return []

    if ingredient_text.strip().lower() in (
        'not found',
        'not visible',
        'not clearly visible',
        ''
    ):
        return []

    text_lower = ingredient_text.lower()

    matches = []

    for key, info in RISKY_INGREDIENTS.items():

        if key in text_lower:

            matches.append({
                "name": key.title(),
                "code": info["code"],
                "risk": info["risk"],
                "note": info["note"]
            })

    return matches


# =========================================================
# SAFETY SCORE
# =========================================================

def compute_safety_score(status, risky_matches):

    score = 100

    if status == 'EXPIRED':
        score -= 50

    elif status == 'UNKNOWN':
        score -= 15

    for item in risky_matches:

        if item["risk"] == "High":
            score -= 20

        else:
            score -= 10

    return max(0, min(100, score))


# =========================================================
# DATE HELPERS
# =========================================================

def is_plausible_year(year):

    return 2020 <= year <= 2035


def parse_indian_date(raw, is_expiry=False, mfg_date=None):

    if not raw:
        return None, None

    if raw.strip().lower() in (
        'not found',
        'not visible',
        '',
        'not clearly visible'
    ):
        return None, None

    s = raw.strip().upper()

    # -----------------------------------------------------
    # Relative expiry
    # -----------------------------------------------------

    match = re.search(
        r'(\d{1,2})\s*(MONTHS?|M)\b',
        s
    )

    if is_expiry and match and mfg_date is not None:

        months_to_add = int(match.group(1))

        total_month = (
            mfg_date.month - 1 +
            months_to_add
        )

        year = (
            mfg_date.year +
            total_month // 12
        )

        month = (
            total_month % 12
        ) + 1

        day = min(
            mfg_date.day,
            calendar.monthrange(year, month)[1]
        )

        return date(
            year,
            month,
            day
        ), 'relative'

    # -----------------------------------------------------
    # Remove clock-like text
    # -----------------------------------------------------

    s = re.sub(
        r'\(\d{1,2}:\d{2}\)',
        '',
        s
    )

    s = s.replace(' ', '')

    # -----------------------------------------------------
    # DD/MM/YYYY
    # DD-MM-YYYY
    # DD.MM.YYYY
    # -----------------------------------------------------

    match = re.search(
        r'(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})(?=\D|$)',
        s
    )

    if match:

        day = int(match.group(1))
        month = int(match.group(2))
        year = match.group(3)

        year = (
            int(year)
            if len(year) == 4
            else 2000 + int(year)
        )

        if not is_plausible_year(year):
            return None, None

        if not (1 <= month <= 12):
            return None, None

        try:

            return date(
                year,
                month,
                day
            ), 'day'

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # DD/MMM/YY
    # Example: 27/DEC/26
    # -----------------------------------------------------

    match = re.search(
        r'(\d{1,2})[/\-]([A-Z]{3,4})(?:[/\-](\d{2,4}))?(?=\D|$)',
        s
    )

    if match and match.group(2).lower()[:3] in MONTHS:

        day = int(match.group(1))

        month = MONTHS[
            match.group(2).lower()[:3]
        ]

        if not match.group(3):
            return None, None

        year = match.group(3)

        year = (
            int(year)
            if len(year) == 4
            else 2000 + int(year)
        )

        if not is_plausible_year(year):
            return None, None

        try:

            return date(
                year,
                month,
                day
            ), 'day'

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # DD MMM YY
    # DDMMMYY
    # -----------------------------------------------------

    match = re.search(
        r'(\d{1,2})([A-Z]{3,4})(\d{2,4})(?=\D|$)',
        s
    )

    if match and match.group(2).lower()[:3] in MONTHS:

        day = int(match.group(1))

        month = MONTHS[
            match.group(2).lower()[:3]
        ]

        year = match.group(3)

        year = (
            int(year)
            if len(year) == 4
            else 2000 + int(year)
        )

        if not is_plausible_year(year):
            return None, None

        try:

            return date(
                year,
                month,
                day
            ), 'day'

        except ValueError:

            return None, None

    # -----------------------------------------------------
    # MMM:YY
    # MMM-YY
    # MMM.YY
    # -----------------------------------------------------

    match = re.search(
        r'([A-Z]{3,4})[:\-.]?(\d{2,4})(?=\D|$)',
        s
    )

    if match and match.group(1).lower()[:3] in MONTHS:

        month = MONTHS[
            match.group(1).lower()[:3]
        ]

        year = match.group(2)

        year = (
            int(year)
            if len(year) == 4
            else 2000 + int(year)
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

        return date(
            year,
            month,
            day
        ), 'month'

    # -----------------------------------------------------
    # MMMYYYY
    # -----------------------------------------------------

    match = re.search(
        r'([A-Z]{3})(\d{4})(?=\D|$)',
        s
    )

    if match and match.group(1).lower() in MONTHS:

        month = MONTHS[
            match.group(1).lower()
        ]

        year = int(match.group(2))

        if not is_plausible_year(year):
            return None, None

        if is_expiry:

            day = calendar.monthrange(
                year,
                month
            )[1]

        else:

            day = 1

        return date(
            year,
            month,
            day
        ), 'month'

    return None, None


# =========================================================
# FILE CHECK
# =========================================================

def allowed_file(filename):

    return (
        '.' in filename and
        filename.rsplit('.', 1)[-1].lower()
        in ALLOWED_EXTENSIONS
    )


# =========================================================
# GROQ VISION
# =========================================================

def call_vision_model(image_data):

    prompt_text = """
This is a photo that may or may not show an Indian packaged food/beverage product label.

FIRST, check carefully whether this image shows an actual food/beverage PRODUCT with:

- product name
- ingredients
- manufacturing date
- expiry date

printed or labelled on it.

If this is only a plastic cap, lid, closure, recycling symbol,
plastic marking, embossed mold code, or surface without actual
product information, respond exactly:

NO_PRODUCT_LABEL_DETECTED

Do not invent dates.

If a real product label is visible, extract the following:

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

If the expiry date appears before manufacturing,
re-check the dates.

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
                            "url":
                            f"data:image/jpeg;base64,{image_data}"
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

    content = response.choices[0].message.content

    if content is None:

        raise ValueError(
            "Model returned empty content."
        )

    return content


# =========================================================
# HOME
# =========================================================

@app.route('/')
def home():

    cur = mysql.connection.cursor()

    # -----------------------------------------------------
    # Total scans
    # -----------------------------------------------------

    cur.execute(
        "SELECT COUNT(*) FROM scans"
    )

    products_checked = cur.fetchone()[0]

    # -----------------------------------------------------
    # Total ingredients reviewed
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT COALESCE(
            SUM(ingredient_count),
            0
        )
        FROM scans
        """
    )

    ingredients_reviewed = cur.fetchone()[0]

    # -----------------------------------------------------
    # Complaints
    # -----------------------------------------------------

    cur.execute(
        "SELECT COUNT(*) FROM complaints"
    )

    reports_submitted = cur.fetchone()[0]

    # -----------------------------------------------------
    # Safety alerts
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT COUNT(*)
        FROM scans
        WHERE status = 'EXPIRED'
           OR risky_count > 0
        """
    )

    safety_alerts = cur.fetchone()[0]

    # -----------------------------------------------------
    # Recent scans
    #
    # IMPORTANT:
    # Your database uses:
    # image_url
    # created_at
    #
    # NOT:
    # image_path
    # scanned_at
    # -----------------------------------------------------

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

    cur.close()

    recent_scans = []

    for row in rows:

        recent_scans.append({

            "product_name":
                row[0] or "Unknown product",

            "image_path":
                row[1],

            "status":
                row[2],

            "scanned_at":
                row[3]
        })

    return render_template(

        'home.html',

        products_checked=products_checked,

        ingredients_reviewed=ingredients_reviewed,

        reports_submitted=reports_submitted,

        safety_alerts=safety_alerts,

        recent_scans=recent_scans
    )


# =========================================================
# INGREDIENT CHECK
# =========================================================

@app.route('/ingredient-check', methods=['GET', 'POST'])
def ingredient_check():
    prefill = request.args.get('ingredients', '')
    ingredients_raw = None
    risky_ingredients = None
    error = None

    if request.method == 'POST':
        ingredients_raw = request.form.get('ingredients', '').strip()

        if not ingredients_raw:
            error = "Please enter at least one ingredient."
        else:
            risky_ingredients = check_ingredient_risks(ingredients_raw)
            prefill = ingredients_raw

    return render_template(
        'ingredient_check.html',
        prefill=prefill,
        ingredients_raw=ingredients_raw,
        risky_ingredients=risky_ingredients,
        error=error
    )

# =========================================================
# COMPLAINT
# =========================================================

@app.route(
    '/complaint',
    methods=['GET', 'POST']
)
def complaint():

    if request.method == 'POST':

        shop_name = request.form['shop_name']

        location = request.form['location']

        product_name = request.form['product_name']

        photo_url = None

        if 'photo' in request.files:

            photo = request.files['photo']

            if photo.filename != '':

                upload_result = (
                    cloudinary.uploader.upload(photo)
                )

                photo_url = upload_result[
                    'secure_url'
                ]

        complaint_id = (
            "VRF-" +
            uuid.uuid4().hex[:6].upper()
        )

        cur = mysql.connection.cursor()

        cur.execute(

            """
            INSERT INTO complaints
            (
                complaint_id,
                shop_name,
                location,
                product_name,
                photo_url
            )
            VALUES (%s, %s, %s, %s, %s)
            """,

            (
                complaint_id,
                shop_name,
                location,
                product_name,
                photo_url
            )
        )

        mysql.connection.commit()

        cur.close()

        return render_template(
            'complaint_submitted.html',
            complaint_id=complaint_id
        )

    return render_template(
        'complaint.html'
    )


# =========================================================
# SCAN
# =========================================================

@app.route(
    '/scan',
    methods=['GET', 'POST']
)
def scan():

    # -----------------------------------------------------
    # GET
    # -----------------------------------------------------

    if request.method != 'POST':

        return render_template(
            'scan.html'
        )

    # -----------------------------------------------------
    # PHOTO
    # -----------------------------------------------------

    photo = request.files.get('photo')

    if not photo or photo.filename == '':

        return render_template(
            'scan.html',
            error="No photo uploaded."
        )

    # -----------------------------------------------------
    # FILE TYPE
    # -----------------------------------------------------

    if not allowed_file(photo.filename):

        return render_template(

            'scan.html',

            error=(
                "Unsupported file type. "
                "Use jpg, png, or webp."
            )
        )

    # -----------------------------------------------------
    # SAVE IMAGE
    # -----------------------------------------------------

    ext = photo.filename.rsplit(
        '.',
        1
    )[-1].lower()

    unique_name = (
        f"{uuid.uuid4().hex}.{ext}"
    )

    photo_path = os.path.join(
        UPLOAD_DIR,
        unique_name
    )

    photo.save(photo_path)

    scan_image_rel = (
        f"uploads/{unique_name}"
    )

    # -----------------------------------------------------
    # DEFAULT VALUES
    # -----------------------------------------------------

    mfg = 'Not found'

    exp = 'Not found'

    name = 'Not visible'

    brand = 'Not visible'

    ingredients_raw = 'Not found'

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

            image_data = base64.b64encode(
                file.read()
            ).decode()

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

        if result.strip() == "NO_PRODUCT_LABEL_DETECTED":

            try:
                os.remove(photo_path)
            except OSError:
                pass

            return render_template(

                'scan.html',

                error=(
                    "No product label detected. "
                    "Please photograph the back or side "
                    "panel showing the product name, "
                    "ingredients, and manufacturing/"
                    "expiry dates."
                )
            )

        # -------------------------------------------------
        # PARSE AI RESPONSE
        # -------------------------------------------------

        for line in result.split('\n'):

            line = (
                line
                .replace('*', '')
                .replace('`', '')
                .strip()
            )

            if line.startswith(
                'Manufacturing Date Precision:'
            ):

                mfg_precision_hint = (
                    line
                    .split(':', 1)[1]
                    .strip()
                    .lower()
                )

            elif line.startswith(
                'Expiry Date Precision:'
            ):

                exp_precision_hint = (
                    line
                    .split(':', 1)[1]
                    .strip()
                    .lower()
                )

            elif line.startswith(
                'Manufacturing Date:'
            ):

                mfg = (
                    line
                    .split(':', 1)[1]
                    .strip()
                )

            elif line.startswith(
                'Expiry Date:'
            ):

                exp = (
                    line
                    .split(':', 1)[1]
                    .strip()
                )

            elif line.startswith(
                'Product Name:'
            ):

                name = (
                    line
                    .split(':', 1)[1]
                    .strip()
                )

            elif line.startswith(
                'Brand:'
            ):

                brand = (
                    line
                    .split(':', 1)[1]
                    .strip()
                )

            elif line.startswith(
                'Ingredients:'
            ):

                ingredients_raw = (
                    line
                    .split(':', 1)[1]
                    .strip()
                )

    except Exception as error:

        print(
            "=== SCAN ERROR ==="
        )

        print(
            repr(error)
        )

        app.logger.error(
            f"Vision model call failed: {error}"
        )

        try:

            os.remove(photo_path)

        except OSError:

            pass

        return render_template(

            'scan.html',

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

    # -----------------------------------------------------
    # DATE SANITY CHECK
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # MONTH PRECISION
    # -----------------------------------------------------

    if (
        mfg_precision_hint == 'month'
        and mfg_date
        and mfg_precision == 'day'
    ):

        mfg_date = date(
            mfg_date.year,
            mfg_date.month,
            1
        )

        mfg_precision = 'month'

    if (
        exp_precision_hint == 'month'
        and exp_date
        and exp_precision == 'day'
    ):

        exp_date = date(
            exp_date.year,
            exp_date.month,
            calendar.monthrange(
                exp_date.year,
                exp_date.month
            )[1]
        )

        exp_precision = 'month'

    # =====================================================
    # STATUS
    # =====================================================

    today = date.today()

    if exp_date is None:

        status = 'UNKNOWN'

    else:

        if exp_date >= today:

            status = 'VALID'

        else:

            status = 'EXPIRED'

    # =====================================================
    # PRECISION NOTE
    # =====================================================

    precision_note = None

    if exp_precision == 'month':

        precision_note = (
            "Note: only month/year printed on label, "
            "day assumed as month-end for expiry check."
        )

    elif exp_precision == 'relative':

        precision_note = (
            "Note: expiry calculated from manufacturing "
            "date + printed duration."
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

        141 -
        (
            safety_score /
            100 *
            141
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
            'not found',
            'not visible',
            ''
        )
    ):

        ingredient_count = len(
            [
                ingredient
                for ingredient
                in ingredients_raw.split(',')
                if ingredient.strip()
            ]
        )

    else:

        ingredient_count = 0

    # =====================================================
    # SAVE SCAN
    #
    # IMPORTANT:
    #
    # Your actual table has:
    #
    # id
    # user_id
    # product_name
    # manufacturing_date
    # expiry_date
    # status
    # risk_score
    # image_url
    # ingredients
    # created_at
    # ingredient_count
    # risky_count
    #
    # Therefore we insert using THESE columns.
    # =====================================================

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

            (
                mfg_date.strftime('%d %b %Y')
                if mfg_date
                else mfg
            ),

            (
                exp_date.strftime('%d %b %Y')
                if exp_date
                else exp
            ),

            status,

            safety_score,

            scan_image_rel,

            ingredients_raw,

            ingredient_count,

            len(risky_ingredients)
        )
    )

    mysql.connection.commit()

    cur.close()

    # =====================================================
    # DISPLAY DATES
    # =====================================================

    if mfg_date:

        mfg_display = (
            mfg_date.strftime(
                '%d %b %Y'
            )
        )

    else:

        mfg_display = mfg

    if (
        mfg_precision == 'month'
        and mfg_date
    ):

        mfg_display = (
            mfg_date.strftime(
                '%b %Y'
            )
        )

    if exp_date:

        exp_display = (
            exp_date.strftime(
                '%d %b %Y'
            )
        )

    else:

        exp_display = exp

    if (
        exp_precision == 'month'
        and exp_date
    ):

        exp_display = (
            exp_date.strftime(
                '%b %Y'
            )
        )

    # =====================================================
    # RENDER SCAN PAGE
    # =====================================================

    return render_template(

        'scan.html',

        scan_image=scan_image_rel,

        product_name=name,

        product_brand=brand,

        manufacturing_date=mfg_display,

        expiry_date=exp_display,

        status=status,

        precision_note=precision_note,

        ingredients_raw=ingredients_raw,

        risky_ingredients=risky_ingredients,

        safety_score=safety_score,

        score_dash_offset=score_dash_offset
    )


# =========================================================
# RUN
# =========================================================

if __name__ == "__main__":

    app.run(

        debug=True,

        use_reloader=False,

        host="0.0.0.0",

        port=8000
    )