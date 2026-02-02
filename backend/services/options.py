import random

def generate_options(target, politicians, k=10):
    options = [target]

    same_party = [p for p in politicians if p["party"] == target["party"] and p != target]
    same_state = [p for p in politicians if p["state"] == target["state"] and p != target]
    same_role  = [p for p in politicians if p["role"] == target["role"] and p != target]

    options += random.sample(same_party, min(3, len(same_party)))
    options += random.sample(same_state, min(2, len(same_state)))
    options += random.sample(same_role,  min(2, len(same_role)))

    while len(options) < k:
        p = random.choice(politicians)
        if p not in options:
            options.append(p)

    random.shuffle(options)
    return options
