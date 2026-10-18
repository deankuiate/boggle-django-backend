"""Small helpers shared by the views: dictionaries, scoring, building games."""
from functools import lru_cache

from django.contrib.staticfiles import finders
from django.db import transaction

from .boggle_solver import Boggle
from .models import Game, LeaderBoard, Player, ValidWord
from .randomGen import random_grid
from .readJSONFile import read_json_to_list

MIN_SIZE, MAX_SIZE = 3, 10

# Used only if no word-list file is found, so the project still runs out of the box.
FALLBACK_WORDS = sorted(set("""
the and are for not you all can her was one our out day get has him his how man new now old see two way
who boy did its let put say she too use ate eat tea ten net set sit tie toe ton tin tan ant art rat rot
rate tear tire tone note rest star stare state taste treat roast toast stone store snore score core care
race acre area earn near rear read dear deal lead lean learn least steal slate stale tales lane line nine
mine mind find fine fire hire hide ride side tide time mile male mole home hose nose rose rise wise wire
were wore word work worm form farm harm hard card cart part port sort soar roar oar ear era ore ale ail
air any ape arc ash ask ice ire ion inn ink kin kit lit lot nit nut pot pat pit pet pen pan pin ran rid
rip sin sip sap sat sea sow son sun tar tip top try then than that thin this thus tens tent tern term
tore torn cat cats act acts tab bat bats cab can cap cop cot dog dot god got hat hit hot hut jam jar jet
jog joy key lap law leg lip log map mat mop mud net owl pig rag ram rug sad sky sun tap van wag web
""".split()))


class DictionaryNotFound(Exception):
    pass


@lru_cache(maxsize=8)
def load_dictionary(language="English"):
    """
    Returns a list of words. English uses data/full-wordlist.json (or full-words.json).
    Any other language "Spanish" looks for data/spanish-wordlist.json.
    """
    language = (language or "English").strip()
    if language.lower() == "english":
        names = ["data/full-wordlist.json", "data/full-words.json", "data/english-wordlist.json"]
    else:
        names = [f"data/{language.lower()}-wordlist.json"]

    for name in names:
        path = finders.find(name)
        if path:
            words = read_json_to_list(path)
            if words:
                return words

    if language.lower() == "english":
        return list(FALLBACK_WORDS)
    raise DictionaryNotFound(f"No dictionary found for language '{language}'.")


def points_for(word):
    """Standard Boggle scoring by word length."""
    n = len(word)
    if n < 3:
        return 0
    return {3: 1, 4: 1, 5: 2, 6: 3, 7: 5}.get(n, 11)


def solve(grid, dictionary):
    words = Boggle(grid, dictionary).getSolution()
    return sorted({str(w).strip().upper() for w in words if str(w).strip()})


def is_valid_grid(grid):
    if not isinstance(grid, list) or not MIN_SIZE <= len(grid) <= MAX_SIZE:
        return False
    return all(
        isinstance(row, list)
        and len(row) == len(grid)
        and all(isinstance(t, str) and t.isalpha() and 1 <= len(t) <= 2 for t in row)
        for row in grid
    )


def fill_valid_words(game, words):
    game.valid_words.all().delete()
    ValidWord.objects.bulk_create(
        [ValidWord(game=game, word=w, points=points_for(w)) for w in words]
    )


def build_game(*, size, name, language, grid=None, creator=None):
    """Make a Game + its LeaderBoard + its ValidWords. Raises DictionaryNotFound."""
    dictionary = load_dictionary(language)
    grid = grid if grid is not None else random_grid(size)
    solution = solve(grid, dictionary)

    with transaction.atomic():
        game = Game.objects.create(
            name=name,
            size=len(grid),
            grid=grid,
            dictionary_language=language,
            solution_words=solution,
            created_by=creator,
        )
        LeaderBoard.objects.create(game=game, title=f"Leaderboard for {game.name}")
        fill_valid_words(game, solution)
        if creator:
            Player.objects.get_or_create(game=game, user=creator)
    return game
