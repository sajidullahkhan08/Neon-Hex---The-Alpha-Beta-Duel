# =============================================================================
# hex_grid.py
# Board logic for Neon Hex using Axial Coordinates (q, r).
#
# Hex orientation: Flat-top.
# Axial layout:
#   q increases right, r increases down-right.
#   The 7×7 rhombus board occupies q ∈ [0,6], r ∈ [0,6].
#
# Player goals:
#   PLAYER_HUMAN (Cyan)  — connects r=0 edge (top) to r=6 edge (bottom).
#   PLAYER_AI   (Magenta)— connects q=0 edge (left) to q=6 edge (right).
# =============================================================================

import math
from collections import deque
import constants as C


# ---------------------------------------------------------------------------
# Axial Coordinate Helpers
# ---------------------------------------------------------------------------

# The six axial neighbours of any hex cell in a flat-top grid.
AXIAL_DIRECTIONS = [
    ( 1,  0), (-1,  0),   # east, west
    ( 0,  1), ( 0, -1),   # south-east, north-west
    ( 1, -1), (-1,  1),   # north-east, south-west
]


def axial_to_pixel(q: int, r: int) -> tuple[float, float]:
    """
    Convert axial hex coordinates (q, r) to pixel (x, y) for flat-top hexagons.
    Reads HEX_SIZE and margins from C.LAYOUT so it adapts to window resize.
    """
    size = C.LAYOUT.HEX_SIZE
    x = size * (3 / 2 * q)
    y = size * (math.sqrt(3) / 2 * q + math.sqrt(3) * r)
    x += C.LAYOUT.HEX_MARGIN_X
    y += C.LAYOUT.HEX_MARGIN_Y
    return x, y


def pixel_to_axial(px: float, py: float) -> tuple[int, int]:
    """
    Inverse of axial_to_pixel — snap a pixel position to the nearest hex cell.
    Reads HEX_SIZE and margins from C.LAYOUT so it adapts to window resize.
    """
    size = C.LAYOUT.HEX_SIZE
    px -= C.LAYOUT.HEX_MARGIN_X
    py -= C.LAYOUT.HEX_MARGIN_Y

    q_frac = (2 / 3 * px) / size
    r_frac = (-1 / 3 * px + math.sqrt(3) / 3 * py) / size

    x_frac = q_frac
    z_frac = r_frac
    y_frac = -x_frac - z_frac

    rx = round(x_frac)
    ry = round(y_frac)
    rz = round(z_frac)

    x_diff = abs(rx - x_frac)
    y_diff = abs(ry - y_frac)
    z_diff = abs(rz - z_frac)

    if x_diff > y_diff and x_diff > z_diff:
        rx = -ry - rz
    elif y_diff > z_diff:
        ry = -rx - rz
    else:
        rz = -rx - ry

    return rx, rz


def hex_distance(q1: int, r1: int, q2: int, r2: int) -> int:
    """Axial distance between two hex cells (equals cube-coordinate distance)."""
    return (abs(q1 - q2) + abs(q1 + r1 - q2 - r2) + abs(r1 - r2)) // 2


def get_neighbors(q: int, r: int, board_size: int) -> list[tuple[int, int]]:
    """Return all valid in-bounds neighbours of cell (q, r)."""
    neighbours = []
    for dq, dr in AXIAL_DIRECTIONS:
        nq, nr = q + dq, r + dr
        if 0 <= nq < board_size and 0 <= nr < board_size:
            neighbours.append((nq, nr))
    return neighbours


def flat_top_hex_corners(cx: float, cy: float, size: float) -> list[tuple[float, float]]:
    """
    Return the six vertex positions of a flat-top regular hexagon
    centred at (cx, cy) with the given circumradius.
    Angle 0° points right (east), angles at 0, 60, 120, 180, 240, 300 degrees.
    """
    corners = []
    for i in range(6):
        angle_deg = 60 * i          # flat-top: vertex at 0°, 60°, …
        angle_rad = math.radians(angle_deg)
        corners.append((
            cx + size * math.cos(angle_rad),
            cy + size * math.sin(angle_rad),
        ))
    return corners


# ---------------------------------------------------------------------------
# HexGrid — the board model
# ---------------------------------------------------------------------------

class HexGrid:
    """
    Manages the state of the 7×7 Hex board.

    Internally stores a 2D list `board[q][r]` where each cell is one of:
        EMPTY (0), PLAYER_HUMAN (1), or PLAYER_AI (2).
    """

    def __init__(self, size: int = C.BOARD_SIZE):
        self.size = size
        # board[q][r] — column-major for natural axial (q, r) indexing
        self.board: list[list[int]] = [
            [C.EMPTY] * size for _ in range(size)
        ]
        self.move_history: list[tuple[int, int, int]] = []  # (player, q, r)

    # ------------------------------------------------------------------
    # State queries
    # ------------------------------------------------------------------

    def is_empty(self, q: int, r: int) -> bool:
        return self.board[q][r] == C.EMPTY

    def place_piece(self, player: int, q: int, r: int) -> None:
        """Place a piece on the board; logs the move for undo support."""
        if not self.is_empty(q, r):
            raise ValueError(f"Cell ({q},{r}) is already occupied.")
        self.board[q][r] = player
        self.move_history.append((player, q, r))

    def undo_last_move(self) -> None:
        """Remove the most recently placed piece (used by Minimax)."""
        if self.move_history:
            _, q, r = self.move_history.pop()
            self.board[q][r] = C.EMPTY

    def get_all_empty(self) -> list[tuple[int, int]]:
        """Return every empty cell as a list of (q, r) tuples."""
        return [
            (q, r)
            for q in range(self.size)
            for r in range(self.size)
            if self.board[q][r] == C.EMPTY
        ]

    def get_occupied_cells(self) -> list[tuple[int, int]]:
        """Return all non-empty cells."""
        return [
            (q, r)
            for q in range(self.size)
            for r in range(self.size)
            if self.board[q][r] != C.EMPTY
        ]

    def is_full(self) -> bool:
        return len(self.get_all_empty()) == 0

    # ------------------------------------------------------------------
    # Win Detection — BFS
    # ------------------------------------------------------------------

    def check_winner(self) -> tuple[int, list[tuple[int, int]]]:
        """
        Check whether either player has won.

        Returns:
            (winner, winning_path) where winner is PLAYER_HUMAN, PLAYER_AI,
            or EMPTY (no winner yet). winning_path is the list of (q, r)
            cells forming the winning chain, or [] if no winner.

        Strategy — BFS from the player's starting edge:
            PLAYER_HUMAN: seed BFS from all cells on row r=0 owned by human;
                          win when BFS reaches any cell on r=size-1.
            PLAYER_AI:    seed BFS from all cells on col q=0 owned by AI;
                          win when BFS reaches any cell on q=size-1.
        """
        # Check Human (top r=0 → bottom r=size-1)
        path = self._bfs_path(
            player=C.PLAYER_HUMAN,
            start_cells=[(q, 0) for q in range(self.size)
                         if self.board[q][0] == C.PLAYER_HUMAN],
            goal_fn=lambda q, r: r == self.size - 1
        )
        if path:
            return C.PLAYER_HUMAN, path

        # Check AI (left q=0 → right q=size-1)
        path = self._bfs_path(
            player=C.PLAYER_AI,
            start_cells=[(0, r) for r in range(self.size)
                         if self.board[0][r] == C.PLAYER_AI],
            goal_fn=lambda q, r: q == self.size - 1
        )
        if path:
            return C.PLAYER_AI, path

        return C.EMPTY, []

    def _bfs_path(
        self,
        player: int,
        start_cells: list[tuple[int, int]],
        goal_fn,
    ) -> list[tuple[int, int]]:
        """
        BFS over the hex graph limited to cells owned by `player`.
        Returns the shortest path from any start cell to any goal cell,
        or [] if unreachable.

        `goal_fn(q, r)` returns True when the cell is a winning destination.
        """
        if not start_cells:
            return []

        visited = set()
        # parent dict maps (q,r) → predecessor (q,r) for path reconstruction
        parent: dict[tuple, tuple | None] = {}
        queue = deque()

        for cell in start_cells:
            if cell not in visited:
                visited.add(cell)
                parent[cell] = None  # root nodes have no parent
                queue.append(cell)

                if goal_fn(*cell):
                    # Win immediately at a start cell that is also a goal cell
                    return [cell]

        while queue:
            q, r = queue.popleft()
            for nq, nr in get_neighbors(q, r, self.size):
                if (nq, nr) not in visited and self.board[nq][nr] == player:
                    visited.add((nq, nr))
                    parent[(nq, nr)] = (q, r)
                    if goal_fn(nq, nr):
                        # Reconstruct path back to start
                        return self._reconstruct_path(parent, (nq, nr))
                    queue.append((nq, nr))

        return []  # No path found

    @staticmethod
    def _reconstruct_path(
        parent: dict,
        end: tuple[int, int],
    ) -> list[tuple[int, int]]:
        """Trace parent pointers from `end` back to a root to build the path."""
        path = []
        node = end
        while node is not None:
            path.append(node)
            node = parent[node]
        path.reverse()
        return path

    # ------------------------------------------------------------------
    # Move ordering helper (used by AI engine)
    # ------------------------------------------------------------------

    def get_candidate_moves(self) -> list[tuple[int, int]]:
        """
        Return only the empty cells that are *adjacent* to at least one
        already-placed piece (human or AI).

        This is the core Move Ordering optimisation:
        instead of returning all ≤49 empty cells, we return only the
        6-12 cells that are "active" — dramatically reducing the
        branching factor and making Depth-3/4 search near-instantaneous.

        If the board is completely empty (no pieces placed yet) we return
        only the centre hex, forcing the AI to always open in the centre.
        """
        occupied = self.get_occupied_cells()

        # Board is empty — open in the centre
        if not occupied:
            centre = self.size // 2
            return [(centre, centre)]

        # Collect empty neighbours of every occupied cell
        candidate_set: set[tuple[int, int]] = set()
        for q, r in occupied:
            for nq, nr in get_neighbors(q, r, self.size):
                if self.board[nq][nr] == C.EMPTY:
                    candidate_set.add((nq, nr))

        # Fallback: if somehow no candidates exist, allow all empty cells
        return list(candidate_set) if candidate_set else self.get_all_empty()

    # ------------------------------------------------------------------
    # Deep-copy for the AI (fast manual copy avoids copy.deepcopy overhead)
    # ------------------------------------------------------------------

    def clone(self) -> "HexGrid":
        """Return a lightweight copy of the board for AI simulation."""
        new = HexGrid(self.size)
        for q in range(self.size):
            new.board[q] = self.board[q][:]
        # We intentionally do NOT copy move_history; the AI uses undo instead.
        return new

    # ------------------------------------------------------------------
    # Heuristic support
    # ------------------------------------------------------------------

    def shortest_distance_to_goal(self, player: int) -> int:
        """
        BFS-based shortest distance from any of `player`'s pieces to their
        target edge, traversing EMPTY or own cells only.

        Used by the AI heuristic function.

        For PLAYER_HUMAN: shortest path from r=0 cells to r=size-1.
        For PLAYER_AI:    shortest path from q=0 cells to q=size-1.

        Returns a large number (size*size) if no pieces placed yet.
        """
        # Decide traversal ownership: player's own cells count as dist=0 moves
        if player == C.PLAYER_HUMAN:
            seeds    = [(q, 0) for q in range(self.size)
                        if self.board[q][0] == player]
            goal_fn  = lambda q, r: r == self.size - 1
        else:
            seeds    = [(0, r) for r in range(self.size)
                        if self.board[0][r] == player]
            goal_fn  = lambda q, r: q == self.size - 1

        if not seeds:
            # No pieces on start edge — estimate maximum possible distance
            return self.size * 2

        # BFS; cells owned by the player cost 0 (already bridged), empty cost 1
        dist: dict[tuple[int, int], int] = {}
        queue = deque()
        for cell in seeds:
            dist[cell] = 0
            queue.append(cell)

        while queue:
            q, r = queue.popleft()
            d = dist[(q, r)]
            if goal_fn(q, r):
                return d
            for nq, nr in get_neighbors(q, r, self.size):
                if (nq, nr) not in dist:
                    cell_val = self.board[nq][nr]
                    if cell_val == player or cell_val == C.EMPTY:
                        nd = d + (0 if cell_val == player else 1)
                        dist[(nq, nr)] = nd
                        queue.append((nq, nr))

        return self.size * 2   # Unreachable — very large cost
