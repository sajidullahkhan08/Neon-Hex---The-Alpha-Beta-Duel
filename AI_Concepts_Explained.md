# 🧠 AI Concepts in Neon Hex: The Alpha-Beta Duel
### A Beginner-Friendly Deep Dive

---

## Table of Contents

1. [What Problem Are We Solving?](#1-what-problem-are-we-solving)
2. [The Game Tree — Thinking Ahead](#2-the-game-tree--thinking-ahead)
3. [Minimax Algorithm — Making Smart Decisions](#3-minimax-algorithm--making-smart-decisions)
4. [Alpha-Beta Pruning — Skipping Useless Work](#4-alpha-beta-pruning--skipping-useless-work)
5. [Move Ordering — Making Pruning Even Better](#5-move-ordering--making-pruning-even-better)
6. [Heuristic Evaluation — Judging an Unfinished Board](#6-heuristic-evaluation--judging-an-unfinished-board)
7. [BFS — How the AI Detects a Win](#7-bfs--how-the-ai-detects-a-win)
8. [Axial Coordinates — The Hex Grid Math](#8-axial-coordinates--the-hex-grid-math)
9. [The Animation Playback Pattern — No Freezing](#9-the-animation-playback-pattern--no-freezing)
10. [Threading — Keeping the UI Responsive](#10-threading--keeping-the-ui-responsive)
11. [Critical Bugs Found & Fixed](#11-critical-bugs-found--fixed)
12. [Performance Summary](#12-performance-summary)
13. [Quick Reference](#13-quick-reference)

---

## 1. What Problem Are We Solving?

Hex is a two-player board game. Each player tries to connect their two opposite sides with an unbroken chain of their own pieces.

```
  HUMAN (Cyan) connects TOP → BOTTOM  (r = 0 to r = 6)
  AI (Magenta) connects LEFT → RIGHT  (q = 0 to q = 6)
```

The AI's challenge: **"Given the current board, what is the single best move I can make?"**

This is a classic **Adversarial Search** problem — two players with *opposite* goals, and the AI must look many moves ahead to find the best current action.

### Why is it hard?

On a 7×7 board there are up to **49 possible moves** per turn. To think 4 moves ahead:

```
49 × 49 × 49 × 49 = 5,764,801 possible game states
```

That would take minutes per turn. We need smart algorithms to solve this in under a second.

---

## 2. The Game Tree — Thinking Ahead

Imagine drawing a **tree** where each branch is one possible move:

```
                    [Current Board]
                   /       |       \
              [Move A]  [Move B]  [Move C]   <- AI's possible moves
             /    \
         [H1]   [H2]                         <- Human's responses
        /    \
     [A2]  [A3]                              <- AI's next moves
```

- **Node** = a board state
- **Edge** = a move made to get there
- **Depth** = how many levels we search (slider: 1–4)
- **Leaf node** = depth 0 or terminal win/loss

### In our code:

Every visited node is stored in `search_trace` (`ai_engine.py`) as a dict:

```python
{
    "id"        : 42,       # unique number for this node
    "parent_id" : 10,       # which node came before this
    "move"      : (3, 4),   # the (q, r) move that led here
    "score"     : 2.5,      # the board evaluation score
    "alpha"     : -inf,     # alpha-beta lower bound
    "beta"      :  inf,     # alpha-beta upper bound
    "was_pruned": False,    # was this branch cut off?
    "depth"     : 2,        # how deep in the tree
    "is_max"    : True,     # AI's turn or Human's turn?
}
```

The **tree visualizer panel** draws these nodes one at a time every 50ms.

---

## 3. Minimax Algorithm — Making Smart Decisions

Minimax is the core AI strategy:

> **AI (maximiser): tries to MAXIMISE its score.**  
> **Human (minimiser): tries to MINIMISE the AI's score.**

Both players play optimally — the AI assumes the human always makes their best move.

### Step by step:

1. Generate all possible moves
2. Simulate each move on a copy of the board
3. Recurse — call Minimax for the resulting board (other player's turn)
4. When depth = 0 or someone won, **evaluate** the board with a score
5. Propagate scores back up: maximiser keeps highest, minimiser keeps lowest

### Visual example (depth = 2):

```
                AI's Turn (pick MAX)
               /              \
          score = +5        score = -1
          (pick this!)
         /       \
       +5         -2
    Human's Turn (pick MIN)
```

### In our code (`ai_engine.py`):

```python
def _minimax(self, depth, alpha, beta, is_maximising, parent_id, last_move):

    # Step 1: Check if game is already over
    winner, _ = self.board.check_winner()
    if winner == self.ai_player:
        return C.WIN_SCORE + depth    # AI won! Prefer faster wins
    if winner == self.human_player:
        return C.LOSE_SCORE - depth   # Human won. Prefer slower losses
    if depth == 0:
        return self._heuristic()      # Too deep — use estimate

    # Step 2: Get and order candidate moves
    candidates = self._order_moves(
        self.board.get_candidate_moves(), is_maximising
    )

    if is_maximising:              # AI's turn — find HIGHEST score
        value = float("-inf")
        for move in candidates:
            q, r = move
            self.board.place_piece(self.ai_player, q, r)   # Try move
            child_val = self._minimax(depth-1, alpha, beta, False, ...)
            self.board.undo_last_move()                     # Undo it
            value = max(value, child_val)
            alpha = max(alpha, value)
            if alpha >= beta:
                return value          # Pruned! (explained in Section 4)
        return value

    else:                          # Human's turn — find LOWEST score
        value = float("inf")
        for move in candidates:
            q, r = move
            self.board.place_piece(self.human_player, q, r)
            child_val = self._minimax(depth-1, alpha, beta, True, ...)
            self.board.undo_last_move()
            value = min(value, child_val)
            beta = min(beta, value)
            if beta <= alpha:
                return value          # Pruned!
        return value
```

> **Key insight:** We use `place_piece()` then `undo_last_move()` — no board copying needed at every node. Much faster!

---

## 4. Alpha-Beta Pruning — Skipping Useless Work

Alpha-Beta pruning is an **optimization of Minimax** that skips branches that can never affect the final decision.

- **Alpha (α)**: Best score the **AI** has guaranteed so far. "I can get at least this."
- **Beta (β)**: Best score the **Human** has guaranteed so far. "I can limit AI to at most this."

**If Alpha ≥ Beta at any node → PRUNE. Stop evaluating this branch.**

### Why it works — example:

```
AI's Turn:
├── Move A evaluated → score = +5   (alpha = 5)
└── Move B
    ├── Human response → score = +2   (beta = 2)
    │
    │   alpha (5) ≥ beta (2) → PRUNE! ✂️
    └── (remaining human moves never evaluated)
```

The AI already has +5 from Move A. The human will never allow more than +2 in Move B's subtree, so there is no reason to look further.

### In our code (`ai_engine.py`):

```python
value = max(value, child_val)
alpha = max(alpha, value)       # Update AI's guarantee

if alpha >= beta:               # THE PRUNING CONDITION
    self._nodes_pruned += 1    # Count as skipped
    return value               # Stop! This whole branch is useless
```

### Real numbers (mid-game, depth 3):

```
Nodes visited: 574
Nodes pruned:   47   <- 47 entire subtrees skipped!
Time taken:   ~68 ms
```

The **red nodes with ✕** in the tree visualizer are the pruned ones.

---

## 5. Move Ordering — Making Pruning Even Better

Alpha-Beta works best when **good moves are evaluated first**. Finding a great move early sets a tight bound and prunes more branches.

We use two levels of move ordering:

### Level 1: Candidate Generation (`hex_grid.py`)

Instead of all 49 empty cells, only look at cells **adjacent to placed pieces**. In Hex, good moves are always near existing pieces.

```python
# From hex_grid.py — get_candidate_moves()
def get_candidate_moves(self):
    occupied = self.get_occupied_cells()
    if not occupied:
        return [(3, 3)]   # Empty board: always open centre

    # Collect empty neighbours of every placed piece
    candidate_set = set()
    for q, r in occupied:
        for nq, nr in get_neighbors(q, r, self.size):
            if self.board[nq][nr] == EMPTY:
                candidate_set.add((nq, nr))

    # Sort: most central cells first (best in Hex)
    centre = self.size // 2
    candidates = sorted(candidate_set,
        key=lambda c: hex_distance(c[0], c[1], centre, centre))

    return candidates[:20]   # Soft cap at 20
```

> **Important:** The cap is 20, NOT 12. An earlier version used 12 but that silently discarded tactically critical edge moves like winning or blocking cells. See Section 11 (Bug Fix #2) for full details.

### Level 2: Within Minimax (`ai_engine.py`)

Before expanding children, sort them by a cheap positional score:

```python
# From ai_engine.py — _order_moves()
def _order_moves(self, candidates, is_maximising):
    N   = self.board.size
    mid = (N - 1) / 2.0    # = 3.0 for 7x7 board

    if is_maximising:   # AI connects q=0 to q=6
        key = lambda c: -(abs(c[0] - mid) + abs(c[1] - mid))
    else:               # Human connects r=0 to r=6
        key = lambda c: -(abs(c[1] - mid) + abs(c[0] - mid))

    return sorted(candidates, key=key, reverse=True)
```

This is O(k log k) per node — extremely fast, no BFS needed.

> **Also important:** `_order_moves()` is called at the **root level** (`find_best_move`) too, not just inside the recursion. An earlier version missed this — see Section 11 (Bug Fix #3).

---

## 6. Heuristic Evaluation — Judging an Unfinished Board

When Minimax reaches depth 0, the game isn't over. We need a **heuristic** — an estimate of how good the position is.

### Our formula:

```
Score = (Human's shortest path to win) − (AI's shortest path to win)
```

- **Positive** → AI is closer to winning → Good ✓
- **Negative** → Human is closer to winning → Bad ✗
- **Zero** → Both equally close

### The 0-1 BFS distance calculation (`hex_grid.py`):

```python
# From hex_grid.py — shortest_distance_to_goal()
# For AI: seeds from entire LEFT edge (q=0), goal = RIGHT edge (q=6)

for (q, r) in start_cells:          # Every cell on start edge
    cell = self.board[q][r]
    if cell == opponent:
        continue                     # Blocked — skip
    cost = 0 if cell == player else 1
    dist[q][r] = cost
    if cost == 0:
        dq.appendleft((q, r))        # Own piece: put at FRONT (0 cost)
    else:
        dq.append((q, r))            # Empty cell: put at BACK (1 cost)

while dq:
    q, r = dq.popleft()
    if goal_fn(q, r):
        return dist[q][r]           # Shortest path found!
    for nq, nr in neighbors(q, r):
        cell = self.board[nq][nr]
        if cell == opponent:
            continue
        step = 0 if cell == player else 1
        nd = dist[q][r] + step
        if nd < dist[nq][nr]:
            dist[nq][nr] = nd
            if step == 0:
                dq.appendleft((nq, nr))   # 0-cost: process first
            else:
                dq.append((nq, nr))       # 1-cost: process after
```

### Why 0-1 BFS instead of regular BFS?

Regular BFS assumes all edges have the same cost. Here, moving through an **own piece costs 0** and through an **empty cell costs 1**. Using `deque.appendleft` for 0-cost edges ensures we always process the cheapest paths first, giving the correct shortest distance.

### Why seed from the FULL edge?

An earlier version only seeded from own pieces already on the start edge. This was **completely wrong** — if the AI had no pieces on q=0, it returned a meaningless default and couldn't evaluate threats at all. The correct approach seeds from every non-blocked cell on the start edge. See Section 11 (Bug Fix #1).

---

## 7. BFS — How the AI Detects a Win

**Breadth-First Search (BFS)** checks whether a connected path of the player's pieces exists from one edge to the opposite edge.

### Algorithm:

```
1. Add all player's pieces on the START edge to a queue.
2. While queue is not empty:
   a. Take the front cell.
   b. Check all 6 hex neighbours.
   c. If neighbour belongs to same player AND not visited:
      - Mark visited. Record parent.
      - If it's on the GOAL edge → WIN! Reconstruct path.
      - Else → add to queue.
3. Queue empty → no win found.
```

### Early-exit optimisation in our code:

```python
def check_winner(self):
    # The minimum winning path in a 7x7 Hex = exactly 7 cells.
    # If neither player has 7 pieces yet, skip BFS entirely.
    human_count = count_pieces(HUMAN)
    ai_count    = count_pieces(AI)

    if human_count < self.size and ai_count < self.size:
        return EMPTY, []   # Fast exit — BFS completely skipped!

    if human_count >= self.size:
        path = self._bfs_path(HUMAN, ...)
    if ai_count >= self.size:
        path = self._bfs_path(AI, ...)
```

This eliminates BFS from the vast majority of internal tree nodes (first ~12 turns), giving a 3–5× speedup on early-game searches.

### Path reconstruction:

```python
parent = {}  # parent[(nq,nr)] = (q,r) that led there

def reconstruct(parent, end):
    path, node = [], end
    while node is not None:
        path.append(node)
        node = parent[node]
    path.reverse()
    return path
```

This gives the exact chain of cells for the **glowing yellow win-path animation**.

---

## 8. Axial Coordinates — The Hex Grid Math

Hex grids use **Axial Coordinates (q, r)** because each cell has 6 neighbours:

- `q` increases going **right** (East)
- `r` increases going **down-right** (South-East)

```
     q=0   q=1   q=2   q=3
r=0:  [0,0] [1,0] [2,0] [3,0]
 r=1:   [0,1] [1,1] [2,1] [3,1]
  r=2:    [0,2] [1,2] [2,2] [3,2]
```

### Six neighbours in axial coordinates:

```python
AXIAL_DIRECTIONS = [
    ( 1,  0),   # East
    (-1,  0),   # West
    ( 0,  1),   # South-East
    ( 0, -1),   # North-West
    ( 1, -1),   # North-East
    (-1,  1),   # South-West
]
```

### Axial → Pixel (for drawing flat-top hexagons):

```python
def axial_to_pixel(q, r):
    size = LAYOUT.HEX_SIZE
    x = size * (3/2 * q)                       # columns spaced 1.5× apart
    y = size * (sqrt(3)/2 * q + sqrt(3) * r)   # diagonal stagger
    x += LAYOUT.HEX_MARGIN_X                    # centre in panel
    y += LAYOUT.HEX_MARGIN_Y
    return x, y
```

### Pixel → Axial (for mouse clicks):

```python
def pixel_to_axial(px, py):
    q_frac = (2/3 * px) / size
    r_frac = (-1/3 * px + sqrt(3)/3 * py) / size
    # Round using cube coordinates to avoid floating-point errors
    rx, rz = round(q_frac), round(r_frac)
    return rx, rz
```

### Axial distance (used for move ordering):

```python
def hex_distance(q1, r1, q2, r2):
    return (abs(q1-q2) + abs(q1+r1-q2-r2) + abs(r1-r2)) // 2
```

This uses the 3D cube embedding of hex grids where `x + y + z = 0` always holds.

---

## 9. The Animation Playback Pattern — No Freezing

### The problem:

Minimax visits hundreds of nodes. Drawing each node *while computing* would freeze the game.

### The solution: Separate Computation from Presentation

```
Phase 1 — COMPUTE (instant):
    Run all of Minimax in a background thread.
    Store every visited node in the search_trace list.

Phase 2 — ANIMATE (frame-by-frame):
    Replay the list one node per 50ms using the game clock.
    Game loop stays at 60 FPS throughout.
```

### In code (`main.py`):

```python
# Called every frame during AI_ANIMATING state
def tick_animation(gs):
    elapsed  = pygame.time.get_ticks() - gs.anim_start_tick
    revealed = elapsed // TREE_ANIM_INTERVAL    # 1 new node per 50ms
    gs.anim_revealed = min(revealed, len(gs.search_trace))

    if gs.anim_revealed >= len(gs.search_trace):
        gs.grid.place_piece(PLAYER_AI, *gs.ai_best_move)
        gs.state = STATE_HUMAN_TURN
```

```python
# In renderer.py — only draw nodes revealed so far
def draw_tree_panel(surface, trace, revealed_count):
    for node in trace[:revealed_count]:
        # Draw circle, edge to parent, score label...
```

**Key:** `pygame.time.get_ticks() // 50` gives a steadily increasing counter — no `sleep()`, no freezing.

---

## 10. Threading — Keeping the UI Responsive

Even at 300–700ms, without threading the game window would freeze during AI computation.

### Solution: Background Daemon Thread

```python
# From main.py — trigger_ai()
def trigger_ai(gs):
    gs.state      = STATE_AI_THINKING
    gs._ai_result = None

    board_snapshot = gs.grid.clone()   # Snapshot board NOW (thread safety)
    depth_snapshot = gs.depth

    def _worker():
        engine = AIEngine(board_snapshot, PLAYER_AI, depth_snapshot)
        gs._ai_result = engine.find_best_move()   # Thread writes result

    gs._ai_thread = threading.Thread(target=_worker, daemon=True)
    gs._ai_thread.start()   # Returns instantly — AI runs in background
```

```python
# Called every frame during AI_THINKING state
def check_ai_thread(gs):
    if gs._ai_result is None:
        return   # Still computing — game loop runs normally
    best_move, trace, stats = gs._ai_result
    gs.state = STATE_AI_ANIMATING   # Thread done, start animation
```

### Why `daemon=True`?

Daemon threads stop automatically when the main program exits. Without this flag, closing the window would leave the AI thread alive and Python would never terminate.

### Thinking animation (`renderer.py`):

Three rippling magenta dots display while the thread computes:

```python
def draw_thinking_indicator(surface, tick):
    for i in range(3):
        phase  = (tick / 350.0 + i / 3.0) % 1.0
        bright = 0.35 + 0.65 * abs(sin(phase * pi))
        color  = tuple(int(c * bright) for c in COLOR_AI)
        draw_glowing_circle(surface, color, (cx + i * 28, cy), 8)
```

---

## 11. Critical Bugs Found & Fixed

During development, three critical bugs were discovered that made the AI **trivially easy to beat** even at depth 4. Each is explained here as a learning example.

---

### Bug #1 — Wrong Heuristic BFS Seeding (`hex_grid.py`)

**File:** `hex_grid.py` — `shortest_distance_to_goal()`

#### The Problem (Wrong Code):

```python
# WRONG — only seeds from own pieces already on the start edge
seeds = [(0, r) for r in range(N) if board[0][r] == AI]

if not seeds:
    return self.size * 2   # Meaningless fallback!
```

**Why this is broken:** If the AI has no pieces on the start edge (`q=0`), the function immediately returns `size * 2` — a made-up constant. This means:

- Early in the game, the heuristic was completely blind to both players' actual threat levels
- The AI couldn't evaluate positions where pieces were built up away from the edges
- Score differences between positions were tiny and meaningless

#### The Fix (Correct 0-1 BFS):

```python
# CORRECT — seed from the ENTIRE start edge (empty + own cells)
for (q, r) in start_cells:       # Every cell on start edge
    cell = self.board[q][r]
    if cell == opponent:
        continue                  # Blocked by opponent — skip
    cost = 0 if cell == player else 1
    dist[q][r] = cost
    if cost == 0:
        dq.appendleft((q, r))    # Own piece: 0 cost, process first
    else:
        dq.append((q, r))        # Empty cell: 1 cost, process after
```

**Why this is correct:** This models the real question — "what is the cheapest path I could build across the board right now?" by considering every possible starting point on the edge, not just where pieces already sit.

**Why 0-1 BFS instead of regular BFS:** When edge costs are 0 (own piece) or 1 (empty cell), regular BFS gives wrong results because it assumes all edges cost the same. The `appendleft` trick for zero-cost edges ensures the deque always processes the cheapest paths first.

---

### Bug #2 — Hard Cap Discarded Critical Moves (`hex_grid.py`)

**File:** `hex_grid.py` — `get_candidate_moves()`

#### The Problem (Wrong Code):

```python
MAX_CANDIDATES = 12   # WRONG — too aggressive

candidates = sorted(candidate_set,
    key=lambda c: hex_distance(c[0], c[1], centre, centre))

return candidates[:12]   # Silently drops important moves!
```

**Why this is broken:** The sort puts the most central cells first, then the cap of 12 **silently drops everything else**. A cell like `(6, 3)` — the only move that blocks a human win or completes the AI's chain — is far from the centre and would be cut off. The AI literally could not see winning or blocking moves near the edges.

**Example of the failure:**
```
Human pieces: (0,3)(1,3)(2,3)(3,3)(4,3)(5,3)  ← needs (6,3) to win
get_candidate_moves() returns:
  [(2,4),(3,4),(4,2),(3,2),(4,4),(1,4),(2,2),(5,2),(1,2),(0,4),(6,2),(5,4)]
Is (6,3) in candidates? FALSE  ← dropped by the cap!
```

#### The Fix:

```python
return candidates[:20]   # Soft cap at 20 — preserves edge moves
```

A cap of 20 is high enough that adjacent cells are never discarded (there are typically only 8–15 in real game positions), while still preventing an explosion from degenerate boards.

---

### Bug #3 — Root Level Not Move-Ordered (`ai_engine.py`)

**File:** `ai_engine.py` — `find_best_move()`

#### The Problem (Wrong Code):

```python
# WRONG — no move ordering at root!
candidates = self.board.get_candidate_moves()

for move in candidates:
    # Evaluate in arbitrary centre-distance order
```

**Why this is broken:** `_order_moves()` was only called inside the recursive `_minimax()` function, but the root level evaluation loop in `find_best_move()` used raw candidates. This meant:

- The very first move evaluated at the root was not the best guess
- Alpha-beta at depth 1 (inside the root's children) had no tight bounds to prune against
- The AI sometimes chose significantly worse moves

#### The Fix:

```python
# CORRECT — apply move ordering at root level too
candidates = self._order_moves(
    self.board.get_candidate_moves(), is_maximising=True
)
```

**The principle:** Alpha-beta pruning is most effective when the BEST move is seen FIRST at every level, including the root.

---

### Impact of the Three Fixes

| Test | Before Fix | After Fix |
|---|---|---|
| AI takes instant win (6 in a row) | ❌ Missed | ✅ Correct |
| AI blocks human near-win | ❌ Ignored edge moves | ✅ Blocks correctly |
| Heuristic on empty board | ❌ Returns size×2 default | ✅ Returns 7 (correct) |
| AI difficulty at depth 3 | ❌ Easily beaten | ✅ Challenging |

---

## 12. Performance Summary

| Optimization | Effect | Approx Speedup |
|---|---|---|
| Adjacent-only candidates | Branching factor: 49 → ~12 | ~40× |
| Soft cap at 20 moves | Bounds mid-game expansion | ~15× vs uncapped |
| Centre-first ordering | Better alpha-beta pruning | ~2–3× |
| Within-minimax ordering | Alpha cuts happen earlier | ~1.5–2× |
| Root-level ordering (bug fix) | Better first-move bound | ~1.5× |
| BFS early exit (piece count) | Skips BFS for early nodes | ~3–5× |
| 0-1 BFS heuristic (bug fix) | Correct distances = better choices | Quality |
| Background threading | UI stays at 60 FPS | Perception |

### Benchmark (mid-game, 12 pieces placed):

```
Depth 1:   17 nodes,    0 pruned,    <1 ms
Depth 2:   67 nodes,   15 pruned,    ~7 ms
Depth 3:  574 nodes,   47 pruned,   ~68 ms
Depth 4: 5975 nodes,  791 pruned,  ~700 ms   (runs in background thread)
```

---

## 13. Quick Reference

| Concept | File | Function / Class |
|---|---|---|
| Minimax recursion | `ai_engine.py` | `AIEngine._minimax()` |
| Alpha-Beta pruning | `ai_engine.py` | `AIEngine._minimax()` (α≥β check) |
| Move ordering | `ai_engine.py` | `AIEngine._order_moves()` |
| Root-level ordering (bug fix) | `ai_engine.py` | `AIEngine.find_best_move()` |
| Candidate generation | `hex_grid.py` | `HexGrid.get_candidate_moves()` |
| BFS win detection | `hex_grid.py` | `HexGrid.check_winner()`, `_bfs_path()` |
| 0-1 BFS heuristic (bug fix) | `hex_grid.py` | `HexGrid.shortest_distance_to_goal()` |
| Axial ↔ pixel conversion | `hex_grid.py` | `axial_to_pixel()`, `pixel_to_axial()` |
| Axial distance | `hex_grid.py` | `hex_distance()` |
| Animation playback | `main.py` | `tick_animation()` |
| Background threading | `main.py` | `trigger_ai()`, `check_ai_thread()` |
| Thinking animation | `renderer.py` | `draw_thinking_indicator()` |
| Tree visualizer | `renderer.py` | `draw_tree_panel()` |
| Neon glow effect | `renderer.py` | `draw_glowing_circle()` |
| Dynamic window layout | `constants.py` | `Layout` class, `LAYOUT` singleton |

---

*Neon Hex: The Alpha-Beta Duel — University AI Project, Spring 2026*
