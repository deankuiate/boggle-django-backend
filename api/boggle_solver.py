"""
name: dean kuiate

boggle solver. finds every dictionary word you can trace through
adjacent tiles (diagonals count) without reusing a tile.
"""

from functools import lru_cache


@lru_cache(maxsize=8)
def _prepare(dictionary):
    """Build (words, prefixes) once per dictionary. Takes a tuple so it can be cached."""
    words = frozenset(w.lower() for w in dictionary if isinstance(w, str) and len(w) >= 3)
    prefixes = set()
    for w in words:
        for i in range(1, len(w) + 1):
            prefixes.add(w[:i])
    return words, frozenset(prefixes)


class Boggle:
    def __init__(self, grid, dictionary):
        self.grid = grid
        self.dictionary = dictionary
        self.solution = []

    def setGrid(self, grid):
        self.grid = grid

    def setDictionary(self, dictionary):
        self.dictionary = dictionary

    def getSolution(self):
        """Return found words, or [] if nothing found or the input is bad."""
        self.solution = []

        if not self._is_valid_grid() or not self._is_valid_dictionary():
            return []

        rows = len(self.grid)
        cols = len(self.grid[0])
        board = [[self.grid[r][c].lower() for c in range(cols)] for r in range(rows)]

        words, prefixes = _prepare(tuple(self.dictionary))

        found = set()
        for r in range(rows):
            for c in range(cols):
                visited = [[False] * cols for _ in range(rows)]
                self._search(board, r, c, "", visited, words, prefixes, found)

        self.solution = sorted(found)
        return self.solution

    # the course's sample code calls it get_solution(); keep both names working
    get_solution = getSolution

    def _search(self, board, r, c, path, visited, words, prefixes, found):
        rows = len(board)
        cols = len(board[0])

        current = path + board[r][c]          # a tile can be 2 letters, like "qu"

        if current not in prefixes:           # dead end
            return

        visited[r][c] = True

        if current in words:
            found.add(current)

        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                    self._search(board, nr, nc, current, visited, words, prefixes, found)

        visited[r][c] = False                 # free the tile again

    def _is_valid_grid(self):
        if not self.grid or not isinstance(self.grid, list):
            return False
        n = len(self.grid)
        for row in self.grid:
            if not isinstance(row, list) or len(row) != n:
                return False
            for tile in row:
                if not isinstance(tile, str) or tile == "":
                    return False
        return True

    def _is_valid_dictionary(self):
        if not self.dictionary or not isinstance(self.dictionary, list):
            return False
        return True


def main():
    grid = [["T", "W", "Y", "R"], ["E", "N", "P", "H"], ["G", "Z", "Qu", "R"], ["O", "N", "T", "A"]]
    dictionary = ["art", "ego", "gent", "get", "net", "new", "newt", "prat", "pry", "qua",
                  "quart", "quartz", "rat", "tar", "tarp", "ten", "went", "wet", "arty", "not"]
    print(Boggle(grid, dictionary).getSolution())


if __name__ == "__main__":
    main()
