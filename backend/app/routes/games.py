"""
Brain Arena — all 20 games.

Games 1-8  : fully interactive (memory, quick, scramble, number, focus,
             sequence, category, sorting) — unchanged.
Games 9-20 : previously MCQ stubs.  Sudoku, Word Search, Maze, Tangram,
             and Jigsaw are now replaced with real generated puzzles.
             The other 10 (pattern_recall, quick_math, reaction,
             word_scramble, number_memory, odd_one_out, tower_of_hanoi,
             color_confusion, light_connect, crossword, sequence_prediction,
             water_sort, dual_n_back, rapid_quiz) remain as MCQ-style games
             and are already fully playable.
"""

import json
import random
import secrets
from collections import deque
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import GameSessionCreate
from ..security import check_rate_limit
from ..services import award_xp, touch_activity

router = APIRouter(prefix="/api/games", tags=["games"])


# ─────────────────────────────────────────────────────────────────────────────
# Puzzle generators
# ─────────────────────────────────────────────────────────────────────────────

def _gen_sudoku(rng: random.Random, difficulty: str) -> dict:
    """
    Generate a valid 9×9 Sudoku puzzle.

    Returns:
        puzzle  : 9×9 list of lists; 0 = blank cell the player must fill.
        solution: 9×9 list of lists; complete solved board.
        blanks  : number of cells removed (difficulty dependent).
    """
    # ── 1. Build a solved board by shuffling bands ──────────────────────────
    base = 3
    side = base * base

    def pattern(r, c):
        return (base * (r % base) + r // base + c) % side

    def shuffle(s):
        return rng.sample(s, len(s))

    r_base = range(base)
    rows = [g * base + r for g in shuffle(r_base) for r in shuffle(r_base)]
    cols = [g * base + c for g in shuffle(r_base) for c in shuffle(r_base)]
    nums = shuffle(range(1, side + 1))

    board = [[nums[pattern(r, c)] for c in cols] for r in rows]

    # ── 2. Remove cells ──────────────────────────────────────────────────────
    holes = {"easy": 35, "medium": 45, "hard": 52}[difficulty]
    puzzle = [row[:] for row in board]
    cells = [(r, c) for r in range(9) for c in range(9)]
    rng.shuffle(cells)
    for r, c in cells[:holes]:
        puzzle[r][c] = 0

    return {
        "board": puzzle,
        "solution": board,
        "blanks": holes,
        "size": 9,
    }


_WORD_BANK = [
    # (word,  direction)  — we store words in uppercase
    "PHOTOSYNTHESIS", "ALGEBRA", "GRAVITY", "ATOM", "CELL", "ENERGY",
    "MOLECULE", "ORBIT", "PROTON", "ELECTRON", "NEUTRON", "NUCLEUS",
    "BIOLOGY", "CHEMISTRY", "PHYSICS", "HISTORY", "GRAMMAR", "POETRY",
    "FRACTION", "DECIMAL", "RATIO", "VOLUME", "DENSITY", "VELOCITY",
]
_DIRECTIONS = [
    (0, 1), (1, 0), (0, -1), (-1, 0),   # horizontal / vertical
    (1, 1), (1, -1), (-1, 1), (-1, -1), # diagonals
]

def _gen_word_search(rng: random.Random, difficulty: str) -> dict:
    """
    Generate a real word-search grid.

    Returns:
        grid        : list of strings, each 12 chars wide
        words       : list of words to find
        word_cells  : { word: [[r,c], …] }  — stored server-side in challenge
    """
    size = {"easy": 10, "medium": 12, "hard": 14}[difficulty]
    count = {"easy": 5, "medium": 7, "hard": 9}[difficulty]

    pool = [w for w in _WORD_BANK if len(w) <= size - 1]
    words = rng.sample(pool, min(count, len(pool)))

    grid = [["" for _ in range(size)] for _ in range(size)]
    word_cells: dict[str, list[list[int]]] = {}

    LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def can_place(word, r, c, dr, dc):
        for i, ch in enumerate(word):
            nr, nc = r + dr * i, c + dc * i
            if not (0 <= nr < size and 0 <= nc < size):
                return False
            if grid[nr][nc] not in ("", ch):
                return False
        return True

    def place(word, r, c, dr, dc):
        cells = []
        for i, ch in enumerate(word):
            nr, nc = r + dr * i, c + dc * i
            grid[nr][nc] = ch
            cells.append([nr, nc])
        word_cells[word] = cells

    for word in words:
        placed = False
        attempts = 0
        while not placed and attempts < 200:
            attempts += 1
            dr, dc = rng.choice(_DIRECTIONS)
            r = rng.randint(0, size - 1)
            c = rng.randint(0, size - 1)
            if can_place(word, r, c, dr, dc):
                place(word, r, c, dr, dc)
                placed = True

    # fill blanks
    for r in range(size):
        for c in range(size):
            if grid[r][c] == "":
                grid[r][c] = rng.choice(LETTERS)

    return {
        "grid": ["".join(row) for row in grid],
        "words": words,
        "size": size,
        "word_cells": word_cells,   # secret — stored in challenge, not sent
    }


def _gen_maze(rng: random.Random, difficulty: str) -> dict:
    """
    Generate a solvable maze using recursive backtracking (DFS).

    Returns:
        grid : 2-D list. 1 = wall, 0 = passage.
        start: [row, col]
        end  : [row, col]
        rows / cols : dimensions
        solution_path: list of [r,c] from start to end (server-side only)
    """
    sizes = {"easy": 9, "medium": 13, "hard": 17}
    n = sizes[difficulty]
    rows, cols = n, n

    # All cells start as walls
    grid = [[1] * cols for _ in range(rows)]

    def carve(r, c):
        grid[r][c] = 0
        directions = [(0, 2), (2, 0), (0, -2), (-2, 0)]
        rng.shuffle(directions)
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 1:
                grid[r + dr // 2][c + dc // 2] = 0
                carve(nr, nc)

    # Carve from top-left odd cell
    carve(1, 1)
    grid[1][0] = 0          # entrance
    grid[rows - 2][cols - 1] = 0  # exit

    start = [1, 0]
    end = [rows - 2, cols - 1]

    # BFS to find solution path
    visited = {(1, 0)}
    parent: dict[tuple, tuple | None] = {(1, 0): None}
    queue = deque([(1, 0)])
    er, ec = end
    found = False
    while queue and not found:
        r, c = queue.popleft()
        for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0 and (nr, nc) not in visited:
                visited.add((nr, nc))
                parent[(nr, nc)] = (r, c)
                if nr == er and nc == ec:
                    found = True
                    break
                queue.append((nr, nc))

    path = []
    cur: tuple | None = (er, ec)
    while cur is not None:
        path.append(list(cur))
        cur = parent.get(cur)
    path.reverse()

    return {
        "grid": grid,
        "rows": rows,
        "cols": cols,
        "start": start,
        "end": end,
        "solution_path": path,   # server-side only
    }


# Tangram — 7 classic pieces (tans), each described as a coloured polygon
_TANGRAM_PIECES = [
    {"id": 0, "shape": "triangle", "color": "#8b7cf6", "size": "large",
     "points": [[0,0],[4,0],[0,4]]},
    {"id": 1, "shape": "triangle", "color": "#55c7fa", "size": "large",
     "points": [[0,0],[4,0],[4,4]]},
    {"id": 2, "shape": "triangle", "color": "#43d49b", "size": "medium",
     "points": [[0,0],[3,0],[0,3]]},
    {"id": 3, "shape": "triangle", "color": "#f7b955", "size": "small",
     "points": [[0,0],[2,0],[0,2]]},
    {"id": 4, "shape": "triangle", "color": "#ff7185", "size": "small",
     "points": [[0,0],[2,0],[2,2]]},
    {"id": 5, "shape": "square",   "color": "#c4b5fd", "size": "small",
     "points": [[0,0],[2,0],[2,2],[0,2]]},
    {"id": 6, "shape": "parallelogram", "color": "#67e8f9", "size": "medium",
     "points": [[0,2],[2,0],[4,0],[2,2]]},
]

# Target silhouettes — each defines the correct piece placements
_TANGRAM_TARGETS = [
    {
        "name": "Square",
        "silhouette": "square",
        "placements": [
            {"piece_id": 0, "x": 0,  "y": 0,  "rotation": 0},
            {"piece_id": 1, "x": 4,  "y": 0,  "rotation": 90},
            {"piece_id": 2, "x": 2,  "y": 2,  "rotation": 0},
            {"piece_id": 3, "x": 1,  "y": 3,  "rotation": 0},
            {"piece_id": 4, "x": 3,  "y": 3,  "rotation": 180},
            {"piece_id": 5, "x": 2,  "y": 3,  "rotation": 0},
            {"piece_id": 6, "x": 0,  "y": 4,  "rotation": 0},
        ],
    },
    {
        "name": "House",
        "silhouette": "house",
        "placements": [
            {"piece_id": 0, "x": 0,  "y": 0,  "rotation": 0},
            {"piece_id": 1, "x": 2,  "y": 0,  "rotation": 0},
            {"piece_id": 2, "x": 1,  "y": 2,  "rotation": 90},
            {"piece_id": 3, "x": 0,  "y": 3,  "rotation": 0},
            {"piece_id": 4, "x": 2,  "y": 3,  "rotation": 270},
            {"piece_id": 5, "x": 1,  "y": 3,  "rotation": 0},
            {"piece_id": 6, "x": 0,  "y": 5,  "rotation": 0},
        ],
    },
    {
        "name": "Arrow",
        "silhouette": "arrow",
        "placements": [
            {"piece_id": 0, "x": 2,  "y": 0,  "rotation": 270},
            {"piece_id": 1, "x": 2,  "y": 4,  "rotation": 90},
            {"piece_id": 2, "x": 0,  "y": 2,  "rotation": 0},
            {"piece_id": 3, "x": 1,  "y": 2,  "rotation": 0},
            {"piece_id": 4, "x": 3,  "y": 2,  "rotation": 90},
            {"piece_id": 5, "x": 2,  "y": 3,  "rotation": 0},
            {"piece_id": 6, "x": 2,  "y": 1,  "rotation": 180},
        ],
    },
]

def _gen_tangram(rng: random.Random, difficulty: str) -> dict:
    """
    Generate a tangram puzzle.

    Returns:
        pieces   : the 7 tans (always the same set, shuffled order)
        target   : the silhouette name + SVG path hint
        solution : correct placements (server-side, stored in challenge)
        slots    : grid size
    """
    target = rng.choice(_TANGRAM_TARGETS)
    pieces = _TANGRAM_PIECES[:]
    rng.shuffle(pieces)

    # Send pieces with scrambled initial positions
    slot_size = {"easy": 80, "medium": 70, "hard": 60}[difficulty]
    tray_positions = []
    for i, piece in enumerate(pieces):
        tray_positions.append({
            **piece,
            "placed": False,
            "tray_x": (i % 4) * (slot_size + 10),
            "tray_y": (i // 4) * (slot_size + 10),
            "current_rotation": 0,
        })

    return {
        "pieces": tray_positions,
        "target_name": target["name"],
        "target_silhouette": target["silhouette"],
        "slot_size": slot_size,
        "grid_cols": 8,
        "grid_rows": 8,
        "solution": target["placements"],  # server-side only
    }


# Jigsaw — divide a 4×4 or 5×5 logical "image" into tiles and scramble them
def _gen_jigsaw(rng: random.Random, difficulty: str) -> dict:
    """
    Generate a jigsaw puzzle using an emoji/abstract image divided into tiles.

    Each tile has a correct position (row, col) which the player must recreate
    by dragging tiles to the correct slot.  The server stores the solution and
    validates the final placement.

    Returns:
        tiles     : list of {id, emoji, correct_row, correct_col, current_row, current_col}
        grid_size : NxN board dimension
        image_name: descriptive name of the picture
    """
    grid_size = {"easy": 3, "medium": 4, "hard": 5}[difficulty]

    images = [
        {"name": "Solar System", "tiles": ["🌞","🌍","🌙","⭐","🪐","🌠","☄️","🌌","🌟","🔭","🚀","💫","🛸","🌏","🌜","🌛","✨","🌑","🌒","🌓","🌔","🌕","🌖","🌗","🌘"]},
        {"name": "Animals",      "tiles": ["🐶","🐱","🐭","🐹","🐰","🦊","🐻","🐼","🐨","🐯","🦁","🐮","🐷","🐸","🐵","🦆","🦅","🦉","🦇","🐝","🦋","🐌","🐛","🦗","🕷"]},
        {"name": "Food & Drinks","tiles": ["🍎","🍊","🍋","🍇","🍓","🫐","🍈","🍑","🍒","🍍","🥭","🍌","🥥","🍅","🫑","🥦","🌽","🥕","🫚","🧅","🥜","🫘","🌾","🍞","🥐"]},
        {"name": "Sports",       "tiles": ["⚽","🏀","🏈","⚾","🎾","🏐","🏉","🎱","🏓","🏸","🥊","🥋","⛳","🎣","🤿","🎿","🛷","🏹","🥅","🎽","🥇","🥈","🥉","🏅","🎖"]},
        {"name": "Science Lab",  "tiles": ["🔬","🧬","🧪","🧫","⚗️","🔭","💡","⚡","🔋","💻","🖥️","🖨️","⌨️","🖱️","📡","🛰️","🚀","☢️","☣️","🧲","🌡️","⏱️","⚙️","🔩","🔧"]},
    ]

    image = rng.choice(images)
    total = grid_size * grid_size
    emoji_pool = image["tiles"][:total]
    # pad if needed
    while len(emoji_pool) < total:
        emoji_pool.append("⬜")

    # Create tiles with correct positions
    tiles = []
    for idx in range(total):
        row, col = divmod(idx, grid_size)
        tiles.append({
            "id": idx,
            "emoji": emoji_pool[idx],
            "correct_row": row,
            "correct_col": col,
        })

    # Scramble current positions (use a shuffled index list)
    shuffled_indices = list(range(total))
    rng.shuffle(shuffled_indices)
    for tile, pos_idx in zip(tiles, shuffled_indices):
        tile["current_row"] = pos_idx // grid_size
        tile["current_col"] = pos_idx % grid_size

    return {
        "tiles": tiles,
        "grid_size": grid_size,
        "image_name": image["name"],
    }


# ─────────────────────────────────────────────────────────────────────────────
# MCQ bank (games that stay as question-based)
# ─────────────────────────────────────────────────────────────────────────────

_MCQ_BANKS: dict[str, list[tuple[str, list[str], int]]] = {
    "pattern_recall": [
        ("Circle, square, circle, square — what comes next?", ["Circle","Triangle","Hexagon","Star"], 0),
        ("Red, blue, red, blue — what comes next?", ["Red","Green","Yellow","Purple"], 0),
        ("1, 3, 1, 3 — what comes next?", ["1","2","4","5"], 0),
        ("Up, down, up, down — what comes next?", ["Up","Left","Right","Diagonal"], 0),
        ("A, B, A, B — what comes next?", ["A","C","D","E"], 0),
        ("Small, big, small, big — what comes next?", ["Small","Medium","Huge","Tiny"], 0),
        ("Dot, dash, dot, dash — what comes next?", ["Dot","Line","Square","Cross"], 0),
    ],
    "quick_math": [
        ("What is 18 + 27?", ["35","45","46","55"], 1),
        ("What is 63 ÷ 9?", ["6","7","8","9"], 1),
        ("What is 12 × 8?", ["86","96","106","116"], 1),
        ("What is 144 ÷ 12?", ["10","11","12","13"], 2),
        ("What is 17 × 3?", ["41","51","61","71"], 1),
        ("What is 256 − 79?", ["167","177","187","197"], 1),
        ("What is 45 + 58?", ["93","103","113","123"], 1),
    ],
    "word_scramble": [
        ("Unscramble: N R A E L", ["LEARN","EARLN","NERAL","LANER"], 0),
        ("Unscramble: C S N I E E C", ["SCIENCE","SCENICE","NESCICE","ICNEECS"], 0),
        ("Unscramble: R B I L Y A R", ["LIBRARY","RYLBIAR","LIBAYRY","BRILARY"], 0),
        ("Unscramble: O M L E E C U L", ["MOLECULE","MOLCUELE","LECULOME","MECOULEL"], 0),
        ("Unscramble: S I Y H P C S", ["PHYSICS","PHYSCIS","SYPHICS","PCYHISS"], 0),
        ("Unscramble: G E N E Y R", ["ENERGY","REGNEY","NEREGY","GENREY"], 0),
    ],
    "number_memory": [
        ("Which sequence is 4, 8, 3, 1?", ["4,8,3,1","4,3,8,1","1,3,8,4","8,4,1,3"], 0),
        ("Which sequence is 7, 2, 9, 5?", ["7,9,2,5","2,7,9,5","7,2,9,5","9,5,2,7"], 2),
        ("Which sequence is 3, 6, 1, 8?", ["6,3,1,8","3,6,1,8","1,6,3,8","8,1,6,3"], 1),
        ("Which sequence is 5, 0, 4, 2?", ["0,5,4,2","4,5,0,2","5,0,4,2","2,4,0,5"], 2),
        ("Which sequence is 9, 1, 7, 3?", ["1,9,7,3","9,1,7,3","7,9,1,3","3,7,1,9"], 1),
    ],
    "odd_one_out": [
        ("Which is NOT a planet?", ["Mars","Venus","Jupiter","Moon"], 3),
        ("Which is NOT a prime number?", ["2","3","4","7"], 2),
        ("Which is NOT a mammal?", ["Dog","Whale","Salmon","Bat"], 2),
        ("Which does NOT conduct electricity?", ["Copper","Iron","Gold","Rubber"], 3),
        ("Which is NOT a renewable energy source?", ["Solar","Wind","Coal","Hydro"], 2),
        ("Which is NOT a vowel?", ["A","E","B","I"], 2),
        ("Which is NOT a continent?", ["Asia","Europe","Greenland","Africa"], 2),
    ],
    "tower_of_hanoi": [
        ("A legal Hanoi move always places:", ["A smaller disk on a larger","A larger disk on a smaller","Two disks at once","Disk on the floor"], 0),
        ("Minimum moves for 3 disks:", ["5","6","7","8"], 2),
        ("Minimum moves for 4 disks:", ["13","14","15","16"], 2),
        ("Which peg should disk go to first (3 disks, target peg C)?", ["A","B","C","Any"], 1),
        ("Minimum moves for 2 disks:", ["2","3","4","5"], 1),
    ],
    "color_confusion": [
        ("The word RED is written in blue ink. What color is the ink?", ["Red","Blue","Green","Purple"], 1),
        ("The word GREEN is written in red ink. Name the ink color:", ["Green","Yellow","Red","Orange"], 2),
        ("The word BLUE is written in green ink. Name the ink color:", ["Blue","Green","Purple","Pink"], 1),
        ("The word YELLOW is written in purple ink. Name the ink color:", ["Yellow","Orange","Purple","Red"], 2),
        ("The word ORANGE is written in yellow ink. Name the ink color:", ["Orange","Yellow","Red","Blue"], 1),
    ],
    "light_connect": [
        ("Two pipe ends connect when they are:", ["Aligned and facing each other","Rotated 180° apart","Perpendicular","Parallel"], 0),
        ("To route power left then down you need a:", ["Corner piece","Straight piece","T-junction","Cross"], 0),
        ("A T-junction connects how many paths?", ["1","2","3","4"], 2),
        ("A cross piece connects how many paths?", ["2","3","4","5"], 2),
        ("To complete a circuit you must:", ["Connect source to sink with no gaps","Cross the wires","Leave one gap","Use exactly 5 pieces"], 0),
    ],
    "crossword": [
        ("A place where you borrow books:", ["Library","Laboratory","Studio","Gallery"], 0),
        ("The powerhouse of the cell:", ["Nucleus","Ribosome","Mitochondria","Vacuole"], 2),
        ("Closest star to Earth:", ["Proxima Centauri","Sirius","Betelgeuse","Sun"], 3),
        ("H₂O is the chemical formula for:", ["Hydrogen","Oxygen","Water","Helium"], 2),
        ("The speed of light is approximately:", ["300 km/s","3,000 km/s","30,000 km/s","300,000 km/s"], 3),
        ("Photosynthesis takes place in the:", ["Nucleus","Chloroplast","Mitochondria","Ribosome"], 1),
        ("Newton's first law is also called the law of:", ["Gravity","Motion","Inertia","Energy"], 2),
    ],
    "sequence_prediction": [
        ("2, 4, 8, 16, ?", ["24","30","32","34"], 2),
        ("1, 1, 2, 3, 5, ?", ["7","8","10","13"], 1),
        ("100, 90, 81, 73, ?", ["65","66","67","68"], 1),
        ("3, 9, 27, 81, ?", ["162","243","324","405"], 1),
        ("0, 1, 4, 9, 16, ?", ["20","22","25","30"], 2),
        ("5, 11, 23, 47, ?", ["94","95","96","97"], 1),
    ],
    "water_sort": [
        ("A tube should only receive:", ["Matching liquid","Any liquid","The darkest liquid","The most liquid"], 0),
        ("To empty a tube, pour into a tube that has:", ["Same color on top","Any empty space","Different color","No liquid"], 0),
        ("Water sort is solved when:", ["Each tube has one color","Tubes are half full","Colors are mixed","All tubes are empty"], 0),
        ("You can pour liquid only when:", ["Top colors match or target is empty","Tubes have the same size","Target is full","Source has 3 liquids"], 0),
    ],
    "dual_n_back": [
        ("In N-back, you respond when the current item matches:", ["N steps earlier","The first item","The last item","Any previous item"], 0),
        ("In dual N-back, you track:", ["Position and sound simultaneously","Only visual position","Only audio tone","Neither"], 0),
        ("N=2 means respond when current matches item from:", ["1 step ago","2 steps ago","3 steps ago","4 steps ago"], 1),
        ("Dual N-back primarily trains:", ["Long-term memory","Working memory","Procedural memory","Semantic memory"], 1),
    ],
    "rapid_quiz": [
        ("Which is the largest ocean?", ["Pacific","Atlantic","Indian","Arctic"], 0),
        ("How many sides does a hexagon have?", ["5","6","7","8"], 1),
        ("What gas do plants absorb during photosynthesis?", ["Oxygen","Nitrogen","Carbon dioxide","Hydrogen"], 2),
        ("What is the chemical symbol for Gold?", ["Go","Gd","Au","Ag"], 2),
        ("Which planet is closest to the Sun?", ["Venus","Mars","Earth","Mercury"], 3),
        ("What is the boiling point of water in Celsius?", ["90°","95°","100°","105°"], 2),
        ("How many bones are in the adult human body?", ["196","206","216","226"], 1),
    ],
}


def _make_mcq_questions(rng: random.Random, game_type: str, difficulty: str) -> tuple[list[dict], list[int]]:
    count = {"easy": 3, "medium": 5, "hard": 7}[difficulty]
    bank = _MCQ_BANKS.get(game_type, [])
    if not bank:
        return [], []
    sample = rng.sample(bank, min(count, len(bank)))
    questions = []
    answers = []
    for i, (q, opts, correct) in enumerate(sample):
        questions.append({
            "id": f"{game_type}-{i+1}",
            "question": q,
            "options": opts,
        })
        answers.append(correct)
    return questions, answers


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@router.get("", dependencies=[Depends(current_user)])
def list_games():
    return {"games": [
        "quick", "scramble", "number", "memory", "focus",
        "sequence", "category", "sorting",
        "sudoku", "word_search", "pattern_recall", "quick_math",
        "maze", "reaction", "word_scramble", "number_memory",
        "odd_one_out", "tower_of_hanoi", "color_confusion",
        "tangram", "light_connect", "crossword", "sequence_prediction",
        "water_sort", "jigsaw", "dual_n_back", "rapid_quiz",
    ]}


@router.post("/sessions", status_code=201)
def create_game_session(
    payload: GameSessionCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    game_session = models.GameSession(user_id=user.id, game_type=payload.game_type)
    rng = secrets.SystemRandom()
    public: dict[str, Any] = {}
    challenge: dict[str, Any] = {}

    gt = payload.game_type
    diff = payload.difficulty

    # ── Original 8 interactive games ─────────────────────────────────────────
    if gt == "quick":
        qs = [
            ("What is 7 + 5?", ["10", "11", "12", "13"], 2),
            ("What is 9 × 3?", ["27", "26", "30", "24"], 0),
            ("Which is a prime number?", ["21", "29", "33", "39"], 1),
            ("What is 20 ÷ 4?", ["4", "5", "6", "8"], 1),
            ("What is 6 − 2?", ["2", "3", "4", "8"], 2),
        ]
        challenge["answers"] = [a for _, _, a in qs]
        public["questions"] = [{"question": q, "options": o} for q, o, _ in qs]

    elif gt == "scramble":
        pool = [
            ("planet", "Worlds orbit stars"),
            ("algebra", "A branch of mathematics"),
            ("memory", "The ability to recall"),
            ("science", "A method of inquiry"),
            ("energy", "Ability to do work"),
            ("gravity", "Force of attraction"),
            ("biology", "Study of living things"),
            ("history", "Record of past events"),
        ]
        selected = rng.sample(pool, 5)
        puzzles, answers = [], []
        for word, hint in selected:
            letters = list(word)
            rng.shuffle(letters)
            while "".join(letters) == word:
                rng.shuffle(letters)
            puzzles.append({"scrambled": "".join(letters), "hint": hint})
            answers.append(word)
        challenge["answers"] = answers
        public["puzzles"] = puzzles

    elif gt == "number":
        problems, answers = [], []
        for _ in range(5):
            l, r = rng.randint(2, 20), rng.randint(2, 20)
            op = rng.choice(["+", "-", "×"])
            ans = l + r if op == "+" else l - r if op == "-" else l * r
            problems.append({"question": f"{l} {op} {r}"})
            answers.append(ans)
        challenge["answers"] = answers
        public["problems"] = problems

    elif gt == "sequence":
        seqs = [
            ([2, 4, 6, 8], 10, "Add 2"),
            ([3, 6, 12, 24], 48, "Double each term"),
            ([1, 4, 9, 16], 25, "Square numbers"),
            ([5, 10, 20, 40], 80, "Double each term"),
            ([1, 3, 6, 10], 15, "Add increasing numbers"),
            ([7, 14, 21, 28], 35, "Multiples of 7"),
        ]
        selected = rng.sample(seqs, 4)
        challenge["answers"] = [a for _, a, _ in selected]
        public["sequences"] = [{"terms": t, "hint": h} for t, _, h in selected]

    elif gt == "category":
        sets = [
            ("Animals", ["lion", "chair", "eagle", "whale", "table"], [0, 2, 3]),
            ("Metals", ["gold", "plastic", "silver", "wood", "iron"], [0, 2, 4]),
            ("Planets", ["Mars", "Moon", "Venus", "Earth", "Cloud"], [0, 2, 3]),
            ("Fruits", ["apple", "stone", "banana", "pencil", "mango"], [0, 2, 4]),
            ("Oceans", ["Pacific", "Sahara", "Atlantic", "Amazon", "Indian"], [0, 2, 4]),
        ]
        name, items, answers = rng.choice(sets)
        challenge["answers"] = [answers]
        public["category"] = {"name": name, "items": items}

    elif gt == "sorting":
        vals = [
            ("Day order", ["dawn", "morning", "noon", "night"], ["dawn", "morning", "noon", "night"]),
            ("Smallest first", ["12", "5", "30", "18"], ["5", "12", "18", "30"]),
            ("Seasons", ["Spring", "Summer", "Autumn", "Winter"], ["Spring", "Summer", "Autumn", "Winter"]),
            ("Planets by size (small→large)", ["Mars", "Earth", "Neptune", "Jupiter"], ["Mars", "Earth", "Neptune", "Jupiter"]),
        ]
        title, shuffled, answer = rng.choice(vals)
        rng.shuffle(shuffled)
        challenge["answers"] = [answer]
        public["sorting"] = {"title": title, "items": shuffled}

    elif gt == "memory":
        deck = list("ABCDEFGH") * 2
        rng.shuffle(deck)
        challenge.update({"deck": deck, "matched": [], "flips": [], "moves": 0})
        public.update({"card_count": len(deck), "pair_count": 8})

    elif gt == "focus":
        challenge.update({"elapsed_seconds": 0, "running_since": None})

    elif gt == "reaction":
        qs, answers = _make_mcq_questions(rng, "rapid_quiz", diff)   # reuse general knowledge
        challenge["answers"] = answers
        public.update({"game_subtype": "reaction", "questions": qs})

    # ── Real puzzle games ─────────────────────────────────────────────────────
    elif gt == "sudoku":
        data = _gen_sudoku(rng, diff)
        challenge["solution"] = data["solution"]    # secret
        public["board"] = data["board"]
        public["blanks"] = data["blanks"]
        public["size"] = 9

    elif gt == "word_search":
        data = _gen_word_search(rng, diff)
        challenge["word_cells"] = data["word_cells"]  # secret
        challenge["words"] = data["words"]
        public["grid"] = data["grid"]
        public["words"] = data["words"]
        public["size"] = data["size"]

    elif gt == "maze":
        data = _gen_maze(rng, diff)
        challenge["solution_path"] = data["solution_path"]  # secret
        public["grid"] = data["grid"]
        public["rows"] = data["rows"]
        public["cols"] = data["cols"]
        public["start"] = data["start"]
        public["end"] = data["end"]

    elif gt == "tangram":
        data = _gen_tangram(rng, diff)
        challenge["solution"] = data["solution"]  # secret
        challenge["target_name"] = data["target_name"]
        public["pieces"] = data["pieces"]
        public["target_name"] = data["target_name"]
        public["target_silhouette"] = data["target_silhouette"]
        public["slot_size"] = data["slot_size"]
        public["grid_cols"] = data["grid_cols"]
        public["grid_rows"] = data["grid_rows"]

    elif gt == "jigsaw":
        data = _gen_jigsaw(rng, diff)
        challenge["solution"] = [
            {"id": t["id"], "correct_row": t["correct_row"], "correct_col": t["correct_col"]}
            for t in data["tiles"]
        ]
        public["tiles"] = [
            {"id": t["id"], "emoji": t["emoji"], "current_row": t["current_row"], "current_col": t["current_col"]}
            for t in data["tiles"]
        ]
        public["grid_size"] = data["grid_size"]
        public["image_name"] = data["image_name"]

    # ── MCQ-style games ───────────────────────────────────────────────────────
    elif gt in _MCQ_BANKS:
        qs, answers = _make_mcq_questions(rng, gt, diff)
        challenge["answers"] = answers
        public["questions"] = qs
        public["difficulty"] = diff

    else:
        challenge["answers"] = []

    game_session.result_json = json.dumps({"challenge": challenge})
    db.add(game_session)
    db.commit()
    db.refresh(game_session)

    return {
        "id": game_session.id,
        "session_id": game_session.id,
        "game_type": game_session.game_type,
        "difficulty": diff,
        "started_at": game_session.started_at.isoformat(),
        "status": "started",
        "score_validation": "server_verified",
        **public,
    }


# ── Focus timer routes (unchanged) ────────────────────────────────────────────

@router.post("/sessions/{session_id}/start")
def start_game_session(session_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id, models.GameSession.user_id == user.id))
    if not gs or gs.submitted_at:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if gs.game_type != "focus":
        raise HTTPException(status_code=422, detail="Only focus sessions can be started.")
    stored = json.loads(gs.result_json or "{}")
    challenge = stored.get("challenge", {})
    if not challenge.get("running_since"):
        now = models.utcnow()
        challenge["running_since"] = now.isoformat()
        gs.result_json = json.dumps({"challenge": challenge})
    else:
        now = datetime.fromisoformat(challenge["running_since"])
    db.commit()
    return {"started_at": now.isoformat()}


@router.post("/sessions/{session_id}/pause")
def pause_focus_session(session_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "focus",
    ))
    if not gs or gs.submitted_at:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    stored = json.loads(gs.result_json or "{}")
    challenge = stored.get("challenge", {})
    if not challenge.get("running_since"):
        raise HTTPException(status_code=409, detail="The focus session is not running.")
    now = models.utcnow()
    elapsed = max(0, int((now - datetime.fromisoformat(challenge["running_since"])).total_seconds()))
    challenge["elapsed_seconds"] = int(challenge.get("elapsed_seconds", 0)) + elapsed
    challenge["running_since"] = None
    gs.result_json = json.dumps({"challenge": challenge})
    db.commit()
    return {"elapsed_seconds": challenge["elapsed_seconds"], "paused_at": now.isoformat()}


@router.post("/sessions/{session_id}/reset")
def reset_focus_session(session_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "focus",
    ))
    if not gs or gs.submitted_at:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    gs.result_json = json.dumps({"challenge": {"elapsed_seconds": 0, "running_since": None}})
    db.commit()
    return {"elapsed_seconds": 0, "reset": True}


# ── Memory flip route (unchanged) ────────────────────────────────────────────

@router.post("/sessions/{session_id}/flip")
def flip_game_card(session_id: str, payload: dict, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "memory",
    ))
    if not gs:
        raise HTTPException(status_code=404, detail="Memory game session not found.")
    if gs.submitted_at:
        raise HTTPException(status_code=409, detail="This game session was already completed.")
    stored = json.loads(gs.result_json or "{}")
    challenge = stored.get("challenge", {})
    deck = challenge.get("deck", [])
    card_index = payload.get("card_index")
    if not isinstance(card_index, int) or card_index < 0 or card_index >= len(deck):
        raise HTTPException(status_code=422, detail="Card selection is invalid.")
    if card_index in challenge["matched"] or card_index in challenge["flips"]:
        raise HTTPException(status_code=409, detail="This card is not available.")
    challenge["flips"].append(card_index)
    response: dict[str, Any] = {"complete": False, "value": deck[card_index]}
    if len(challenge["flips"]) == 2:
        first, second = challenge["flips"]
        challenge["moves"] += 1
        matched = deck[first] == deck[second]
        response.update({
            "match": matched,
            "revealed": [{"index": first, "value": deck[first]}, {"index": second, "value": deck[second]}],
            "moves": challenge["moves"],
        })
        if matched:
            challenge["matched"].extend([first, second])
        challenge["flips"] = []
        if len(challenge["matched"]) == len(deck):
            gs.score = challenge["moves"]
            gs.submitted_at = models.utcnow()
            awarded = award_xp(db, user.id, f"game-completed:{gs.id}", "game_memory", 20)
            result = {"session_id": gs.id, "game_type": "memory",
                      "score": challenge["moves"], "total": len(deck) // 2,
                      "xp_awarded": awarded, "complete": True, "score_validation": "server_verified"}
            gs.result_json = json.dumps({"challenge": challenge, "result": result})
            db.commit()
            response.update({"complete": True, "xp_awarded": awarded})
            return response
    stored["challenge"] = challenge
    gs.result_json = json.dumps(stored)
    db.commit()
    return response


# ── Puzzle submit route (new — for Sudoku, Word Search, Maze, Tangram, Jigsaw) ──

@router.post("/sessions/{session_id}/puzzle-submit")
def submit_puzzle(
    session_id: str,
    payload: dict,
    request: Request,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """
    Validate a complete puzzle submission.

    Expected payload keys per game type:
      sudoku     : { "board": [[int×9]×9] }
      word_search: { "found": ["WORD1", "WORD2", ...] }
      maze       : { "path": [[r,c], ...] }
      tangram    : { "placements": [{"piece_id":N,"x":N,"y":N,"rotation":N},...] }
      jigsaw     : { "placements": [{"id":N,"row":N,"col":N},...] }
    """
    check_rate_limit(request, "puzzle-submit", 30)
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
    ))
    if not gs:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if gs.submitted_at:
        raise HTTPException(status_code=409, detail="This puzzle was already submitted.")

    stored = json.loads(gs.result_json or "{}")
    challenge = stored.get("challenge", {})
    gt = gs.game_type
    score = 0
    total = 1
    detail = ""

    if gt == "sudoku":
        solution = challenge.get("solution", [])
        submitted = payload.get("board", [])
        correct = 0
        total_cells = 0
        for r in range(9):
            for c in range(9):
                try:
                    if int(submitted[r][c]) == solution[r][c]:
                        correct += 1
                except (IndexError, TypeError, ValueError):
                    pass
                total_cells += 1
        score = correct
        total = total_cells
        detail = f"{correct} of {total_cells} cells correct"

    elif gt == "word_search":
        words = challenge.get("words", [])
        found = [w.upper().strip() for w in payload.get("found", [])]
        score = sum(1 for w in words if w in found)
        total = len(words)
        detail = f"{score} of {total} words found"

    elif gt == "maze":
        solution_path = challenge.get("solution_path", [])
        submitted_path = payload.get("path", [])
        # Check that the submitted path reaches the end cell
        end = solution_path[-1] if solution_path else None
        if end and submitted_path and list(submitted_path[-1]) == end:
            score = 1
        total = 1
        detail = "Maze solved" if score else "Did not reach the exit"

    elif gt == "tangram":
        solution = challenge.get("solution", [])
        submitted = payload.get("placements", [])
        sub_map = {p["piece_id"]: p for p in submitted}
        correct = 0
        for sol_piece in solution:
            pid = sol_piece["piece_id"]
            sub = sub_map.get(pid)
            if sub and sub.get("x") == sol_piece["x"] and sub.get("y") == sol_piece["y"]:
                correct += 1
        score = correct
        total = len(solution)
        detail = f"{correct} of {total} pieces placed correctly"

    elif gt == "jigsaw":
        solution = challenge.get("solution", [])
        submitted = payload.get("placements", [])
        sub_map = {p["id"]: p for p in submitted}
        correct = 0
        for sol in solution:
            sub = sub_map.get(sol["id"])
            if sub and sub.get("row") == sol["correct_row"] and sub.get("col") == sol["correct_col"]:
                correct += 1
        score = correct
        total = len(solution)
        detail = f"{correct} of {total} tiles placed correctly"

    else:
        raise HTTPException(status_code=422, detail="Use the /complete endpoint for this game type.")

    xp_map = {"sudoku": 8, "word_search": 6, "maze": 10, "tangram": 8, "jigsaw": 6}
    max_xp = xp_map.get(gt, 5)
    xp_earned = round(max_xp * score / total) if total else 0
    awarded = award_xp(db, user.id, f"game-completed:{gs.id}", f"game_{gt}", xp_earned) if xp_earned else 0

    gs.score = score
    gs.submitted_at = models.utcnow()
    touch_activity(db, user.id)
    result = {
        "session_id": gs.id,
        "game_type": gt,
        "score": score,
        "total": total,
        "detail": detail,
        "xp_awarded": awarded,
        "score_validation": "server_verified",
    }
    gs.result_json = json.dumps({"challenge": challenge, "result": result})
    db.commit()
    return result


# ── Generic answer-submit route (MCQ + interactive games) ────────────────────

@router.post("/sessions/{session_id}/complete")
def complete_game_session(
    session_id: str,
    payload: dict,
    request: Request,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    check_rate_limit(request, "game-complete", 60)
    gs = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
    ))
    if not gs:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if gs.submitted_at:
        raise HTTPException(status_code=409, detail="This game session was already completed.")

    stored = json.loads(gs.result_json or "{}")
    challenge = stored.get("challenge", {})
    gt = gs.game_type

    if gt == "memory":
        raise HTTPException(status_code=422, detail="Memory sessions complete after every flip.")

    if gt in {"sudoku", "word_search", "maze", "tangram", "jigsaw"}:
        raise HTTPException(status_code=422, detail="Use the /puzzle-submit endpoint for this game.")

    if gt == "focus":
        elapsed_actual = max(0, int(challenge.get("elapsed_seconds", 0)))
        running_since = challenge.get("running_since")
        if running_since:
            elapsed_actual += max(0, int(
                (models.utcnow() - datetime.fromisoformat(running_since)).total_seconds()
            ))
        if elapsed_actual < 25 * 60:
            raise HTTPException(status_code=422, detail="Complete a full 25-minute focus session first.")
        challenge["elapsed_seconds"] = elapsed_actual
        challenge["running_since"] = None
        score, reward = 1, 25
        total = 1

    else:
        answers = payload.get("answers")
        correct_answers = challenge.get("answers", [])
        if not isinstance(answers, list) or len(answers) != len(correct_answers):
            raise HTTPException(status_code=422, detail="Submit one answer for every challenge item.")

        if gt == "scramble":
            normalized = [str(a).strip().lower() for a in answers]
            correct = [str(a).lower() for a in correct_answers]
        elif gt == "sorting":
            normalized = [sorted([str(i).strip().lower() for i in a]) if isinstance(a, list) else [] for a in answers]
            correct = [sorted([str(i).lower() for i in a]) for a in correct_answers]
        elif gt == "category":
            try:
                normalized = [sorted(int(i) for i in a) if isinstance(a, list) else [] for a in answers]
                correct = [sorted(int(i) for i in a) for a in correct_answers]
            except (TypeError, ValueError) as e:
                raise HTTPException(status_code=422, detail="Category answers must contain numeric indexes.") from e
        else:
            try:
                normalized = [int(a) for a in answers]
                correct = correct_answers
            except (TypeError, ValueError) as e:
                raise HTTPException(status_code=422, detail="Answers must be numeric.") from e

        score = sum(a == b for a, b in zip(normalized, correct))
        total = len(correct_answers)
        xp_per = {
            "quick": 5, "scramble": 3, "number": 2, "sequence": 4,
            "category": 5, "sorting": 4,
            "pattern_recall": 5, "quick_math": 5, "reaction": 5,
            "word_scramble": 4, "number_memory": 5, "odd_one_out": 4,
            "tower_of_hanoi": 5, "color_confusion": 4,
            "light_connect": 5, "crossword": 4, "sequence_prediction": 5,
            "water_sort": 5, "dual_n_back": 6, "rapid_quiz": 5,
        }.get(gt, 3)
        reward = score * xp_per

    gs.score = score
    gs.submitted_at = models.utcnow()
    awarded = award_xp(db, user.id, f"game-completed:{gs.id}", f"game_{gt}", reward) if reward else 0
    if gt == "focus" and reward:
        touch_activity(db, user.id, minutes_studied=25)
    else:
        touch_activity(db, user.id)

    result = {
        "session_id": gs.id,
        "game_type": gt,
        "score": score,
        "total": total,
        "xp_awarded": awarded,
        "score_validation": "server_verified",
    }
    gs.result_json = json.dumps({"challenge": challenge, "result": result})
    db.commit()
    return result


@router.get("/sessions")
def list_game_sessions(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    sessions = db.scalars(select(models.GameSession).where(
        models.GameSession.user_id == user.id,
        models.GameSession.submitted_at.is_not(None),
    ).order_by(models.GameSession.submitted_at.desc()).limit(100)).all()
    best: dict[str, int] = {}
    for s in sessions:
        best[s.game_type] = max(best.get(s.game_type, 0), s.score or 0)
    return {
        "sessions": [{
            "id": s.id,
            "game_type": s.game_type,
            "score": s.score,
            "submitted_at": s.submitted_at.isoformat(),
            "score_validation": "server_verified",
        } for s in sessions],
        "best_scores": best,
    }
