def _bool_hint(condition: bool) -> str:
    """
    Maps a boolean condition to a color hint.
    """
    return "green" if condition else "gray"


def birth_year_hint(guess: dict, target: dict) -> str:
    """
    Birth year comparison:
    - green  : exact match
    - yellow : within ±5 years
    - gray   : otherwise
    """
    diff = abs(guess["birth_year"] - target["birth_year"])

    if diff == 0:
        return "green"
    elif diff <= 5:
        return "yellow"
    else:
        return "gray"


def compare(guess: dict, target: dict) -> dict:
    """
    Compares guessed politician with target politician
    and returns frontend-ready hint values.
    """

    hints = {
        "party": _bool_hint(guess["party"] == target["party"]),
        "state": _bool_hint(guess["state"] == target["state"]),
        "role": _bool_hint(guess["role"] == target["role"]),
        "party_role": _bool_hint(guess["party_role"] == target["party_role"]),
        "birth_year": birth_year_hint(guess, target),
    }

    return hints

def get_hint(target, hint_key):
    if hint_key == "birth_year":
        return f"Born in the {target['birth_year'] // 10 * 10}s"
    return target[hint_key]
