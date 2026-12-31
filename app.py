from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from google import genai
import os
import base64
import io
from PIL import Image
import requests
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

app = Flask(__name__)

# Ρύθμιση του Limiter
limiter = Limiter(
    get_remote_address,
    app=app,
    storage_uri="memory://",
    default_limits=["200 per day", "50 per hour"]
)

load_dotenv()
# Διαβάζουμε το κλειδί του Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if GEMINI_API_KEY:
    client = genai.Client(api_key=GEMINI_API_KEY)
else:
    client = None

# Χρησιμοποιούμε το μοντέλο gemini-2.5-flash
MODEL_ID = "gemini-2.5-flash"


def is_model_unavailable_error(error_message):
    lowered_message = error_message.lower()
    return any(keyword in lowered_message for keyword in [
        "deprecated",
        "not found",
        "model not found",
        "unsupported model",
        "unavailable",
        "does not exist"
    ])


def is_rate_limit_error(error_message):
    lowered_message = error_message.lower()
    return any(keyword in lowered_message for keyword in [
        "429",
        "resource_exhausted",
        "rate limit",
        "rate_limit",
        "quota",
        "too many requests"
    ])


@app.errorhandler(429)
def handle_rate_limit_exceeded(_error):
    return jsonify({
        'notice_key': 'app_rate_limit',
        'error': 'Έχεις φτάσει προσωρινά το όριο αιτημάτων. Περίμενε περίπου ένα λεπτό και δοκίμασε ξανά.'
    }), 429


def parse_bilingual_description(description):
    """Extract the English and Greek sections returned by the vision model."""
    sections = description.split("\nGREEK:", 1)
    if len(sections) != 2 or not sections[0].startswith("ENGLISH:"):
        raise ValueError("Το μοντέλο δεν επέστρεψε την αναμενόμενη δίγλωσση περιγραφή.")

    desc_en = sections[0][len("ENGLISH:"):].strip()
    desc_el = sections[1].strip()
    if not desc_en or not desc_el:
        raise ValueError("Το μοντέλο επέστρεψε κενή περιγραφή σε μία από τις γλώσσες.")
    return desc_en, desc_el


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'], strict_slashes=False)
@limiter.limit("5 per minute")
def analyze():
    image_bytes = None
    
    # 1. Λήψη της εικόνας
    if 'image_file' in request.files and request.files['image_file'].filename != '':
        image_bytes = request.files['image_file'].read()
    elif 'image_url' in request.form and request.form['image_url'].strip() != '':
        try:
            url = request.form['image_url'].strip()
            
            # Πλήρη headers για να παρακάμψουμε το σφάλμα 415
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,el;q=0.8",
                "Referer": "https://www.google.com/" # Δείχνουμε ότι ήρθαμε από αναζήτηση
            }
            
            res = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
            res.raise_for_status()
            image_bytes = res.content
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 415:
                return jsonify({'error': 'Το site της εικόνας αρνείται την πρόσβαση (415). Δοκίμασε να κατεβάσεις την εικόνα και να την ανεβάσεις χειροκίνητα.'}), 415
            return jsonify({'error': f'Σφάλμα λήψης (Status {e.response.status_code})'}), 400
        except Exception as e:
            return jsonify({'error': f'Αδυναμία λήψης εικόνας: {str(e)}'}), 400

    if not image_bytes:
        return jsonify({'error': 'Δεν βρέθηκε εικόνα'}), 400

    try:
        # 2. ΕΠΕΞΕΡΓΑΣΙΑ: Φιλτράρισμα μέσω Pillow για να αποφύγουμε το Error 500
        img = Image.open(io.BytesIO(image_bytes))
        
        # Μετατροπή σε RGB (αφαιρεί transparency/metadata που κρασάρουν το AI)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Resize: Αν η εικόνα είναι τεράστια (όπως της ΕΡΤ), την μικραίνουμε
        img.thumbnail((1024, 1024)) 
        
        buffered = io.BytesIO()
        img.save(buffered, format="JPEG", quality=85) # Σώζουμε ως "καθαρό" JPEG
        base64_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        # 3. Αποστολή στο AI (Gemini) - Ζητάμε και τις δύο γλώσσες σε μία κλήση
        if not client:
            return jsonify({
                'notice_key': 'missing_api_key',
                'error': 'Δεν βρέθηκε κλειδί GEMINI_API_KEY στο περιβάλλον .env'
            }), 500
            
        # Το νέο API google.genai χρησιμοποιεί το 'contents'
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=[
                (
                    "Describe this image in detail and return exactly two sections, "
                    "with no markdown or extra text. The first section must start with "
                    "'ENGLISH:' and contain the description in English. The second "
                    "section must start on a new line with 'GREEK:' and contain a "
                    "natural, accurate Greek translation of the same description."
                ),
                img
            ]
        )
        
        desc_en, desc_el = parse_bilingual_description(response.text.strip())
            
        return jsonify({'description_en': desc_en, 'description_el': desc_el})

    except Exception as e:
        error_msg = str(e)
        lowered_msg = error_msg.lower()
        if is_rate_limit_error(error_msg):
            return jsonify({
                'notice_key': 'api_rate_limit',
                'error': 'Το Gemini API έφτασε προσωρινά το όριο αιτημάτων του. Δοκίμασε ξανά σε λίγο.'
            }), 429
        if is_model_unavailable_error(error_msg):
            return jsonify({
                'notice_key': 'model_unavailable'
            }), 200
        if "500" in lowered_msg or "503" in lowered_msg or "overloaded" in lowered_msg:
            return jsonify({
                'notice_key': 'service_overloaded',
                'error': 'Ο server του AI είναι προσωρινά υπερφορτωμένος. Δοκίμασε ξανά σε λίγο!'
            }), 503
        return jsonify({'error': f"Σφάλμα AI: {error_msg}"}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)