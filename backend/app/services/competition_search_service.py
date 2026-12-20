"""Competition search service: pluggable real search data sources + mock.

支持的 provider（通过 SEARCH_PROVIDER 配置）：
- searxng: 自建 SearXNG 实例（无需付费凭据，需配置 SEARCH_API_URL）
- tavily:  Tavily Search API（需 SEARCH_API_KEY）
- serpapi: SerpAPI Google 搜索（需 SEARCH_API_KEY）
- bocha:   博查 Web Search API（需 SEARCH_API_KEY）
- generic: 自建/第三方搜索网关，返回 {results: [...]}（需 SEARCH_API_URL）
- mock:    本地示例数据（仅开发调试）

所有 provider 统一输出字段：
title, organizer, level, type, deadline, date, description, official_url, source, provider
（date 为识别到的比赛日期，用于没有报名截止时间时的时间范围筛选兜底）
"""
from abc import ABC, abstractmethod
import asyncio
import html
import logging
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import httpx

from app.core.config import settings


logger = logging.getLogger(__name__)

PROVIDER_LABELS = {
    "searxng": "SearXNG 自建搜索",
    "tavily": "Tavily Search API",
    "serpapi": "SerpAPI (Google)",
    "bocha": "博查 Web Search API",
    "generic": "通用搜索网关",
    "mock": "示例数据（开发用）",
}

COMPETITION_HINTS = (
    "大赛",
    "竞赛",
    "比赛",
    "挑战赛",
    "赛事",
    "赛项",
    "competition",
    "contest",
    "challenge",
    "hackathon",
)


class SearchServiceError(RuntimeError):
    """Raised when the search provider is unavailable or misconfigured."""


# 引擎降级识别：首词截断时通常只剩百科/词典/日历/测速等噪声页
NOISE_DOMAINS = (
    "baike.baidu.com",
    "hanyu.baidu.com",
    "zdic.net",
    "iciba.com",
    "dict.cn",
    "youdao.com",
    "cambridge.org",
    "hydcd.com",
    "cidianwang.com",
    "chazidian.com",
    "rili.com",
    "wannianli",
    "timeanddate.com",
    "calendar",
    "speedtest",
    "fast.com",
    "chinaz.com",
)

NOISE_TITLE_WORDS = (
    "百度百科",
    "汉典",
    "词典",
    "字典",
    "释义",
    "翻译",
    "汉语",
    "成语",
    "万年历",
    "日历",
    "放假",
    "节假日",
    "调休",
    "测速",
    "网速",
    "calendar",
    "dictionary",
)


def _is_noise_result(raw: Dict[str, Any]) -> bool:
    url = str(raw.get("url") or raw.get("link") or "").lower()
    title = str(raw.get("title") or raw.get("name") or "")
    return any(domain in url for domain in NOISE_DOMAINS) or any(
        word in title for word in NOISE_TITLE_WORDS
    )


def evaluate_result_quality(
    keyword: str,
    query: str,
    raw_items: List[Dict[str, Any]],
    normalized: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """判断一批搜索结果是否疑似被引擎降级（只返回首词/噪声页）。"""
    raw_count = len(raw_items)
    normalized_count = len(normalized)
    noise_count = sum(1 for item in raw_items if _is_noise_result(item))
    degraded = False
    reason = ""

    if raw_count >= 5 and normalized_count == 0:
        topic = (keyword or "").strip()
        topic_hits = 0
        if topic:
            for item in raw_items:
                text = f"{item.get('title') or ''} {item.get('content') or item.get('snippet') or ''}"
                if topic in text:
                    topic_hits += 1
        if noise_count / raw_count >= 0.5:
            degraded = True
            reason = (
                f"疑似首词降级：{noise_count}/{raw_count} 条为百科/词典/日历/测速等噪声页"
            )
        elif topic and topic_hits <= raw_count * 0.2:
            degraded = True
            reason = f"结果与关键词「{topic}」基本无关（{raw_count} 条中仅 {topic_hits} 条提及）"
        else:
            first_token = query.strip().split()[0].strip('"') if query.strip() else ""
            if first_token:
                hits = sum(1 for item in raw_items if first_token in str(item.get("title") or ""))
                if hits >= raw_count * 0.8:
                    degraded = True
                    reason = f"结果高度集中在查询首词「{first_token}」"

    return {
        "query": query,
        "raw": raw_count,
        "normalized": normalized_count,
        "degraded": degraded,
        "reason": reason,
    }


class CompetitionSearchService(ABC):
    """Abstract base class for competition search services."""

    provider_name: str = "unknown"

    @abstractmethod
    async def search(self, keyword: str, limit: int = 10, query: Optional[str] = None) -> List[Dict]:
        """Search competitions.

        Args:
            keyword: 用户配置的关键词（用于展示/记录）。
            limit: 返回条数上限。
            query: 实际发送给搜索引擎的查询串，缺省时等于 keyword。

        Returns:
            List of dicts: title, organizer, level, type, deadline,
            description, official_url, source, provider
        """
        ...

    async def search_batch(
        self, keyword: str, limit: int = 10, query: Optional[str] = None
    ) -> tuple[List[Dict], Dict[str, Any]]:
        """Return (items, diagnostics); 默认实现不做降级判断。"""
        items = await self.search(keyword, limit=limit, query=query)
        return items, {
            "query": query or keyword,
            "raw": len(items),
            "normalized": len(items),
            "degraded": False,
            "reason": "",
        }


class MockSearchService(CompetitionSearchService):
    """Mock search service that returns generated data (for development)."""

    provider_name = "mock"

    async def search(self, keyword: str, limit: int = 10, query: Optional[str] = None) -> List[Dict]:
        import hashlib

        seed = hashlib.md5(keyword.encode()).hexdigest()[:8]
        base = int(seed, 16) % 100

        levels = ["国际级", "国家级", "省级", "校级"]
        types = ["CTF", "对抗赛", "实践赛", "作品赛", "创新赛"]

        items = [
            {
                "title": f"2026全国{keyword}创新大赛",
                "organizer": "中国高等教育学会",
                "level": levels[base % 4],
                "type": types[base % 5],
                "deadline": "2026-09-30",
                "description": f"面向全国高校的{keyword}领域创新竞赛，旨在激发大学生创新思维和实践能力。",
                "official_url": "https://example.com/competition/1",
                "source": "教育部官网",
                "provider": self.provider_name,
            },
            {
                "title": f"第六届{keyword}应用挑战赛",
                "organizer": "中国计算机学会",
                "level": levels[(base + 1) % 4],
                "type": types[(base + 1) % 5],
                "deadline": "2026-10-15",
                "description": f"聚焦{keyword}技术应用，鼓励跨学科团队合作，解决实际问题。",
                "official_url": "https://example.com/competition/2",
                "source": "CCF官网",
                "provider": self.provider_name,
            },
            {
                "title": f"2026年{keyword}设计竞赛",
                "organizer": f"教育部高等学校{keyword}类专业教学指导委员会",
                "level": levels[(base + 2) % 4],
                "type": types[(base + 2) % 5],
                "deadline": "2026-08-20",
                "description": f"全国性{keyword}设计竞赛，已连续举办多届，影响力广泛。",
                "official_url": "https://example.com/competition/3",
                "source": "竞赛官网",
                "provider": self.provider_name,
            },
            {
                "title": f"2026国际{keyword}峰会挑战赛",
                "organizer": "IEEE",
                "level": levels[(base + 3) % 4],
                "type": types[(base + 3) % 5],
                "deadline": "2026-11-01",
                "description": f"国际性{keyword}竞赛，与全球顶尖团队同台竞技。",
                "official_url": "https://example.com/competition/4",
                "source": "IEEE官网",
                "provider": self.provider_name,
            },
            {
                "title": f"第{base}届{keyword}创新创业大赛",
                "organizer": "中国互联网协会",
                "level": levels[base % 4],
                "type": types[(base + 5) % 5],
                "deadline": "2026-07-31",
                "description": f"鼓励{keyword}领域的创新创业项目，提供孵化机会和资金支持。",
                "official_url": "https://example.com/competition/5",
                "source": "互联网协会",
                "provider": self.provider_name,
            },
        ]
        return items[:limit]


class HttpSearchService(CompetitionSearchService):
    """Base class for providers queried over HTTP."""

    provider_name = "http"
    default_api_url = ""

    def __init__(self, api_url: str = "", api_key: str = ""):
        self.api_url = (api_url or self.default_api_url).strip()
        self.api_key = (api_key or "").strip()
        self._client: Optional[httpx.AsyncClient] = None

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "CompetitionAutoSearchBot/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _get_client(self) -> httpx.AsyncClient:
        """Reuse one client per batch: creating one is expensive (TLS 上下文初始化)."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=settings.SEARCH_TIMEOUT_SECONDS)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @abstractmethod
    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        """Return raw result items from the upstream API."""

    async def search(self, keyword: str, limit: int = 10, query: Optional[str] = None) -> List[Dict]:
        items, _ = await self.search_batch(keyword, limit=limit, query=query)
        return items

    async def search_batch(
        self, keyword: str, limit: int = 10, query: Optional[str] = None
    ) -> tuple[List[Dict], Dict[str, Any]]:
        limit = max(1, min(int(limit or 10), 50))
        search_query = (query or keyword or "").strip()
        if not search_query:
            return [], {"query": "", "raw": 0, "normalized": 0, "degraded": False, "reason": ""}

        try:
            client = await self._get_client()
            raw_items = await self._fetch(client, search_query, limit)
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:200] if exc.response is not None else ""
            raise SearchServiceError(
                f"{PROVIDER_LABELS.get(self.provider_name, self.provider_name)} 返回 HTTP "
                f"{exc.response.status_code}: {body}"
            ) from exc
        except httpx.HTTPError as exc:
            raise SearchServiceError(f"访问搜索服务失败: {exc}") from exc

        normalized = normalize_items(raw_items, self.provider_name, limit)
        diagnostics = evaluate_result_quality(keyword, search_query, raw_items, normalized)
        return normalized, diagnostics


class SearxngSearchService(HttpSearchService):
    """Query a self-hosted SearXNG instance with the JSON output format."""

    provider_name = "searxng"

    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        if not self.api_url:
            raise SearchServiceError("未配置 SEARCH_API_URL（SearXNG 实例地址）")
        endpoint = self.api_url.rstrip("/")
        if not endpoint.endswith("/search"):
            endpoint = f"{endpoint}/search"
        headers = self._headers()
        if self.api_key:
            # SearXNG limiter 插件使用 X-API-Key 校验
            headers["X-API-Key"] = self.api_key
        response = await client.get(
            endpoint,
            params={
                "q": query,
                "format": "json",
                "language": "zh-CN",
                "safesearch": 0,
                "categories": "general",
            },
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("results") or []


class TavilySearchService(HttpSearchService):
    """Tavily Search API (https://docs.tavily.com)."""

    provider_name = "tavily"
    default_api_url = "https://api.tavily.com/search"

    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            raise SearchServiceError("未配置 SEARCH_API_KEY（Tavily API Key）")
        response = await client.post(
            self.api_url or self.default_api_url,
            json={
                "query": query,
                "max_results": limit,
                "search_depth": "basic",
                "include_answer": False,
                "include_raw_content": False,
            },
            headers=self._headers(),
        )
        response.raise_for_status()
        return response.json().get("results") or []


class SerpApiSearchService(HttpSearchService):
    """SerpAPI Google search (https://serpapi.com)."""

    provider_name = "serpapi"
    default_api_url = "https://serpapi.com/search.json"

    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            raise SearchServiceError("未配置 SEARCH_API_KEY（SerpAPI Key）")
        response = await client.get(
            self.api_url or self.default_api_url,
            params={
                "engine": "google",
                "q": query,
                "num": limit,
                "hl": "zh-cn",
                "api_key": self.api_key,
            },
            headers={"Accept": "application/json", "User-Agent": "CompetitionAutoSearchBot/1.0"},
        )
        response.raise_for_status()
        return response.json().get("organic_results") or []


class BochaSearchService(HttpSearchService):
    """博查 Web Search API (https://bochaai.com)."""

    provider_name = "bocha"
    default_api_url = "https://api.bochaai.com/v1/web-search"

    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            raise SearchServiceError("未配置 SEARCH_API_KEY（博查 API Key）")
        response = await client.post(
            self.api_url or self.default_api_url,
            json={"query": query, "freshness": "noLimit", "summary": True, "count": limit},
            headers=self._headers(),
        )
        response.raise_for_status()
        data = response.json().get("data") or {}
        web_pages = data.get("webPages") or {}
        return web_pages.get("value") or []


class GenericSearchService(HttpSearchService):
    """Generic search gateway: GET SEARCH_API_URL?keyword=&limit= -> {results: [...]}."""

    provider_name = "generic"

    async def _fetch(self, client: httpx.AsyncClient, query: str, limit: int) -> List[Dict[str, Any]]:
        if not self.api_url:
            raise SearchServiceError("未配置 SEARCH_API_URL（搜索网关地址）")
        response = await client.get(
            self.api_url,
            params={"keyword": query, "q": query, "limit": limit},
            headers=self._headers(),
        )
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list):
            return data
        return data.get("results") or []


# ---------------------------------------------------------------------------
# 结果归一化：把各家搜索引擎的原始字段转换为统一结构
# ---------------------------------------------------------------------------


def _first_value(item: Dict[str, Any], keys: tuple) -> Optional[str]:
    for key in keys:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _clean_text(raw: Optional[str], limit: int = 500) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _domain_of(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    try:
        netloc = urlsplit(url).netloc.lower()
    except ValueError:
        return None
    if not netloc:
        return None
    return netloc[4:] if netloc.startswith("www.") else netloc


_EXPLICIT_LEVEL_PATTERNS = (
    ("国际级", r"国际级|国际性"),
    ("国家级", r"国家级|全国性"),
    ("省级", r"省级|市级"),
    ("校级", r"校级"),
)

_TITLE_LEVEL_PATTERNS = (
    ("国际级", r"国际|全球|世界|international|global"),
    ("国家级", r"全国|national"),
    ("省级", r"全省|省赛|省级|市级|市赛|自治区"),
    ("校级", r"校赛|校级"),
)


def _infer_level(title: str, snippet: str) -> Optional[str]:
    """仅根据明确措辞推断级别，识别不到返回 None（不臆造）。"""
    text = f"{title} {snippet}"
    for level, pattern in _EXPLICIT_LEVEL_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return level
    for level, pattern in _TITLE_LEVEL_PATTERNS:
        if re.search(pattern, title, re.IGNORECASE):
            return level
    return None


def _infer_type(text: str) -> Optional[str]:
    if re.search(r"CTF|夺旗|攻防|AWD", text, re.IGNORECASE):
        return "CTF"
    if re.search(r"对抗|擂台", text):
        return "对抗赛"
    if re.search(r"实践|实训|技能", text):
        return "实践赛"
    if re.search(r"作品|设计|创意", text):
        return "作品赛"
    if re.search(r"创新|创业", text):
        return "创新赛"
    return None


_DEADLINE_PATTERNS = (
    re.compile(
        r"(?:报名|提交|申报|截止|截稿|deadline)[^0-9]{0,8}"
        r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})",
        re.IGNORECASE,
    ),
    re.compile(
        r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})\s*(?:日|号)?\s*"
        r"[^0-9]{0,8}(?:截止|截止日期|报名截止|截止报名)"
    ),
)

# 未写年份的报名截止时间（如“报名截止：3月15日”“报名时间：3月1日至3月15日”）
_DEADLINE_MONTH_DAY_PATTERNS = (
    re.compile(
        r"(?:报名截止|报名截止时间|报名截止日期|截止报名|截稿|提交截止|申报截止)"
        r"[^0-9]{0,8}(\d{1,2})\s*[月./-]\s*(\d{1,2})"
    ),
    re.compile(
        r"(?:报名|提交|申报|征稿)(?:时间|日期)[^0-9]{0,12}"
        r"(?:\d{4}\s*[年./-]\s*)?\d{1,2}\s*[月./-]\s*\d{1,2}\s*(?:日|号)?\s*"
        r"(?:—|－|-|至|到)\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})"
    ),
)


# 报名时间是一个区间时（如“报名时间：3月1日至3月15日”），截止时间取区间结束日
_DEADLINE_RANGE_PATTERN = re.compile(
    r"(?:报名|提交|申报|征稿)[^0-9]{0,10}"
    r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})\s*(?:日|号)?\s*"
    r"(?:—|－|-|~|～|至|到)\s*"
    r"(?:(\d{4})\s*[-年./]\s*)?(\d{1,2})\s*[-月./]\s*(\d{1,2})"
)


_YEAR_HINT_PATTERN = re.compile(r"(20\d{2})\s*年")


def _normalize_date_spacing(text: str) -> str:
    """网页常把“2025年11月30日”排成“202 5 年 11 月 30 日”，先去掉数字/日期单位之间的空格。"""
    if not text:
        return ""
    normalized = re.sub(r"(?<=\d)[ \t]+(?=\d)", "", text)
    normalized = re.sub(r"(?<=\d)[ \t]+(?=[年月日号])", "", normalized)
    normalized = re.sub(r"(?<=[年月日号])[ \t]+(?=\d)", "", normalized)
    return normalized


def _year_hint(text: str) -> Optional[int]:
    """取文本里出现的第一个年份，用于补全缺少年份的月/日。"""
    match = _YEAR_HINT_PATTERN.search(text)
    return int(match.group(1)) if match else None


def _infer_month_day_date(
    month: int,
    day: int,
    today: Optional[date] = None,
    year_hint: Optional[int] = None,
) -> Optional[date]:
    """把缺失年份的月/日补成日期：优先用文本里的年份，否则取最近一次未过期太久的年份。"""
    if year_hint:
        try:
            return date(year_hint, month, day)
        except ValueError:
            return None
    today = today or date.today()
    for year in (today.year, today.year + 1):
        try:
            candidate = date(year, month, day)
        except ValueError:
            return None
        if candidate >= today - timedelta(days=90):
            return candidate
    return None


def _extract_deadline(text: str) -> Optional[str]:
    """只识别带有“截止/报名”等上下文的日期，避免把任意日期当截止时间。"""
    text = _normalize_date_spacing(text)
    range_match = _DEADLINE_RANGE_PATTERN.search(text)
    if range_match:
        start_year, start_month, _, end_year, end_month, end_day = range_match.groups()
        year = int(end_year) if end_year else int(start_year)
        if not end_year and int(end_month) < int(start_month):
            year += 1  # 跨年区间（如 12月20日至1月5日）
        try:
            return datetime(year, int(end_month), int(end_day)).strftime("%Y-%m-%d")
        except ValueError:
            pass
    for pattern in _DEADLINE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        year, month, day = (int(part) for part in match.groups())
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            continue
    for pattern in _DEADLINE_MONTH_DAY_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        month, day = (int(part) for part in match.groups())
        inferred = _infer_month_day_date(month, day, year_hint=_year_hint(text))
        if inferred is not None:
            return inferred.strftime("%Y-%m-%d")
    return None


_EVENT_DATE_PATTERNS = (
    re.compile(
        r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})\s*(?:日|号)?\s*(?:前后)?\s*"
        r"(?:正式)?(?:举办|举行|开赛|开幕|比赛|决赛|初赛|颁奖)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:比赛时间|赛事时间|举办时间|开赛时间|比赛日期|赛事日期|活动时间)[：:\s]*"
        r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})",
        re.IGNORECASE,
    ),
)

# 未写年份的比赛日期（如“比赛时间：5月18日”“5月18日举行”）
_EVENT_DATE_MONTH_DAY_PATTERNS = (
    re.compile(
        r"(?:比赛时间|赛事时间|举办时间|开赛时间|比赛日期|赛事日期|活动时间|决赛时间)"
        r"[：:\s]*(\d{1,2})\s*[月./-]\s*(\d{1,2})"
    ),
    re.compile(
        r"(\d{1,2})\s*月\s*(\d{1,2})\s*(?:日|号)?\s*(?:正式)?(?:举办|举行|开赛|开幕)"
    ),
)


def _extract_event_date(text: str) -> Optional[str]:
    """识别“比赛日期”（举办/开赛等语境下的日期），作为没有报名截止时间时的兜底。"""
    text = _normalize_date_spacing(text)
    for pattern in _EVENT_DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        year, month, day = (int(part) for part in match.groups())
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            continue
    for pattern in _EVENT_DATE_MONTH_DAY_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        month, day = (int(part) for part in match.groups())
        inferred = _infer_month_day_date(month, day, year_hint=_year_hint(text))
        if inferred is not None:
            return inferred.strftime("%Y-%m-%d")
    return None


def _extract_organizer(text: str) -> Optional[str]:
    match = re.search(
        r"(?:主办单位|主办方|主办|承办单位|承办)[：:\s]*([^\s，。；、|]{2,40})",
        text,
    )
    if not match:
        return None
    return match.group(1).strip(" ：:，,。")


def _looks_like_competition(title: str, description: str) -> bool:
    text = f"{title} {description}".lower()
    return any(hint in text for hint in COMPETITION_HINTS)


def normalize_items(raw_items: List[Dict[str, Any]], provider: str, limit: int = 10) -> List[Dict]:
    """Normalize arbitrary search-engine items into competition records."""
    results: List[Dict] = []
    seen: set = set()

    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        title = _clean_text(_first_value(raw, ("title", "name")), limit=200)
        url = _first_value(raw, ("url", "link", "href"))
        snippet = _clean_text(
            _first_value(raw, ("snippet", "content", "description", "summary", "text")),
            limit=500,
        )
        if not title:
            continue
        if not _looks_like_competition(title, snippet):
            continue

        key = (url or title).strip().lower()
        if key in seen:
            continue
        seen.add(key)

        combined = f"{title} {snippet}"
        source = _first_value(raw, ("siteName", "source")) or _domain_of(url)
        results.append(
            {
                "title": title,
                "organizer": _extract_organizer(snippet),
                "level": _infer_level(title, snippet),
                "type": _infer_type(combined),
                "deadline": _extract_deadline(combined),
                "date": _extract_event_date(combined),
                "description": snippet or None,
                "official_url": url,
                "source": _clean_text(source, limit=100) or None,
                "provider": provider,
            }
        )
        if len(results) >= limit:
            break

    return results


# ---------------------------------------------------------------------------
# 详情页补全：搜索结果摘要经常没有报名截止/级别，抓一次详情页补齐空字段
# ---------------------------------------------------------------------------

ENRICH_MAX_ITEMS = 20
ENRICH_CONCURRENCY = 4
ENRICH_TIMEOUT_SECONDS = 6.0
ENRICH_MAX_CHARS = 20000

# 详情页兜底：通知里常见“各学院于2026年4月5日前提交材料”这类不带“报名/截止”字样的截止表述
_PAGE_DEADLINE_FALLBACK = re.compile(
    r"(\d{4})\s*[-年./]\s*(\d{1,2})\s*[-月./]\s*(\d{1,2})\s*(?:日|号)?\s*(?:之前|以前|前|截止)"
)

# 同上，但年月日里没有年份（如“于11月20前发送至教务处”）
_PAGE_DEADLINE_MONTH_DAY_FALLBACK = re.compile(
    r"(?:于|截至|截止到?)\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})\s*(?:日|号)?\s*(?:之前|以前|前)"
)


def _extract_page_deadline(text: str) -> Optional[str]:
    text = _normalize_date_spacing(text)
    deadline = _extract_deadline(text)
    if deadline:
        return deadline
    for match in _PAGE_DEADLINE_FALLBACK.finditer(text):
        year, month, day = (int(part) for part in match.groups())
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            continue
    match = _PAGE_DEADLINE_MONTH_DAY_FALLBACK.search(text)
    if match:
        month, day = (int(part) for part in match.groups())
        inferred = _infer_month_day_date(month, day, year_hint=_year_hint(text))
        if inferred is not None:
            return inferred.strftime("%Y-%m-%d")
    return None

_ENRICH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
}


def _apply_page_details(item: Dict[str, Any], text: str) -> None:
    """用详情页正文补全空字段，已有值不覆盖。"""
    if not text:
        return
    if not item.get("deadline"):
        item["deadline"] = _extract_page_deadline(text)
    if not item.get("date"):
        item["date"] = _extract_event_date(text)
    if not item.get("organizer"):
        item["organizer"] = _extract_organizer(text)
    if not item.get("level"):
        for level, pattern in _EXPLICIT_LEVEL_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                item["level"] = level
                break


async def enrich_item_details(
    items: List[Dict[str, Any]],
    max_items: int = ENRICH_MAX_ITEMS,
) -> None:
    """抓取结果详情页，补全报名截止/比赛日期/主办方/级别（就地修改 items）。"""
    candidates = [
        item
        for item in items
        if str(item.get("official_url") or "").startswith("http")
        and (not item.get("deadline") or not item.get("date") or not item.get("organizer"))
    ]
    # 优先补全还没有报名截止时间的条目
    candidates.sort(key=lambda item: bool(item.get("deadline")))
    targets = candidates[:max_items]
    if not targets:
        return

    semaphore = asyncio.Semaphore(ENRICH_CONCURRENCY)

    async with httpx.AsyncClient(
        timeout=ENRICH_TIMEOUT_SECONDS,
        follow_redirects=True,
        headers=_ENRICH_HEADERS,
    ) as client:

        async def fetch(item: Dict[str, Any]) -> None:
            async with semaphore:
                try:
                    response = await client.get(item["official_url"])
                    if response.status_code >= 400:
                        return
                    content_type = response.headers.get("content-type", "").lower()
                    if content_type and "html" not in content_type:
                        return
                    text = _clean_text(response.text, limit=ENRICH_MAX_CHARS)
                except Exception:  # 单个页面失败不影响整体
                    logger.debug("Enrich fetch failed: %s", item.get("official_url"), exc_info=True)
                    return
            _apply_page_details(item, text)

        await asyncio.gather(*(fetch(item) for item in targets), return_exceptions=True)


# ---------------------------------------------------------------------------
# 工厂与配置状态
# ---------------------------------------------------------------------------


def get_active_provider() -> str:
    """Return the effective provider name (USE_MOCK_SEARCH wins for development)."""
    if settings.USE_MOCK_SEARCH:
        return "mock"
    provider = (settings.SEARCH_PROVIDER or "searxng").strip().lower()
    if provider not in PROVIDER_LABELS:
        logger.warning("Unknown SEARCH_PROVIDER '%s', falling back to 'searxng'", provider)
        return "searxng"
    return provider


def provider_status() -> Dict[str, Any]:
    """Describe provider readiness without exposing credentials."""
    provider = get_active_provider()
    configured = True
    missing = []
    if provider == "mock":
        configured = True
    elif provider in {"searxng", "generic"}:
        if not settings.SEARCH_API_URL.strip():
            configured = False
            missing.append("SEARCH_API_URL")
    else:
        if not settings.SEARCH_API_KEY.strip():
            configured = False
            missing.append("SEARCH_API_KEY")
    return {
        "provider": provider,
        "label": PROVIDER_LABELS.get(provider, provider),
        "configured": configured,
        "missing": missing,
        "timeout_seconds": settings.SEARCH_TIMEOUT_SECONDS,
        "result_limit": settings.SEARCH_RESULT_LIMIT,
    }


def get_search_service() -> CompetitionSearchService:
    """Factory: return the configured search service.

    Raises:
        SearchServiceError: 当 provider 未配置或配置不支持时。
    """
    if settings.USE_MOCK_SEARCH:
        logger.info("Using MockSearchService (USE_MOCK_SEARCH=true)")
        return MockSearchService()

    provider = get_active_provider()
    api_url = settings.SEARCH_API_URL
    api_key = settings.SEARCH_API_KEY

    if provider == "mock":
        return MockSearchService()
    if provider == "searxng":
        if not api_url.strip():
            raise SearchServiceError(
                "未配置搜索数据源：请设置 SEARCH_API_URL 指向 SearXNG 实例，"
                "或改用 SEARCH_PROVIDER=tavily/serpapi/bocha 并配置 SEARCH_API_KEY"
            )
        return SearxngSearchService(api_url=api_url, api_key=api_key)
    if provider == "tavily":
        return TavilySearchService(api_url=api_url, api_key=api_key)
    if provider == "serpapi":
        return SerpApiSearchService(api_url=api_url, api_key=api_key)
    if provider == "bocha":
        return BochaSearchService(api_url=api_url, api_key=api_key)
    if provider == "generic":
        if not api_url.strip():
            raise SearchServiceError("未配置搜索数据源：请设置 SEARCH_API_URL（通用搜索网关地址）")
        return GenericSearchService(api_url=api_url, api_key=api_key)

    raise SearchServiceError(f"不支持的搜索数据源：{provider}")
