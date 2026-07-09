import copy
# Didactical implementation of Ullman's Subgraph Isometry Search (1976) 

# ════════════════════════════════════════════════════════════════════════════════
# SECTION 1 — DATA STRUCTURE
# ════════════════════════════════════════════════════════════════════════════════
class LabeledDiGraph:
    """Labeled directed graph: nodes have type labels; edges have relation labels."""
    def __init__(self, name : str ="G"):
        self.name = name
        self.node_labels : dict[str,str] = {}
        self.edges = {}

    def add_node(self, nid : str, label : str):
        self.node_labels[nid] = label
        self.edges.setdefault(nid, {})

    def add_edge(self, src : str, dst : str, label : str):
        self.edges.setdefault(src, {})[dst] = label
        self.edges.setdefault(dst, {})

    def nodes(self) -> list[str]:
        return list(self.node_labels)

    def successors(self, n : str):
        return list(self.edges.get(n, {}))

    """Returns the total degree (in-degree + out-degree) of node n."""
    def degree(self, n: str) -> int:
        out_degree = len(self.edges.get(n, {}))
        in_degree = sum(1 for src in self.edges if n in self.edges[src])
        return out_degree + in_degree

    def edge_label(self, s : str, d : str):
        return self.edges.get(s, {}).get(d)

    def pretty(self):
        total_edges = sum(len(v) for v in self.edges.values())
        lines = [f"Graph '{self.name}'  ({len(self.node_labels)} nodes, {total_edges} edges)"]
        lines.append("  Nodes:")
        for n, l in self.node_labels.items():
            lines.append(f"    {n:4s}  [{l}]")
        lines.append("  Edges:")
        for s, nbrs in self.edges.items():
            for d, el in nbrs.items():
                lines.append(f"    {s} --[{el}]--> {d}")
        return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════════════
# SECTION 2 — BUILD GRAPHS
# ════════════════════════════════════════════════════════════════════════════════
# Pattern P: "A Person who lives in a City and knows (another) City"
P = LabeledDiGraph("P (pattern)")
P.add_node("p0", "Person")
P.add_node("p1", "City")
P.add_node("p2", "City")
P.add_edge("p0", "p1", "knows")
P.add_edge("p0", "p2", "livesIn")

# Supergraph G: RDF-like knowledge graph
G = LabeledDiGraph("G (supergraph)")
for nid, lbl in [("a","Person"), ("b","City"), ("c","Person"),
                  ("d","City"),  ("e","Animal"), ("f","Person")]:
    G.add_node(nid, lbl)

G.add_edge("a", "b", "knows")      # Person -knows-> City  
G.add_edge("a", "e", "knows")      # Person -knows-> Animal 
G.add_edge("a", "d", "livesIn")    # Person -livesIn-> City
G.add_edge("c", "d", "knows")      # Person -knows-> City
G.add_edge("c", "b", "livesIn")    # Person -livesIn-> City
G.add_edge("f", "b", "knows")      # Person -knows-> City

sep = "=" * 62
print(sep)
print("  ULLMANN'S LABELED SUBGRAPH ISOMORPHISM — TEACHING EXAMPLE")
print(sep)
print()
print(P.pretty())
print()
print(G.pretty())


# ════════════════════════════════════════════════════════════════════════════════
# SECTION 3 — CANDIDATE MATRIX (LABELED vs UNLABELED)
# ════════════════════════════════════════════════════════════════════════════════

def build_matrix(P, G, use_labels=True) -> dict[str,dict[str,bool]]:
    """M[pi][gi] = True iff gi is a candidate for pi.
    - Degree constraint: G.degree(gi) >= P.degree(pi)
    - Label constraint (if use_labels): P.node_labels[pi] == G.node_labels[gi]
    """
    return {
        pi: {
            gi: (
                (not use_labels or P.node_labels[pi] == G.node_labels[gi]) and
                (G.degree(gi) >= P.degree(pi))
            )
            for gi in G.nodes()
        }
        for pi in P.nodes()
    }

def print_matrix(M, P, G, title):
    g_nodes = G.nodes()
    active = sum(M[pi][gi] for pi in P.nodes() for gi in g_nodes)
    total  = len(P.nodes()) * len(g_nodes)
    print(f"\n{title}  [{active}/{total} entries = 1]")
    header = f"{'':>6}" + "".join(f"{gi:>8}" for gi in g_nodes)
    print(header)
    print("  " + "-" * (6 + 8 * len(g_nodes)))
    for pi in P.nodes():
        row = f"{pi:>4} |" + "".join(
            f"{'  1  ' if M[pi][gi] else '  .  ':>8}" for gi in g_nodes)
        print(row)
    return active, total

print(f"\n{sep}")
print("  SECTION 3 — CANDIDATE MATRIX INITIALIZATION")
print(sep)

M_unlabeled = build_matrix(P, G, use_labels=False)
active_u, total = print_matrix(M_unlabeled, P, G,
    "Unlabeled M (no label filtering — only degree pattern <= graph ):")

M_labeled = build_matrix(P, G, use_labels=True)
active_l, _ = print_matrix(M_labeled, P, G,
    "Labeled M (node label must match — immediate pruning before backtracking):")

pruned = total - active_l
kept   = total - active_u   # always 0 for unlabeled
print(f"\n  >>> Node-label filtering pruned {pruned}/{total} entries "
      f"({100*pruned/total:.0f}%) before any backtracking begins!")


# ════════════════════════════════════════════════════════════════════════════════
# SECTION 4 — REFINEMENT WITH STEP-BY-STEP TRACE
# ════════════════════════════════════════════════════════════════════════════════

def refine_traced(P, G, M, use_labels=True):
    """
    Ullmann refinement: iterate until fixed point.
    For each M[pi][gi]=True, verify every pattern outgoing edge (pi -[lbl]-> pj)
    has at least one witness gi -[lbl]-> gj where M[pj][gj]=True.
    Prints a reason for every eliminated entry.
    Returns True if M is still feasible, False if any row empties.
    """
    iteration = 0
    changed = True
    elimination_log = []

    while changed:
        iteration += 1
        changed = False
        print(f"\n  [Refinement iteration {iteration}]")
        iter_changes = 0

        for pi in P.nodes():
            for gi in list(G.nodes()):
                if not M[pi][gi]:
                    continue  # already eliminated

                for pj in P.successors(pi):
                    req_lbl = P.edge_label(pi, pj)
                    # Search for a valid witness
                    witnesses = [gj for gj in G.nodes()
                                 if M[pj][gj] and ( not use_labels or G.edge_label(gi, gj) == req_lbl )]

                    if not witnesses:
                        M[pi][gi] = False
                        changed = True
                        iter_changes += 1
                        reason = (f"    PRUNE M[{pi}][{gi}]: "
                                  f"no candidate for '{pj}' reachable from '{gi}' "
                                  f"via edge label '{req_lbl}' "
                                  f"(G.node_labels['{gi}']={G.node_labels[gi]})")
                        print(reason)
                        elimination_log.append((pi, gi, pj, req_lbl))
                        break

        if iter_changes == 0:
            print(f"    (no changes — fixed point reached)")

        if any(not any(M[pi].values()) for pi in P.nodes()):
            print("  !! Matrix became infeasible (some pattern node has NO candidates)")
            return False

    return True

print(f"\n{sep}")
print("  SECTION 4 — REFINEMENT TRACE (edge-label pruning)")
print(sep)
print("  Unlabeled refinement ...")
M_refined = copy.deepcopy(M_unlabeled)
feasible = refine_traced(P, G, M_refined, use_labels=False)

print()
active_r_unlabeled, _ = print_matrix(M_refined, P, G,
    "Candidate Matrix M after full refinement:")

print(sep)
print("  Labeled refinement...")

M_refined = copy.deepcopy(M_labeled)
feasible = refine_traced(P, G, M_refined)

print()
active_r, _ = print_matrix(M_refined, P, G,
    "Candidate Matrix M after full refinement:")


# ════════════════════════════════════════════════════════════════════════════════
# SECTION 5 — BACKTRACKING SEARCH
# ════════════════════════════════════════════════════════════════════════════════

def refine_silent(P, G, M):
    """Ullmann refinement without trace (used during backtracking)."""
    changed = True
    while changed:
        changed = False
        for pi in P.nodes():
            for gi in list(G.nodes()):
                if not M[pi][gi]:
                    continue
                for pj in P.successors(pi):
                    req_lbl = P.edge_label(pi, pj)
                    if not any(M[pj][gj] and G.edge_label(gi, gj) == req_lbl
                               for gj in G.nodes()):
                        M[pi][gi] = False
                        changed = True
                        break
        if any(not any(M[pi].values()) for pi in P.nodes()):
            return False
    return True

def ullmann_search(P, G, M_init):
    """
    Recursive backtracking search.
    Returns (list_of_mappings, total_backtrack_steps).
    """
    p_nodes = P.nodes()
    results = []
    steps   = [0]   # mutable counter

    def backtrack(depth, mapping, M):
        steps[0] += 1
        if depth == len(p_nodes):
            results.append(dict(mapping))
            return

        pi = p_nodes[depth]
        candidates = [gi for gi in G.nodes() if M[pi][gi]]

        for gi in candidates:
            # Injectivity: each G-node used at most once
            if gi in mapping.values():
                continue

            # Edge consistency with already-assigned pattern nodes
            ok = True
            for pk, gk in mapping.items():
                if P.edge_label(pk, pi) and G.edge_label(gk, gi) != P.edge_label(pk, pi):
                    ok = False; break
                if P.edge_label(pi, pk) and G.edge_label(gi, gk) != P.edge_label(pi, pk):
                    ok = False; break
            if not ok:
                continue

            # Fix assignment and forward-refine a copy of M
            mapping[pi] = gi
            M_copy = copy.deepcopy(M)
            for p in p_nodes:
                for g in G.nodes():
                    if p == pi:
                        M_copy[p][g] = (g == gi)
                    elif g == gi:
                        M_copy[p][g] = False

            if refine_silent(P, G, M_copy):
                backtrack(depth + 1, mapping, M_copy)

            del mapping[pi]

    M_start = copy.deepcopy(M_init)
    refine_silent(P, G, M_start)
    backtrack(0, {}, M_start)
    return results, steps[0]

print(f"\n{sep}")
print("  SECTION 5 — BACKTRACKING SEARCH (with forward refinement at each node)")
print(sep)

results, bt_steps = ullmann_search(P, G, M_labeled)

print(f"\n  Search explored {bt_steps} recursive call(s).")
print(f"\n  Found {len(results)} subgraph isomorphism(s):\n")
for i, m in enumerate(results, 1):
    parts = [f"{pk}({P.node_labels[pk]}) -> {gk}({G.node_labels[gk]})"
             for pk, gk in m.items()]
    print(f"    Mapping #{i}:  " + ",  ".join(parts))
    # Verify the mapped edge exists with correct label
    for pk in P.nodes():
        for pj in P.successors(pk):
            elbl = P.edge_label(pk, pj)
            gk, gj = m[pk], m[pj]
            actual = G.edge_label(gk, gj)
            status = "✓ VALID" if actual == elbl else "✗ INVALID"
            print(f"             Edge: {gk} --[{actual}]--> {gj}  (pattern requires [{elbl}])  {status}")


# ════════════════════════════════════════════════════════════════════════════════
# SECTION 6 — FINAL SUMMARY
# ════════════════════════════════════════════════════════════════════════════════

print(f"\n{sep}")
print("  SECTION 6 — SUMMARY OF LABEL-BASED PRUNING IMPACT")
print(sep)
print(f"  Pattern nodes  : {len(P.nodes())}")
print(f"  Supergraph nodes: {len(G.nodes())}")
print(f"  Total M entries : {total}  ({len(P.nodes())} × {len(G.nodes())})")
print()
print(f"  [Unlabeled case]  Active entries: {active_u}/{total}  "
      f"-> every node is a candidate for every pattern node")
print(f"  [After node-label filter] Active: {active_l}/{total}  "
      f"({total - active_l} pruned — {100*(total-active_l)/total:.0f}% of search space eliminated!)")
print(f"  [After edge-label refine] Active: {active_r}/{total}  "
      f"({active_l - active_r} further pruned by edge-label consistency)")
print()
print(f"  Backtracking calls during search : {bt_steps}")
print(f"  Valid isomorphic mappings found  : {len(results)}")
print()
print(sep)