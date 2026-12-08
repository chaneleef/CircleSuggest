"""CircleSuggest: follow suggestions for a directed social network.

An edge A -> B means A follows B. For a selected user, every other account is
scored on mutual follows, shared interests, and community membership. Each
suggestion is explained in plain English, and the network is drawn with
communities colored.
"""

import csv

import matplotlib.pyplot as plt
import networkx as nx

NODE_FIELDS = ("display_name", "interest_1", "interest_2", "interest_3")
INTEREST_FIELDS = ("interest_1", "interest_2", "interest_3")

MUTUAL_POINTS = 2
INTEREST_POINTS = 2
COMMUNITY_POINTS = 1



def _clean(value):
    """Return value stripped of surrounding whitespace; None becomes ''."""
    return value.strip() if isinstance(value, str) else ""


def _clean_row(row):
    """Return a copy of a DictReader row with stripped keys and values."""
    return {_clean(key): _clean(val) for key, val in row.items() if key is not None}


def read_users(nodes_file):
    """Read nodes.csv and return {user_id: {display_name, interest_1..3}}."""
    users = {}
    with open(nodes_file, newline="", encoding="utf-8-sig") as f:
        for raw_row in csv.DictReader(f):
            row = _clean_row(raw_row)
            user_id = row.get("user_id", "")
            if not user_id or user_id in users:
                continue
            users[user_id] = {field: row.get(field, "") for field in NODE_FIELDS}
    return users


def make_follow_graph(users, edges_file):
    """Build an nx.DiGraph of users; an edge A -> B means A follows B."""
    graph = nx.DiGraph()
    for user_id, info in users.items():
        graph.add_node(user_id, **{field: info.get(field, "") for field in NODE_FIELDS})

    with open(edges_file, newline="", encoding="utf-8-sig") as f:
        for raw_row in csv.DictReader(f):
            row = _clean_row(raw_row)
            source = row.get("source_user_id", "")
            target = row.get("target_user_id", "")
            if not source or not target or source == target:
                continue
            if source in graph and target in graph:
                graph.add_edge(source, target)
    return graph


def detect_groups(graph):
    """Return communities as a sorted list of sets using greedy modularity."""
    if graph.number_of_nodes() == 0:
        return []
    if graph.number_of_edges() == 0:
        return sorted(({node} for node in graph.nodes), key=min)
    found = nx.algorithms.community.greedy_modularity_communities(graph.to_undirected())
    return sorted((set(c) for c in found), key=min)


def name_of(graph, user_id):
    """Return a user's display name, or their ID if no name is stored."""
    return graph.nodes[user_id].get("display_name", "") or user_id



def interest_set(graph, user_id):
    """Return a user's interests as a set of lowercase, non-blank strings."""
    if user_id not in graph:
        return set()
    interests = set()
    for field in INTEREST_FIELDS:
        value = graph.nodes[user_id].get(field, "").strip().lower()
        if value:
            interests.add(value)
    return interests


def common_follows(graph, user_id, other_id):
    """Return the set of accounts followed by both users."""
    if user_id not in graph or other_id not in graph:
        return set()
    return set(graph.successors(user_id)) & set(graph.successors(other_id))


def group_index(groups):
    """Map each user ID to the index of its community."""
    index = {}
    for number, members in enumerate(groups):
        for user_id in members:
            index[user_id] = number
    return index



def rate_candidate(graph, user_id, other_id, group_map):
    """Return the evidence and score for one candidate, or None if not eligible."""
    if (user_id not in graph or other_id not in graph
            or user_id == other_id
            or graph.has_edge(user_id, other_id)):
        return None

    shared_follows = common_follows(graph, user_id, other_id)
    shared_interests = interest_set(graph, user_id) & interest_set(graph, other_id)
    same_group = int(
        user_id in group_map
        and other_id in group_map
        and group_map[user_id] == group_map[other_id]
    )

    score = (MUTUAL_POINTS * len(shared_follows)
             + INTEREST_POINTS * len(shared_interests)
             + COMMUNITY_POINTS * same_group)

    return {
        "user_id": other_id,
        "score": score,
        "shared_follows": sorted(shared_follows),
        "shared_interests": sorted(shared_interests),
        "same_group": same_group,
        "follows_you": graph.has_edge(other_id, user_id),
    }


def suggest_accounts(graph, user_id, groups, limit=5):
    """Return up to limit ranked follow suggestions for user_id."""
    if user_id not in graph or limit <= 0:
        return []

    group_map = group_index(groups)
    suggestions = []
    for other_id in graph.nodes:
        result = rate_candidate(graph, user_id, other_id, group_map)
        if result is not None and result["score"] > 0:
            suggestions.append(result)

    suggestions.sort(key=lambda s: (
        -s["score"],
        -len(s["shared_follows"]),
        -len(s["shared_interests"]),
        s["user_id"],
    ))
    return suggestions[:limit]


def connection_chain(graph, source_id, target_id):
    """Return one shortest directed follow path, or [] if none exists."""
    if source_id not in graph or target_id not in graph:
        return []
    if source_id == target_id:
        return [source_id]
    try:
        return nx.shortest_path(graph, source=source_id, target=target_id)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []


# ----------------------------------------------------------------------
# Explanations and output
# ----------------------------------------------------------------------

def _join_words(items):
    """Join a list as 'a', 'a and b', or 'a, b and c'."""
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def explain_suggestion(graph, user_id, suggestion):
    """Return a list of plain-English sentences explaining one suggestion."""
    reasons = []

    if suggestion["shared_follows"]:
        names = [name_of(graph, uid) for uid in suggestion["shared_follows"]]
        reasons.append(f"You both follow {_join_words(names)}.")

    if suggestion["shared_interests"]:
        reasons.append(f"You both like {_join_words(suggestion['shared_interests'])}.")

    if suggestion["same_group"]:
        reasons.append("You're in the same community of the network.")

    if suggestion["follows_you"]:
        reasons.append("They already follow you, so following back would make it mutual.")

    path = connection_chain(graph, user_id, suggestion["user_id"])
    if len(path) > 2:
        steps = " -> ".join(name_of(graph, uid) for uid in path)
        reasons.append(f"You can already reach them in {len(path) - 1} steps: {steps}.")
    elif not path:
        reasons.append("No one you follow leads to them yet, so this opens a new part of the network.")

    return reasons


def show_suggestions(graph, user_id, suggestions):
    """Print one user's suggestions with their scores and explanations."""
    print(f"Suggestions for {user_id} - {name_of(graph, user_id)}")
    print()

    if not suggestions:
        print("No suggestions available.")
        print()
        return None

    for rank, item in enumerate(suggestions, start=1):
        other_id = item["user_id"]
        print(f"{rank}. {other_id} - {name_of(graph, other_id)}   (score {item['score']})")
        for reason in explain_suggestion(graph, user_id, item):
            print(f"   - {reason}")
        print()

    return None


def draw_network(graph, communities, output_file="network_visualization.png"):
    """Draw the directed graph colored by community, save it, then show it."""
    community_of = {}
    for index, community in enumerate(communities):
        for node in community:
            community_of[node] = index
    layout_graph = nx.Graph()
    layout_graph.add_nodes_from(graph.nodes)
    for u, v in graph.edges:
        same = community_of.get(u) == community_of.get(v)
        layout_graph.add_edge(u, v, weight=2.0 if same else 0.3)
    pos = nx.spring_layout(layout_graph, seed=42, k=2.0, iterations=300,
                           weight="weight")
    cmap = plt.get_cmap("tab10" if len(communities) <= 10 else "tab20")

    node_list = list(graph.nodes)
    colors = [cmap(community_of.get(node, 0) % cmap.N) for node in node_list]

    fig, ax = plt.subplots(figsize=(12, 9))
    nx.draw_networkx_nodes(graph, pos, nodelist=node_list, node_color=colors,
                           node_size=1200, edgecolors="black", ax=ax)
    nx.draw_networkx_edges(graph, pos, arrows=True, arrowstyle="-|>",
                           arrowsize=18, width=1.2, edge_color="dimgray",
                           node_size=1200, connectionstyle="arc3,rad=0.12",
                           ax=ax)
    nx.draw_networkx_labels(graph, pos, font_size=9, font_weight="bold", ax=ax)

    # Legend: one entry per detected community
    for index, community in enumerate(communities):
        ax.scatter([], [], color=cmap(index % cmap.N), s=120,
                   label=f"Community {index + 1}: " + ", ".join(sorted(community)))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), fontsize=8,
              frameon=False, ncol=1)

    ax.set_title("CircleSuggest Follow Network (A → B means A follows B)\n"
                 "Node colors = detected communities", fontsize=13)
    ax.axis("off")
    plt.tight_layout()
    plt.savefig(output_file, dpi=200, bbox_inches="tight")
    plt.show()


if __name__ == "__main__":
    users = read_users("nodes.csv")
    graph = make_follow_graph(users, "edges.csv")
    groups = detect_groups(graph)

    print(f"Network: {graph.number_of_nodes()} users, {graph.number_of_edges()} follows, "
          f"{len(groups)} communities")
    print()

    for user_id in ["s01", "s12", "s20"]:
        suggestions = suggest_accounts(graph, user_id, groups, limit=5)
        show_suggestions(graph, user_id, suggestions)

    draw_network(graph, groups)
