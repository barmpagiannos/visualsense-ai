# VisualSense AI

**VisualSense AI** is a lightweight, full-stack web application that analyzes images and generates detailed descriptions in both **English** and **Greek** using Google's **Gemini 2.5 Flash** Vision-Language Model (VLM).

![Python](https://img.shields.io/badge/Python-3.12-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![Flask](https://img.shields.io/badge/Flask-Backend-000000?style=for-the-badge&logo=flask&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Gemini_2.5_Flash-VLM-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Render](https://img.shields.io/badge/Render-Ready-46E3B7?style=for-the-badge&logo=render&logoColor=white)

> **Note on the repository name:** This project started as a LLaVA experiment (`llava-web-app`) and has since been upgraded to use **Google Gemini 2.5 Flash** for faster inference, higher visual accuracy, and native bilingual output.

---

## How It Works

VisualSense AI follows a simple, resilient 4-step pipeline on every request:

1. **Image Input (Frontend)**  
   Users can either drag & drop / upload a local image file (`PNG`, `JPG`, `WEBP`, `GIF`) or paste a direct image URL. A client-side preview is rendered immediately before anything is sent to the server.
2. **Sanitization & Preprocessing (Backend — Flask + Pillow)**  
   - If an image URL is submitted, the Flask backend fetches it with browser-like HTTP headers to avoid `415`/`403` rejections from CDNs.
   - The image is opened with `Pillow`, converted to `RGB` (stripping alpha channels and problematic metadata), and resized proportionally to a maximum of `1024×1024` pixels.
3. **Vision-Language Inference (Google Gemini 2.5 Flash)**  
   - The backend calls the **Google Gemini API** via the official `google-genai` Python SDK using the **`gemini-2.5-flash`** Vision-Language Model (VLM).
   - A single structured prompt instructs the VLM to inspect the image and return both an **English** description (`ENGLISH:`) and a natural **Greek** translation (`GREEK:`) in one API call—eliminating the need for a separate translation API.
4. **Bilingual Response & Graceful Error Handling**  
   - The server parses both sections and returns them as JSON (`description_en`, `description_el`).
   - Built-in rate limiting (`Flask-Limiter`) and upstream Gemini API quota/rate-limit checks (`429` / `RESOURCE_EXHAUSTED`) return structured JSON notices so the UI displays friendly, localized messages instead of breaking.

---

## Key Features

- **Gemini 2.5 Flash VLM**: High-quality visual understanding and natural bilingual output in a single inference call.
- **Dual Input Modes**: Drag-and-drop file upload or direct image URL input with live preview.
- **Bilingual UI & Results**: Instant Greek/English interface toggle, side-by-side result tabs, and one-click copy to clipboard.
- **Smart Image Preprocessing**: Automatic RGB conversion and `1024×1024` thumbnailing via `Pillow`.
- **Graceful Rate-Limit Protection**: IP-based rate limiting (`5/min`, `50/hour`, `200/day`) via `Flask-Limiter`, plus friendly UI notices if either the app limit or Gemini API quota is reached.

---

## Project Structure

```text
.
├── app.py                 # Flask backend, Pillow preprocessing, Gemini 2.5 Flash integration & rate limiting
├── templates/
│   └── index.html         # Responsive bilingual UI (drag & drop, preview, result tabs, friendly notices)
├── requirements.txt       # Python dependencies
├── .gitignore             # Excludes .env, virtual environments, and cache files
└── README.md
```

---

## Local Setup

### 1. Clone the repository
```bash
git clone https://github.com/barmpagiannos/visualsense-ai.git
cd visualsense-ai
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment variables
Create a `.env` file in the project root with your [Google AI Studio](https://aistudio.google.com/) API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Run the app
```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## Deployment on Render

This project is ready to deploy on [Render](https://render.com) as a **Web Service**:

| Setting | Value |
|---|---|
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app` |

**Environment Variables:**

| Variable | Description |
|---|---|
| `GEMINI_API_KEY` | Your Google Gemini API key |
| `PYTHON_VERSION` | `3.12.8` *(recommended)* |

---

## License

Distributed under the **Apache 2.0 License**. See [LICENSE](LICENSE) for details.
