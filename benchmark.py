from hex_grid import HexGrid
from ai_engine import AIEngine
import constants as C, time

# Test 1: AI takes immediate win
g = HexGrid(7)
for q in range(6):
    g.board[q][3] = C.PLAYER_AI  # needs (6,3) to win
engine = AIEngine(g, C.PLAYER_AI, 1)
bm, _, _ = engine.find_best_move()
print(f"AI takes win:   {bm}  (want (6,3))")

# Test 2: AI blocks imminent human win
g2 = HexGrid(7)
for q in range(6):
    g2.board[q][3] = C.PLAYER_HUMAN  # human needs (6,3)
engine2 = AIEngine(g2, C.PLAYER_AI, 2)
bm2, _, _ = engine2.find_best_move()
print(f"AI blocks win:  {bm2}  (want (6,3))")

# Test 3: Heuristic correctness on empty board
g3 = HexGrid(7)
d_ai = g3.shortest_distance_to_goal(C.PLAYER_AI)
d_hu = g3.shortest_distance_to_goal(C.PLAYER_HUMAN)
print(f"Empty heuristic: AI={d_ai}, Human={d_hu}  (want both 6)")

# Test 4: Speed benchmark
g4 = HexGrid(7)
pieces = [(3,3),(2,3),(4,3),(3,2),(3,4),(2,2),(4,2),(1,3),(5,3),(2,4),(4,4),(3,1)]
for i, (q, r) in enumerate(pieces):
    g4.board[q][r] = C.PLAYER_HUMAN if i % 2 == 0 else C.PLAYER_AI

for depth in [2, 3, 4]:
    t = time.perf_counter()
    e = AIEngine(g4, C.PLAYER_AI, depth)
    mv, _, st = e.find_best_move()
    ms = (time.perf_counter() - t) * 1000
    nv = st["nodes_visited"]
    np_ = st["nodes_pruned"]
    print(f"Depth {depth}: move={mv}  nodes={nv:5d}  pruned={np_:4d}  {ms:.0f}ms")
