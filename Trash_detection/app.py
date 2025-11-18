# first run the command in terminal : pip install -r requirements.txt

from flask import Flask, request, jsonify, send_from_directory, render_template, session
import google.generativeai as genai
import base64
import os
import re
from PIL import Image

app = Flask(__name__)
app.secret_key = "supersecretkey"  # Needed for session management

# Configure Gemini API securely using environment variables
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyCBD3QbPd5NIUvZ3CIiQpR8eYk-uRA38vY")
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_image():
    if "image" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    # Validate file format
    allowed_extensions = {"jpg", "jpeg", "png"}
    if file.filename.split(".")[-1].lower() not in allowed_extensions:
        return jsonify({"error": "Invalid file format. Only JPG, JPEG, and PNG are allowed."}), 400

    # Save and resize the image
    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    image = Image.open(file)
    image = image.resize((300, 300))  # Resize
    image.save(file_path)

    # Convert image to base64
    with open(file_path, "rb") as img_file:
        base64_image = base64.b64encode(img_file.read()).decode("utf-8")

    try:
        response = model.generate_content([
            {"text": "Identify the trash in the image, based on that ask the user what his query is in 1 line"},
            {"inline_data": {"mime_type": "image/jpeg", "data": base64_image}}
        ])

        caption = response.text.strip() if response.text else "Could not generate a description."

        # Store image context in session
        session["image_context"] = caption

        return jsonify({
            "history": [{"message": caption}],  
            "image_url": f"/uploads/{file.filename}"
        })

    except Exception as e:
        return jsonify({"error": f"API request failed: {str(e)}"}), 500

# Serve uploaded images
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

def clean_response(text):
    """Format AI response for better readability with enhanced styling"""
    text = re.sub(r"\*\*(.*?)\*\*", r'<span class="bot-bold">\1</span>', text)  # Bold text
    text = re.sub(r"\*(.*?)\*", r'<span class="bot-bullet">• \1</span>', text)  # Bullet points
    text = re.sub(r"[_`]", "", text)  # Remove underscores and backticks
    text = text.replace("\n", "<br>")  # Add line breaks

    return f'<div class="bot-message-content">{text.strip()}</div>'

prompt = """You're a helpful AI assistant who assists users with waste/trash-related questions. 
Be polite and stick to the topic of waste treatment and disposal, Also answer if the user asks queries that are related to waste recycling, reusing and reducing. 
Please refrain from answering any other queries besides the ones i've mentioned above. 
explain in detail only when required. If the user asks for some suggestions, mention them point wise. The user query: """

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"error": "No message received"}), 400

    # Retrieve stored image context if available
    image_context = session.get("image_context", "")

    # Modify the prompt to continue based on the uploaded image
    full_prompt = prompt
    if image_context:
        full_prompt += f"\nContext from image: {image_context}\n"

    full_prompt += user_message

    try:
        response = model.generate_content(full_prompt)
        bot_reply = response.text if response.text else "Sorry, I couldn't generate a response."

        bot_reply = clean_response(bot_reply)

        return jsonify({"history": [{"message": bot_reply}]})

    except Exception as e:
        return jsonify({"error": f"API request failed: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(debug=True)
