import uuid

games = {}
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask import render_template
import random

HINT_ORDER = [
    "party",
    "state",
    "role",
    "birth_year",
    "party_role",
    "birth_city"
]


from config import GAME_YEAR
from services.loader import load_politicians
from services.game_logic import compare
from services.options import generate_options

app = Flask(__name__)
CORS(app)

def format_hint(target, hint_key):
    if hint_key == "birth_year":
        decade = (target["birth_year"] // 10) * 10
        return f"Born in the {decade}s"

    label = hint_key.replace("_", " ").title()
    return f"{label}: {target[hint_key]}"


POLITICIANS = load_politicians()
TARGET = random.choice(POLITICIANS)

@app.route("/create_game", methods=["POST"])
def create_game():
    data = request.json or {}
    total_rounds = data.get("total_rounds", 3)  # Default to 3 rounds
    
    # Validate total_rounds
    try:
        total_rounds = int(total_rounds)
        if total_rounds < 1 or total_rounds > 20:
            total_rounds = 3
    except (ValueError, TypeError):
        total_rounds = 3
    
    game_id = str(uuid.uuid4())[:6]
    player_id = str(uuid.uuid4())[:6]

    target = random.choice(POLITICIANS)

    games[game_id] = {
        "players": {
            player_id: {
                "name": None,
                "guess": None,
                "score": 0,
                "wants_skip": False
            }
        },
        "round": 1,
        "total_rounds": total_rounds,
        "target": target,
        "hint_index": 0,
        "options": None,  # Will be generated when game starts
        "game_finished": False,
        "is_started": False,
        "host_player_id": player_id  # Track who created the game
    }

    return jsonify({
        "game_id": game_id,
        "player_id": player_id
    })

@app.route("/join_game", methods=["POST"])
def join_game():
    data = request.json
    game_id = data.get("game_id")
    name = data.get("name")
    existing_player_id = data.get("player_id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]

    # If existing_player_id provided and exists, update name
    if existing_player_id and existing_player_id in game["players"]:
        game["players"][existing_player_id]["name"] = name
        return jsonify({
            "player_id": existing_player_id
        })

    if len(game["players"]) >= 2:
        return jsonify({"error": "Game full"}), 400

    player_id = str(uuid.uuid4())[:6]

    game["players"][player_id] = {
        "name": name,
        "guess": None,
        "score": 0,
        "wants_skip": False
    }

    return jsonify({
        "player_id": player_id
    })


@app.route("/start", methods=["GET"])
def start_single_player_game():
    global TARGET, CURRENT_HINT_INDEX
    TARGET = random.choice(POLITICIANS)
    CURRENT_HINT_INDEX = 0

    hint_key = HINT_ORDER[CURRENT_HINT_INDEX]

    return jsonify({
        "hint": format_hint(TARGET, hint_key),
        "options": generate_options(TARGET, POLITICIANS)
    })


@app.route("/guess", methods=["POST"])
def make_guess():
    data = request.json
    game_id = data.get("game_id")
    player_id = data.get("player_id")
    guess_id = data.get("id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]

    if player_id not in game["players"]:
        return jsonify({"error": "Invalid player"}), 400

    game["players"][player_id]["guess"] = guess_id
    # Clear skip flag when player guesses
    game["players"][player_id]["wants_skip"] = False

    # Check if both players have guessed (round end)
    both_guessed = all(p["guess"] is not None for p in game["players"].values())
    
    if both_guessed:
        # Calculate scores and advance round
        return handle_round_end(game, player_id)

    # If other player wants to skip, advance hint immediately
    other_players = [p for pid, p in game["players"].items() if pid != player_id]
    if other_players and other_players[0]["wants_skip"]:
        # Clear skip flag
        other_players[0]["wants_skip"] = False
        game["hint_index"] += 1
        
        if game["hint_index"] >= len(HINT_ORDER):
            return jsonify({
                "locked": True,
                "finished": True
            })
        
        hint_key = HINT_ORDER[game["hint_index"]]
        return jsonify({
            "locked": True,
            "hint_advanced": True,
            "hint": format_hint(game["target"], hint_key)
        })

    return jsonify({
        "locked": True
    })


@app.route("/skip", methods=["POST"])
def skip():
    data = request.json
    game_id = data.get("game_id")
    player_id = data.get("player_id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]
    
    # Single-player mode (no game_id or player_id)
    if not player_id:
        # Old single-player behavior
        game["hint_index"] += 1
        if game["hint_index"] >= len(HINT_ORDER):
            return jsonify({"finished": True})
        hint_key = HINT_ORDER[game["hint_index"]]
        return jsonify({
            "hint": format_hint(game["target"], hint_key)
        })

    if player_id not in game["players"]:
        return jsonify({"error": "Invalid player"}), 400

    # Set skip flag for this player
    game["players"][player_id]["wants_skip"] = True

    # Check if both players have guessed
    if all(p["guess"] is not None for p in game["players"].values()):
        return jsonify({"finished": True})

    # Check skip conditions:
    # 1. Both players want to skip, OR
    # 2. One player has guessed and the other wants to skip
    players = list(game["players"].values())
    both_want_skip = all(p["wants_skip"] for p in players)
    one_guessed = any(p["guess"] is not None for p in players)
    other_wants_skip = any(p["wants_skip"] and p["guess"] is None for p in players)

    should_advance = both_want_skip or (one_guessed and other_wants_skip)

    if should_advance:
        # Clear skip flags
        for p in game["players"].values():
            p["wants_skip"] = False
        
        game["hint_index"] += 1

        if game["hint_index"] >= len(HINT_ORDER):
            return jsonify({"finished": True})

        hint_key = HINT_ORDER[game["hint_index"]]
        return jsonify({
            "hint": format_hint(game["target"], hint_key),
            "advanced": True
        })
    else:
        # Waiting for other player
        return jsonify({
            "waiting": True
        })

@app.route("/state", methods=["GET"])
def game_state():
    game_id = request.args.get("game_id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]

    return jsonify({
        "round": game["round"],
        "total_rounds": game.get("total_rounds", 3),
        "hint_index": game["hint_index"],
        "game_finished": game.get("game_finished", False),
        "is_started": game.get("is_started", False),
        "host_player_id": game.get("host_player_id"),
        "players": {
            pid: {
                "name": p["name"],
                "has_guessed": p["guess"] is not None,
                "wants_skip": p["wants_skip"],
                "score": p["score"],
                "guess_id": p["guess"]  # Include guess_id for locked display
            }
            for pid, p in game["players"].items()
        }
    })

@app.route("/get_game_data", methods=["GET"])
def get_game_data():
    game_id = request.args.get("game_id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]
    
    # Only return game data if game has started
    if not game.get("is_started", False):
        return jsonify({"error": "Game not started"}), 400
    
    hint_index = game["hint_index"]
    
    if hint_index >= len(HINT_ORDER):
        return jsonify({"error": "No more hints"}), 400

    hint_key = HINT_ORDER[hint_index]
    hint_text = format_hint(game["target"], hint_key)
    
    # Use stored options (generated once per round)
    options = game.get("options")
    if options is None:
        # Generate options for new round
        options = generate_options(game["target"], POLITICIANS)
        game["options"] = options

    return jsonify({
        "hint": hint_text,
        "options": options
    })

def calculate_score(hint_index):
    """Calculate score based on hint_index. 
    1st hint (index 0) → 5 points
    2nd hint (index 1) → 4 points
    3rd hint (index 2) → 3 points
    4th hint (index 3) → 2 points
    5th hint (index 4) → 1 point
    After that (index 5+) → 0 points
    """
    if hint_index < 5:
        return 5 - hint_index
    return 0

def handle_round_end(game, triggering_player_id):
    """Handle round completion: calculate scores, advance round, or end game."""
    # Store hint_index before resetting (needed for score calculation)
    round_hint_index = game["hint_index"]
    target_id = game["target"]["id"]
    
    # Calculate round scores for each player
    round_scores = {}
    for player_id, player in game["players"].items():
        guess_id = player["guess"]
        is_correct = (guess_id == target_id)
        
        if is_correct:
            # Award points based on hint_index (fewer hints = more points)
            round_score = calculate_score(round_hint_index)
            player["score"] += round_score
            round_scores[player_id] = round_score
        else:
            round_scores[player_id] = 0
    
    # Check if game is finished (all rounds completed)
    if game["round"] >= game["total_rounds"]:
        # Determine winner
        scores = {pid: p["score"] for pid, p in game["players"].items()}
        max_score = max(scores.values())
        winners = [pid for pid, score in scores.items() if score == max_score]
        
        # Mark game as finished for winner display
        game["game_finished"] = True
        
        # Reset game state for replay (but keep players and scores)
        game["is_started"] = False
        game["round"] = 1
        game["target"] = random.choice(POLITICIANS)
        game["hint_index"] = 0
        game["options"] = None
        
        # Reset per-round state
        for player in game["players"].values():
            player["guess"] = None
            player["wants_skip"] = False
        
        return jsonify({
            "locked": True,
            "round_complete": True,
            "game_finished": True,
            "scores": scores,
            "winners": winners,
            "round_scores": round_scores
        })
    
    # Start next round
    game["round"] += 1
    game["target"] = random.choice(POLITICIANS)
    game["hint_index"] = 0
    game["options"] = None
    
    # Reset per-round state
    for player in game["players"].values():
        player["guess"] = None
        player["wants_skip"] = False
    
    return jsonify({
        "locked": True,
        "round_complete": True,
        "next_round": game["round"],
        "round_scores": round_scores
    })

@app.route("/update_rounds", methods=["POST"])
def update_rounds():
    data = request.json
    game_id = data.get("game_id")
    player_id = data.get("player_id")
    total_rounds = data.get("total_rounds")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]

    # Only host can update rounds
    if game.get("host_player_id") != player_id:
        return jsonify({"error": "Only host can update rounds"}), 403

    # Check if game is already started
    if game.get("is_started", False):
        return jsonify({"error": "Cannot change rounds after game started"}), 400

    # Validate total_rounds
    try:
        total_rounds = int(total_rounds)
        if total_rounds < 1 or total_rounds > 20:
            return jsonify({"error": "Invalid number of rounds"}), 400
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid number of rounds"}), 400

    game["total_rounds"] = total_rounds

    return jsonify({
        "success": True,
        "total_rounds": total_rounds
    })

@app.route("/start_game", methods=["POST"])
def start_game():
    data = request.json
    game_id = data.get("game_id")
    player_id = data.get("player_id")

    if game_id not in games:
        return jsonify({"error": "Game not found"}), 404

    game = games[game_id]

    # Only host can start the game
    if game.get("host_player_id") != player_id:
        return jsonify({"error": "Only host can start the game"}), 403

    # Check if game is already started
    if game.get("is_started", False):
        return jsonify({"error": "Game already started"}), 400

    # Check if both players have joined
    if len(game["players"]) < 2:
        return jsonify({"error": "Need at least 2 players to start"}), 400

    # Start the game
    game["is_started"] = True
    game["game_finished"] = False  # Reset finished flag for new game
    # Generate options for first round
    game["options"] = generate_options(game["target"], POLITICIANS)

    return jsonify({
        "started": True,
        "round": game["round"]
    })

def both_guessed(game):
    return all(p["guess"] is not None for p in game["players"].values())


@app.route("/")
def home():
    return render_template("index1.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
