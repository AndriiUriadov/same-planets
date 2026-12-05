"""Interface texts in Ukrainian and English (FR-044, contracts/ui.md "Тексти").

No pygame here: the texts can be checked without a window.
"""

from __future__ import annotations

from enum import Enum


class Language(Enum):
    UK = "uk"
    EN = "en"

    def other(self) -> Language:
        return Language.EN if self is Language.UK else Language.UK


DEFAULT_LANGUAGE = Language.UK

TEXTS: dict[Language, dict[str, str]] = {
    Language.UK: {
        "title": "Same Planets",
        "score": "Рахунок",
        "potential": "Бали за групу",
        "remaining": "Залишилося планет",
        "seed": "Seed",
        "seed_placeholder": "Введіть seed",
        "seed_invalid": "Seed не прийнято: ціле число від 0 до 4294967295",
        "seed_cli_invalid": "Seed із параметра запуску не прийнято; обрано випадковий",
        "new_game": "Нова гра",
        "replay": "Повтор початкового поля",
        "language": "English",
        "won_title": "Перемога!",
        "no_moves_title": "Ходів більше немає",
        "final_score": "Підсумковий рахунок",
        "clear_bonus": "Бонус за очищення поля",
        "planets": "Планет на полі",
        "planets_cli_invalid": (
            "Кількість планет із параметра запуску не прийнято (дозволено 3 – 8); обрано 6"
        ),
    },
    Language.EN: {
        "title": "Same Planets",
        "score": "Score",
        "potential": "Group points",
        "remaining": "Planets left",
        "seed": "Seed",
        "seed_placeholder": "Enter seed",
        "seed_invalid": "Seed rejected: whole number from 0 to 4294967295",
        "seed_cli_invalid": "Launch seed rejected; a random one was used",
        "new_game": "New game",
        "replay": "Replay this board",
        "language": "Українська",
        "won_title": "You won!",
        "no_moves_title": "No moves left",
        "final_score": "Final score",
        "clear_bonus": "Board clear bonus",
        "planets": "Planets on board",
        "planets_cli_invalid": "Launch planet count rejected (allowed 3 – 8); 6 is used",
    },
}


def text(language: Language, key: str) -> str:
    """The text with identifier ``key`` in ``language``; ``KeyError`` for an unknown key."""
    return TEXTS[language][key]
