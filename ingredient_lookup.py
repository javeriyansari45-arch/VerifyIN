import re
import MySQLdb.cursors

def normalize_ingredient(text):
    return re.sub(r'[^\w\s]', '', text.strip().lower())


def extract_ins_numbers(ingredient_text):
    matches = re.findall(r'INS[\s\-]?(\d+[a-zA-Z]?)', ingredient_text, re.IGNORECASE)
    return list(dict.fromkeys(f"INS{m.upper()}" for m in matches))


def _fetch_assessment_row(cursor, ins_code, normalized_name):
    if ins_code:
        cursor.execute("SELECT * FROM verifyin_assessment WHERE ins_code = %s", (ins_code,))
        row = cursor.fetchone()
        if row:
            return row
    cursor.execute("SELECT * FROM verifyin_assessment WHERE canonical_name = %s", (normalized_name,))
    return cursor.fetchone()


def _build_note(row):
    parts = []
    if row.get("india_status") and row["india_status"] != "Unknown":
        parts.append(f"India: {row['india_status']}")
    if row.get("international_status") and row["international_status"] != "Unknown":
        parts.append(f"International: {row['international_status']}")
    base = ". ".join(parts)
    if row.get("notes"):
        base = f"{base}. {row['notes']}" if base else row["notes"]
    return base or None


def _build_banned_in(row):
    banned = []
    if row.get("india_status") == "Not Permitted":
        banned.append("India")
    if row.get("international_status") == "Not Permitted":
        banned.append("International (see note)")
    return banned or None


def analyze_ingredients(ingredient_text, db_connection):
    """
    Returns a list shaped for ingredient_check.html / scan results:
    [{ "code", "name", "risk", "note", "banned_in" }, ...]
    Only includes ingredients with a curated verifyin_assessment row.
    Unmatched items ("Not Yet Assessed") are omitted - see caller for why.
    """
    if not db_connection:
        return []

    cursor = db_connection.cursor(MySQLdb.cursors.DictCursor)
    items = re.split(r'[,;\n]', ingredient_text)

    results = []
    seen = set()

    for raw_item in items:
        item = raw_item.strip()
        if not item:
            continue

        ins_codes = extract_ins_numbers(item)
        ins_code = ins_codes[0] if ins_codes else None
        normalized_name = normalize_ingredient(item)

        row = _fetch_assessment_row(cursor, ins_code, normalized_name)
        if not row:
            continue

        key = row.get("ins_code") or row["canonical_name"]
        if key in seen:
            continue
        seen.add(key)

        results.append({
            "code": row.get("ins_code") or "",
            "name": row["canonical_name"].title(),
            "risk": row["risk_level"],
            "note": _build_note(row),
            "banned_in": _build_banned_in(row),
        })

    cursor.close()
    return results