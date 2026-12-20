"""比赛推荐检索的时间范围筛选。

口径（与前端选项一一对应）：
- 每条检索结果取"生效日期"：报名截止时间（deadline）优先，没有截止时间时用比赛日期（date）兜底；
- 预设范围 one_month / half_year / one_year：以今天为起点向后推算对应月份，形成闭区间；
- 自定义范围 custom：使用用户选择的起止日期（含首尾两天）；
- 生效日期缺失或不在区间内的结果不返回（无法判断时不臆测）。

另外提供「可参赛性」过滤（filter_upcoming_items）：丢弃赛后报道、
已过期（报名截止/比赛日期已过）以及无日期且不含前瞻信号的条目。
"""
from datetime import date, datetime
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

TIME_RANGE_VALUES = ("one_month", "half_year", "one_year", "custom")

TIME_RANGE_MONTHS = {
    "one_month": 1,
    "half_year": 6,
    "one_year": 12,
}

DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d")


def parse_date(value: Any) -> Optional[date]:
    """把截止日期/比赛日期字符串解析成 date，无法识别时返回 None。"""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        for candidate in (text, text[:10]):
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def add_months(base: date, months: int) -> date:
    """按自然月向后推算，月末自动裁剪（如 1月31日 + 1 个月 = 2月28/29日）。"""
    month_index = base.month - 1 + months
    year = base.year + month_index // 12
    month = month_index % 12 + 1
    for day in (base.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return date(year, month, 1)


def resolve_window(
    time_range: Optional[str],
    start_date: Any = None,
    end_date: Any = None,
    today: Optional[date] = None,
) -> Optional[Tuple[date, date]]:
    """把前端参数解析为闭区间 [start, end]；未传 time_range 时返回 None（不过滤）。"""
    if not time_range:
        return None
    if time_range not in TIME_RANGE_VALUES:
        raise ValueError(f"不支持的时间范围：{time_range}")

    if time_range == "custom":
        start = parse_date(start_date)
        end = parse_date(end_date)
        if not start or not end:
            raise ValueError("自定义时间范围需要同时选择开始日期和结束日期")
        if start > end:
            raise ValueError("开始日期不能晚于结束日期")
        return start, end

    base = today or date.today()
    return base, add_months(base, TIME_RANGE_MONTHS[time_range])


def item_effective_date(item: Dict[str, Any]) -> Optional[date]:
    """报名截止时间优先，没有截止时间时用比赛日期兜底。"""
    return parse_date(item.get("deadline")) or parse_date(item.get("date"))


def filter_items(
    items: Iterable[Dict[str, Any]],
    window: Optional[Tuple[date, date]],
) -> List[Dict[str, Any]]:
    """按时间范围过滤检索结果；window 为 None 时原样返回。"""
    results = list(items)
    if window is None:
        return results
    start, end = window
    filtered: List[Dict[str, Any]] = []
    for item in results:
        effective = item_effective_date(item)
        if effective is None:
            continue
        if start <= effective <= end:
            filtered.append(item)
    return filtered


# ---------------------------------------------------------------------------
# 可参赛性过滤：只要"还能报名 / 即将开始 / 公开征集"的信息，丢弃赛后报道与过期信息
# ---------------------------------------------------------------------------

# 强赛后信号：出现即视为赛后报道
POST_EVENT_SIGNALS = (
    "落幕",
    "闭幕",
    "收官",
    "圆满",
    "成功举办",
    "成功举行",
    "顺利举办",
    "顺利举行",
    "圆满结束",
    "落下帷幕",
    "赛后",
    "赛事回顾",
    "精彩回顾",
    "活动回顾",
    "获奖名单",
    "获奖结果",
    "获奖公示",
    "颁奖典礼",
    "颁奖仪式",
    "顺利召开",
    "成功召开",
    "总结大会",
    "活动总结",
    "赛事总结",
    "大赛总结",
    "结果公布",
    "成绩公示",
    "名单公示",
    "报名已结束",
    "报名结束",
    "报名已截止",
    "报名通道已关闭",
    "学院新闻",
    "校园新闻",
    "活动新闻",
    "系部新闻",
    "新闻动态",
)

# 中性动词：需要结合时态判断，前瞻语境（报名/通知/征集/启动/即将…）下属于预告
EVENT_VERBS = ("举行", "召开", "举办", "开赛", "开幕")

# 前瞻信号：说明信息是"还没结束/还在征集"的
PROSPECTIVE_SIGNALS = (
    "报名",
    "征集",
    "启动",
    "通知",
    "公告",
    "即将",
    "招募",
    "申报",
    "选拔",
    "参赛",
    "预报名",
    "将于",
    "定于",
    "拟于",
)

# 明显不是比赛信息的噪声页（题库、试题、课程等）
NON_COMPETITION_SIGNALS = (
    "题库",
    "试题",
    "真题",
    "答案",
    "刷题",
    "试卷",
    "范文",
    "课件",
    "教材",
    "网课",
    "指南",
    "入门",
    "攻略",
    "备考",
    "培训",
)

# 标题里至少要出现比赛类字样，避免把平台首页/汇总博客当比赛信息
COMPETITION_TITLE_HINTS = (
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


def _contains_any(text: str, words: Iterable[str]) -> bool:
    return any(word in text for word in words)


def has_prospective_signal(text: str) -> bool:
    """是否包含"仍在报名/即将开始/公开征集"这类前瞻信号。"""
    return _contains_any(text or "", PROSPECTIVE_SIGNALS)


def is_post_event(title: Any, description: Any = "") -> bool:
    """判断是否为赛后报道。

    - 出现"落幕/圆满/成功举办/获奖名单"等强赛后信号 → 赛后；
    - 只出现"举行/召开/举办"这类中性动词时，若同时带报名/通知/征集等前瞻信号，
      视为赛事预告（如"关于举办2026年XX大赛的通知"），否则视为赛后报道。
    """
    text = f"{title or ''} {description or ''}"
    if not text.strip():
        return False
    if _contains_any(text, POST_EVENT_SIGNALS):
        return True
    # “在XX大学举办/举行”这类带地点的完成态表述，且无“将于/即将”等未来说法 → 赛后报道
    title_text = (title or "").strip()
    if re.search(r"(?:在|于)[^，。；、]{2,20}(?:举办|举行|召开)", title_text) and not _contains_any(
        title_text, ("将于", "即将", "拟于", "预计")
    ):
        return True
    if _contains_any(text, EVENT_VERBS):
        return not has_prospective_signal(text)
    return False


def rejection_reason(item: Dict[str, Any], today: Optional[date] = None) -> Optional[str]:
    """返回不可入库的原因；可保留时返回 None。"""
    today = today or date.today()
    title = item.get("title") or ""
    description = item.get("description") or ""
    text = f"{title} {description}"

    if _contains_any(text, NON_COMPETITION_SIGNALS):
        return "non_competition"
    if is_post_event(title, description):
        return "post_event"

    deadline = parse_date(item.get("deadline"))
    event_date = parse_date(item.get("date"))
    if deadline is not None and deadline < today:
        return "deadline_expired"
    if event_date is not None and event_date < today:
        return "event_passed"
    # 没有任何日期时，只保留带前瞻信号（报名/征集/通知/即将…）且标题像比赛的信息
    if deadline is None and event_date is None:
        if not has_prospective_signal(text):
            return "no_date_no_signal"
        if not _contains_any(title, COMPETITION_TITLE_HINTS):
            return "no_date_no_signal"
    return None


def filter_upcoming_items(
    items: Iterable[Dict[str, Any]],
    today: Optional[date] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """过滤掉赛后/过期/无法判断的条目，返回 (保留列表, 各原因丢弃数量)。"""
    kept: List[Dict[str, Any]] = []
    dropped: Dict[str, int] = {}
    for item in items:
        reason = rejection_reason(item, today=today)
        if reason is None:
            kept.append(item)
        else:
            dropped[reason] = dropped.get(reason, 0) + 1
    return kept, dropped
