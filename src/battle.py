import pygame

from copy import deepcopy
from dataclasses import dataclass
from math import inf
from pathlib import Path


def scale_sprite(sprite, scale, pos, rot=0, flipped=False):
    scaled = pygame.transform.scale(
        sprite,
        (sprite.get_width() * scale, sprite.get_height() * scale),
    )
    scaled = pygame.transform.rotate(scaled, rot)
    scaled = pygame.transform.flip(scaled, flipped, False)
    rect = scaled.get_rect()
    rect.x = pos[0]
    rect.y = pos[1]
    return scaled, rect

weakness_path = Path(__file__).parent / "assets" / "weaknesses.txt"
type_advantages = set()
with weakness_path.open(encoding="utf-8") as weakness_file:
    for line in weakness_file:
        if "->" not in line:
            continue
        stronger, weaker = (element.strip() for element in line.split("->", 1))
        type_advantages.add((stronger, weaker))

box = pygame.image.load("assets/box.png")
vert_box = pygame.image.load("assets/vert_box.png")
options = pygame.image.load("assets/options.png")

move_logs = []
battle_text = ""
chosen_log = 0
showing_log = True
turn_count = 0
current_agent = "NPC_A"
battle_started = False
battle_over = False
battle_winner = None
last_search = None
last_interaction = "No interaction has been executed."


class MoveLogEntry:
    def __init__(
        self,
        move,
        user,
        npc_a_state,
        npc_b_state,
        actor_pokemon,
        target_pokemon,
    ):
        self.move = move
        self.user = user
        self.actor_pokemon = actor_pokemon
        self.target_pokemon = target_pokemon
        self.npc_a = deepcopy(npc_a_state)
        self.npc_b = deepcopy(npc_b_state)


@dataclass(frozen=True)
class BattleAction:
    actor_index: int
    target_index: int
    move_index: int


class Move:
    def __init__(self, name, pp, value):
        self.name = name

        # power points
        self.pp = pp
        self.max_pp = pp

        # generic value corresponding to the move.
        # eg; ATTACK move of 10 will reduce HP by 10
        self.value = value


class Trainer:
    def __init__(self, name, pokemon, identity=None):
        self.name = name
        self.pokemon = pokemon
        self.identity = identity or name
        self.active_index = 0

    @property
    def active(self):
        if not self.pokemon:
            return None
        return self.pokemon[self.active_index]

    @property
    def is_defeated(self):
        return not any(pokemon.hp > 0 for pokemon in self.pokemon)

    def advance_active(self):
        if not self.pokemon or self.active is None or self.active.hp > 0:
            return False
        for offset in range(1, len(self.pokemon) + 1):
            index = (self.active_index + offset) % len(self.pokemon)
            if self.pokemon[index].hp > 0:
                self.active_index = index
                return True
        return False


class Pokemon:
    def __init__(self, name, hp, moves, element):
        self.name = name
        self.hp = hp
        self.defense = 0
        self.max_hp = hp
        self.moves = moves
        self.pkmn_img = ""
        self.idx = -1
        self.element = element


# load all 10 pokemon
pokemons = [
    Pokemon(
        "KOBRA",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "poison",
    ),
    Pokemon(
        "BLASTOISE",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "water",
    ),
    Pokemon(
        "JIGGLYTUFF",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "fairy",
    ),
    Pokemon(
        "RAPIDASH",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "fire",
    ),
    Pokemon(
        "HAUNTER",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "ghost",
    ),
    Pokemon(
        "ONYX",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "rock",
    ),
    Pokemon(
        "MEGUNIM",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "grass",
    ),
    Pokemon(
        "LUGIA",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "flying",
    ),
    Pokemon(
        "CHARIZARD",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "fire",
    ),
    Pokemon(
        "PIKACHU",
        100,
        [
            Move("ATTACK", 5, 15),
            Move("DEFEND", 5, 15),
            Move("HEAL", 5, 20),
            Move("REST", -1, -1),  # -1 PP means infinite move
        ],
        "electric",
    ),
]

# Load the Pokémon sprites used by both NPC battle rosters.
for i in range(10):
    pokemons[i].pkmn_img = pygame.image.load(f"assets/pokemon/pokemon_{i * 2}.png")
    pokemons[i].idx = i

# Draft data is used only by the unchanged pre-battle selection screen.
player_trainer = Trainer(
    "draft NPC A roster",
    [
        pokemons[0],
        pokemons[1],
        pokemons[2],
    ],
)
rival_trainer = Trainer(
    "draft NPC B roster",
    [
        pokemons[3],
        pokemons[4],
        pokemons[5],
    ],
)

rival = rival_trainer.pokemon[0]
npc_a_trainer = None
npc_b_trainer = None


def available_moves(pokemon):
    return [index for index, move in enumerate(pokemon.moves) if move.pp != 0]


def _pokemon_identity(trainer, index):
    pokemon = trainer.pokemon[index]
    return f"{trainer.identity}:{index}:{pokemon.name}"


def _action_label(actor, opponent, action):
    user = actor.pokemon[action.actor_index]
    move = user.moves[action.move_index]
    target_trainer = opponent if move.name.upper() == "ATTACK" else actor
    target = target_trainer.pokemon[action.target_index]
    return f"{user.name} -> {target.name}: {move.name}"


def _legal_actions(actor, opponent):
    actions = []
    for actor_index, pokemon in enumerate(actor.pokemon):
        if pokemon.hp <= 0:
            continue
        for move_index in available_moves(pokemon):
            move = pokemon.moves[move_index]
            target_trainer = opponent if move.name.upper() == "ATTACK" else actor
            target_indices = (
                range(len(target_trainer.pokemon))
                if target_trainer is opponent
                else (actor_index,)
            )
            for target_index in target_indices:
                if target_trainer.pokemon[target_index].hp > 0:
                    actions.append(BattleAction(actor_index, target_index, move_index))
    return actions


def simulate_move(actor, enemy, move_idx):
    move = actor.moves[move_idx]

    if move_idx == 0:  # ATTACK
        damage = max(move.value - enemy.defense, 0)
        if (actor.element, enemy.element) in type_advantages:
            damage *= 1.5
        elif (enemy.element, actor.element) in type_advantages:
            damage /= 1.5
        enemy.hp = max(enemy.hp - damage, 0)
        enemy.defense = max(enemy.defense - move.value, 0)

    elif move_idx == 1:  # DEFEND
        actor.defense += move.value

    elif move_idx == 2:  # HEAL
        actor.hp = min(actor.hp + move.value, actor.max_hp)

    elif move_idx == 3:  # REST
        for actor_move in actor.moves:
            actor_move.pp = actor_move.max_pp

    if move.pp != -1:
        move.pp -= 1


hp_weight = 10
def_weight = 2


def _team_score(trainer):
    return sum(
        pokemon.hp * hp_weight + (pokemon.defense * def_weight if pokemon.hp > 0 else 0)
        for pokemon in trainer.pokemon
    )


def evaluate(npc_a_state, npc_b_state):
    if npc_b_state.is_defeated:
        return 100000

    if npc_a_state.is_defeated:
        return -100000

    return _team_score(npc_a_state) - _team_score(npc_b_state)


def _new_search_node(label, maximizing):
    return {
        "label": label,
        "kind": "MAX" if maximizing else "MIN",
        "value": None,
        "alpha": None,
        "beta": None,
        "pruned": False,
        "on_path": False,
        "children": [],
    }


def _search(
    npc_a_state,
    npc_b_state,
    depth,
    maximizing,
    alpha,
    beta,
    pruning,
    metrics=None,
    node=None,
):
    if metrics is not None:
        metrics["nodes"] += 1
    if depth == 0 or npc_a_state.is_defeated or npc_b_state.is_defeated:
        if metrics is not None:
            metrics["leaves"] += 1
        score = evaluate(npc_a_state, npc_b_state)
        if node is not None:
            node["value"] = score
            node["alpha"] = alpha
            node["beta"] = beta
        return score

    actor = npc_a_state if maximizing else npc_b_state
    opponent = npc_b_state if maximizing else npc_a_state
    actions = _legal_actions(actor, opponent)
    if not actions:
        return evaluate(npc_a_state, npc_b_state)

    best_score = -inf if maximizing else inf
    for action_pos, action in enumerate(actions):
        next_a = deepcopy(npc_a_state)
        next_b = deepcopy(npc_b_state)
        next_actor = next_a if maximizing else next_b
        next_opponent = next_b if maximizing else next_a
        user = next_actor.pokemon[action.actor_index]
        target_trainer = (
            next_opponent
            if user.moves[action.move_index].name.upper() == "ATTACK"
            else next_actor
        )
        target = target_trainer.pokemon[action.target_index]
        simulate_move(user, target, action.move_index)
        next_opponent.advance_active()

        child = None
        if node is not None:
            child = _new_search_node(
                _action_label(next_actor, next_opponent, action),
                not maximizing,
            )
            node["children"].append(child)

        score = _search(
            next_a,
            next_b,
            depth - 1,
            not maximizing,
            alpha,
            beta,
            pruning,
            metrics,
            child,
        )
        if maximizing:
            best_score = max(best_score, score)
            alpha = max(alpha, best_score)
        else:
            best_score = min(best_score, score)
            beta = min(beta, best_score)

        if pruning and beta <= alpha:
            if metrics is not None:
                metrics["pruned"] += len(actions) - action_pos - 1
            if node is not None:
                for remaining_action in actions[action_pos + 1 :]:
                    remaining_user = actor.pokemon[remaining_action.actor_index]
                    remaining_target_trainer = (
                        opponent
                        if remaining_user.moves[
                            remaining_action.move_index
                        ].name.upper()
                        == "ATTACK"
                        else actor
                    )
                    remaining_target = remaining_target_trainer.pokemon[
                        remaining_action.target_index
                    ]
                    cut_node = _new_search_node(
                        f"{remaining_user.name} -> {remaining_target.name}: "
                        f"{remaining_user.moves[remaining_action.move_index].name}",
                        not maximizing,
                    )
                    cut_node["pruned"] = True
                    node["children"].append(cut_node)
            break

    if node is not None:
        node["value"] = best_score
        node["alpha"] = alpha
        node["beta"] = beta
    return best_score


def minimax(npc_a_state, npc_b_state, depth, maximizing=True):
    return _search(npc_a_state, npc_b_state, depth, maximizing, -inf, inf, False)


def alpha_beta(npc_a_state, npc_b_state, depth, alpha, beta, maximizing=True):
    return _search(npc_a_state, npc_b_state, depth, maximizing, alpha, beta, True)


def _trainers_for(actor_id):
    if actor_id == "NPC_A":
        return npc_a_trainer, npc_b_trainer
    if actor_id == "NPC_B":
        return npc_b_trainer, npc_a_trainer
    raise ValueError(f"Unknown battle agent: {actor_id}")


def start_battle():
    global player_trainer, rival_trainer, rival
    global npc_a_trainer, npc_b_trainer, battle_started, battle_over
    global battle_winner, current_agent, turn_count, move_logs, chosen_log
    global last_search, last_interaction, battle_text

    if player_trainer is None or rival_trainer is None:
        raise RuntimeError("Pre-battle rosters are unavailable.")
    if not player_trainer.pokemon or not rival_trainer.pokemon:
        raise ValueError("Both NPCs must have at least one Pokémon.")

    npc_a_trainer = Trainer("NPC A", deepcopy(player_trainer.pokemon), identity="NPC_A")
    npc_b_trainer = Trainer("NPC B", deepcopy(rival_trainer.pokemon), identity="NPC_B")
    player_trainer = None
    rival_trainer = None
    rival = None
    battle_started = True
    battle_over = False
    battle_winner = None
    current_agent = "NPC_A"
    turn_count = 0
    move_logs = []
    chosen_log = 0
    last_search = None
    last_interaction = "No interaction has been executed."
    battle_text = "NPC A is scheduled to act. Press SPACE to\nadvance."


def choose_action(actor_id, depth=2, mode="minimax"):
    global last_search
    actor, opponent = _trainers_for(actor_id)
    if actor.is_defeated or opponent.is_defeated:
        return None

    actions = _legal_actions(actor, opponent)
    if not actions:
        return None

    actions.sort(
        key=lambda action: (
            action.actor_index,
            action.target_index,
            action.move_index,
        )
    )

    maximizing = actor_id == "NPC_A"
    best_score = -inf if maximizing else inf
    best_action = None
    alpha = -inf
    beta = inf
    metrics = {"nodes": 1, "leaves": 0, "pruned": 0}
    root = _new_search_node(
        f"{actor.name} ({'MAX' if maximizing else 'MIN'})", maximizing
    )
    action_scores = []

    for action in actions:
        next_a = deepcopy(npc_a_trainer)
        next_b = deepcopy(npc_b_trainer)
        next_actor = next_a if actor_id == "NPC_A" else next_b
        next_opponent = next_b if actor_id == "NPC_A" else next_a
        user = next_actor.pokemon[action.actor_index]
        move = user.moves[action.move_index]
        target_trainer = next_opponent if move.name.upper() == "ATTACK" else next_actor
        target = target_trainer.pokemon[action.target_index]
        simulate_move(user, target, action.move_index)
        next_opponent.advance_active()

        child = _new_search_node(
            _action_label(next_actor, next_opponent, action),
            not maximizing,
        )
        root["children"].append(child)
        next_maximizing = actor_id == "NPC_B"
        if mode == "alpha-beta":
            score = _search(
                next_a,
                next_b,
                depth - 1,
                next_maximizing,
                alpha,
                beta,
                True,
                metrics,
                child,
            )
        else:
            score = _search(
                next_a,
                next_b,
                depth - 1,
                next_maximizing,
                -inf,
                inf,
                False,
                metrics,
                child,
            )
        action_scores.append(
            {
                "actor_index": action.actor_index,
                "actor": actor.pokemon[action.actor_index].name,
                "target_index": action.target_index,
                "target": target_trainer.pokemon[action.target_index].name,
                "move_index": action.move_index,
                "name": actor.pokemon[action.actor_index].moves[action.move_index].name,
                "score": score,
            }
        )

        if (maximizing and score > best_score) or (
            not maximizing and score < best_score
        ):
            best_score = score
            best_action = action
        if maximizing:
            alpha = max(alpha, best_score)
        else:
            beta = min(beta, best_score)

    root["value"] = best_score
    root["alpha"] = alpha
    root["beta"] = beta
    selected_action = best_action

    if selected_action is not None:
        chosen_label = _action_label(actor, opponent, selected_action)
        for child in root["children"]:
            if child["label"] == chosen_label:
                node = child
                while node is not None:
                    node["on_path"] = True
                    node = next(
                        (
                            item
                            for item in node["children"]
                            if not item["pruned"] and item["value"] == node["value"]
                        ),
                        None,
                    )
                break

    last_search = {
        "actor": actor_id,
        "mode": mode,
        "depth": depth,
        "action_scores": action_scores,
        "best_action": best_action,
        "selected_action": selected_action,
        "best_score": best_score,
        "metrics": metrics,
        "tree": root,
    }
    return selected_action


def _finish_battle():
    global battle_over, battle_winner, battle_text
    battle_over = True
    if npc_a_trainer.is_defeated and npc_b_trainer.is_defeated:
        battle_winner = "Draw"
    elif npc_a_trainer.is_defeated:
        battle_winner = npc_b_trainer.name
    else:
        battle_winner = npc_a_trainer.name
    battle_text = f"{battle_winner} wins! The battle is over."


def advance_battle():
    global current_agent, turn_count, battle_text, last_interaction

    if not battle_started or battle_over:
        return False

    npc_a_trainer.advance_active()
    npc_b_trainer.advance_active()
    if npc_a_trainer.is_defeated or npc_b_trainer.is_defeated:
        _finish_battle()
        return False

    actor, opponent = _trainers_for(current_agent)
    action = choose_action(
        current_agent,
        depth=2,
        mode="alpha-beta",
    )
    if action is None:
        return False

    user = actor.pokemon[action.actor_index]
    move = user.moves[action.move_index]
    target_trainer = opponent if move.name.upper() == "ATTACK" else actor
    target = target_trainer.pokemon[action.target_index]
    if user.hp <= 0 or target is None or target.hp <= 0 or move.pp == 0:
        last_interaction = (
            f"{actor.name}'s selected action was rejected because "
            "the battle state no longer permits it."
        )
        return False

    actor.active_index = action.actor_index
    target_trainer.active_index = action.target_index
    simulate_move(user, target, action.move_index)
    target_trainer.advance_active()
    move_logs.append(
        MoveLogEntry(
            move,
            actor.name,
            npc_a_trainer,
            npc_b_trainer,
            user.name,
            target.name,
        )
    )
    turn_count += 1
    last_interaction = (
        f"{actor.name}'s {user.name} used {move.name} "
        f"on {target_trainer.name}'s {target.name}."
    )

    if npc_a_trainer.is_defeated or npc_b_trainer.is_defeated:
        _finish_battle()
    else:
        current_agent = "NPC_B" if current_agent == "NPC_A" else "NPC_A"
        next_name = (
            npc_a_trainer.name if current_agent == "NPC_A" else npc_b_trainer.name
        )
        battle_text = (
            f"{actor.name}'s {user.name} used {move.name} on "
            f"{target_trainer.name}'s {target.name}.\n"
            f"{next_name} is scheduled. Press SPACE to continue."
        )
    return True


def printLogs():
    for log in move_logs:
        print(log.move.name, log.user)


def draw_pokemon(screen, font):
    screen.blit(font.render("NPC A", False, "black"), (20, 0))
    screen.blit(font.render("NPC B", False, "black"), (490, 0))
    _draw_trainer(npc_a_trainer, 0, screen, font, True)
    _draw_trainer(npc_b_trainer, 475, screen, font, False)


def _draw_trainer(trainer, x, screen, font, flip):
    for index, pokemon in enumerate(trainer.pokemon[:3]):
        y = 35 + index * 105
        is_active = index == trainer.active_index
        if is_active:
            pygame.draw.rect(screen, (230, 240, 255), (x, y - 5, 455, 100))
        sprite = scale_sprite(
            pokemon.pkmn_img,
            1,
            (x + 5, y + 5),
            0,
            flip,
        )
        screen.blit(sprite[0], sprite[1])
        color = "grey" if pokemon.hp <= 0 else "black"
        marker = ">" if is_active else "-"
        screen.blit(
            font.render(f"{marker}{pokemon.name}", False, color),
            (x + 80, y + 5),
        )
        screen.blit(
            font.render(f"HP: {pokemon.hp:.0f}/{pokemon.max_hp}", False, color),
            (x + 80, y + 35),
        )
        screen.blit(
            font.render(f"DEF: {pokemon.defense:.0f}", False, color),
            (x + 80, y + 65),
        )


def draw_battle_text(screen, font):
    sprite = scale_sprite(box, 6.15, (0, 380))
    screen.blit(sprite[0], sprite[1])

    for line_index, line in enumerate(battle_text.splitlines()):
        screen.blit(
            font.render(line, False, "black"),
            (30, 410 + line_index * 26),
        )


def draw_logs(screen, font):
    scaled = scale_sprite(vert_box, 8, (900 - 260, -50))
    screen.blit(scaled[0], scaled[1])

    screen.blit(
        font.render("MOVE LOG:", False, "black"),
        (675, 0),
    )

    for i in range(len(move_logs)):
        if i < chosen_log:
            continue
        y = 40 + ((i - chosen_log) * 150)
        log = move_logs[i]
        screen.blit(
            font.render(f"{i + 1}", False, "black"),
            (900 - 230, y),
        )
        npc_a_hp = sum(pokemon.hp for pokemon in log.npc_a.pokemon)
        npc_b_hp = sum(pokemon.hp for pokemon in log.npc_b.pokemon)
        screen.blit(font.render(f"{npc_a_hp:.0f}", False, (0, 130, 0)), (670, y))
        screen.blit(
            font.render("/", False, "black"),
            (765, y),
        )
        screen.blit(font.render(f"{npc_b_hp:.0f}", False, (170, 0, 0)), (805, y))
        npc_a_defense = sum(pokemon.defense for pokemon in log.npc_a.pokemon)
        npc_b_defense = sum(pokemon.defense for pokemon in log.npc_b.pokemon)
        screen.blit(
            font.render(f"{npc_a_defense:.0f}", False, (0, 0, 150)),
            (670, y + 40),
        )
        screen.blit(
            font.render(f"{npc_b_defense:.0f}", False, (0, 0, 150)),
            (805, y + 40),
        )
        text = font.render(
            f"{log.actor_pokemon} > {log.target_pokemon}: {log.move.name}",
            False,
            "black",
        )
        side = text.get_rect(topleft=(670, y + 80))
        if log.user == "NPC B":
            side = text.get_rect(topright=(930, y + 80))
        screen.blit(text, side)


