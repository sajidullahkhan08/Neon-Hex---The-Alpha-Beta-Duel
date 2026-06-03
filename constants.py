# =============================================================================
# constants.py
# Centralized configuration for Neon Hex: The Alpha-Beta Duel
# All colors, dimensions, timing, and game-state constants live here.
# =============================================================================

import math
import pygame

# ---------------------------------------------------------------------------
# Default window size (used only for initial creation)
# ---------------------------------------------------------------------------
WINDOW_WIDTH  = 1400
WINDOW_HEIGHT = 860
FPS           = 60

# ---------------------------------------------------------------------------
# Board size
# ---------------------------------------------------------------------------
BOARD_SIZE = 7   # 7×7 rhombus grid


# ---------------------------------------------------------------------------
# Dynamic Layout — recomputed whenever the window is resized
# ---------------------------------------------------------------------------

class Layout:
    """
    Computes every pixel-level dimension from the current window size.
    Call  Layout.update(w, h)  whenever the window is resized.
    All other modules read dimensions from the global  LAYOUT  singleton.
    """

    def __init__(self, win_w: int = WINDOW_WIDTH, win_h: int = WINDOW_HEIGHT):
        self.update(win_w, win_h)

    def update(self, win_w: int, win_h: int) -> None:
        """Recompute all layout values for the given window dimensions."""
        self.WIN_W = win_w
        self.WIN_H = win_h

        # --- Panel split ---
        self.BOTTOM_H  = max(95, int(win_h * 0.12))   # bottom stats bar
        self.BOARD_W   = int(win_w * 0.52)             # left board panel
        self.BOARD_H   = win_h - self.BOTTOM_H         # usable board height
        self.RIGHT_X   = self.BOARD_W                  # right panel starts here
        self.RIGHT_W   = win_w - self.BOARD_W          # tree panel width
        self.BOTTOM_Y  = self.BOARD_H                  # y-coord of bottom panel

        # --- Hex geometry ---
        N   = BOARD_SIZE
        pad = 36          # pixels of breathing room around the grid

        avail_w = self.BOARD_W - 2 * pad
        avail_h = self.BOARD_H - 2 * pad

        # For flat-top axial layout:
        #   Grid pixel width  = (1.5*(N-1) + 2) * size  = 11*size  (N=7)
        #   Grid pixel height = 10 * sqrt(3) * size              (N=7)
        size_by_w = avail_w / (1.5 * (N - 1) + 2)        # = avail_w / 11
        size_by_h = avail_h / (10 * math.sqrt(3))         # ≈ avail_h / 17.32
        self.HEX_SIZE = max(18.0, min(size_by_w, size_by_h))

        s = self.HEX_SIZE
        # Center the grid within the board panel:
        #   x(0,0) = MARGIN_X,  x(6,0) = MARGIN_X + 9*s
        #   We want the midpoint = BOARD_W / 2:
        self.HEX_MARGIN_X = self.BOARD_W / 2.0 - s * 1.5 * (N - 1) / 2.0
        #   y(0,0) = MARGIN_Y,  y(6,6) = MARGIN_Y + 9*sqrt(3)*s
        self.HEX_MARGIN_Y = self.BOARD_H / 2.0 - s * math.sqrt(3) * 1.5 * (N - 1) / 2.0

        # --- Bottom panel widget positions (updated proportionally) ---
        slider_left   = int(win_w * 0.03)
        self.SLIDER_TRACK_RECT = pygame.Rect(
            slider_left, self.BOTTOM_Y + int(self.BOTTOM_H * 0.38),
            int(win_w * 0.14), 6
        )
        btn_left = slider_left + int(win_w * 0.16)
        self.RESET_BTN_RECT = pygame.Rect(
            btn_left, self.BOTTOM_Y + int(self.BOTTOM_H * 0.22),
            int(win_w * 0.07), int(self.BOTTOM_H * 0.52)
        )
        stats_left = btn_left + int(win_w * 0.08)
        self.STATS_BOX_RECT = pygame.Rect(
            stats_left, self.BOTTOM_Y + int(self.BOTTOM_H * 0.1),
            win_w - stats_left - 8, int(self.BOTTOM_H * 0.85)
        )


# Global singleton — import and call LAYOUT.update(w, h) on resize
LAYOUT = Layout(WINDOW_WIDTH, WINDOW_HEIGHT)

# ---------------------------------------------------------------------------
# Game States
# ---------------------------------------------------------------------------
STATE_MENU        = "MENU"
STATE_HUMAN_TURN  = "HUMAN_TURN"
STATE_AI_THINKING = "AI_THINKING"
STATE_AI_ANIMATING= "AI_ANIMATING"
STATE_GAME_OVER   = "GAME_OVER"

# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------
PLAYER_HUMAN = 1   # Cyan  — connects Top-to-Bottom
PLAYER_AI    = 2   # Magenta — connects Left-to-Right
EMPTY        = 0

# ---------------------------------------------------------------------------
# Cyberpunk / Neon Color Palette
# ---------------------------------------------------------------------------
# Backgrounds
COLOR_BG            = (10,  10,  15)    # #0a0a0f  — deep void
COLOR_PANEL_BG      = (14,  14,  22)    # slightly lighter panel bg
COLOR_GRID_LINE     = (30,  30,  50)    # dim hex outline
COLOR_PANEL_BORDER  = (40,  40,  70)    # border between panels

# Player colors
COLOR_HUMAN         = (0,   255, 255)   # #00ffff  Cyan
COLOR_AI            = (255, 0,   255)   # #ff00ff  Magenta
COLOR_EMPTY_HEX     = (28,  28,  52)    # dark fill for empty hexes (brighter for visibility)
COLOR_HOVER         = (0,   200, 200)   # dimmer cyan for ghost

# Accent / UI
COLOR_WHITE         = (255, 255, 255)
COLOR_OFF_WHITE     = (200, 210, 230)
COLOR_PRUNED        = (255, 51,  51)    # #ff3333  red for pruned nodes
COLOR_NEUTRAL_NODE  = (80,  80,  120)   # unvisited tree node
COLOR_VISITED_NODE  = (120, 120, 180)   # visited node (non-pruned)
COLOR_BEST_EDGE     = (255, 215, 0)     # gold — best-move edge
COLOR_SLIDER_TRACK  = (50,  50,  80)
COLOR_SLIDER_THUMB  = (0,   220, 220)
COLOR_BUTTON_BG     = (30,  30,  60)
COLOR_BUTTON_HOVER  = (50,  50,  100)
COLOR_BUTTON_BORDER = (0,   200, 200)
COLOR_WIN_PATH      = (255, 255, 0)     # yellow pulsing win path
COLOR_STATS_BG      = (18,  18,  32)

# Glow layers (alpha values for bloom circles)
GLOW_ALPHAS  = [30, 80, 200]     # outermost → innermost
GLOW_RADII   = [3.0, 1.8, 1.0]  # multipliers relative to base radius

# ---------------------------------------------------------------------------
# Tree Visualizer
# ---------------------------------------------------------------------------
TREE_NODE_RADIUS    = 9
TREE_LEVEL_HEIGHT   = 60     # vertical distance between depth levels
TREE_ANIM_INTERVAL  = 50     # ms between revealing successive nodes
MAX_TREE_NODES_DRAW = 300    # cap rendering at this many nodes for perf

# ---------------------------------------------------------------------------
# AI Depths
# ---------------------------------------------------------------------------
AI_DEPTH_MIN = 1
AI_DEPTH_MAX = 4
AI_DEPTH_DEFAULT = 3

# Scores for terminal states
WIN_SCORE  =  100_000
LOSE_SCORE = -100_000

# ---------------------------------------------------------------------------
# Font sizes (loaded lazily in renderer.py after pygame.init())
# ---------------------------------------------------------------------------
FONT_SIZE_LARGE  = 28
FONT_SIZE_MEDIUM = 20
FONT_SIZE_SMALL  = 15
FONT_SIZE_TINY   = 12
