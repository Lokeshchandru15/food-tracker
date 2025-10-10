import os
import csv
import threading
import time
from flask import Flask, request, render_template_string, send_file

# -----------------------------------------------------
# Configuration
# -----------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILENAME = "food traker f.csv"  # your CSV file (exact same name)
CSV_PATH = os.path.join(APP_DIR, CSV_FILENAME)

app = Flask(__name__)

# -----------------------------------------------------
# CSV loader (fixed BOM + spaces)
# -----------------------------------------------------
def load_csv(path):
    foods = []
    if not os.path.exists(path):
        print(f"[ERROR] CSV file not found: {path}")
        return foods
    with open(path, newline='', encoding='utf-8-sig') as f:  # utf-8-sig fixes BOM issues
        reader = csv.DictReader(f)
        for row in reader:
            # Normalize headers and values
            foods.append({k.strip().lower(): v.strip() for k, v in row.items()})
    print(f"[INFO] Loaded {len(foods)} food items from CSV.")
    if foods:
        print("[DEBUG] First food entry:", foods[0])
    return foods

FOODS = load_csv(CSV_PATH)

# -----------------------------------------------------
# Helper functions
# -----------------------------------------------------
def safe_float(x):
    try:
        return float(x)
    except Exception:
        return 0.0

def macros_from_row(row, grams=100.0):
    grams = float(grams)
    factor = grams / 100.0
    cal = safe_float(row.get('calories', 0))
    prot = safe_float(row.get('protein', 0))
    carbs = safe_float(row.get('carbs', 0)) or safe_float(row.get('carbohydrates', 0))
    fat = safe_float(row.get('fat', 0))
    fiber = safe_float(row.get('fiber', 0)) or safe_float(row.get('fibre', 0))
    sugar = safe_float(row.get('sugar', 0))

    if cal == 0:
        cal = prot * 4 + carbs * 4 + fat * 9

    return {
        'food': row.get('food', 'Unknown'),
        'grams': round(grams, 2),
        'calories': round(cal * factor, 2),
        'protein': round(prot * factor, 2),
        'carbs': round(carbs * factor, 2),
        'fat': round(fat * factor, 2),
        'fiber': round(fiber * factor, 2),
        'sugar': round(sugar * factor, 2)
    }

# -----------------------------------------------------
# HTML Template
# -----------------------------------------------------
INDEX_HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Food Tracker — Macros & Maintenance</title>
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <style>
    body { font-family: Arial, sans-serif; margin:20px; background:#f7fafc; color:#0f172a; }
    .card { background:#fff; padding:16px; border-radius:10px; box-shadow:0 6px 18px rgba(0,0,0,0.08); margin-bottom:14px; }
    label { display:block; margin-top:8px; color:#333; font-weight:600; }
    input,select { width:100%; padding:10px; border-radius:8px; border:1px solid #ccc; margin-top:6px; }
    button { background:#0369a1; color:#fff; padding:10px 14px; border:none; border-radius:8px; margin-top:10px; cursor:pointer; }
    table { border-collapse:collapse; width:100%; margin-top:8px; }
    td,th { border:1px solid #eee; padding:8px; text-align:left; }
    th { background:#f1f5f9; }
    .muted { color:#6b7280; font-size:14px; }
    .topbar { display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; }
  </style>
</head>
<body>
  <div class="topbar">
    <h2>Food Tracker</h2>
    <div class="muted">CSV: <strong>{{ csv_name }}</strong></div>
  </div>

  <div class="card">
    <h3>Find macros for a food</h3>
    <form method="post" action="/macros">
      <label>Food name (partial match)</label>
      <input name="food" placeholder="chicken breast" value="{{ form_food|default('') }}">
      <label>Weight (grams)</label>
      <input name="grams" type="number" step="0.1" value="{{ form_grams|default(100) }}">
      <button type="submit">Calculate Macros</button>
    </form>

    {% if macro %}
      <div style="margin-top:12px">
        <b>{{ macro.food }}</b> ({{ macro.grams }} g)
        <table>
          <tr><th>Calories</th><td>{{ macro.calories }} kcal</td></tr>
          <tr><th>Protein</th><td>{{ macro.protein }} g</td></tr>
          <tr><th>Carbs</th><td>{{ macro.carbs }} g</td></tr>
          <tr><th>Fat</th><td>{{ macro.fat }} g</td></tr>
          <tr><th>Fiber</th><td>{{ macro.fiber }} g</td></tr>
          <tr><th>Sugar</th><td>{{ macro.sugar }} g</td></tr>
        </table>
      </div>
    {% elif macro_error %}
      <div style="margin-top:12px;color:#b91c1c;background:#fee2e2;padding:10px;border-radius:8px">{{ macro_error }}</div>
    {% endif %}
  </div>

  <div class="card">
    <h3>Maintenance calories</h3>
    <form method="post" action="/maintenance">
      <label>Weight (kg)</label><input name="wt" type="number" step="0.1" value="{{ form_wt|default(70) }}">
      <label>Height (cm)</label><input name="ht" type="number" step="0.1" value="{{ form_ht|default(175) }}">
      <label>Age (years)</label><input name="age" type="number" value="{{ form_age|default(30) }}">
      <label>Sex</label>
      <select name="sex">
        <option value="male" {% if form_sex=='male' %}selected{% endif %}>Male</option>
        <option value="female" {% if form_sex=='female' %}selected{% endif %}>Female</option>
      </select>
      <label>Activity level</label>
      <select name="activity">
        <option value="sedentary" {% if form_activity=='sedentary' %}selected{% endif %}>Sedentary</option>
        <option value="light" {% if form_activity=='light' %}selected{% endif %}>Light</option>
        <option value="normal" {% if form_activity=='normal' %}selected{% endif %}>Normal</option>
        <option value="heavy" {% if form_activity=='heavy' %}selected{% endif %}>Heavy</option>
        <option value="very_active" {% if form_activity=='very_active' %}selected{% endif %}>Very Active</option>
      </select>
      <button type="submit">Calculate Maintenance</button>
    </form>

    {% if maint %}
      <div style="margin-top:12px">
        <table>
          <tr><th>BMR</th><td>{{ maint.bmr }} kcal/day</td></tr>
          <tr><th>Activity factor</th><td>{{ maint.activity_factor }}</td></tr>
          <tr><th>Maintenance Calories</th><td>{{ maint.maintenance_calories }} kcal/day</td></tr>
        </table>
      </div>
    {% elif maint_error %}
      <div style="margin-top:12px;color:#b91c1c;background:#fee2e2;padding:10px;border-radius:8px">{{ maint_error }}</div>
    {% endif %}
  </div>

  <div class="card muted">
    Tip: Place a CSV file named "<strong>{{ csv_name }}</strong>" in the same folder as this app.<br>
    Columns required: <code>food,calories,protein,carbs,fat,fiber,sugar</code>
  </div>
</body>
</html>
"""

# -----------------------------------------------------
# Flask Routes
# -----------------------------------------------------
@app.route('/', methods=['GET'])
def index():
    return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME)

@app.route('/macros', methods=['POST'])
def macros_route():
    food_q = (request.form.get('food') or '').strip().lower()
    grams = request.form.get('grams') or '100'
    try:
        grams_val = float(grams)
    except Exception:
        return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME,
                                      macro_error="Invalid grams value", form_food=food_q, form_grams=grams)

    if not FOODS:
        return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME,
                                      macro_error="CSV not found or empty. Place the CSV in app folder.")

    # search for food
    found = None
    for row in FOODS:
        name = (row.get('food') or '').lower()
        if food_q in name:
            found = row
            break

    if not found:
        return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME,
                                      macro_error=f'Food not found: "{food_q}"', form_food=food_q, form_grams=grams)
    macro = macros_from_row(found, grams_val)
    return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME, macro=macro,
                                  form_food=food_q, form_grams=grams)

@app.route('/maintenance', methods=['POST'])
def maintenance_route():
    try:
        wt = float(request.form.get('wt', ''))
        ht = float(request.form.get('ht', ''))
    except Exception:
        return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME,
                                      maint_error='Provide numeric weight and height.')

    age = int(request.form.get('age') or 30)
    sex = (request.form.get('sex') or 'male').lower()
    activity = request.form.get('activity') or 'normal'

    ACTIVITY_FACTORS = {
        'sedentary': 1.2, 'light': 1.375, 'normal': 1.55,
        'heavy': 1.725, 'very_active': 1.9
    }

    af = ACTIVITY_FACTORS.get(activity, 1.55)
    if sex.startswith('m'):
        bmr = 10 * wt + 6.25 * ht - 5 * age + 5
    else:
        bmr = 10 * wt + 6.25 * ht - 5 * age - 161

    maint = {
        'bmr': round(bmr, 2),
        'activity_factor': af,
        'maintenance_calories': round(bmr * af, 2)
    }

    return render_template_string(INDEX_HTML, csv_name=CSV_FILENAME, maint=maint,
                                  form_wt=wt, form_ht=ht, form_age=age,
                                  form_sex=sex, form_activity=activity)

@app.route('/download_csv')
def download_csv():
    if os.path.exists(CSV_PATH):
        return send_file(CSV_PATH, as_attachment=True, download_name=CSV_FILENAME)
    return "No CSV packaged."

# -----------------------------------------------------
# Server Runner
# -----------------------------------------------------
def run_flask():
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 5000)), threaded=True, debug=False)

if __name__ == "__main__":
    if os.path.exists(CSV_PATH):
        FOODS = load_csv(CSV_PATH)
    else:
        print(f"[ERROR] CSV not found at: {CSV_PATH}")

    t = threading.Thread(target=run_flask, daemon=True)
    t.start()

    time.sleep(1)
    try:
        import webbrowser
        webbrowser.open("http://127.0.0.1:5000/")
        print("[INFO] Flask server running at http://127.0.0.1:5000/")
    except Exception as e:
        print("[WARN] Could not open browser:", e)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Exiting...")
