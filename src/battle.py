import pygame
import config
from copy import deepcopy
from math import inf
from pathlib import Path
from llm_harness import BattleMemory, PokemonAgentOrchestrator
from utils import scale_sprite

weakness_path = Path(__file__).parent / "assets" / "weaknesses.txt"
asset_dir = Path(__file__).parent / "assets"
type_advantages = set()
with weakness_path.open(encoding="utf-8") as weakness_file:
    for line in weakness_file:
        if "->" not in line:
            continue
        stronger, weaker = (element.strip() for element in line.split("->", 1))
        type_advantages.add((stronger, weaker))

box = pygame.image.load(str(asset_dir / "box.png"))
vert_box = pygame.image.load(str(asset_dir / "vert_box.png"))
options = pygame.image.load(str(asset_dir / "options.png"))

move_logs = []
chosen_move = 0
battle_text = ""
chosen_log = 0
showing_log = True
last_rival_turn = 0
chosen_pkmn = 0
show_llm_overlay = False

# 0 - player chooses move
# 1 - player uses move
# 2 - enemy chooses move
# 3 - enemy uses move
turn_step = 0
llm_orchestrator = PokemonAgentOrchestrator()
llm_memory = BattleMemory()


class MoveLogEntry:
    def __init__(self, move, user):
        self.move = move
        self.user = user
        self.player = deepcopy(player)
        self.rival = deepcopy(rival)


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
    def __init__(self, name, pokemon):
        self.name = name
        self.pokemon = pokemon
        self.chosen_enemy = -1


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

    def choose_move(self, move_idx, b_text, logs, enemy):
        move = self.moves[move_idx]

        simulate_move(self, enemy, move_idx)

        b_text = self.name + " used " + move.name + "!\n(" + str(move.value) + ")"

        move_entry = MoveLogEntry(move, self.name)
        logs.append(move_entry)

        return (b_text, logs)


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

# load all pokemon images (player & rival side)
for i in range(10):
    pokemons[i].pkmn_img = pygame.image.load(
        str(asset_dir / "pokemon" / f"pokemon_{i * 2}.png")
    )
    pokemons[i].idx = i

# trainer data
player_trainer = Trainer(
    "player",
    [
        pokemons[0],
        pokemons[1],
        pokemons[2],
    ],
)
rival_trainer = Trainer(
    "rival",
    [
        pokemons[3],
        pokemons[4],
        pokemons[5],
    ],
)

# the currently-active pokemon (both sides)
player = player_trainer.pokemon[0]
rival = rival_trainer.pokemon[0]


def available_moves(pokemon):
    return [index for index, move in enumerate(pokemon.moves) if move.pp != 0]


async def choose_llm_action(gym_env):
    decision = await llm_orchestrator.choose_battle_action(
        gym_env.observation_for_llm(),
        gym_env.legal_actions(),
        llm_memory.recent(),
    )
    return decision


def apply_llm_action(gym_env, decision):
    from gym_envs import apply_gym_action

    action_id = decision.action["id"]
    if action_id not in {action["id"] for action in gym_env.legal_actions()}:
        raise ValueError("The LLM action is no longer legal in the current battle.")
    return apply_gym_action(gym_env, int(action_id), decision.reflection)


def apply_classical_rival_action(ai_type, gym_env, choose_pokemon=False):
    from gym_envs import apply_gym_action

    global rival
    if choose_pokemon:
        rival = choose_rival_pokemon(2, ai_type)
    move_idx, target = choose_rival_action(2, ai_type)
    action_index = gym_env.encode_action(
        rival_trainer.pokemon.index(rival),
        move_idx,
        player_trainer.pokemon.index(target),
    )
    return apply_gym_action(gym_env, action_index)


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


# 0 - 10 HP, 2 DEF
# 1 - 25 HP, 1 DEF
# 2 - 5 HP, 15 DEF
hp_weight = 10
def_weight = 2


def evaluate(rival_state, player_state):
    if player_state.hp <= 0:
        return 100000

    if rival_state.hp <= 0:
        return -100000

    return (rival_state.hp - player_state.hp) * hp_weight + (
        rival_state.defense - player_state.defense
    ) * def_weight


def minimax(rival_state, player_state, depth, maximizing):
    if depth == 0 or rival_state.hp <= 0 or player_state.hp <= 0:
        return evaluate(rival_state, player_state)

    actor = rival_state if maximizing else player_state
    best_score = -inf if maximizing else inf

    for move_idx in available_moves(actor):
        next_rival = deepcopy(rival_state)
        next_player = deepcopy(player_state)

        if maximizing:
            simulate_move(next_rival, next_player, move_idx)
        else:
            simulate_move(next_player, next_rival, move_idx)

        score = minimax(
            next_rival,
            next_player,
            depth - 1,
            not maximizing,
        )

        if maximizing:
            best_score = max(best_score, score)
        else:
            best_score = min(best_score, score)

    return best_score


def alpha_beta(rival_state, player_state, depth, alpha, beta, maximizing):
    if depth == 0 or rival_state.hp <= 0 or player_state.hp <= 0:
        return evaluate(rival_state, player_state)

    actor = rival_state if maximizing else player_state
    best_score = -inf if maximizing else inf

    for move_idx in available_moves(actor):
        next_rival = deepcopy(rival_state)
        next_player = deepcopy(player_state)

        if maximizing:
            simulate_move(next_rival, next_player, move_idx)
        else:
            simulate_move(next_player, next_rival, move_idx)

        score = alpha_beta(
            next_rival,
            next_player,
            depth - 1,
            alpha,
            beta,
            not maximizing,
        )

        if maximizing:
            best_score = max(best_score, score)
            alpha = max(alpha, best_score)
        else:
            best_score = min(best_score, score)
            beta = min(beta, best_score)

        if beta <= alpha:
            break

    return best_score


def choose_rival_pokemon(depth=2, type="minimax"):
    best_pokemon = None
    best_score = -inf

    for candidate in rival_trainer.pokemon:
        if candidate.hp <= 0:
            continue

        simulated_rival = deepcopy(candidate)
        simulated_player = deepcopy(player)

        if type == "alpha-beta":
            score = alpha_beta(
                simulated_rival,
                simulated_player,
                depth,
                -inf,
                inf,
                True,
            )
        else:
            score = minimax(
                simulated_rival,
                simulated_player,
                depth,
                True,
            )

        if score > best_score:
            best_score = score
            best_pokemon = candidate

    return best_pokemon if best_pokemon is not None else rival


def choose_rival_move(depth=2, type="minimax"):
    return choose_rival_action(depth, type, [player])[0]


def choose_rival_action(depth=2, type="minimax", targets=None):
    if targets is None:
        targets = player_trainer.pokemon
    targets = [target for target in targets if target.hp > 0]

    if not targets:
        return 0, player

    best_move = 0
    best_target = targets[0]
    best_score = -inf
    alpha = -inf
    beta = inf

    for target in targets:
        for move_idx in available_moves(rival):
            simulated_rival = deepcopy(rival)
            simulated_player = deepcopy(target)

            simulate_move(
                simulated_rival,
                simulated_player,
                move_idx,
            )

            if type == "alpha-beta":
                score = alpha_beta(
                    simulated_rival,
                    simulated_player,
                    depth - 1,
                    alpha,
                    beta,
                    False,
                )
            else:
                score = minimax(
                    simulated_rival,
                    simulated_player,
                    depth - 1,
                    False,
                )

            if score > best_score:
                best_score = score
                best_move = move_idx
                best_target = target

            alpha = max(alpha, best_score)

    return best_move, best_target


def printLogs():
    for log in move_logs:
        print(log.name, log.user)


# cycle thru moves when pressing up/down
def inc_chosen_move(inc, co):
    co += inc
    if co > 3:
        co = 0
    elif co < 0:
        co = 3
    return co


def draw_moves(screen, font):
    sprite = scale_sprite(box, 5, (0, 380))
    screen.blit(sprite[0], sprite[1])

    def chosen(move):
        str = ""
        if chosen_move == move:
            str = ">"
        else:
            str = "-"
        str += moves[move].name
        if moves[move].pp != -1:
            str += f"  ({moves[move].pp}/{moves[move].max_pp})"

        return str

    moves = player.moves

    screen.blit(font.render(chosen(0), False, "black"), (30, 410))
    screen.blit(font.render(chosen(1), False, "black"), (30, 450))
    screen.blit(font.render(chosen(2), False, "black"), (30, 490))
    screen.blit(font.render(chosen(3), False, "black"), (30, 530))


def draw_pokemon(screen, font):
    draw_player_pokemon(0, 0, 0, chosen_pkmn, screen, font)
    draw_player_pokemon(0, 120, 1, chosen_pkmn, screen, font)
    draw_player_pokemon(0, 240, 2, chosen_pkmn, screen, font)

    draw_rival_pokemon(275, 0, 0, player_trainer.chosen_enemy, screen, font)
    draw_rival_pokemon(275, 120, 1, player_trainer.chosen_enemy, screen, font)
    draw_rival_pokemon(275, 240, 2, player_trainer.chosen_enemy, screen, font)


def draw_player_pokemon(x, y, index, chosen_idx, screen, font):
    is_chosen = index == chosen_idx

    pokemon = player_trainer.pokemon[index]
    scaled = scale_sprite(pokemon.pkmn_img, 1, (x, y + 10 - is_chosen * 10), 0, True)
    screen.blit(scaled[0], scaled[1])

    screen.blit(font.render(pokemon.name, False, "black"), (x + 80, y + 10))
    screen.blit(
        font.render(f"HP: {pokemon.hp}/{pokemon.max_hp}", False, "black"),
        (x + 80, y + 40),
    )
    screen.blit(
        font.render(f"DEF: {pokemon.defense}", False, "black"), (x + 80, y + 70)
    )


def draw_rival_pokemon(x, y, index, chosen_idx, screen, font):
    is_chosen = index == chosen_idx

    pokemon = rival_trainer.pokemon[index]
    scaled = scale_sprite(pokemon.pkmn_img, 1, (x + 275, y + 10 - is_chosen * 10))
    screen.blit(scaled[0], scaled[1])

    screen.blit(font.render(pokemon.name, False, "black"), (x + 80, y + 10))
    screen.blit(
        font.render(f"HP: {pokemon.hp}/{pokemon.max_hp}", False, "black"),
        (x + 80, y + 40),
    )
    screen.blit(
        font.render(f"DEF: {pokemon.defense}", False, "black"), (x + 80, y + 70)
    )


def draw_battle_text(screen, font):
    sprite = scale_sprite(box, 5, (0, 380))
    screen.blit(sprite[0], sprite[1])

    screen.blit(
        font.render(
            battle_text,
            False,
            "black",
        ),
        (30, 410),
    )


def draw_llm_overlay(screen, font, phase):
    if not show_llm_overlay:
        return

    panel = pygame.Rect(20, 20, 910, 560)
    overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
    overlay.fill((245, 248, 250, 245))
    screen.blit(overlay, panel.topleft)
    pygame.draw.rect(screen, (28, 52, 75), panel, 3, border_radius=8)

    title_font = pygame.font.Font("assets/pkmn.ttf", 20)
    small_font = pygame.font.Font("assets/pkmn.ttf", 15)
    left = panel.left + 18
    right = panel.right - 18

    screen.blit(
        title_font.render("LLM AGENT INSPECTOR", True, (20, 70, 130)),
        (left, panel.top + 12),
    )
    screen.blit(
        small_font.render("Press I to close", True, (90, 90, 90)),
        (right - 125, panel.top + 16),
    )
    pygame.draw.line(
        screen, (120, 140, 150), (left, panel.top + 45), (right, panel.top + 45), 1
    )

    orchestrator = llm_orchestrator
    latest = orchestrator.latest_decisions
    decision = latest.get(phase)
    handoff = orchestrator.shared_memory.get("team_draft_handoff")

    def blit_wrapped(text, x, y, max_width, face=small_font, color=(20, 20, 20)):
        words = str(text).split()
        line = ""
        line_height = face.get_linesize()
        for word in words:
            candidate = f"{line} {word}".strip()
            if face.size(candidate)[0] <= max_width:
                line = candidate
            else:
                if line:
                    screen.blit(face.render(line, True, color), (x, y))
                    y += line_height
                line = word
        if line:
            screen.blit(face.render(line, True, color), (x, y))
            y += line_height
        return y

    y = panel.top + 58
    screen.blit(font.render(f"PHASE: {phase.upper()}", True, (0, 120, 70)), (left, y))
    y += 34

    if decision is None:
        y = blit_wrapped(
            "No completed LLM decision for this phase yet.",
            left,
            y,
            panel.width - 36,
            face=font,
        )
    else:
        action = decision["action"]
        y = blit_wrapped(
            f"Selected action: {action.get('id', '?')} - {action.get('name') or action.get('pokemon') or action.get('move') or ''}",
            left,
            y,
            panel.width - 36,
            face=font,
            color=(0, 100, 160),
        )
        y += 4
        y = blit_wrapped(
            f"Thought/reflection: {decision['reflection'] or '(empty)'}",
            left,
            y,
            panel.width - 36,
            face=font,
        )
        y += 4
        y = blit_wrapped(
            f"Raw JSON response: {decision['raw_response'] or '(unavailable)'}",
            left,
            y,
            panel.width - 36,
            face=small_font,
            color=(70, 70, 70),
        )

    y += 12
    pygame.draw.line(screen, (120, 140, 150), (left, y), (right, y), 1)
    y += 10
    screen.blit(font.render("ORCHESTRATOR STATUS", True, (20, 70, 130)), (left, y))
    y += 28

    tasks = orchestrator.task_ledger[-4:]
    if not tasks:
        y = blit_wrapped("No delegated tasks.", left, y, panel.width - 36)
    else:
        for task in tasks:
            detail = (
                f"#{task['id']} {task['phase']} -> {task['specialist']}: "
                f"{task['status']}"
            )
            if task.get("error"):
                detail += f" ({task['error']})"
            y = blit_wrapped(detail, left, y, panel.width - 36, face=small_font)

    y += 8
    if handoff:
        y = blit_wrapped(
            f"Team handoff: {', '.join(p['name'] for p in handoff['roster'])}",
            left,
            y,
            panel.width - 36,
            face=small_font,
            color=(0, 120, 70),
        )

    if phase == "battle":
        y += 8
        screen.blit(font.render("RECENT TRAJECTORY", True, (20, 70, 130)), (left, y))
        y += 26
        recent = llm_memory.recent()[-3:]
        if not recent:
            blit_wrapped("No battle decisions recorded yet.", left, y, panel.width - 36)
        else:
            for entry in recent:
                action = entry["action"]
                blit_wrapped(
                    f"{action.get('side', '?')}: {action.get('pokemon', '?')} "
                    f"used {action.get('move', '?')} -> "
                    f"{entry.get('reflection', '') or '(no reflection)'}",
                    left,
                    y,
                    panel.width - 36,
                    face=small_font,
                )
                y += 6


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
        screen.blit(
            font.render(f"{log.player.hp}", False, (0, 205, 0)),
            (900 - 130, y),
        )
        screen.blit(
            font.render("/", False, "black"),
            (900 - 50, y),
        )
        screen.blit(
            font.render(f"{log.rival.hp}", False, (205, 0, 0)),
            (900 - 10, y),
        )
        screen.blit(
            font.render(f"{log.player.defense}", False, (0, 0, 205)),
            (900 - 130, y + 40),
        )
        screen.blit(
            font.render(f"{log.rival.defense}", False, (0, 0, 205)),
            (900 - 10, y + 40),
        )
        text = font.render(f"{log.move.name}", False, "black")
        side = text.get_rect(topleft=(900 - 230, y + 80))
        if log.user == "CHARIZARD":
            side = text.get_rect(topright=(900 + 40, y + 80))
        screen.blit(text, side)
