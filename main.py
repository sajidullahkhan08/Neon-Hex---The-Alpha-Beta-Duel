# =============================================================================
# main.py
# Neon Hex: The Alpha-Beta Duel — Main Game Loop
#
# Architecture:
#   • State machine: HUMAN_TURN → AI_THINKING → AI_ANIMATING → HUMAN_TURN
#   • AI runs synchronously in AI_THINKING (instant due to move ordering).
#   • Search trace is replayed frame-by-frame in AI_ANIMATING using
#     pygame.time.get_ticks() — no sleep(), no threading needed.
#   • All rendering is delegated to renderer.py.
# =============================================================================

import sys
import math
import threading
import pygame
import pygame.gfxdraw

import constants as C
import renderer as R
from hex_grid import HexGrid, pixel_to_axial
from ai_engine import AIEngine


# ---------------------------------------------------------------------------
# GameState — central data object passed around the game loop
# ---------------------------------------------------------------------------

class GameState:
    """Holds all mutable game data for a single match."""

    def __init__(self, depth: int = C.AI_DEPTH_DEFAULT):
        self.grid           = HexGrid(C.BOARD_SIZE)
        self.state          = C.STATE_HUMAN_TURN
        self.current_player = C.PLAYER_HUMAN
        self.winner         = C.EMPTY
        self.win_path: list = []
        self.hover_cell     = None

        # AI output
        self.ai_best_move   = None
        self.search_trace: list[dict] = []
        self.ai_stats: dict | None    = None
        self.depth          = depth

        # Threading — AI search runs in a background daemon thread
        self._ai_thread: threading.Thread | None = None
        self._ai_result = None   # set by worker thread when search completes

        # Animation playback
        self.anim_start_tick  = 0     # pygame.time.get_ticks() snapshot
        self.anim_revealed    = 0     # how many trace nodes are currently visible
        self.win_pulse        = 0.0   # oscillating 0→1 for win-path glow

    def reset(self, depth: int | None = None):
        """Re-initialise for a fresh game."""
        if depth is not None:
            self.depth = depth
        self.__init__(self.depth)


# ---------------------------------------------------------------------------
# Win check helper
# ---------------------------------------------------------------------------

def check_and_handle_win(gs: GameState, player: int) -> bool:
    """
    Run win detection for `player`. If they have won, update gs accordingly.
    Returns True if the game is now over.
    """
    winner, path = gs.grid.check_winner()
    if winner != C.EMPTY:
        gs.winner   = winner
        gs.win_path = path
        gs.state    = C.STATE_GAME_OVER
        return True
    return False


# ---------------------------------------------------------------------------
# AI move trigger
# ---------------------------------------------------------------------------

def trigger_ai(gs: GameState) -> None:
    """
    Launch the Minimax search in a background thread so the game loop
    stays responsive (60 FPS) while the AI computes.

    Flow:
      1. Snapshot the board and depth into the closure.
      2. Start a daemon Thread — it will not block the process from exiting.
      3. The worker sets gs._ai_result when done.
      4. The main game loop detects the result and transitions to AI_ANIMATING.
    """
    gs.state      = C.STATE_AI_THINKING
    gs._ai_result = None

    # Snapshot board NOW (before any future moves can change it)
    board_snapshot = gs.grid.clone()
    depth_snapshot = gs.depth

    def _worker():
        engine = AIEngine(board_snapshot, ai_player=C.PLAYER_AI,
                          depth=depth_snapshot)
        gs._ai_result = engine.find_best_move()   # tuple: (move, trace, stats)

    gs._ai_thread = threading.Thread(target=_worker, daemon=True)
    gs._ai_thread.start()


def check_ai_thread(gs: GameState) -> None:
    """
    Called every frame while in AI_THINKING state.
    When the worker thread finishes, transition to AI_ANIMATING.
    """
    if gs._ai_result is None:
        return   # still computing
    best_move, trace, stats = gs._ai_result
    gs.ai_best_move  = best_move
    gs.search_trace  = trace
    gs.ai_stats      = stats
    gs.anim_start_tick = pygame.time.get_ticks()
    gs.anim_revealed   = 0
    gs.state           = C.STATE_AI_ANIMATING


# ---------------------------------------------------------------------------
# Animation tick — called every frame during AI_ANIMATING
# ---------------------------------------------------------------------------

def tick_animation(gs: GameState) -> None:
    """
    Advance the tree animation based on elapsed time.
    Once all nodes are revealed, execute the AI's best move.
    """
    elapsed    = pygame.time.get_ticks() - gs.anim_start_tick
    revealed   = elapsed // C.TREE_ANIM_INTERVAL
    total      = len(gs.search_trace)
    gs.anim_revealed = min(revealed, total)

    if gs.anim_revealed >= total:
        # --- Playback complete: place AI piece ---
        if gs.ai_best_move is not None:
            q, r = gs.ai_best_move
            if gs.grid.is_empty(q, r):
                gs.grid.place_piece(C.PLAYER_AI, q, r)

        if not check_and_handle_win(gs, C.PLAYER_AI):
            gs.state          = C.STATE_HUMAN_TURN
            gs.current_player = C.PLAYER_HUMAN


# ---------------------------------------------------------------------------
# Event handling
# ---------------------------------------------------------------------------

def handle_events(
    gs: GameState,
    slider: R.DepthSlider,
    reset_btn: R.ResetButton,
) -> bool:
    """
    Process all pending Pygame events.
    Returns False if the application should quit.
    """
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return False

        # --- Slider ---
        if slider.handle_event(event):
            # Depth changed — apply immediately (takes effect next AI turn)
            gs.depth = slider.value

        # --- Reset button ---
        if reset_btn.handle_event(event):
            gs.reset(depth=slider.value)

        # --- Board hover (only care during human turn) ---
        if event.type == pygame.MOUSEMOTION:
            mx, my = event.pos
            if mx < C.LAYOUT.BOARD_W and my < C.LAYOUT.BOARD_H:
                q, r = pixel_to_axial(mx, my)
                if (0 <= q < C.BOARD_SIZE and 0 <= r < C.BOARD_SIZE
                        and gs.grid.is_empty(q, r)):
                    gs.hover_cell = (q, r)
                else:
                    gs.hover_cell = None
            else:
                gs.hover_cell = None

        # --- Window resize: recompute all layout dimensions ---
        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWRESIZED):
            w = getattr(event, 'w', None) or getattr(event, 'x', C.LAYOUT.WIN_W)
            h = getattr(event, 'h', None) or getattr(event, 'y', C.LAYOUT.WIN_H)
            C.LAYOUT.update(w, h)

        if (event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and gs.state == C.STATE_HUMAN_TURN):
            mx, my = event.pos
            if mx < C.LAYOUT.BOARD_W and my < C.LAYOUT.BOARD_H:
                q, r = pixel_to_axial(mx, my)
                if (0 <= q < C.BOARD_SIZE and 0 <= r < C.BOARD_SIZE
                        and gs.grid.is_empty(q, r)):
                    gs.grid.place_piece(C.PLAYER_HUMAN, q, r)
                    gs.hover_cell = None
                    if not check_and_handle_win(gs, C.PLAYER_HUMAN):
                        gs.current_player = C.PLAYER_AI
                        trigger_ai(gs)

    return True


# ---------------------------------------------------------------------------
# Main rendering call
# ---------------------------------------------------------------------------

def render_frame(
    surface: pygame.Surface,
    gs: GameState,
    slider: R.DepthSlider,
    reset_btn: R.ResetButton,
) -> None:
    """Compose the entire frame: background, board, tree panel, bottom UI."""
    surface.fill(C.COLOR_BG)

    # --- Board panel ---
    R.draw_hex_board(
        surface,
        gs.grid,
        gs.hover_cell if gs.state == C.STATE_HUMAN_TURN else None,
        gs.win_path,
        gs.win_pulse,
        gs.current_player,
    )
    R.draw_status_bar(surface, gs.state, gs.winner, gs.current_player)
    R.draw_legend(surface)

    # --- Thinking animation overlay while AI thread is running ---
    if gs.state == C.STATE_AI_THINKING:
        R.draw_thinking_indicator(surface, pygame.time.get_ticks())

    # --- Right panel: tree ---
    R.draw_tree_panel(surface, gs.search_trace, gs.anim_revealed)

    # --- Bottom panel ---
    R.draw_bottom_panel(surface)
    slider.draw(surface)
    reset_btn.draw(surface)
    R.draw_stats_overlay(
        surface,
        gs.ai_stats,
        gs.state,
        gs.anim_revealed,
        len(gs.search_trace),
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    pygame.init()
    pygame.display.set_caption("Neon Hex — The Alpha-Beta Duel")

    # Try to set a window icon (optional; silently skip if asset missing)
    try:
        icon = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.gfxdraw.filled_circle(icon, 16, 16, 14, (*C.COLOR_AI, 200))
        pygame.gfxdraw.filled_circle(icon, 16, 16, 8,  (*C.COLOR_HUMAN, 220))
        pygame.display.set_icon(icon)
    except Exception:
        pass

    screen = pygame.display.set_mode(
        (C.WINDOW_WIDTH, C.WINDOW_HEIGHT),
        pygame.RESIZABLE          # allow free resize and fullscreen (F11 / maximize)
    )
    clock  = pygame.time.Clock()

    # Initialise fonts and UI widgets
    R.init_fonts()
    slider    = R.DepthSlider()
    reset_btn = R.ResetButton()

    # Create initial game state
    gs = GameState(depth=slider.value)

    running = True
    while running:
        dt = clock.tick(C.FPS)   # ms since last frame; caps to FPS

        # --- Win-path pulse oscillator ---
        gs.win_pulse = (pygame.time.get_ticks() % 2000) / 2000.0

        # --- Thread result check (AI_THINKING → AI_ANIMATING) ---
        if gs.state == C.STATE_AI_THINKING:
            check_ai_thread(gs)

        # --- Animation tick ---
        if gs.state == C.STATE_AI_ANIMATING:
            tick_animation(gs)

        # --- Events ---
        running = handle_events(gs, slider, reset_btn)

        # --- Sync LAYOUT to actual surface size every frame ---
        # (covers maximize / OS-level resize that may not fire an event)
        sw, sh = screen.get_size()
        if sw != C.LAYOUT.WIN_W or sh != C.LAYOUT.WIN_H:
            C.LAYOUT.update(sw, sh)

        # --- Render ---
        render_frame(screen, gs, slider, reset_btn)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
