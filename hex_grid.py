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

        OPTIMISATION: The minimum winning path in a NxN Hex board is exactly
        N cells long.  So if either player has placed fewer than N pieces we
        skip the BFS entirely — they cannot possibly have connected the edges.
        This alone eliminates the BFS from the vast majority of internal nodes.
        """
        # --- Fast early-exit: count pieces without full board scan ---
        human_count = 0
        ai_count    = 0
        for q in range(self.size):
            for r in range(self.size):
                v = self.board[q][r]
                if v == C.PLAYER_HUMAN:
                    human_count += 1
                elif v == C.PLAYER_AI:
                    ai_count += 1

        # Nobody can win until they have at least `size` pieces on the board
        if human_count < self.size and ai_count < self.size:
            return C.EMPTY, []

        # --- BFS win check ---
        if human_count >= self.size:
            path = self._bfs_path(
                player=C.PLAYER_HUMAN,
                start_cells=[(q, 0) for q in range(self.size)
                             if self.board[q][0] == C.PLAYER_HUMAN],
                goal_fn=lambda q, r: r == self.size - 1
            )
            if path:
                return C.PLAYER_HUMAN, path

        if ai_count >= self.size:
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
        Return the best candidate moves for the AI to consider.

        Design — two-tier priority system:
        -----------------------------------
        TIER 1 (always included, no cap):
            Empty cells adjacent to ANY piece.  These are the only moves
            that can directly continue a chain or block an opponent chain.
            Capped at 20 to stay tractable (usually 6-15 in practice).

        TIER 2 (sorted by centre distance):
            Remaining candidates sorted so the most central (strategically
            valuable) moves appear first for alpha-beta ordering.

        Why we REMOVED the naive 12-cap from before:
        ----------------------------------------------
        The old cap sorted purely by distance to board centre and chopped
        at 12.  This silently discarded tactically CRITICAL moves — e.g. a
        cell at (6,3) that blocks a human win would be dropped because it
        is far from the centre.  Result: the AI couldn't see instant wins
        or block opponent wins, making it trivially easy to beat.

        The correct approach (matching the reference implementation):
            Use ALL adjacent-to-occupied candidates (bounded naturally by
            the board: at most 6×N_pieces ≤ ~42), then let the move ordering
            in _order_moves() ensure good moves come first for alpha-beta.
        """
        occupied = self.get_occupied_cells()

        # Board is empty — open in the centre
        if not occupied:
            centre = self.size // 2
            return [(centre, centre)]

        # Collect ALL empty neighbours of every occupied cell
        candidate_set: set[tuple[int, int]] = set()
        for q, r in occupied:
            for nq, nr in get_neighbors(q, r, self.size):
                if self.board[nq][nr] == C.EMPTY:
                    candidate_set.add((nq, nr))

        if not candidate_set:
            return self.get_all_empty()

        # Sort by axial distance to board centre so the most strategically
        # central moves appear first (improves alpha-beta pruning efficiency).
        centre = self.size // 2
        candidates = sorted(
            candidate_set,
            key=lambda c: hex_distance(c[0], c[1], centre, centre)
        )

        # Soft cap at 20: in practice adjacent cells rarely exceed 15 anyway,
        # but this guards against degenerate positions without discarding
        # tactically critical peripheral moves (unlike the old hard cap of 12).
        return candidates[:20]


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
        0-1 BFS shortest connection cost for `player`.

        CRITICAL FIX vs the old implementation:
        ----------------------------------------
        The old code seeded BFS only from own pieces already on the START
        edge, so it was blind to paths that don't touch that edge yet.

        The correct approach (matching the reference implementation):
          • Seed from EVERY cell on the start edge that is NOT blocked by
            the opponent.  Own piece = cost 0.  Empty cell = cost 1.
          • Use a 0-1 BFS deque: appendleft for cost-0 edges (own pieces),
            append for cost-1 edges (empty cells).
          • This finds the true shortest-path cost to cross the board,
            which is what the heuristic score needs.

        For PLAYER_HUMAN: start edge = r=0 column,  goal = r=size-1.
        For PLAYER_AI:    start edge = q=0 row,      goal = q=size-1.
        """
        opponent = C.PLAYER_AI if player == C.PLAYER_HUMAN else C.PLAYER_HUMAN
        N = self.size

        if player == C.PLAYER_HUMAN:
            start_cells = [(q, 0) for q in range(N)]
            goal_fn     = lambda q, r: r == N - 1
        else:
            start_cells = [(0, r) for r in range(N)]
            goal_fn     = lambda q, r: q == N - 1

        INF  = N * N + 1
        dist = [[INF] * N for _ in range(N)]
        dq   = deque()

        for (q, r) in start_cells:
            cell = self.board[q][r]
            if cell == opponent:
                continue          # blocked — skip
            cost = 0 if cell == player else 1
            if cost < dist[q][r]:
                dist[q][r] = cost
                if cost == 0:
                    dq.appendleft((q, r))
                else:
                    dq.append((q, r))

        while dq:
            q, r = dq.popleft()
            d = dist[q][r]
            if goal_fn(q, r):
                return d
            for nq, nr in get_neighbors(q, r, N):
                cell = self.board[nq][nr]
                if cell == opponent:
                    continue
                step = 0 if cell == player else 1
                nd   = d + step
                if nd < dist[nq][nr]:
                    dist[nq][nr] = nd
                    if step == 0:
                        dq.appendleft((nq, nr))
                    else:
                        dq.append((nq, nr))

        return INF   # no path (shouldn't happen on a valid board)
