# =============================================================================
# ai_engine.py
# Minimax with Alpha-Beta Pruning for Neon Hex.
#
# Key features:
#   • Move Ordering — only adjacent-to-occupied cells are evaluated,
#     reducing the branching factor from ~49 to ~6-12.
#   • Alpha-Beta Pruning — cuts off subtrees that cannot influence outcome.
#   • Search Trace — a flat list of node dicts for tree visualisation.
#   • Stats — nodes_visited, nodes_pruned, time_taken_ms.
#   • Heuristic — distance-based evaluation using BFS shortest paths.
# =============================================================================

import time
import constants as C
from hex_grid import HexGrid


# ---------------------------------------------------------------------------
# Search Trace Node Schema
# ---------------------------------------------------------------------------
# Each node in the search trace is a plain dict:
# {
#   "id"        : int  — unique index (assigned in order of first visit),
#   "parent_id" : int | None — id of the parent node,
#   "move"      : (q, r) | None — the move that led to this state,
#   "score"     : float — evaluated or propagated minimax score,
#   "alpha"     : float — alpha bound at entry,
#   "beta"      : float — beta bound at entry,
#   "was_pruned": bool  — True if the branch was pruned here,
#   "depth"     : int   — depth in the game tree (0 = leaf / terminal),
#   "is_max"    : bool  — True if this is a maximising node,
# }


class AIEngine:
    """
    Encapsulates the Minimax search with Alpha-Beta Pruning.

    Usage:
        engine = AIEngine(board, ai_player=C.PLAYER_AI, depth=3)
        best_move, trace, stats = engine.find_best_move()
    """

    def __init__(self, board: HexGrid, ai_player: int, depth: int):
        """
        Parameters
        ----------
        board     : HexGrid — current game state (will NOT be mutated).
        ai_player : int     — PLAYER_AI or PLAYER_HUMAN (the "maximising" side).
        depth     : int     — maximum search depth (plies).
        """
        self.board      = board.clone()       # work on an independent copy
        self.ai_player  = ai_player
        self.human_player = (
            C.PLAYER_HUMAN if ai_player == C.PLAYER_AI else C.PLAYER_AI
        )
        self.max_depth  = depth

        # Internal counters (reset each call to find_best_move)
        self._nodes_visited = 0
        self._nodes_pruned  = 0
        self._node_id_ctr   = 0        # monotonically increasing node id
        self._trace: list[dict] = []   # flat search trace list

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def find_best_move(self) -> tuple[
        tuple[int, int] | None,
        list[dict],
        dict,
    ]:
        """
        Run Minimax with Alpha-Beta Pruning and return:
            (best_move, search_trace, stats)

        best_move   : (q, r) or None if board is full.
        search_trace: list of node dicts describing the explored tree.
        stats       : {"nodes_visited", "nodes_pruned", "time_taken_ms"}.
        """
        # Reset per-search state
        self._nodes_visited = 0
        self._nodes_pruned  = 0
        self._node_id_ctr   = 0
        self._trace         = []

        t_start = time.perf_counter()

        # Apply move ordering at root level too — critical for quality!
        # The reference implementation does this in _ordered_moves().
        candidates = self._order_moves(
            self.board.get_candidate_moves(), is_maximising=True
        )
        if not candidates:
            stats = self._build_stats(t_start)
            return None, self._trace, stats

        best_move  = None
        best_score = float("-inf")
        alpha      = float("-inf")
        beta       = float("inf")

        # Root node (virtual — represents the current board state)
        root_id = self._new_node_id()
        root_node = self._make_node(
            node_id=root_id,
            parent_id=None,
            move=None,
            score=0.0,
            alpha=alpha,
            beta=beta,
            was_pruned=False,
            depth=self.max_depth,
            is_max=True,
        )
        self._trace.append(root_node)

        for move in candidates:
            q, r = move
            self.board.place_piece(self.ai_player, q, r)

            child_score = self._minimax(
                depth=self.max_depth - 1,
                alpha=alpha,
                beta=beta,
                is_maximising=False,
                parent_id=root_id,
                last_move=move,
            )

            self.board.undo_last_move()

            if child_score > best_score:
                best_score = child_score
                best_move  = move

            alpha = max(alpha, best_score)
            # Note: we do NOT prune at root so every top-level move is scored
            # (we need the best_move, not just a bound).

        # Annotate root with final score
        root_node["score"] = best_score

        stats = self._build_stats(t_start)
        return best_move, self._trace, stats

    # ------------------------------------------------------------------
    # Minimax Recursion
    # ------------------------------------------------------------------

    def _minimax(
        self,
        depth: int,
        alpha: float,
        beta: float,
        is_maximising: bool,
        parent_id: int,
        last_move: tuple[int, int],
    ) -> float:
        """
        Minimax with Alpha-Beta Pruning.

        Parameters
        ----------
        depth         : plies remaining (0 = evaluate leaf).
        alpha         : current alpha bound (maximiser's best so far).
        beta          : current beta bound (minimiser's best so far).
        is_maximising : True → maximising player (AI); False → minimiser (Human).
        parent_id     : id of the parent node in the search trace.
        last_move     : the (q, r) move that produced the current board state.

        Returns
        -------
        float : minimax value of the current board state.
        """
        self._nodes_visited += 1
        node_id = self._new_node_id()

        # --- Terminal & depth checks ---
        winner, _ = self.board.check_winner()
        if winner == self.ai_player:
            score = C.WIN_SCORE + depth   # prefer faster wins
            self._trace.append(self._make_node(
                node_id, parent_id, last_move, score,
                alpha, beta, False, depth, is_maximising))
            return score

        if winner == self.human_player:
            score = C.LOSE_SCORE - depth  # prefer slower losses
            self._trace.append(self._make_node(
                node_id, parent_id, last_move, score,
                alpha, beta, False, depth, is_maximising))
            return score

        if depth == 0:
            score = self._heuristic()
            self._trace.append(self._make_node(
                node_id, parent_id, last_move, score,
                alpha, beta, False, depth, is_maximising))
            return score

        # --- Expand children with move ordering ---
        # Sort candidates so alpha-beta sees the best moves first.
        # Better pruning = fewer nodes visited = faster search.
        candidates = self._order_moves(
            self.board.get_candidate_moves(), is_maximising
        )

        if is_maximising:
            value = float("-inf")
            for move in candidates:
                q, r = move
                self.board.place_piece(self.ai_player, q, r)
                child_val = self._minimax(
                    depth - 1, alpha, beta, False, node_id, move
                )
                self.board.undo_last_move()
                value = max(value, child_val)
                alpha = max(alpha, value)
                if alpha >= beta:
                    # Alpha-Beta cut-off (pruning)
                    self._nodes_pruned += 1
                    pruned_node = self._make_node(
                        node_id, parent_id, last_move, value,
                        alpha, beta, True, depth, is_maximising)
                    self._trace.append(pruned_node)
                    return value
            self._trace.append(self._make_node(
                node_id, parent_id, last_move, value,
                alpha, beta, False, depth, is_maximising))
            return value

        else:  # minimising
            value = float("inf")
            for move in candidates:
                q, r = move
                self.board.place_piece(self.human_player, q, r)
                child_val = self._minimax(
                    depth - 1, alpha, beta, True, node_id, move
                )
                self.board.undo_last_move()
                value = min(value, child_val)
                beta = min(beta, value)
                if beta <= alpha:
                    # Beta cut-off
                    self._nodes_pruned += 1
                    pruned_node = self._make_node(
                        node_id, parent_id, last_move, value,
                        alpha, beta, True, depth, is_maximising)
                    self._trace.append(pruned_node)
                    return value
            self._trace.append(self._make_node(
                node_id, parent_id, last_move, value,
                alpha, beta, False, depth, is_maximising))
            return value

    # ------------------------------------------------------------------
    # Move Ordering
    # ------------------------------------------------------------------

    def _order_moves(
        self,
        candidates: list[tuple[int, int]],
        is_maximising: bool,
    ) -> list[tuple[int, int]]:
        """
        Sort candidate moves so that the most promising ones come first.

        Why this matters
        ----------------
        Alpha-Beta pruning is most effective when it sees the BEST move
        first.  If we find a great move early, we set a tight alpha/beta
        bound and prune many sibling branches without evaluating them.

        Strategy (O(k) per candidate, no BFS needed)
        -----------------------------------------------
        For each player we use a cheap positional heuristic:
          • AI  (connects q=0 → q=6, maximising): prefer cells that are
            central on the q-axis, i.e. far from both q-edges.
            score = (N-1) - |q - (N-1)/2| * 2  (higher = more central)
          • Human (connects r=0 → r=6, minimising): same idea on r-axis.

        We sort descending so the highest-scoring move comes first
        (whether maximising or minimising we want the sharpest moves first).
        """
        N = self.board.size
        mid = (N - 1) / 2.0

        if is_maximising:
            # AI wants the best score → most central q first
            key_fn = lambda c: -(abs(c[0] - mid) + abs(c[1] - mid))
        else:
            # Human wants worst score for AI → most central r first
            key_fn = lambda c: -(abs(c[1] - mid) + abs(c[0] - mid))

        return sorted(candidates, key=key_fn, reverse=True)

    # ------------------------------------------------------------------
    # Heuristic Evaluation
    # ------------------------------------------------------------------

    def _heuristic(self) -> float:
        """
        Distance-based heuristic.

        Score = (Human's distance to goal) − (AI's distance to goal)

        A large positive score is good for the AI (human is far from winning,
        AI is close). Uses BFS shortest-distance from hex_grid.

        This is fast and accurate enough for Depth 3-4 search.
        """
        ai_dist    = self.board.shortest_distance_to_goal(self.ai_player)
        human_dist = self.board.shortest_distance_to_goal(self.human_player)
        # Positive → AI is closer to winning → good for AI (maximiser)
        return float(human_dist - ai_dist)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _new_node_id(self) -> int:
        nid = self._node_id_ctr
        self._node_id_ctr += 1
        return nid

    @staticmethod
    def _make_node(
        node_id: int,
        parent_id: int | None,
        move: tuple[int, int] | None,
        score: float,
        alpha: float,
        beta: float,
        was_pruned: bool,
        depth: int,
        is_max: bool,
    ) -> dict:
        """Construct a search-trace node dictionary."""
        return {
            "id"        : node_id,
            "parent_id" : parent_id,
            "move"      : move,
            "score"     : score,
            "alpha"     : round(alpha, 1) if abs(alpha) < 1e8 else alpha,
            "beta"      : round(beta,  1) if abs(beta)  < 1e8 else beta,
            "was_pruned": was_pruned,
            "depth"     : depth,
            "is_max"    : is_max,
        }

    def _build_stats(self, t_start: float) -> dict:
        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        return {
            "nodes_visited" : self._nodes_visited,
            "nodes_pruned"  : self._nodes_pruned,
            "time_taken_ms" : round(elapsed_ms, 2),
            "depth"         : self.max_depth,
        }
