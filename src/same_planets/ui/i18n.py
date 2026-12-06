"""Interface texts in Ukrainian and English (FR-044, contracts/ui.md "Тексти").

No pygame here: the texts can be checked without a window.
"""

from __future__ import annotations

from enum import Enum

from same_planets.config import DEFAULT_PLANET_COUNT, MAX_PLANET_COUNT, MIN_PLANET_COUNT


class Language(Enum):
    UK = "uk"
    EN = "en"

    def other(self) -> Language:
        return Language.EN if self is Language.UK else Language.UK


DEFAULT_LANGUAGE = Language.UK

TEXTS: dict[Language, dict[str, str]] = {
    Language.UK: {
        "score": "Рахунок",
        "potential": "Бали за групу",
        "remaining": "Залишилося планет",
        "seed": "Seed",
        "seed_placeholder": "Введіть seed",
        "seed_invalid": "Seed не прийнято: ціле число від 0 до 4294967295",
        "seed_cli_invalid": "Seed із параметра запуску не прийнято; обрано випадковий",
        "new_game": "Нова гра",
        "replay": "Повтор початкового поля",
        "replay_short": "Повтор",
        "undo": "Скасувати хід",
        "undo_short": "Скасувати",
        "language_label": "Мова",
        "language_uk": "Українська",
        "language_en": "English",
        "menu_close_hint": "Esc або клік поза меню — закрити",
        "won_title": "Перемога!",
        "no_moves_title": "Ходів більше немає",
        "final_score": "Підсумковий рахунок",
        "clear_bonus": "Бонус за очищення поля",
        "planets": "Планет на полі",
        "planets_cli_invalid": (
            "Кількість планет із параметра запуску не прийнято "
            f"(дозволено {MIN_PLANET_COUNT} – {MAX_PLANET_COUNT}); обрано {DEFAULT_PLANET_COUNT}"
        ),
    },
    Language.EN: {
        "score": "Score",
        "potential": "Group points",
        "remaining": "Planets left",
        "seed": "Seed",
        "seed_placeholder": "Enter seed",
        "seed_invalid": "Seed rejected: whole number from 0 to 4294967295",
        "seed_cli_invalid": "Launch seed rejected; a random one was used",
        "new_game": "New game",
        "replay": "Replay this board",
        "replay_short": "Replay",
        "undo": "Undo move",
        "undo_short": "Undo",
        "language_label": "Language",
        "language_uk": "Українська",
        "language_en": "English",
        "menu_close_hint": "Esc or click outside to close",
        "won_title": "You won!",
        "no_moves_title": "No moves left",
        "final_score": "Final score",
        "clear_bonus": "Board clear bonus",
        "planets": "Planets on board",
        "planets_cli_invalid": (
            f"Launch planet count rejected (allowed {MIN_PLANET_COUNT} – {MAX_PLANET_COUNT}); "
            f"{DEFAULT_PLANET_COUNT} is used"
        ),
    },
}


def text(language: Language, key: str) -> str:
    """The text with identifier ``key`` in ``language``; ``KeyError`` for an unknown key."""
    return TEXTS[language][key]
