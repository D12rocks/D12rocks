"""Load a contribution calendar from GraphQL, the public page, or a JSON file."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .model import COLOR_LEVEL, Calendar, Day, level_from_count

GRAPHQL_URL = "https://api.github.com/graphql"
CONTRIB_URL = "https://github.com/users/{login}/contributions"
USER_AGENT = "d12rocks-contribution-field"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
            color
          }
        }
      }
    }
  }
}
"""


class FetchError(RuntimeError):
    pass


def calendar_from_json(payload: dict) -> Calendar:
    days = [
        Day(
            date=item["date"],
            count=int(item["count"]),
            weekday=int(item["weekday"]),
            week=int(item["week"]),
            level=int(item["level"]),
        )
        for item in payload["days"]
    ]
    return Calendar(
        login=payload.get("login", "D12rocks"),
        days=days,
        reported_total=payload.get("total"),
    )


def calendar_to_json(calendar: Calendar) -> dict:
    return {
        "login": calendar.login,
        "total": calendar.total,
        "days": [
            {
                "date": day.date,
                "count": day.count,
                "weekday": day.weekday,
                "week": day.week,
                "level": day.level,
            }
            for day in calendar.days
        ],
    }


def load_json(path: str) -> Calendar:
    with open(path, encoding="utf-8") as handle:
        return calendar_from_json(json.load(handle))


def _request(url: str, *, data: bytes | None = None, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise FetchError(f"{url} returned {exc.code}: {detail}") from exc


def fetch_graphql(login: str, token: str) -> Calendar:
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    raw = _request(
        GRAPHQL_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("errors"):
        message = payload["errors"][0].get("message", "graphql error")
        raise FetchError(message)
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise FetchError(f"no GitHub user named {login}")
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days: list[Day] = []
    max_count = 0
    for week_index, week in enumerate(calendar["weeks"]):
        for item in week["contributionDays"]:
            count = int(item["contributionCount"])
            max_count = max(max_count, count)
            color = (item.get("color") or "").lower()
            known = COLOR_LEVEL.get(color)
            days.append(
                Day(
                    date=item["date"],
                    count=count,
                    weekday=int(item["weekday"]),
                    week=week_index,
                    level=0 if count <= 0 else (known if known is not None else -1),
                )
            )
    resolved: list[Day] = []
    for day in days:
        level = day.level
        if level < 0:
            level = level_from_count(day.count, max_count)
        resolved.append(
            Day(day.date, day.count, day.weekday, day.week, level)
        )
    return Calendar(login=login, days=resolved, reported_total=int(calendar["totalContributions"]))


def fetch_html(login: str) -> Calendar:
    raw = _request(
        CONTRIB_URL.format(login=login),
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    html = raw.decode("utf-8", "replace")
    cells: dict[str, dict] = {}
    for match in re.finditer(r"<td\b([^>]*)>", html):
        attrs = match.group(1)
        if "data-date" not in attrs:
            continue

        def take(name: str, source: str = attrs) -> str | None:
            found = re.search(rf'{name}="([^"]*)"', source)
            return found.group(1) if found else None

        ident = take("id") or ""
        parts = ident.split("-")
        if len(parts) < 2 or not parts[-1].isdigit() or not parts[-2].isdigit():
            continue
        cells[ident] = {
            "date": take("data-date"),
            "level": int(take("data-level") or 0),
            "weekday": int(parts[-2]),
            "week": int(parts[-1]),
            "count": 0,
        }
    if not cells:
        raise FetchError("public contribution page had no calendar cells")
    for match in re.finditer(r'<tool-tip\b([^>]*)>(.*?)</tool-tip>', html, re.S):
        ident = re.search(r'for="([^"]+)"', match.group(1))
        if not ident or ident.group(1) not in cells:
            continue
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group(2))).strip()
        count_match = re.search(r"(\d+)\s+contribution", text)
        if count_match:
            cells[ident.group(1)]["count"] = int(count_match.group(1))
        elif text.lower().startswith("no contribution"):
            cells[ident.group(1)]["count"] = 0
    days = [
        Day(
            date=cell["date"],
            count=cell["count"] if cell["count"] or cell["level"] == 0 else cell["level"],
            weekday=cell["weekday"],
            week=cell["week"],
            level=cell["level"],
        )
        for cell in cells.values()
        if cell["date"]
    ]
    days.sort(key=lambda day: day.date)
    if not days:
        raise FetchError("could not parse contribution days")
    return Calendar(login=login, days=days, reported_total=sum(day.count for day in days))


def load_calendar(login: str, token: str | None = None, source_file: str | None = None) -> tuple[Calendar, str]:
    if source_file:
        return load_json(source_file), f"file:{source_file}"
    token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    errors: list[str] = []
    if token:
        try:
            return fetch_graphql(login, token), "graphql"
        except FetchError as exc:
            errors.append(f"graphql: {exc}")
    try:
        return fetch_html(login), "html"
    except FetchError as exc:
        errors.append(f"html: {exc}")
    detail = "; ".join(errors) or "no source available"
    raise FetchError(f"could not load contributions for {login} ({detail})")


def _graphql(token: str, query: str, variables: dict) -> dict:
    body = json.dumps({"query": query, "variables": variables}).encode()
    raw = _request(
        GRAPHQL_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("errors"):
        raise FetchError(payload["errors"][0].get("message", "graphql error"))
    return payload.get("data") or {}


def fetch_profile(login: str, token: str) -> dict:
    """Public profile totals: every contribution year, owned repos, and language bytes.

    The default Actions token reads public contributions and public repositories.
    Private contributions showed up as restrictedContributionsCount when the token
    can see them; a zero there means the public calendar is the whole story.
    """
    if not token:
        raise FetchError("GITHUB_TOKEN is required to build the stats cards")
    overview = _graphql(
        token,
        """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection { contributionYears }
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
              totalCount
              nodes {
                stargazerCount
                languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                  edges { size node { name } }
                }
              }
            }
          }
        }
        """,
        {"login": login},
    )
    user = overview.get("user")
    if not user:
        raise FetchError(f"no GitHub user named {login}")
    years = user["contributionsCollection"]["contributionYears"]
    if not years:
        years = [__import__("datetime").date.today().year]
    aliases = []
    for year in years:
        aliases.append(
            f"""
            y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z", to: "{year}-12-31T23:59:59Z") {{
              contributionCalendar {{ weeks {{ contributionDays {{ date contributionCount }} }} }}
              totalCommitContributions
              totalIssueContributions
              totalPullRequestContributions
              restrictedContributionsCount
            }}
            """
        )
    history = _graphql(token, "query($login: String!) { user(login: $login) { " + "\n".join(aliases) + " } }", {"login": login})
    owner = history["user"]
    days: dict[str, int] = {}
    commits = prs = issues = restricted = 0
    for year in years:
        block = owner[f"y{year}"]
        commits += int(block["totalCommitContributions"])
        prs += int(block["totalPullRequestContributions"])
        issues += int(block["totalIssueContributions"])
        restricted += int(block["restrictedContributionsCount"])
        for week in block["contributionCalendar"]["weeks"]:
            for item in week["contributionDays"]:
                days[item["date"]] = max(days.get(item["date"], 0), int(item["contributionCount"]))
    languages: dict[str, int] = {}
    stars = 0
    nodes = user["repositories"]["nodes"]
    for repo in nodes:
        stars += int(repo["stargazerCount"])
        for edge in repo["languages"]["edges"]:
            languages[edge["node"]["name"]] = languages.get(edge["node"]["name"], 0) + int(edge["size"])
    return {
        "days": days,
        "commits": commits,
        "prs": prs,
        "issues": issues,
        "restricted": restricted,
        "repos": int(user["repositories"]["totalCount"]),
        "stars": stars,
        "languages": sorted(languages.items(), key=lambda item: item[1], reverse=True),
    }


def dump_calendar(calendar: Calendar, path: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(calendar_to_json(calendar), handle, indent=2)
        handle.write("\n")
