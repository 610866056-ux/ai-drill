import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, Protocol


class BaseScoutAdapter(Protocol):
    name: str
    source_type: str

    def fetch(self, niche: str, limit: int, timeout_seconds: float) -> list[dict[str, Any]]:
        ...


_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub(" ", text or "").replace("\n", " ").strip()


def _fetch_url(url: str, timeout_seconds: float, user_agent: str) -> str:
    req = urllib.request.Request(
        url=url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json, application/xml, text/xml, text/plain",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
        return response.read().decode("utf-8", errors="replace")


@dataclass
class RSSFeedAdapter:
    feed_urls: list[str]
    name: str = "rss_feeds"
    source_type: str = "rss"
    user_agent: str = "AI-Drill-Scout/0.1"

    def fetch(self, niche: str, limit: int, timeout_seconds: float) -> list[dict[str, Any]]:
        if not self.feed_urls:
            return []

        per_feed = max(1, limit // max(1, len(self.feed_urls)))
        items: list[dict[str, Any]] = []

        for feed_url in self.feed_urls:
            try:
                xml_text = _fetch_url(feed_url, timeout_seconds=timeout_seconds, user_agent=self.user_agent)
                root = ET.fromstring(xml_text)
            except (urllib.error.URLError, ET.ParseError, TimeoutError, ValueError):
                continue

            # RSS style
            for node in root.findall(".//channel/item"):
                if len(items) >= limit:
                    break
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip() or feed_url
                desc = _strip_html(node.findtext("description") or "")
                if not title:
                    continue
                items.append(
                    {
                        "source": f"rss:{urllib.parse.urlparse(feed_url).netloc}",
                        "source_url": feed_url,
                        "source_type": self.source_type,
                        "title": title,
                        "text": desc or title,
                        "url": link,
                    }
                )
                if len(items) % per_feed == 0:
                    break

            # Atom style fallback
            atom_ns = {"atom": "http://www.w3.org/2005/Atom"}
            if len(items) < limit:
                for entry in root.findall(".//atom:entry", atom_ns):
                    if len(items) >= limit:
                        break
                    title = (entry.findtext("atom:title", default="", namespaces=atom_ns) or "").strip()
                    summary = _strip_html(entry.findtext("atom:summary", default="", namespaces=atom_ns) or "")
                    link_node = entry.find("atom:link", atom_ns)
                    link = link_node.get("href") if link_node is not None else feed_url
                    if not title:
                        continue
                    items.append(
                        {
                            "source": f"rss:{urllib.parse.urlparse(feed_url).netloc}",
                            "source_url": feed_url,
                            "source_type": self.source_type,
                            "title": title,
                            "text": summary or title,
                            "url": link or feed_url,
                        }
                    )
                    if len(items) % per_feed == 0:
                        break

        return items[:limit]


@dataclass
class RedditForumAdapter:
    subreddits: list[str]
    name: str = "reddit_forum"
    source_type: str = "forum"
    user_agent: str = "AI-Drill-Scout/0.1"

    def fetch(self, niche: str, limit: int, timeout_seconds: float) -> list[dict[str, Any]]:
        if not self.subreddits:
            return []

        per_sub = max(1, limit // max(1, len(self.subreddits)))
        items: list[dict[str, Any]] = []

        for subreddit in self.subreddits:
            try:
                endpoint = f"https://www.reddit.com/r/{subreddit}/new.json?limit={per_sub}"
                raw_text = _fetch_url(endpoint, timeout_seconds=timeout_seconds, user_agent=self.user_agent)
                payload = json.loads(raw_text)
            except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
                continue

            children = payload.get("data", {}).get("children", [])
            for child in children:
                if len(items) >= limit:
                    break
                data = child.get("data", {})
                title = (data.get("title") or "").strip()
                text = (data.get("selftext") or "").strip()
                permalink = data.get("permalink") or ""
                url = f"https://www.reddit.com{permalink}" if permalink else data.get("url")
                if not title or not url:
                    continue
                items.append(
                    {
                        "external_id": data.get("id"),
                        "source": f"reddit:r/{subreddit}",
                        "source_url": f"https://www.reddit.com/r/{subreddit}/",
                        "source_type": self.source_type,
                        "title": title,
                        "text": text or title,
                        "url": url,
                    }
                )

        return items[:limit]


@dataclass
class HackerNewsApiAdapter:
    name: str = "hn_algolia"
    source_type: str = "public_api"
    user_agent: str = "AI-Drill-Scout/0.1"

    def fetch(self, niche: str, limit: int, timeout_seconds: float) -> list[dict[str, Any]]:
        query = urllib.parse.quote_plus(niche.strip() or "market pain")
        endpoint = f"https://hn.algolia.com/api/v1/search?query={query}&tags=story&hitsPerPage={max(1, limit)}"
        try:
            raw_text = _fetch_url(endpoint, timeout_seconds=timeout_seconds, user_agent=self.user_agent)
            payload = json.loads(raw_text)
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
            return []

        items: list[dict[str, Any]] = []
        for hit in payload.get("hits", []):
            title = (hit.get("title") or hit.get("story_title") or "").strip()
            text = (hit.get("story_text") or hit.get("comment_text") or title).strip()
            direct_url = (hit.get("url") or "").strip()
            object_id = str(hit.get("objectID") or "").strip()
            item_url = direct_url or (f"https://news.ycombinator.com/item?id={object_id}" if object_id else "")
            if not title or not item_url:
                continue
            items.append(
                {
                    "external_id": object_id or None,
                    "source": "hackernews:algolia",
                    "source_url": "https://hn.algolia.com/api",
                    "source_type": self.source_type,
                    "title": title,
                    "text": _strip_html(text),
                    "url": item_url,
                }
            )
            if len(items) >= limit:
                break

        return items


@dataclass
class V2EXHotAdapter:
    name: str = "v2ex_hot"
    source_type: str = "local_forum"
    user_agent: str = "AI-Drill-Scout/0.1"

    def fetch(self, niche: str, limit: int, timeout_seconds: float) -> list[dict[str, Any]]:
        endpoint = "https://www.v2ex.com/api/topics/hot.json"
        try:
            raw_text = _fetch_url(endpoint, timeout_seconds=timeout_seconds, user_agent=self.user_agent)
            payload = json.loads(raw_text)
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
            return []

        if not isinstance(payload, list):
            return []

        items: list[dict[str, Any]] = []
        for topic in payload:
            if not isinstance(topic, dict):
                continue
            title = str(topic.get("title") or "").strip()
            content = str(topic.get("content") or topic.get("content_rendered") or "").strip()
            topic_id = str(topic.get("id") or "").strip()
            if not title:
                continue
            url = f"https://www.v2ex.com/t/{topic_id}" if topic_id else "https://www.v2ex.com/"
            items.append(
                {
                    "external_id": topic_id or None,
                    "source": "v2ex:hot",
                    "source_url": "https://www.v2ex.com/api/topics/hot.json",
                    "source_type": self.source_type,
                    "title": title,
                    "text": _strip_html(content) or title,
                    "url": url,
                }
            )
            if len(items) >= limit:
                break

        return items
