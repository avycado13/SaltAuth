from math import log, sin
from flask import Flask, request, jsonify, session, render_template, redirect
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import hashlib
import random
import base64
from openai import OpenAI


app = Flask(__name__)
app.secret_key = 'supersecretkey'


users: dict[str, dict] = {}


# Conversational authentication evaluation
def evaluate_conversational_auth(transcript: list[str], username: str) -> bool:
    """
    Evaluates a chat-based login flow to verify if the user's conversation matches their known style.
    For demo purposes, it just checks if at least 2 of 3 known facts are mentioned.
    """
    user_facts = users.get(username, {}).get("facts", [])
    matched_facts = sum(
        1
        for fact in user_facts
        if any(fact.lower() in msg.lower() for msg in transcript)
    )
    return matched_facts >= 2


client = OpenAI(
    base_url="https://api.cerebras.ai/v1",
    api_key=app.config.get("CEREBRAS_API_KEY", ""),
)


def mutate_password(original_password: str) -> str:
    # Seed based on date for daily consistency
    today = datetime.date.today().isoformat()
    seed = int(hashlib.sha256(today.encode()).hexdigest(), 16)
    rng = random.Random(seed)

    # List of transformation functions
    def add_office_quote(pw):
        quotes = [
            "Sometimes I’ll start a sentence and I don’t even know where it’s going. I just hope I find it along the way.",
            "I’m not superstitious, but I am a little stitious.",
            "And I knew exactly what to do. But in a much more real sense, I had no idea what to do.",
            "Would I rather be feared or loved? Easy. Both. I want people to be afraid of how much they love me.",
            "Guess what, I have flaws. What are they? Oh, I don’t know. I sing in the shower. Sometimes I spend too much time volunteering. Occasionally I’ll hit somebody with my car. So sue me.",
            "I declare bankruptcy!",
            "If I don’t have some cake soon, I might die.",
            "I am Beyoncé, always.",
            "I wish there was a way to know you're in the good old days before you've actually left them.",
            "Me think, why waste time say lot word when few word do trick.",
            "Everything I have I owe to this job… this stupid, wonderful, boring, amazing job.",
            "The worst thing about prison was the dementors.",
        ]
        return pw + " " + rng.choice(quotes)

    def reverse_on_tuesday(pw):
        if datetime.date.today().weekday() == 1:  # Tuesday
            return pw[::-1]
        return pw

    def replace_vowels_with_frog(pw):
        return "".join("🐸" if c.lower() in "aeiou" else c for c in pw)

    def pig_latin(pw):
        words = pw.split()
        return " ".join(w[1:] + w[0] + "ay" if w.isalpha() else w for w in words)

    def add_pokemon(pw):
        pokemons = ["Pikachu", "Bulbasaur", "Charmander", "Squirtle", "Snorlax"]
        return pw[: len(pw) // 2] + rng.choice(pokemons) + pw[len(pw) // 2 :]

    def base64_then_rot13(pw):
        b64 = base64.b64encode(pw.encode()).decode()
        return b64.translate(
            str.maketrans(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
                "NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm",
            )
        )

    def moon_phase_append(pw):
        # Approximate moon phase
        synodic_month = 29.53058867
        known_new_moon = datetime.date(2000, 1, 6)  # Reference
        days_since = (datetime.date.today() - known_new_moon).days
        phase = days_since % synodic_month
        if phase < 1.8457:
            moon = "new_moon"
        elif phase < 5.53699:
            moon = "waxing_crescent"
        elif phase < 9.22831:
            moon = "first_quarter"
        elif phase < 12.91963:
            moon = "waxing_gibbous"
        elif phase < 16.61096:
            moon = "full_moon"
        elif phase < 20.30228:
            moon = "waning_gibbous"
        elif phase < 23.99361:
            moon = "last_quarter"
        elif phase < 27.68493:
            moon = "waning_crescent"
        else:
            moon = "new_moon"
        return f"{pw}_{moon}"

    def http_status_joke(pw):
        codes = {
            418: "I'm a teapot",
            451: "Unavailable For Legal Reasons",
            206: "Partial Content",
            103: "Early Hints",
        }
        code = rng.choice(list(codes.keys()))
        return f"{pw} [{code} {codes[code]}]"

    def import_this(pw):
        return "import this\n" + pw

    def scrabble_score(pw):
        scores = dict(zip("AEIOULNRST", [1] * 10))
        scores.update(dict(zip("DG", [2] * 2)))
        scores.update(dict(zip("BCMP", [3] * 4)))
        scores.update(dict(zip("FHVWY", [4] * 5)))
        scores.update(dict(zip("K", [5])))
        scores.update(dict(zip("JX", [8] * 2)))
        scores.update(dict(zip("QZ", [10] * 2)))
        score = sum(scores.get(c.upper(), 0) for c in pw)
        return f"{pw}_score{score}"

    # Choose transformation deterministically based on the date
    transformations = [
        add_office_quote,
        reverse_on_tuesday,
        replace_vowels_with_frog,
        pig_latin,
        add_pokemon,
        base64_then_rot13,
        moon_phase_append,
        http_status_joke,
        import_this,
        scrabble_score,
    ]
    choice = rng.choice(transformations)
    return choice(original_password)


@app.route("/")
def index():
    riddle = "What has keys but can't open locks?"
    session['correct_riddle_answer'] = 'keyboard'
    return render_template("index.html", riddle=riddle)


@app.route("/register", methods=["POST"])
def register():
    data = request.form
    # Check required fields
    required_fields = ['username', 'password', 'riddle_answer', 'object_description', 'shoe_size', 'filling']
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"Missing required field: {field}"}), 400

    # Verify riddle answer
    # correct_answer = session.get('correct_riddle_answer')
    # if not correct_answer or data['riddle_answer'].lower() != correct_answer.lower():
    #     return jsonify({"error": "Incorrect riddle answer"}), 400

    password = data["password"]
    riddle_answer = data["riddle_answer"]
    object_description = data["object_description"]
    shoe_size = data["shoe_size"]
    filling = data["filling"]

    # 🔀 Mutate the password first
    mutated = mutate_password(password)

    # Combine with riddle answer
    combined = mutated + riddle_answer

    object_description_hash = (
        f"{object_description}::{datetime.datetime.now().isoformat()}::{shoe_size}"
    )

    # Store the hash and facts
    users[data["username"]] = {
        "hash": generate_password_hash(combined),
        "filling": filling,
        "object_description_hash": generate_password_hash(object_description_hash),
        "facts": [
            "my dog’s name is Spoons",
            "i live in denver",
            "i like sushi",
        ],  # Replace with dynamic input later
    }
    return redirect(f"/chat?mode=collect&username={data['username']}")


@app.route("/login", methods=["POST"])
def login():
    data = request.json
    user = users.get(data["username"])
    if not user:
        return jsonify({"error": "User not found"}), 404

    # 🔀 Mutate the password the same way
    mutated = mutate_password(data["password"])

    # Combine with riddle answer
    combined = mutated + data["riddle_answer"]

    if check_password_hash(user["hash"], combined):
        session['username'] = data['username']
        return redirect('/chat')
    return jsonify({"status": "denied"}), 401



@app.route('/chat')
def chat():
    if 'username' not in session:
        return redirect('/')
    return render_template('chat.html', username=session['username'])

@app.route("/users", methods=["GET"])
def get_users():
    return jsonify(list(users.keys()))


# Conversational authentication endpoint
@app.route("/convoauth", methods=["POST"])
def convoauth():
    data = request.json
    username = data["username"]
    transcript = data["transcript"]  # List of messages

    if evaluate_conversational_auth(transcript, username):
        return jsonify({"status": "authenticated"})
    else:
        return jsonify({"status": "denied"}), 401


@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect('/')
    return render_template('dashboard.html', username=session['username'])

@app.route('/logout', methods=['POST'])
def logout():
    session.pop('username', None)
    return redirect('/')

@app.route("/aichat", methods=["POST"])
def aichat():
    data = request.json
    username = data["username"]
    messages = data["messages"]  # List of messages
    user = users.get(username)
    if not user:
        return jsonify({"error": "User not found"}), 404
    facts_str = ", ".join(user["facts"])
    response = client.responses.create(
        model="chatgpt-4o-latest",
        input=[
            {
                "role": "developer",
                "content": f"Analyze these messages and check if they match this tone. These are the facts known about the user: {facts_str}",
            },
            {
                "role": "user",
                "content": "Analyze these messages and check if they match this tone",
            },
        ],
    )

    # Extract AI response and determine authentication status
    ai_response = response.choices[0].message.content.strip().lower()
    if "authenticated" in ai_response:
        return jsonify({"status": "authenticated", "message": response.choices[0].message.content})
    else:
        return jsonify({"status": "denied", "message": response.choices[0].message.content}), 401
