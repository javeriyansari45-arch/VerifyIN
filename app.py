from flask import Flask, render_template, request, redirect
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

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

app = Flask(__name__)

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = os.environ.get("MYSQL_PASSWORD")
app.config['MYSQL_DB'] = 'verifyin'

mysql = MySQL(app)

cloudinary.config(
    cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
    api_key=os.environ.get("CLOUDINARY_API_KEY"),
    api_secret=os.environ.get("CLOUDINARY_API_SECRET")
)

# Uploaded scan photos are kept here (not deleted) so they can be
# displayed back to the user on the result page.
UPLOAD_DIR = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}

MONTHS = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
}

# ---------------------------------------------------------
# Reference table for risky/regulated ingredients (India-relevant).
# This is intentionally small and hand-curated for a capstone demo -
# it is NOT a substitute for a licensed FSSAI database. Extend this
# dict as you validate more entries.
# ---------------------------------------------------------
RISKY_INGREDIENTS = {
    "sodium benzoate": {
        "code": "INS 211", "risk": "High",
        "note": "May trigger allergic reactions in sensitive individuals; "
                "restricted combination with ascorbic acid."
    },
    "tartrazine": {
        "code": "INS 102", "risk": "Moderate",
        "note": "Synthetic yellow dye linked to hypersensitivity reactions "
                "in some individuals, especially children."
    },
    "monosodium glutamate": {
        "code": "INS 621", "risk": "Moderate",
        "note": "Flavor enhancer; some individuals report sensitivity "
                "reactions (headache, flushing)."
    },
    "potassium bromate": {
        "code": "INS 924", "risk": "High",
        "note": "Banned as a food additive in several countries; "
                "linked to carcinogenic potential in animal studies."
    },
    "aspartame": {
        "code": "INS 951", "risk": "Moderate",
        "note": "Artificial sweetener; not recommended for individuals "
                "with phenylketonuria."
    },
    "sunset yellow": {
        "code": "INS 110", "risk": "Moderate",
        "note": "Synthetic dye associated with hyperactivity concerns "
                "in children in some studies."
    },
    "sodium nitrite": {
        "code": "INS 250", "risk": "High",
        "note": "Preservative in processed meats; linked to nitrosamine "
                "formation with prolonged high intake."
    },
    "trans fat": {
        "code": "TFA", "risk": "High",
        "note": "Raises LDL cholesterol; linked to cardiovascular risk "
                "with regular consumption."
    },
}


def check_ingredient_risks(ingredient_text):
    """
    Matches extracted label ingredient text against the risky-ingredient
    reference table. Returns a list of dicts (empty list if none found
    or if no ingredient text was extracted).
    """
    if not ingredient_text or ingredient_text.strip().lower() in (
        'not found', 'not visible', 'not clearly visible', ''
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
                "note": info["note"],
            })
    return matches


def compute_safety_score(status, risky_matches):
    """
    Simple transparent scoring - not a black box, easy to defend at viva.
    Starts at 100, deducts for expiry and for each risky ingredient found.
    """
    score = 100

    if status == 'EXPIRED':
        score -= 50
    elif status == 'UNKNOWN':
        score -= 15

    for m in risky_matches:
        score -= 20 if m["risk"] == "High" else 10

    return max(0, min(100, score))


# ---------------------------------------------------------
# Date parsing helpers
# ---------------------------------------------------------
def is_plausible_year(y):
    return 2020 <= y <= 2035


def parse_indian_date(raw, is_expiry=False, mfg_date=None):
    """
    Normalizes Indian food-label date formats to a date object.
    Handles DD/MM/YYYY, DD/MM/YY, DD/MMM, DD MMM YY (spaced or jammed),
    MMM:YY, MMMYYYY, and relative expiry like "6 Months from Packaging".
    Tolerates trailing junk (e.g. batch codes) glued onto a date.
    Returns (date_object, precision) where precision is
    'day', 'month', 'relative', or (None, None) if unparseable.
    """
    if not raw or raw.strip().lower() in ('not found', 'not visible', ''):
        return None, None

    s = raw.strip().upper()

    # Relative expiry: "6 MONTHS FROM PACKAGING" / "12M FROM MFG" etc.
    m = re.search(r'(\d{1,2})\s*(MONTHS?|M)\b', s)
    if is_expiry and m and mfg_date is not None:
        months_to_add = int(m.group(1))
        total_month = mfg_date.month - 1 + months_to_add
        y = mfg_date.year + total_month // 12
        mo = total_month % 12 + 1
        d = min(mfg_date.day, calendar.monthrange(y, mo)[1])
        return date(y, mo, d), 'relative'

    s = re.sub(r'\(\d{1,2}:\d{2}\)', '', s)
    s = s.replace(' ', '')

    # DD/MM/YYYY or DD/MM/YY - allow trailing junk, and allow leading junk
    # too (e.g. a stray batch-code digit run together with the date)
    m = re.search(r'(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})(?=\D|$)', s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        y = int(y) if len(y) == 4 else 2000 + int(y)
        if not is_plausible_year(y) or not (1 <= mo <= 12):
            return None, None
        try:
            return date(y, mo, d), 'day'
        except ValueError:
            return None, None

    # DD/MMM or DD/MMM/YY, e.g. 26/JAN, 27/DEC/26
    m = re.search(r'(\d{1,2})[/\-]([A-Z]{3,4})(?:[/\-](\d{2,4}))?(?=\D|$)', s)
    if m and m.group(2).lower()[:3] in MONTHS:
        d = int(m.group(1))
        mo = MONTHS[m.group(2).lower()[:3]]
        if m.group(3):
            y = m.group(3)
            y = int(y) if len(y) == 4 else 2000 + int(y)
        else:
            return None, None
        if not is_plausible_year(y):
            return None, None
        try:
            return date(y, mo, d), 'day'
        except ValueError:
            return None, None

    # DD MMM YY / DDMMMYY - spaces already stripped above, so this
    # matches both "07 MAR 26" and "06DEC26" as "07MAR26" / "06DEC26".
    # Uses search (not anchored to start) so a stray leading digit from
    # an adjacent batch code doesn't break the whole match - e.g. it
    # will correctly pull "07MAR26" out of "2607MAR26".
    m = re.search(r'(\d{1,2})([A-Z]{3,4})(\d{2,4})(?=\D|$)', s)
    if m and m.group(2).lower()[:3] in MONTHS:
        d = int(m.group(1))
        mo = MONTHS[m.group(2).lower()[:3]]
        y = m.group(3)
        y = int(y) if len(y) == 4 else 2000 + int(y)
        if not is_plausible_year(y):
            return None, None
        try:
            return date(y, mo, d), 'day'
        except ValueError:
            return None, None

    # MMM:YY / MMM-YY / MMM.YY - allow trailing junk (e.g. "JAN:26/P:01A")
    m = re.search(r'([A-Z]{3,4})[:\-.]?(\d{2,4})(?=\D|$)', s)
    if m and m.group(1).lower()[:3] in MONTHS:
        mo = MONTHS[m.group(1).lower()[:3]]
        y = m.group(2)
        y = int(y) if len(y) == 4 else 2000 + int(y)
        if not is_plausible_year(y):
            return None, None
        d = calendar.monthrange(y, mo)[1] if is_expiry else 1
        return date(y, mo, d), 'month'

    # MMMYYYY jammed together
    m = re.search(r'([A-Z]{3})(\d{4})(?=\D|$)', s)
    if m and m.group(1).lower() in MONTHS:
        mo = MONTHS[m.group(1).lower()]
        y = int(m.group(2))
        if not is_plausible_year(y):
            return None, None
        d = calendar.monthrange(y, mo)[1] if is_expiry else 1
        return date(y, mo, d), 'month'

    return None, None


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[-1].lower() in ALLOWED_EXTENSIONS


# ---------------------------------------------------------
# Vision model call
# ---------------------------------------------------------
def call_vision_model(image_data):
    prompt_text = """This is a photo that may or may not show an Indian packaged food/beverage product label.

FIRST, check carefully: does this image show an actual food/beverage PRODUCT with
ingredients, a product name, and manufacturing/expiry dates PRINTED or LABELED on it?

The following are NOT product labels, even though they may contain visible text -
if this is ALL you see, you must refuse:
- A plastic cap, lid, or closure by itself, from the inside or outside
- Text like "HDPE", "PET", "PP", or any plastics manufacturer/resin marking
  (e.g. "PITAMBERA POLYMERS")
- A recycling symbol or triangle with a number
- Mold/batch codes stamped or EMBOSSED (raised, not printed) into plastic
- Any surface with no ingredients list, no product name, and no date fields

If what you see matches any of the above and NOTHING else, respond with EXACTLY
this and nothing more - no brand, no product name, no dates:

NO_PRODUCT_LABEL_DETECTED

Do not attempt to read embossed plastic mold text as a brand or product name.
Do not invent dates if no date is visible in the image.

If, and only if, a real product label IS visible with actual printed product
information, then proceed with the following:

Find the product name - this is usually the specific item, often in a phrase like
"[Type] of [Product]" or displayed prominently as the main title.

Find the manufacturer/brand name - look EVERYWHERE on the label including any
text near the cap or lid. It's often a formal company name. Do NOT confuse a
marketing tagline or slogan with the manufacturer name. If the brand name is
cut off, blurry, or not clearly legible, respond with "Not clearly visible"
rather than guessing a brand name from general knowledge.

Find the manufacturing date. It may be labeled any of:
DATE OF MFG, Mfg Date, Manufacturing Date, MONTH OF MFG, MFD, Pkd On, Packed On,
Batch Date, DATE OF PKG, Date of Packaging.

Find the expiry date. It may be labeled any of:
USE BY, Expiry Date, Best Before, Exp, BB, Best Before End, EXPIRY DATE.

Find the full ingredients list exactly as printed (usually starts after the
word "Ingredients:" on the label). List them separated by commas, in the
order printed. If no ingredients list is visible, write "Not found".

CRITICAL: Many Indian labels only print month and year, like "JAN:26" - with NO
day digit anywhere. If you do not see a specific day number printed next to the
month, do NOT invent one and do NOT invent a different year.

CRITICAL: If two dates appear together with column headers above them (e.g. a
table with "DATE OF PKG." and "EXPIRY DATE" as column headers), match each date
to the column it sits directly under - do not guess based on position alone.
If no headers are visible and you must infer, the EARLIER date is almost always
Manufacturing Date and the LATER date is Expiry Date. An expiry date before a
manufacturing date is impossible - if your reading produces that, you have the
two dates backwards. Re-check before answering.

Some labels print a batch code right next to the date, e.g. "JAN:26/P:01A".
Report only the date part, not the batch code.

Many Indian labels print MRP, Net Weight, Batch Number, Date of Packaging,
and Expiry Date all in a single row with column headers above them (e.g.
"MRP | Net wt. | BATCH NO. | DATE OF PKG. | EXPIRY DATE" as headers, with
a row like "20.00 80g J7C2642 07 MAR 26 06DEC26" underneath). In this case,
carefully separate each value under its own header - the batch number is
alphanumeric (letters and digits mixed) while the two dates that follow it
are each in DD MMM YY format. Do NOT include any digits from the batch
number, MRP, or net weight in your reported date strings.

If instead of a fixed expiry date the label says something like
"Best Before 6 Months from Date of Packaging", report that exact phrase.

Reply ONLY in this exact format, no other text:
Manufacturing Date: <exact date characters only, no batch code>
Manufacturing Date Precision: <day if a specific day number is visible, month if only month/year is visible>
Expiry Date: <exact date characters only, no batch code>
Expiry Date Precision: <day, month, or relative>
Product Name: <the specific item name>
Brand: <the formal manufacturer/company name only, or "Not clearly visible">
Ingredients: <comma separated ingredients list, or "Not found">"""

    response = client.chat.completions.create(
        model="qwen/qwen3.6-27b",
        reasoning_effort="none",
        reasoning_format="hidden",
        max_completion_tokens=700,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}},
                {"type": "text", "text": prompt_text}
            ]
        }]
    )
    content = response.choices[0].message.content
    if content is None:
        raise ValueError("Model returned empty content (reasoning_effort/format issue)")
    return content


# ---------------------------------------------------------
# Routes
# ---------------------------------------------------------
@app.route('/')
def home():
    return render_template('home.html')


@app.route('/complaint', methods=['GET', 'POST'])
def complaint():
    if request.method == 'POST':
        shop_name = request.form['shop_name']
        location = request.form['location']
        product_name = request.form['product_name']
        photo_url = None

        if 'photo' in request.files:
            photo = request.files['photo']
            if photo.filename != '':
                upload_result = cloudinary.uploader.upload(photo)
                photo_url = upload_result['secure_url']

        # Anonymous complaint ID - the only way the consumer can check
        # status later, since there is no login for consumers.
        complaint_id = "VRF-" + uuid.uuid4().hex[:6].upper()

        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO complaints (complaint_id, shop_name, location, product_name, photo_url) "
            "VALUES (%s, %s, %s, %s, %s)",
            (complaint_id, shop_name, location, product_name, photo_url)
        )
        mysql.connection.commit()
        cur.close()

        return render_template('complaint_submitted.html', complaint_id=complaint_id)

    return render_template('complaint.html')


@app.route('/scan', methods=['GET', 'POST'])
def scan():
    if request.method != 'POST':
        # No scan performed yet - render the page with no result data,
        # so the template's "no image uploaded" branch is used.
        return render_template('scan.html')

    photo = request.files.get('photo')
    if not photo or photo.filename == '':
        return render_template('scan.html', error="No photo uploaded.")

    if not allowed_file(photo.filename):
        return render_template(
            'scan.html', error="Unsupported file type. Use jpg, png, or webp."
        )

    ext = photo.filename.rsplit('.', 1)[-1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    photo_path = os.path.join(UPLOAD_DIR, unique_name)
    photo.save(photo_path)
    # Flask's static URLs always need forward slashes, regardless of OS.
    # os.path.join() on Windows would produce a backslash here, which
    # silently breaks the <img> src in the browser.
    scan_image_rel = f"uploads/{unique_name}"

    mfg = 'Not found'
    exp = 'Not found'
    name = 'Not visible'
    brand = 'Not visible'
    ingredients_raw = 'Not found'
    mfg_precision_hint = None
    exp_precision_hint = None

    try:
        with open(photo_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode()

        result = call_vision_model(image_data)
        print("=== RAW MODEL OUTPUT ===")
        print(result)

        if result.strip() == "NO_PRODUCT_LABEL_DETECTED":
            os.remove(photo_path)
            return render_template(
                'scan.html',
                error="No product label detected. Please photograph the back "
                      "or side panel showing the product name, ingredients, "
                      "and manufacturing/expiry dates."
            )

        for line in result.split('\n'):
            line = line.replace('*', '').replace('`', '').strip()
            if line.startswith('Manufacturing Date Precision:'):
                mfg_precision_hint = line.split(':', 1)[1].strip().lower()
            elif line.startswith('Expiry Date Precision:'):
                exp_precision_hint = line.split(':', 1)[1].strip().lower()
            elif line.startswith('Manufacturing Date:'):
                mfg = line.split(':', 1)[1].strip()
            elif line.startswith('Expiry Date:'):
                exp = line.split(':', 1)[1].strip()
            elif line.startswith('Product Name:'):
                name = line.split(':', 1)[1].strip()
            elif line.startswith('Brand:'):
                brand = line.split(':', 1)[1].strip()
            elif line.startswith('Ingredients:'):
                ingredients_raw = line.split(':', 1)[1].strip()

    except Exception as e:
        print("=== SCAN ERROR ===")
        print(repr(e))
        app.logger.error(f"Vision model call failed: {e}")
        try:
            os.remove(photo_path)
        except OSError:
            pass
        return render_template(
            'scan.html',
            error="Could not process the image. Please try again with a clearer photo."
        )

    mfg_date, mfg_precision = parse_indian_date(mfg, is_expiry=False)
    exp_date, exp_precision = parse_indian_date(exp, is_expiry=True, mfg_date=mfg_date)

    # Sanity check: expiry must be after manufacturing. If the model
    # mislabeled which date is which, swap both the parsed dates and
    # the display strings so everything stays consistent.
    if mfg_date and exp_date and exp_date < mfg_date:
        mfg_date, exp_date = exp_date, mfg_date
        mfg_precision, exp_precision = exp_precision, mfg_precision
        mfg, exp = exp, mfg

    if mfg_precision_hint == 'month' and mfg_date and mfg_precision == 'day':
        mfg_date = date(mfg_date.year, mfg_date.month, 1)
        mfg_precision = 'month'

    if exp_precision_hint == 'month' and exp_date and exp_precision == 'day':
        exp_date = date(exp_date.year, exp_date.month,
                         calendar.monthrange(exp_date.year, exp_date.month)[1])
        exp_precision = 'month'

    today = date.today()

    if exp_date is None:
        status = 'UNKNOWN'
    else:
        status = 'VALID' if exp_date >= today else 'EXPIRED'

    precision_note = None
    if exp_precision == 'month':
        precision_note = ("Note: only month/year printed on label, day "
                           "assumed as month-end for expiry check.")
    elif exp_precision == 'relative':
        precision_note = ("Note: expiry calculated from manufacturing date "
                           "+ printed duration.")

    risky_ingredients = check_ingredient_risks(ingredients_raw)
    safety_score = compute_safety_score(status, risky_ingredients)

    # Circular score gauge: circumference of the arc path is 141 (from the
    # existing SVG path in scan.css). Offset controls how much is "filled".
    score_dash_offset = round(141 - (safety_score / 100 * 141), 1)

    # Prefer showing the cleanly parsed date over the raw OCR string -
    # the raw string can carry stray digits from adjacent batch codes
    # even when the parser successfully recovered the real date.
    mfg_display = mfg_date.strftime('%d %b %Y') if mfg_date else mfg
    if mfg_precision == 'month' and mfg_date:
        mfg_display = mfg_date.strftime('%b %Y')

    exp_display = exp_date.strftime('%d %b %Y') if exp_date else exp
    if exp_precision == 'month' and exp_date:
        exp_display = exp_date.strftime('%b %Y')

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
        score_dash_offset=score_dash_offset,
    )


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False, host="0.0.0.0", port=8000)