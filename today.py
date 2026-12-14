"""Fetches GitHub stats via GraphQL and renders dark_mode.svg & light_mode.svg."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import profile_config as cfg

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"
CACHE_FILE = Path("cache/stats.json")
SVG_HEIGHT = 608
ASCII_X = 24
ASCII_Y_START = 36
RIGHT_Y_START = 36
RIGHT_LINE_HEIGHT = 16.5


def compute_uptime(birthday_str: str, today: dt.date | None = None) -> str:
    """Return 'X years' from birthday_str (YYYY-MM-DD)."""
    today = today or dt.date.today()
    born = dt.date.fromisoformat(birthday_str)
    if born > today:
        return "0 years"

    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return "1 year" if years == 1 else f"{years} years"


def graphql_query(query: str, variables: dict, token: str) -> dict:
    """Execute a GitHub GraphQL request using only Python stdlib."""
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{cfg.GITHUB_USERNAME}-readme-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]


def fetch_github_stats(username: str, token: str) -> dict:
    """Fetch user stats, commit totals, and LOC across owned repositories."""
    repos_query = """
    query($login: String!, $cursor: String) {
      user(login: $login) {
        id
        repositories(ownerAffiliations: [OWNER], first: 100, after: $cursor) {
          totalCount
          pageInfo {
            hasNextPage
            endCursor
          }
          nodes {
            nameWithOwner
            isFork
            primaryLanguage {
              name
            }
            defaultBranchRef {
              target {
                ... on Commit {
                  oid
                }
              }
            }
          }
        }
        repositoriesContributedTo(
          first: 1
          includeUserRepositories: true
          contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]
        ) {
          totalCount
        }
      }
    }
    """

    repo_nodes: list[dict] = []
    cursor: str | None = None
    user_id = ""
    owned_total = 0
    contributed_total = 0

    while True:
        user_data = graphql_query(repos_query, {"login": username, "cursor": cursor}, token)["user"]
        user_id = user_data["id"]
        contributed_total = user_data["repositoriesContributedTo"]["totalCount"]

        repos_info = user_data["repositories"]
        owned_total = repos_info["totalCount"]
        repo_nodes.extend(repos_info["nodes"])

        if not repos_info["pageInfo"]["hasNextPage"]:
            break
        cursor = repos_info["pageInfo"]["endCursor"]

    lang_counts = Counter(
        node["primaryLanguage"]["name"]
        for node in repo_nodes
        if node.get("primaryLanguage") and node["primaryLanguage"].get("name")
    )
    top_langs = ", ".join(lang for lang, _ in lang_counts.most_common(2)) or "C++, Python"
    contributed = max(owned_total, contributed_total)

    cached_repos: dict = {}
    if CACHE_FILE.exists():
        try:
            cached_repos = json.loads(CACHE_FILE.read_text(encoding="utf-8")).get("repos", {})
        except (OSError, json.JSONDecodeError):
            cached_repos = {}

    loc_query = """
    query($owner: String!, $name: String!, $authorId: ID!, $cursor: String) {
      repository(owner: $owner, name: $name) {
        defaultBranchRef {
          target {
            ... on Commit {
              history(first: 100, author: {id: $authorId}, after: $cursor) {
                pageInfo {
                  hasNextPage
                  endCursor
                }
                edges {
                  node {
                    additions
                    deletions
                  }
                }
              }
            }
          }
        }
      }
    }
    """

    new_cache_repos: dict = {}
    total_add = 0
    total_del = 0

    for node in repo_nodes:
        repo_name = node["nameWithOwner"]
        branch = node.get("defaultBranchRef")
        if not branch or not branch.get("target"):
            continue
        head_oid = branch["target"]["oid"]

        cached = cached_repos.get(repo_name)
        if cached and cached.get("oid") == head_oid:
            repo_add = cached["add"]
            repo_del = cached["del"]
        else:
            owner, name = repo_name.split("/", 1)
            repo_add = 0
            repo_del = 0
            loc_cursor = None
            try:
                while True:
                    loc_data = graphql_query(
                        loc_query,
                        {"owner": owner, "name": name, "authorId": user_id, "cursor": loc_cursor},
                        token,
                    )
                    repo_obj = loc_data.get("repository") or {}
                    branch_obj = repo_obj.get("defaultBranchRef") or {}
                    target_obj = branch_obj.get("target") or {}
                    history = target_obj.get("history")
                    if not history:
                        break
                    for edge in history["edges"]:
                        repo_add += edge["node"]["additions"]
                        repo_del += edge["node"]["deletions"]
                    if not history["pageInfo"]["hasNextPage"]:
                        break
                    loc_cursor = history["pageInfo"]["endCursor"]
            except (urllib.error.URLError, TimeoutError, RuntimeError):
                continue

        new_cache_repos[repo_name] = {"oid": head_oid, "add": repo_add, "del": repo_del}
        total_add += repo_add
        total_del += repo_del

    stats = {
        "repos": owned_total,
        "contributed": contributed,
        "top_langs": top_langs,
        "loc_add": total_add,
        "loc_del": total_del,
    }

    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(
        json.dumps({"stats": stats, "repos": new_cache_repos}, indent=2),
        encoding="utf-8",
    )
    return stats


def load_cached_or_default_stats() -> dict:
    """Load stats from local cache if available, otherwise fall back to DEFAULT_STATS."""
    if CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if "stats" in data:
                return data["stats"]
        except (OSError, json.JSONDecodeError):
            pass
    return dict(cfg.DEFAULT_STATS)


def format_kv_spans(
    key: str, value: str, width: int, leading_dot: bool = True
) -> list[tuple[str, str]]:
    """Build (css_class, text) spans for a single dot-leader key/value line."""
    prefix = ". " if leading_dot else ""
    label = f"{key}: "
    dots_count = max(2, width - len(prefix) - len(label) - len(value) - 1)
    spans: list[tuple[str, str]] = []
    if leading_dot:
        spans.append(("dot", ". "))
    spans.extend([
        ("key", label),
        ("dot", "." * dots_count),
        ("text", " "),
        ("value", value),
    ])
    return spans


def format_split_kv_spans(
    left_key: str,
    left_val: str,
    right_key: str,
    right_val: str,
    width: int,
) -> list[tuple[str, str]]:
    """Build spans for a two-column stat row separated by ' | '."""
    left_width = (width - 3) // 2 + 7
    right_width = width - 3 - left_width
    left_spans = format_kv_spans(left_key, left_val, left_width, leading_dot=True)
    right_spans = format_kv_spans(right_key, right_val, right_width, leading_dot=False)
    return left_spans + [("text", " | ")] + right_spans


def format_loc_spans(loc_add: int, loc_del: int, width: int) -> list[tuple[str, str]]:
    """Build spans for the Lines of Code row with green ++ and red -- counters."""
    loc_total = loc_add - loc_del
    total_str = f"{loc_total:,}"
    add_str = f"{loc_add:,}++"
    del_str = f"{loc_del:,}--"
    plain_value = f"{total_str} ( {add_str}, {del_str} )"
    prefix = ". "
    label = "Lines of Code: "
    dots_count = max(2, width - len(prefix) - len(label) - len(plain_value) - 1)
    return [
        ("dot", prefix),
        ("key", label),
        ("dot", "." * dots_count),
        ("text", " "),
        ("value", total_str),
        ("text", " ( "),
        ("add", add_str),
        ("text", ", "),
        ("del", del_str),
        ("text", " )"),
    ]


def section_divider(title: str, width: int) -> list[tuple[str, str]]:
    """Build a Neofetch-style section divider line."""
    prefix = f"- {title} "
    dashes = "-" * max(2, width - len(prefix))
    return [("header", prefix), ("dot", dashes)]


def build_right_lines(stats: dict) -> list[list[tuple[str, str]]]:
    """Assemble all lines for the right-hand info block."""
    w = cfg.RIGHT_COL_WIDTH
    uptime = compute_uptime(cfg.BIRTHDAY)

    header_prefix = f"{cfg.TERMINAL_HEADER} "
    header_dashes = "-" * max(2, w - len(header_prefix))
    lines: list[list[tuple[str, str]]] = [
        [("header", header_prefix), ("dot", header_dashes)],
        [],
    ]

    for key, val in cfg.SYSTEM_INFO:
        lines.append(format_kv_spans(key, val.format(uptime=uptime), w))

    lines.append([])
    for key, val in cfg.LANGUAGES_INFO:
        lines.append(format_kv_spans(key, val, w))

    lines.append([])
    for key, val in cfg.FOCUS_INFO:
        lines.append(format_kv_spans(key, val, w))

    lines.append([])
    lines.append(section_divider("Professional", w))
    for key, val in cfg.PROFESSIONAL_INFO:
        lines.append(format_kv_spans(key, val, w))

    lines.append([])
    lines.append(section_divider("Contact", w))
    for key, val in cfg.CONTACT_INFO:
        lines.append(format_kv_spans(key, val, w))

    lines.append([])
    lines.append(section_divider("GitHub Stats", w))

    repos_val = f"{stats['repos']} {{Contributed: {stats['contributed']}}}"
    top_langs = stats.get("top_langs", "C++, Python")
    lines.append(format_split_kv_spans("Repos", repos_val, "Top Langs", top_langs, w))

    lines.append(format_loc_spans(stats["loc_add"], stats["loc_del"], w))
    return lines


def render_svg(theme_name: str, ascii_lines: list[str], right_lines: list[list[tuple[str, str]]]) -> str:
    """Render a complete SVG string for the given theme ('dark' or 'light')."""
    t = cfg.THEMES[theme_name]

    num_lines = max(1, len(ascii_lines))
    max_cols = max((len(line) for line in ascii_lines), default=44)

    # Fit image.txt verbatim on the left side matching the right-column height
    target_box_w = 450.0
    target_box_h = 544.0
    ascii_font_size = min(13.5, target_box_w / (max_cols * 0.602))
    ascii_line_height = min(22.0, target_box_h / num_lines)
    ascii_font_size = max(5.5, min(ascii_font_size, ascii_line_height * 1.12))

    ascii_rendered_w = max_cols * ascii_font_size * 0.602
    right_x = round(ASCII_X + ascii_rendered_w + 26)
    right_font_size = 13.0
    right_rendered_w = cfg.RIGHT_COL_WIDTH * right_font_size * 0.602
    svg_width = max(1040, round(right_x + right_rendered_w + 24))

    ascii_tspans = []
    for idx, line in enumerate(ascii_lines):
        y = ASCII_Y_START + idx * ascii_line_height
        escaped = html.escape(line, quote=False)
        ascii_tspans.append(
            f'    <tspan x="{ASCII_X}" y="{y:.1f}">{escaped}</tspan>'
        )

    right_text_elems = []
    for idx, spans in enumerate(right_lines):
        if not spans:
            continue
        y = RIGHT_Y_START + idx * RIGHT_LINE_HEIGHT
        span_markup = "".join(
            f'<tspan class="{cls}">{html.escape(text, quote=False)}</tspan>'
            for cls, text in spans
        )
        right_text_elems.append(
            f'    <text x="{right_x}" y="{y:.1f}" xml:space="preserve">{span_markup}</text>'
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" font-family="'DejaVu Sans Mono', 'Consolas', 'Liberation Mono', 'Courier New', monospace" width="{svg_width}px" height="{SVG_HEIGHT}px" viewBox="0 0 {svg_width} {SVG_HEIGHT}" font-size="{right_font_size:.0f}px">
  <style>
    .ascii {{ fill: {t['ascii']}; font-size: {ascii_font_size:.2f}px; }}
    .key {{ fill: {t['key']}; font-weight: 600; }}
    .value {{ fill: {t['value']}; }}
    .dot {{ fill: {t['dot']}; }}
    .text {{ fill: {t['text']}; }}
    .header {{ fill: {t['header']}; font-weight: 700; }}
    .add {{ fill: {t['add']}; font-weight: 600; }}
    .del {{ fill: {t['del']}; font-weight: 600; }}
  </style>
  <rect width="{svg_width - 2}" height="{SVG_HEIGHT - 2}" x="1" y="1" rx="15" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>
  <text class="ascii" xml:space="preserve">
{chr(10).join(ascii_tspans)}
  </text>
  <g>
{chr(10).join(right_text_elems)}
  </g>
</svg>
"""


def generate_all_svgs(stats: dict) -> None:
    """Write both dark_mode.svg and light_mode.svg using image.txt verbatim."""
    ascii_lines = Path(cfg.ASCII_ART_PATH).read_text(encoding="utf-8").splitlines()
    right_lines = build_right_lines(stats)

    for theme_name, out_file in (("dark", "dark_mode.svg"), ("light", "light_mode.svg")):
        svg_content = render_svg(theme_name, ascii_lines, right_lines)
        Path(out_file).write_text(svg_content, encoding="utf-8")
        print(f"Generated {out_file}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Update GitHub profile Neofetch SVGs.")
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Render SVGs from cached/default stats without calling GitHub API.",
    )
    args = parser.parse_args()

    os.chdir(Path(__file__).resolve().parent)

    if args.render_only:
        stats = load_cached_or_default_stats()
    else:
        token = os.environ.get("ACCESS_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("No ACCESS_TOKEN or GITHUB_TOKEN found; rendering with cached/default stats.")
            stats = load_cached_or_default_stats()
        else:
            try:
                stats = fetch_github_stats(cfg.GITHUB_USERNAME, token)
            except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
                print(f"GitHub API fetch failed ({exc}); falling back to cached/default stats.")
                stats = load_cached_or_default_stats()

    generate_all_svgs(stats)


if __name__ == "__main__":
    main()
