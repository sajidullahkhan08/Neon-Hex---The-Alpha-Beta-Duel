# =============================================================================
# renderer.py
# All Pygame drawing functions for Neon Hex: The Alpha-Beta Duel.
# Handles: hex board, neon glow, win-path animation, tree visualiser, UI.
# =============================================================================

import math
import pygame
import pygame.gfxdraw
import constants as C
from hex_grid import HexGrid, axial_to_pixel, flat_top_hex_corners


# ---------------------------------------------------------------------------
# Font cache — populated once after pygame.init()
# ---------------------------------------------------------------------------
_fonts: dict[str, pygame.font.Font] = {}

def init_fonts():
    """Call once after pygame.init() to load all fonts into the cache."""
    global _fonts
    _fonts = {
        "large" : pygame.font.SysFont("consolas", C.FONT_SIZE_LARGE,  bold=True),
        "medium": pygame.font.SysFont("consolas", C.FONT_SIZE_MEDIUM, bold=False),
        "small" : pygame.font.SysFont("consolas", C.FONT_SIZE_SMALL,  bold=False),
        "tiny"  : pygame.font.SysFont("consolas", C.FONT_SIZE_TINY,   bold=False),
        "title" : pygame.font.SysFont("consolas", 36, bold=True),
    }


def font(key: str) -> pygame.font.Font:
    return _fonts[key]


# ---------------------------------------------------------------------------
# Neon Glow Helper
# ---------------------------------------------------------------------------

def draw_glowing_circle(
    surface: pygame.Surface,
    color: tuple,
    center: tuple[float, float],
    radius: float,
) -> None:
    """
    Simulate a bloom/glow effect by drawing three concentric circles
    with decreasing radius and decreasing alpha on a temporary surface.

    The outermost circle is faint and wide (glow halo),
    the innermost is fully opaque and tight (the core).
    """
    cx, cy = int(center[0]), int(center[1])
    for alpha_val, r_mult in zip(C.GLOW_ALPHAS, C.GLOW_RADII):
        glow_r = int(radius * r_mult)
        if glow_r <= 0:
            continue
        size = glow_r * 2 + 2
        tmp = pygame.Surface((size, size), pygame.SRCALPHA)
        tmp.fill((0, 0, 0, 0))
        glow_color = (*color[:3], alpha_val)
        pygame.gfxdraw.filled_circle(tmp, glow_r + 1, glow_r + 1, glow_r, glow_color)
        surface.blit(tmp, (cx - glow_r - 1, cy - glow_r - 1))


def draw_glowing_polygon(
    surface: pygame.Surface,
    color: tuple,
    points: list[tuple],
    alpha: int = 60,
) -> None:
    """Draw a filled, semi-transparent polygon (used for hex fills with glow)."""
    if len(points) < 3:
        return
    tmp = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    tmp.fill((0, 0, 0, 0))
    int_points = [(int(x), int(y)) for x, y in points]
    pygame.gfxdraw.filled_polygon(tmp, int_points, (*color[:3], alpha))
    surface.blit(tmp, (0, 0))


def draw_text(
    surface: pygame.Surface,
    text: str,
    font_key: str,
    color: tuple,
    pos: tuple[int, int],
    center: bool = False,
) -> pygame.Rect:
    """Render antialiased text and blit it. Returns the blit rect."""
    rendered = font(font_key).render(text, True, color)
    rect = rendered.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(rendered, rect)
    return rect


# ---------------------------------------------------------------------------
# Hex Board Renderer
# ---------------------------------------------------------------------------

def draw_hex_board(
    surface: pygame.Surface,
    grid: HexGrid,
    hover_cell: tuple[int, int] | None,
    win_path: list[tuple[int, int]],
    win_pulse: float,        # 0.0–1.0 oscillating value for pulsing effect
    current_player: int,
) -> None:
    """
    Draw the full 7×7 hexagonal grid with:
      • Dark fill for empty cells
      • Cyan/Magenta filled + glowing circles for occupied cells
      • Ghost piece on hover (human's turn only)
      • Glowing win-path line when the game is over
    """
    size = grid.size

    # -- Draw edge goal indicators (faint strips) --
    _draw_goal_edges(surface, size)

    # -- Draw each hex cell --
    win_path_set = set(map(tuple, win_path))
    for q in range(size):
        for r in range(size):
            cx, cy = axial_to_pixel(q, r)
            corners = flat_top_hex_corners(cx, cy, C.LAYOUT.HEX_SIZE - 2)

            cell_val = grid.board[q][r]
            is_hover = hover_cell == (q, r) and cell_val == C.EMPTY
            in_win   = (q, r) in win_path_set

            # --- Hex fill ---
            if cell_val == C.EMPTY:
                fill_color = C.COLOR_HOVER if is_hover else C.COLOR_EMPTY_HEX
                fill_alpha = 160 if is_hover else 255
                _draw_filled_hex(surface, corners, fill_color, fill_alpha)
            elif cell_val == C.PLAYER_HUMAN:
                _draw_filled_hex(surface, corners, (0, 40, 40), 255)
            else:
                _draw_filled_hex(surface, corners, (40, 0, 40), 255)

            # --- Hex border ---
            border_color = C.COLOR_GRID_LINE
            if in_win:
                pulse_alpha = int(180 + 75 * math.sin(win_pulse * math.pi * 2))
                border_color = (*C.COLOR_WIN_PATH, pulse_alpha)[:3]
                border_w = 4
            elif is_hover:
                border_color = C.COLOR_HUMAN
                border_w = 2
            else:
                border_w = 2   # always 2px so empty hex borders are visible

            int_pts = [(int(x), int(y)) for x, y in corners]
            pygame.draw.polygon(surface, border_color, int_pts, border_w)

            # --- Piece circle with glow ---
            if cell_val == C.PLAYER_HUMAN:
                draw_glowing_circle(surface, C.COLOR_HUMAN, (cx, cy), C.LAYOUT.HEX_SIZE * 0.42)
            elif cell_val == C.PLAYER_AI:
                draw_glowing_circle(surface, C.COLOR_AI, (cx, cy), C.LAYOUT.HEX_SIZE * 0.42)
            elif is_hover and current_player == C.PLAYER_HUMAN:
                hs = int(C.LAYOUT.HEX_SIZE)
                ghost = pygame.Surface((hs * 2, hs * 2), pygame.SRCALPHA)
                gr = int(C.LAYOUT.HEX_SIZE * 0.42)
                pygame.gfxdraw.filled_circle(
                    ghost, hs, hs, gr, (*C.COLOR_HUMAN, 80)
                )
                surface.blit(ghost, (int(cx) - hs, int(cy) - hs))

    # --- Pulsing win-path line ---
    if len(win_path) >= 2:
        _draw_win_path(surface, win_path, win_pulse)


def _draw_filled_hex(surface, corners, color, alpha):
    tmp = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    tmp.fill((0, 0, 0, 0))
    int_pts = [(int(x), int(y)) for x, y in corners]
    pygame.gfxdraw.filled_polygon(tmp, int_pts, (*color[:3], alpha))
    surface.blit(tmp, (0, 0))


def _draw_goal_edges(surface: pygame.Surface, size: int) -> None:
    """Faint colored strips along the goal edges for each player."""
    strip_alpha = 45
    s = C.LAYOUT.HEX_SIZE
    for r_edge in (0, size - 1):
        for q in range(size):
            cx, cy = axial_to_pixel(q, r_edge)
            corners = flat_top_hex_corners(cx, cy, s - 2)
            _draw_filled_hex(surface, corners, C.COLOR_HUMAN, strip_alpha)
    for q_edge in (0, size - 1):
        for r in range(size):
            cx, cy = axial_to_pixel(q_edge, r)
            corners = flat_top_hex_corners(cx, cy, s - 2)
            _draw_filled_hex(surface, corners, C.COLOR_AI, strip_alpha)


def _draw_win_path(
    surface: pygame.Surface,
    win_path: list[tuple[int, int]],
    pulse: float,
) -> None:
    """Draw a thick, glowing polyline along the winning cells."""
    pts = [axial_to_pixel(q, r) for q, r in win_path]
    pulse_val = 0.5 + 0.5 * math.sin(pulse * math.pi * 2)
    width = int(4 + 4 * pulse_val)
    alpha = int(160 + 95 * pulse_val)
    if len(pts) >= 2:
        for i in range(len(pts) - 1):
            p1 = (int(pts[i][0]),   int(pts[i][1]))
            p2 = (int(pts[i+1][0]), int(pts[i+1][1]))
            # Glow layers
            for gw, ga in ((width + 8, 40), (width + 4, 80), (width, alpha)):
                color_a = (*C.COLOR_WIN_PATH, ga)
                tmp = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
                pygame.draw.line(tmp, color_a, p1, p2, gw)
                surface.blit(tmp, (0, 0))


# ---------------------------------------------------------------------------
# Decision Tree Visualiser
# ---------------------------------------------------------------------------

def draw_tree_panel(
    surface: pygame.Surface,
    trace: list[dict],
    revealed_count: int,
) -> None:
    """
    Draw the search trace as a growing tree on the right panel.

    Only the first `revealed_count` nodes in the trace are drawn.
    Nodes are laid out by depth (Y-axis) and ordered by insertion (X-axis).
    Pruned nodes are shown in red with an "✕".
    """
    panel_rect = pygame.Rect(
        C.LAYOUT.RIGHT_X, 0,
        C.LAYOUT.RIGHT_W, C.LAYOUT.BOARD_H
    )

    # Panel background
    pygame.draw.rect(surface, C.COLOR_PANEL_BG, panel_rect)
    pygame.draw.line(
        surface, C.COLOR_PANEL_BORDER,
        (C.LAYOUT.RIGHT_X, 0), (C.LAYOUT.RIGHT_X, C.LAYOUT.BOARD_H), 2
    )

    # Title
    draw_text(
        surface, "⬡  SEARCH TREE  ⬡", "small", C.COLOR_AI,
        (C.LAYOUT.RIGHT_X + C.LAYOUT.RIGHT_W // 2, 18), center=True
    )

    if not trace:
        draw_text(
            surface, "Waiting for AI…", "small", C.COLOR_OFF_WHITE,
            (C.LAYOUT.RIGHT_X + C.LAYOUT.RIGHT_W // 2, 60), center=True
        )
        return

    # Cap rendering for performance
    visible = trace[:min(revealed_count, C.MAX_TREE_NODES_DRAW)]
    if not visible:
        return

    # --- Layout: assign pixel positions to each node ---
    positions: dict[int, tuple[int, int]] = {}
    depth_counters: dict[int, int] = {}

    for node in visible:
        d = node["depth"]
        if d not in depth_counters:
            depth_counters[d] = 0
        idx = depth_counters[d]
        depth_counters[d] += 1

        # Y: deeper nodes (lower depth number) are lower on screen
        max_d = max(n["depth"] for n in trace) if trace else 1
        y_ratio = (max_d - d) / max(max_d, 1)
        y = 40 + int(y_ratio * (C.LAYOUT.BOARD_H - 80))

        # X: distribute evenly within the right panel width
        total_at_depth = sum(1 for n in trace if n["depth"] == d)
        total_at_depth = max(total_at_depth, 1)
        x_step = C.LAYOUT.RIGHT_W / (total_at_depth + 1)
        x = C.LAYOUT.RIGHT_X + int(x_step * (idx + 1))

        positions[node["id"]] = (x, y)

    # --- Draw edges first (behind nodes) ---
    for node in visible:
        if node["parent_id"] is not None and node["parent_id"] in positions:
            p1 = positions[node["parent_id"]]
            p2 = positions[node["id"]]
            edge_color = C.COLOR_PRUNED if node["was_pruned"] else C.COLOR_PANEL_BORDER
            pygame.draw.line(surface, edge_color, p1, p2, 1)

    # --- Draw nodes ---
    for node in visible:
        if node["id"] not in positions:
            continue
        x, y = positions[node["id"]]
        r = C.TREE_NODE_RADIUS

        if node["was_pruned"]:
            draw_glowing_circle(surface, C.COLOR_PRUNED, (x, y), r)
            # Draw ✕
            d = r - 2
            pygame.draw.line(surface, C.COLOR_WHITE, (x-d, y-d), (x+d, y+d), 2)
            pygame.draw.line(surface, C.COLOR_WHITE, (x+d, y-d), (x-d, y+d), 2)
        elif node["parent_id"] is None:
            draw_glowing_circle(surface, C.COLOR_AI, (x, y), r + 2)
        elif node["is_max"]:
            draw_glowing_circle(surface, C.COLOR_AI, (x, y), r)
        else:
            draw_glowing_circle(surface, C.COLOR_HUMAN, (x, y), r)

        # Score label (only for leaf / pruned nodes to avoid clutter)
        if node["depth"] == 0 or node["was_pruned"]:
            score = node["score"]
            score_str = (
                "WIN" if score >= C.WIN_SCORE // 2
                else "LOSE" if score <= C.LOSE_SCORE // 2
                else str(int(score))
            )
            color = (
                C.COLOR_WIN_PATH if score >= C.WIN_SCORE // 2
                else C.COLOR_PRUNED if score <= C.LOSE_SCORE // 2
                else C.COLOR_OFF_WHITE
            )
            draw_text(surface, score_str, "tiny", color, (x, y + r + 3), center=True)


# ---------------------------------------------------------------------------
# Bottom Stats / Controls Panel
# ---------------------------------------------------------------------------

class DepthSlider:
    """Interactive horizontal slider for selecting AI search depth."""

    def __init__(self):
        self.value    = C.AI_DEPTH_DEFAULT
        self.min_v    = C.AI_DEPTH_MIN
        self.max_v    = C.AI_DEPTH_MAX
        self.dragging = False

    @property
    def track_rect(self) -> pygame.Rect:
        """Always reads from LAYOUT so it repositions on resize."""
        return C.LAYOUT.SLIDER_TRACK_RECT

    def _thumb_x(self) -> int:
        ratio = (self.value - self.min_v) / (self.max_v - self.min_v)
        return int(self.track_rect.left + ratio * self.track_rect.width)

    def draw(self, surface: pygame.Surface) -> None:
        tr = self.track_rect
        pygame.draw.rect(surface, C.COLOR_SLIDER_TRACK, tr, border_radius=3)
        filled = pygame.Rect(
            tr.left, tr.top,
            self._thumb_x() - tr.left, tr.height
        )
        pygame.draw.rect(surface, C.COLOR_HUMAN, filled, border_radius=3)
        tx = self._thumb_x()
        ty = tr.centery
        draw_glowing_circle(surface, C.COLOR_SLIDER_THUMB, (tx, ty), 10)
        draw_text(surface, f"Depth: {self.value}", "small", C.COLOR_OFF_WHITE,
                  (tr.left, tr.top - 22))
        draw_text(surface, "1", "tiny", C.COLOR_OFF_WHITE,
                  (tr.left - 8, tr.bottom + 4))
        draw_text(surface, "4", "tiny", C.COLOR_OFF_WHITE,
                  (tr.right - 4, tr.bottom + 4))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True if depth value changed."""
        tr = self.track_rect
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            tx = self._thumb_x()
            ty = tr.centery
            if math.hypot(event.pos[0] - tx, event.pos[1] - ty) <= 14:
                self.dragging = True
        elif event.type == pygame.MOUSEBUTTONUP:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            old = self.value
            rx = max(tr.left, min(event.pos[0], tr.right))
            ratio = (rx - tr.left) / tr.width
            self.value = round(self.min_v + ratio * (self.max_v - self.min_v))
            return self.value != old
        return False


class ResetButton:
    """Simple glowing reset button."""

    def __init__(self):
        self.hovered = False

    @property
    def rect(self) -> pygame.Rect:
        """Always reads from LAYOUT so it repositions on resize."""
        return C.LAYOUT.RESET_BTN_RECT

    def draw(self, surface: pygame.Surface) -> None:
        bg = C.COLOR_BUTTON_HOVER if self.hovered else C.COLOR_BUTTON_BG
        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        border_color = C.COLOR_HUMAN if self.hovered else C.COLOR_BUTTON_BORDER
        pygame.draw.rect(surface, border_color, self.rect, 2, border_radius=8)
        draw_text(surface, "⟳  RESET", "small", C.COLOR_HUMAN,
                  self.rect.center, center=True)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True if the button was clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.rect.collidepoint(event.pos)
        return False


def draw_stats_overlay(
    surface: pygame.Surface,
    stats: dict | None,
    game_state: str,
    revealed: int,
    total: int,
) -> None:
    """
    Draw the Empirical Data Overlay box showing AI stats.
    Located in the bottom panel, right side.
    """
    box_rect = C.LAYOUT.STATS_BOX_RECT
    pygame.draw.rect(surface, C.COLOR_STATS_BG, box_rect, border_radius=8)
    pygame.draw.rect(surface, C.COLOR_PANEL_BORDER, box_rect, 1, border_radius=8)

    if stats:
        depth   = stats.get("depth", "—")
        nodes   = stats.get("nodes_visited", 0)
        pruned  = stats.get("nodes_pruned", 0)
        t_ms    = stats.get("time_taken_ms", 0.0)
        pct     = int(pruned / max(nodes, 1) * 100)

        col1x = box_rect.left + 18
        col2x = col1x + 220
        col3x = col2x + 210
        row1y = box_rect.top + 12
        row2y = row1y + 26

        draw_text(surface, "⬡  AI PERFORMANCE METRICS", "small",
                  C.COLOR_AI, (col1x, row1y))

        draw_text(surface, f"Depth : {depth}", "small",
                  C.COLOR_OFF_WHITE, (col1x, row2y))
        draw_text(surface, f"Nodes : {nodes:,}", "small",
                  C.COLOR_HUMAN, (col2x, row2y))
        draw_text(surface, f"Pruned: {pruned:,} ({pct}%)", "small",
                  C.COLOR_PRUNED, (col3x, row2y))

        t_color = C.COLOR_WIN_PATH if t_ms < 500 else C.COLOR_PRUNED
        draw_text(surface, f"Time  : {t_ms:.1f} ms", "small",
                  t_color, (col3x + 220, row2y))

        # Animation progress bar
        if game_state == C.STATE_AI_ANIMATING and total > 0:
            bar_rect = pygame.Rect(col1x, row2y + 28, box_rect.width - 36, 8)
            pygame.draw.rect(surface, C.COLOR_SLIDER_TRACK, bar_rect, border_radius=4)
            fill_w = int(bar_rect.width * revealed / total)
            if fill_w > 0:
                fill_r = pygame.Rect(bar_rect.left, bar_rect.top, fill_w, bar_rect.height)
                pygame.draw.rect(surface, C.COLOR_AI, fill_r, border_radius=4)
            draw_text(surface, f"Animating tree… {revealed}/{total}", "tiny",
                      C.COLOR_OFF_WHITE, (col1x, row2y + 40))
    else:
        msg = {
            C.STATE_HUMAN_TURN : "Your turn — click a hex to place your piece.",
            C.STATE_AI_THINKING: "AI is thinking…",
            C.STATE_MENU       : "Press RESET or make a move to start.",
            C.STATE_GAME_OVER  : "Game over! Press RESET to play again.",
        }.get(game_state, "")
        draw_text(surface, msg, "medium", C.COLOR_OFF_WHITE,
                  (box_rect.centerx, box_rect.centery), center=True)


def draw_thinking_indicator(surface: pygame.Surface, tick: int) -> None:
    """
    Three pulsing glowing dots centred on the board panel.
    Shown while the AI background thread is computing its move.
    This lets the player know the game is alive and not frozen.
    """
    cx = C.LAYOUT.BOARD_W // 2
    cy = C.LAYOUT.BOARD_H // 2
    n_dots   = 3
    spacing  = 28
    dot_r    = 8

    # Semi-transparent overlay so the board dims a little
    dim = pygame.Surface((C.LAYOUT.BOARD_W, C.LAYOUT.BOARD_H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 110))
    surface.blit(dim, (0, 0))

    # Label
    draw_text(surface, "AI IS THINKING…", "medium", C.COLOR_AI,
              (cx, cy - 40), center=True)

    # Pulsing dots — each dot has a phase offset so they ripple
    for i in range(n_dots):
        phase  = (tick / 350.0 + i / n_dots) % 1.0
        bright = 0.35 + 0.65 * abs(math.sin(phase * math.pi))
        color  = tuple(int(c * bright) for c in C.COLOR_AI)
        dx     = cx + (i - n_dots // 2) * spacing
        draw_glowing_circle(surface, color, (dx, cy), dot_r)


def draw_bottom_panel(surface: pygame.Surface) -> None:
    """Draw the bottom panel background and divider line."""
    panel_rect = pygame.Rect(0, C.LAYOUT.BOTTOM_Y,
                             C.LAYOUT.WIN_W, C.LAYOUT.BOTTOM_H)
    pygame.draw.rect(surface, C.COLOR_PANEL_BG, panel_rect)
    pygame.draw.line(
        surface, C.COLOR_PANEL_BORDER,
        (0, C.LAYOUT.BOTTOM_Y),
        (C.LAYOUT.WIN_W, C.LAYOUT.BOTTOM_Y), 2
    )


def draw_status_bar(
    surface: pygame.Surface,
    game_state: str,
    winner: int,
    current_player: int,
) -> None:
    """Small status text in the top-left of the board panel."""
    if game_state == C.STATE_GAME_OVER:
        if winner == C.PLAYER_HUMAN:
            msg, col = "  ★  YOU WIN!  ★", C.COLOR_HUMAN
        else:
            msg, col = "  ★  AI WINS!  ★", C.COLOR_AI
    elif game_state == C.STATE_HUMAN_TURN:
        msg, col = "  YOUR TURN  (Cyan)", C.COLOR_HUMAN
    elif game_state in (C.STATE_AI_THINKING, C.STATE_AI_ANIMATING):
        msg, col = "  AI THINKING…", C.COLOR_AI
    else:
        msg, col = "  NEON HEX", C.COLOR_OFF_WHITE

    draw_text(surface, msg, "medium", col,
              (C.LAYOUT.BOARD_W // 2, 18), center=True)


def draw_legend(surface: pygame.Surface) -> None:
    """Small legend: which color connects which direction."""
    y = C.LAYOUT.BOARD_H - 30
    draw_text(surface, "● Cyan: Top ↔ Bottom", "tiny", C.COLOR_HUMAN, (10, y))
    draw_text(surface, "● Magenta: Left ↔ Right", "tiny", C.COLOR_AI, (10, y + 16))
