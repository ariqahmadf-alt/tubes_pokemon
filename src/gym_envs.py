from dataclasses import dataclass

import gymnasium as gym
import numpy as np
from gymnasium import spaces
from gymnasium.envs.registration import register, registry

import battle


ROSTER_SIZE = len(battle.pokemons)
TEAM_SIZE = len(battle.player_trainer.pokemon)
MOVE_COUNT = len(battle.pokemons[0].moves)
ACTION_COUNT = TEAM_SIZE * MOVE_COUNT * TEAM_SIZE
EMPTY_SLOT = ROSTER_SIZE


@dataclass
class _MoveState:
    name: str
    pp: int
    max_pp: int
    value: int


@dataclass
class _PokemonState:
    name: str
    element: str
    hp: float
    max_hp: float
    defense: float
    moves: list


def _copy_pokemon(source):
    return _PokemonState(
        name=source.name,
        element=source.element,
        hp=source.hp,
        max_hp=source.max_hp,
        defense=source.defense,
        moves=[
            _MoveState(move.name, move.pp, move.max_pp, move.value)
            for move in source.moves
        ],
    )


class PokemonSelectionEnv(gym.Env):
    """Draft a distinct rival team against a fixed player team."""

    metadata = {"render_modes": []}

    def __init__(self, render_mode=None):
        if render_mode is not None:
            raise ValueError("PokemonSelectionEnv does not support rendering.")
        self.render_mode = render_mode
        self.action_space = spaces.Discrete(ROSTER_SIZE)
        self.observation_space = spaces.Dict(
            {
                "player_team": spaces.MultiDiscrete(
                    np.full(TEAM_SIZE, ROSTER_SIZE, dtype=np.int64)
                ),
                "selected_team": spaces.MultiDiscrete(
                    np.full(TEAM_SIZE, ROSTER_SIZE + 1, dtype=np.int64)
                ),
                "candidate_mask": spaces.MultiBinary(ROSTER_SIZE),
                "candidate_scores": spaces.Box(
                    low=-TEAM_SIZE,
                    high=TEAM_SIZE,
                    shape=(ROSTER_SIZE,),
                    dtype=np.int8,
                ),
                "slot": spaces.Discrete(TEAM_SIZE + 1),
            }
        )
        self._player_team = []
        self._selected_team = []
        self._episode_over = False

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = options or {}
        default_team = battle.player_trainer.pokemon
        player_team = options.get("player_team", default_team)
        if len(player_team) > 0 and not isinstance(player_team[0], (int, np.integer)):
            player_team = [pokemon.idx for pokemon in player_team]
        self._player_team = [int(index) for index in player_team]
        if len(self._player_team) != TEAM_SIZE or any(
            index < 0 or index >= ROSTER_SIZE for index in self._player_team
        ):
            raise ValueError(f"player_team must contain {TEAM_SIZE} roster indices.")

        self._selected_team = []
        self._episode_over = False
        observation = self._observation()
        return observation, {"legal_actions": self.legal_actions()}

    def step(self, action):
        if self._episode_over:
            raise gym.error.ResetNeeded("Call reset before stepping a completed draft.")
        if not self.action_space.contains(action):
            raise ValueError(
                f"Pokemon selection action must be in [0, {ROSTER_SIZE - 1}]."
            )

        selected_index = int(action)
        if selected_index not in {
            candidate["pokemon_index"] for candidate in self.legal_actions()
        }:
            self._episode_over = True
            return (
                self._observation(),
                -1.0,
                True,
                False,
                {
                    "invalid_action": selected_index,
                    "reason": "Pokemon is unavailable or already selected.",
                    "team": [],
                    "legal_actions": [],
                },
            )

        reward = self._matchup_score(selected_index)
        self._selected_team.append(selected_index)
        terminated = len(self._selected_team) == TEAM_SIZE
        self._episode_over = terminated
        observation = self._observation()
        info = {
            "selected_pokemon": battle.pokemons[selected_index].name,
            "selected_team": self._selected_team.copy(),
            "team": self._selected_team.copy() if terminated else [],
            "matchup_score": reward,
            "legal_actions": self.legal_actions(),
        }
        return observation, float(reward), terminated, False, info

    def legal_actions(self):
        if self._episode_over:
            return []
        selected = set(self._selected_team)
        return [
            {
                "id": str(index),
                "pokemon_index": index,
                "pokemon": pokemon.name,
                "element": pokemon.element,
                "matchup_score": self._matchup_score(index),
            }
            for index, pokemon in enumerate(battle.pokemons)
            if index not in self._player_team and index not in selected
        ]

    def observation_for_llm(self):
        observation = self._observation()
        return {
            "player_team": [
                {
                    "name": battle.pokemons[index].name,
                    "element": battle.pokemons[index].element,
                }
                for index in self._player_team
            ],
            "selected_rival_team": [
                {
                    "name": battle.pokemons[index].name,
                    "element": battle.pokemons[index].element,
                }
                for index in self._selected_team
            ],
            "remaining_slots": TEAM_SIZE - len(self._selected_team),
            "candidate_mask": observation["candidate_mask"].tolist(),
            "candidate_scores": observation["candidate_scores"].tolist(),
        }

    def _matchup_score(self, pokemon_index):
        pokemon = battle.pokemons[pokemon_index]
        return sum(
            int(
                (pokemon.element, battle.pokemons[player_index].element)
                in battle.type_advantages
            )
            - int(
                (battle.pokemons[player_index].element, pokemon.element)
                in battle.type_advantages
            )
            for player_index in self._player_team
        )

    def _observation(self):
        selected = set(self._selected_team)
        mask = np.array(
            [
                int(index not in self._player_team and index not in selected)
                for index in range(ROSTER_SIZE)
            ],
            dtype=np.int8,
        )
        scores = np.array(
            [self._matchup_score(index) for index in range(ROSTER_SIZE)],
            dtype=np.int8,
        )
        selected_team = self._selected_team + [EMPTY_SLOT] * (
            TEAM_SIZE - len(self._selected_team)
        )
        return {
            "player_team": np.asarray(self._player_team, dtype=np.int64),
            "selected_team": np.asarray(selected_team, dtype=np.int64),
            "candidate_mask": mask,
            "candidate_scores": scores,
            "slot": len(self._selected_team),
        }


class PokemonBattleEnv(gym.Env):
    """Turn-based Gymnasium environment for the existing Pokemon combat rules."""

    metadata = {"render_modes": []}

    def __init__(self, max_episode_steps=200, render_mode=None):
        if render_mode is not None:
            raise ValueError("PokemonBattleEnv does not support rendering.")
        if max_episode_steps < 1:
            raise ValueError("max_episode_steps must be positive.")
        self.render_mode = render_mode
        self.max_episode_steps = max_episode_steps
        self.action_space = spaces.Discrete(ACTION_COUNT)
        self.observation_space = spaces.Dict(
            {
                "teams": spaces.Box(
                    low=-1,
                    high=10000,
                    shape=(2, TEAM_SIZE, 4 + MOVE_COUNT * 3),
                    dtype=np.float32,
                ),
                "acting_side": spaces.Discrete(2),
                "action_mask": spaces.MultiBinary(ACTION_COUNT),
            }
        )
        self._teams = {}
        self._source_teams = {}
        self._acting_side = 0
        self._steps = 0
        self._episode_over = False
        self._types = {
            element: index
            for index, element in enumerate(
                sorted({pokemon.element for pokemon in battle.pokemons})
            )
        }

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        options = options or {}
        player_sources = list(options.get("player_team", battle.player_trainer.pokemon))
        rival_sources = list(options.get("rival_team", battle.rival_trainer.pokemon))
        if len(player_sources) != TEAM_SIZE or len(rival_sources) != TEAM_SIZE:
            raise ValueError(f"Both teams must contain exactly {TEAM_SIZE} Pokemon.")

        self._source_teams = {"player": player_sources, "rival": rival_sources}
        self._teams = {
            side: [_copy_pokemon(pokemon) for pokemon in roster]
            for side, roster in self._source_teams.items()
        }
        self._acting_side = 0
        self._steps = 0
        self._episode_over = False
        return self._observation(), {"legal_actions": self.legal_actions()}

    def step(self, action):
        if self._episode_over:
            raise gym.error.ResetNeeded(
                "Call reset before stepping a completed battle."
            )
        if not self.action_space.contains(action):
            raise ValueError(f"Battle action must be in [0, {ACTION_COUNT - 1}].")

        action_index = int(action)
        selected = next(
            (
                candidate
                for candidate in self.legal_actions()
                if candidate["action_index"] == action_index
            ),
            None,
        )
        if selected is None:
            self._episode_over = True
            return (
                self._observation(),
                -1.0,
                True,
                False,
                {
                    "invalid_action": action_index,
                    "actor_side": "player" if self._acting_side == 0 else "rival",
                    "outcome": "invalid_action",
                    "legal_actions": [],
                },
            )

        before_score = self._score()
        actor_side = self._acting_side
        actor_name = "player" if actor_side == 0 else "rival"
        target_name = "rival" if actor_side == 0 else "player"
        actor = self._teams[actor_name][selected["pokemon_index"]]
        target = self._teams[target_name][selected["target_index"]]
        battle.simulate_move(actor, target, selected["move_index"])
        self._steps += 1
        self._acting_side = 1 - actor_side

        player_defeated = all(pokemon.hp <= 0 for pokemon in self._teams["player"])
        rival_defeated = all(pokemon.hp <= 0 for pokemon in self._teams["rival"])
        terminated = player_defeated or rival_defeated
        truncated = not terminated and self._steps >= self.max_episode_steps
        self._episode_over = terminated or truncated

        reward = (self._score() - before_score) / 100.0
        outcome = None
        if terminated:
            outcome = "rival_win" if player_defeated else "player_win"
            reward += -1.0 if player_defeated else 1.0
        elif truncated:
            outcome = "draw"

        info = {
            "action": selected,
            "actor_side": actor_name,
            "reward": reward,
            "outcome": outcome,
            "steps": self._steps,
            "legal_actions": [] if self._episode_over else self.legal_actions(),
        }
        return self._observation(), float(reward), terminated, truncated, info

    def legal_actions(self):
        if self._episode_over:
            return []
        actor_name = "player" if self._acting_side == 0 else "rival"
        target_name = "rival" if self._acting_side == 0 else "player"
        actions = []
        for pokemon_index, pokemon in enumerate(self._teams[actor_name]):
            if pokemon.hp <= 0:
                continue
            for move_index, move in enumerate(pokemon.moves):
                if move.pp == 0:
                    continue
                for target_index, target in enumerate(self._teams[target_name]):
                    if target.hp <= 0:
                        continue
                    action_index = (
                        pokemon_index * MOVE_COUNT * TEAM_SIZE
                        + move_index * TEAM_SIZE
                        + target_index
                    )
                    actions.append(
                        {
                            "id": str(action_index),
                            "action_index": action_index,
                            "pokemon_index": pokemon_index,
                            "pokemon": pokemon.name,
                            "move_index": move_index,
                            "move": move.name,
                            "target_index": target_index,
                            "target": target.name,
                        }
                    )
        return actions

    @staticmethod
    def encode_action(pokemon_index, move_index, target_index):
        if not (
            0 <= pokemon_index < TEAM_SIZE
            and 0 <= move_index < MOVE_COUNT
            and 0 <= target_index < TEAM_SIZE
        ):
            raise ValueError(
                "Pokemon, move, or target index is outside the battle space."
            )
        return (
            pokemon_index * MOVE_COUNT * TEAM_SIZE
            + move_index * TEAM_SIZE
            + target_index
        )

    def observation_for_llm(self):
        actor_name = "player" if self._acting_side == 0 else "rival"
        target_name = "rival" if self._acting_side == 0 else "player"
        return {
            "acting_side": actor_name,
            "your_team": [
                self._describe_pokemon(pokemon) for pokemon in self._teams[actor_name]
            ],
            "opposing_team": [
                self._describe_pokemon(pokemon) for pokemon in self._teams[target_name]
            ],
            "type_advantages": sorted(
                [stronger, weaker] for stronger, weaker in battle.type_advantages
            ),
            "turn": self._steps,
        }

    def source_team(self, side):
        return self._source_teams[side]

    def team(self, side):
        return self._teams[side]

    @property
    def episode_over(self):
        return self._episode_over

    def _observation(self):
        teams = np.zeros(
            (2, TEAM_SIZE, 4 + MOVE_COUNT * 3),
            dtype=np.float32,
        )
        for side_index, side in enumerate(("player", "rival")):
            for pokemon_index, pokemon in enumerate(self._teams[side]):
                features = [
                    pokemon.hp,
                    pokemon.max_hp,
                    pokemon.defense,
                    self._types[pokemon.element],
                ]
                for move in pokemon.moves:
                    features.extend((move.pp, move.max_pp, move.value))
                teams[side_index, pokemon_index] = features

        mask = np.zeros(ACTION_COUNT, dtype=np.int8)
        for candidate in self.legal_actions():
            mask[candidate["action_index"]] = 1
        return {
            "teams": teams,
            "acting_side": self._acting_side,
            "action_mask": mask,
        }

    def _score(self):
        player_value = sum(
            pokemon.hp + 0.25 * pokemon.defense for pokemon in self._teams["player"]
        )
        rival_value = sum(
            pokemon.hp + 0.25 * pokemon.defense for pokemon in self._teams["rival"]
        )
        return player_value - rival_value

    @staticmethod
    def _describe_pokemon(pokemon):
        return {
            "name": pokemon.name,
            "element": pokemon.element,
            "hp": pokemon.hp,
            "max_hp": pokemon.max_hp,
            "defense": pokemon.defense,
            "moves": [
                {
                    "name": move.name,
                    "pp": move.pp,
                    "max_pp": move.max_pp,
                    "value": move.value,
                }
                for move in pokemon.moves
            ],
        }


def apply_gym_action(env, action_index, reflection=""):
    observation_before = env.observation_for_llm()
    _, reward, terminated, truncated, info = env.step(action_index)

    battle.player_trainer.pokemon = env.source_team("player")
    battle.rival_trainer.pokemon = env.source_team("rival")
    for side in ("player", "rival"):
        for source, current in zip(env.source_team(side), env.team(side)):
            source.hp = current.hp
            source.defense = current.defense
            for source_move, current_move in zip(source.moves, current.moves):
                source_move.pp = current_move.pp

    action = info["action"]
    actor = env.source_team(info["actor_side"])[action["pokemon_index"]]
    target_side = "rival" if info["actor_side"] == "player" else "player"
    target = env.source_team(target_side)[action["target_index"]]
    if info["actor_side"] == "player":
        battle.player = actor
        battle.rival = target
        battle.chosen_pkmn = action["pokemon_index"]
        battle.player_trainer.chosen_enemy = action["target_index"]
        battle.last_rival_turn = len(battle.move_logs) + 1
    else:
        battle.rival = actor
        battle.player = target
        battle.chosen_pkmn = action["target_index"]
        battle.player_trainer.chosen_enemy = action["pokemon_index"]

    move = actor.moves[action["move_index"]]
    battle.move_logs.append(battle.MoveLogEntry(move, actor.name))
    battle.battle_text = f"{actor.name} used {move.name}!\n({move.value})"
    if info["actor_side"] == "player":
        battle.last_rival_turn = len(battle.move_logs) + 1
    battle.llm_memory.record(
        observation_before,
        {
            "side": info["actor_side"],
            "pokemon": actor.name,
            "move": move.name,
            "target": target.name,
        },
        env.observation_for_llm(),
        reflection,
    )
    return reward, terminated, truncated, info


async def choose_rival_team_with_llm(player_team, orchestrator):
    env = PokemonSelectionEnv()
    observation, _ = env.reset(options={"player_team": player_team})
    orchestrator.begin_team_draft()
    history = []

    while True:
        decision = await orchestrator.choose_selection_action(
            env.observation_for_llm(),
            env.legal_actions(),
            history,
        )
        selected_action = decision.action
        observation, reward, terminated, truncated, info = env.step(
            int(selected_action["id"])
        )
        orchestrator.record_selection_step(
            selected_action,
            reward,
            decision.reflection,
        )
        history.append(
            {
                "slot": int(observation["slot"]) - 1,
                "action": selected_action,
                "matchup_reward": reward,
                "reflection": decision.reflection,
            }
        )
        if terminated or truncated:
            if len(info["team"]) != TEAM_SIZE:
                raise ValueError(
                    "The Gymnasium selection episode did not draft a full team."
                )
            roster = [
                {
                    "name": battle.pokemons[index].name,
                    "element": battle.pokemons[index].element,
                    "matchup_score": env._matchup_score(index),
                }
                for index in info["team"]
            ]
            orchestrator.complete_team_draft(
                roster,
                sum(pokemon["matchup_score"] for pokemon in roster),
            )
            return info["team"]


for _env_id, _entry_point in (
    ("PokemonSelection-v0", "gym_envs:PokemonSelectionEnv"),
    ("PokemonBattle-v0", "gym_envs:PokemonBattleEnv"),
):
    if _env_id not in registry:
        register(id=_env_id, entry_point=_entry_point)
