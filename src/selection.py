import pygame
from copy import deepcopy

import battle


bigbox = pygame.image.load("assets/bigbox.png")
pkmn_icon = pygame.image.load("assets/pkmn_icon.png")
selected = 0
rival_chooses = False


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


def choose_rival_team():
    player_team = battle.player_trainer.pokemon
    team_size = len(battle.rival_trainer.pokemon)
    candidates = [pokemon for pokemon in battle.pokemons if pokemon not in player_team]
    battle.rival_trainer.pokemon = deepcopy(candidates[:team_size])
    battle.rival = battle.rival_trainer.pokemon[0]
    return battle.rival_trainer.pokemon


def draw(screen, font):
    player_pokemon = battle.player_trainer.pokemon
    rival_pokemon = battle.rival_trainer.pokemon

    screen.blit(font.render("PLAYER:", False, "black"), (10, 0))
    gap = 70
    player_y = 50
    for p in range(len(player_pokemon)):
        player_pkmn = player_pokemon[p]
        arrow_pos = 40 if selected == p else 30
        screen.blit(
            font.render(">", False, "black"), (arrow_pos, player_y + 10 + p * gap)
        )
        icon = scale_sprite(
            player_pkmn.pkmn_img, 1, (60, player_y - 10 + p * gap), 0, True
        )
        screen.blit(
            font.render(player_pkmn.name, False, "black"), (160, player_y + p * gap)
        )
        screen.blit(icon[0], icon[1])
        screen.blit(
            font.render(str(player_pkmn.hp) + " HP", False, "black"),
            (450, player_y + p * gap),
        )

    screen.blit(font.render("RIVAL:", False, "black"), (10, 300))
    rival_y = 350
    for p in range(len(rival_pokemon)):
        rival_pkmn = rival_pokemon[p]
        arrow_pos = 40 if selected == p else 30
        icon = scale_sprite(rival_pkmn.pkmn_img, 1, (60, rival_y - 10 + p * gap))
        screen.blit(
            font.render(rival_pkmn.name, False, "black"), (160, rival_y + p * gap)
        )
        screen.blit(icon[0], icon[1])
        screen.blit(
            font.render(str(rival_pkmn.hp) + " HP", False, "black"),
            (450, rival_y + p * gap),
        )


def draw_pkmn_stats(screen, font):
    scaled = scale_sprite(battle.vert_box, 8, (900 - 260, -50))
    screen.blit(scaled[0], scaled[1])
    this_pkmn = battle.player_trainer.pokemon[selected]

    screen.blit(font.render(this_pkmn.name + ":", False, "black"), (680, 10))
    y_offset = 60
    for move in this_pkmn.moves:
        screen.blit(font.render(move.name, False, "black"), (680, y_offset))
        screen.blit(font.render(str(move.value), False, "black"), (880, y_offset))
        y_offset += 60


def next_pokemon():
    slot = battle.player_trainer.pokemon[selected]
    battle.player_trainer.pokemon[selected] = deepcopy(
        battle.pokemons[(slot.idx + 1) % len(battle.pokemons)]
    )


def prev_pokemon():
    slot = battle.player_trainer.pokemon[selected]
    battle.player_trainer.pokemon[selected] = deepcopy(
        battle.pokemons[(slot.idx - 1) % len(battle.pokemons)]
    )
