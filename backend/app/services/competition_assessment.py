"""比赛研判：用规则/关键词启发式判断是否适合高校、赛道、届次与往届参考。

原则：
- 只基于标题/摘要里出现的措辞判断，不臆测；
- 拿不准时给出「待人工确认」，而不是强行下结论；
- 明显面向中小学/幼儿园等非高校场景的条目判为「不适合高校」，由调用方丢弃。
"""
import re
from datetime import date
from typing import Any, Dict, Optional

# 高校场景的核心信号
HIGHER_ED_CORE = (
    "高校",
    "大学",
    "学院",
    "本科",
    "高职",
    "高专",
    "职业院校",
    "职业大学",
    "在校生",
    "大学生",
    "研究生",
    "教指委",
    "教育部",
    "教育厅",
    "教育局",
    "教务",
    "校赛",
    "校内",
    "校园",
)

TEACHER_TRACK = (
    "教师",
    "教职工",
    "师资",
    "教学能力",
    "教学创新",
    "青年教师",
    "教师组",
    "教师赛道",
    "教学团队",
    "教研室",
)

STUDENT_TRACK = (
    "大学生",
    "学生组",
    "学生赛道",
    "本科生",
    "研究生",
    "高职学生",
    "在校生",
    "学生",
)

EDU_TRACK = (
    "教育",
    "教学",
    "课程",
    "教改",
    "产教融合",
    "协同育人",
    "人才培养",
    "育人",
)

# 明确面向中小学/学前等非高校场景（且没有高校信号时判为不适合）
K12_ONLY = (
    "中小学",
    "幼儿园",
    "学前",
    "少儿",
    "小学生",
    "初中",
    "高中",
    "中学生",
    "小学",
)

# 仅面向企业/社会人群（且没有高校信号时判为不适合）
NON_HIGHER_ONLY = ("企业组", "职工组", "社会组", "行业职工", "工匠杯")

SUITABLE = "适合高校"
REVIEW = "待人工确认"
UNSUITABLE = "不适合高校"

_CN_DIGITS = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}

_EDITION_PATTERN = re.compile(r"第\s*([0-9一二三四五六七八九十百零〇两]+)\s*届")
_YEAR_PATTERN = re.compile(r"(20\d{2})")


def _cn_number(text: str) -> Optional[int]:
    """把「十」「二十三」「一百零五」这类中文数字转成整数，失败返回 None。"""
    if text.isdigit():
        return int(text)
    if not text or any(ch not in _CN_DIGITS and ch not in "十百" for ch in text):
        return None
    total, section, number = 0, 0, 0
    for ch in text:
        if ch in _CN_DIGITS:
            number = _CN_DIGITS[ch]
        elif ch == "十":
            section += (number or 1) * 10
            number = 0
        elif ch == "百":
            section += (number or 1) * 100
            number = 0
    total += section + number
    return total or None


def parse_edition(text: str) -> tuple[Optional[str], Optional[int]]:
    """识别届次，返回（展示文本, 届数）。"""
    match = _EDITION_PATTERN.search(text)
    if match:
        raw = match.group(1)
        number = _cn_number(raw)
        return f"第{raw}届", number
    if "首届" in text:
        return "首届", 1
    return None, None


def parse_edition_year(text: str, today: Optional[date] = None) -> Optional[int]:
    """识别最近一届年份：取文本里出现的最大的合理年份。"""
    today = today or date.today()
    years = [int(y) for y in _YEAR_PATTERN.findall(text)]
    years = [y for y in years if today.year - 30 <= y <= today.year + 2]
    return max(years) if years else None


def _hits(text: str, words) -> list:
    return [w for w in words if w in text]


def _join_unique(parts) -> str:
    seen, result = set(), []
    for part in parts:
        if part and part not in seen:
            seen.add(part)
            result.append(part)
    return " · ".join(result)


def assess_item(
    item: Dict[str, Any],
    audience: str = "teacher",
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """研判单条检索结果，返回可入库的研判字段。"""
    today = today or date.today()
    title = str(item.get("title") or "")
    description = str(item.get("description") or "")
    text = f"{title} {description}"

    higher_hits = _hits(text, HIGHER_ED_CORE)
    teacher_hits = _hits(text, TEACHER_TRACK)
    student_hits = _hits(text, STUDENT_TRACK)
    edu_hits = _hits(text, EDU_TRACK)
    k12_hits = _hits(text, K12_ONLY)
    non_higher_hits = _hits(text, NON_HIGHER_ONLY)

    has_teacher = bool(teacher_hits)
    has_student = bool(student_hits)

    # 结论：有高校信号 → 适合；只有中小学/企业组信号 → 不适合；其余待确认
    if higher_hits:
        suitability = SUITABLE
    elif k12_hits or non_higher_hits:
        suitability = UNSUITABLE
    else:
        suitability = REVIEW

    track_parts = []
    if has_teacher:
        track_parts.append("教师赛道")
    if has_student:
        track_parts.append("学生赛道")
    if edu_hits:
        track_parts.append("教育/教学赛道")
    if any(word in text for word in ("高校", "大学", "学院")):
        track_parts.append("高校组")
    track_info = " · ".join(track_parts) if track_parts else "未识别赛道"

    edition, edition_number = parse_edition(text)
    # 年份优先取标题（标题里的年份才是本届年份），标题没有再用摘要兜底
    edition_year = parse_edition_year(title, today=today) or parse_edition_year(description, today=today)
    deadline = item.get("deadline")
    event_date = item.get("date")

    # 往届参考：识别到的最近届年份早于今年，且没有未来日期
    future_date = False
    for value in (deadline, event_date):
        if not value:
            continue
        try:
            parsed = date.fromisoformat(str(value)[:10])
        except ValueError:
            continue
        if parsed >= today:
            future_date = True
            break
    is_past_reference = bool(edition_year and edition_year < today.year and not future_date)

    if audience == "student":
        audience_fit = "学生赛道" if has_student else ("教师赛道为主" if has_teacher else "待确认")
    else:
        audience_fit = "教师赛道" if has_teacher else ("学生赛道为主" if has_student else "待确认")

    basis_parts = []
    if higher_hits:
        basis_parts.append("命中高校信号：" + "、".join(higher_hits[:4]))
    if k12_hits:
        basis_parts.append("命中非高校信号：" + "、".join(k12_hits[:3]))
    if teacher_hits:
        basis_parts.append("教师相关：" + "、".join(teacher_hits[:3]))
    if student_hits:
        basis_parts.append("学生相关：" + "、".join(student_hits[:3]))
    if edu_hits:
        basis_parts.append("教育/教学：" + "、".join(edu_hits[:3]))
    if edition:
        basis_parts.append(f"届次：{edition}")
    if edition_year:
        basis_parts.append(f"最近届年份：{edition_year}")
    if deadline:
        basis_parts.append(f"报名截止：{deadline}")
    elif event_date:
        basis_parts.append(f"比赛日期：{event_date}")
    else:
        basis_parts.append("未识别到报名截止/比赛日期")
    if is_past_reference:
        basis_parts.append("往届信息，仅作参考")
    elif edition_year == today.year and not deadline and not event_date:
        basis_parts.append("年份为今年，报名/比赛日期未识别，可人工核对")
    elif suitability == REVIEW:
        basis_parts.append("未命中明确高校/赛道措辞，待人工确认")

    return {
        "suitability": suitability,
        "track_info": track_info,
        "edition": edition,
        "edition_year": edition_year,
        "is_past_reference": is_past_reference,
        "audience_fit": audience_fit,
        "assessment_basis": "；".join(basis_parts)[:1000],
    }


def is_obviously_unsuitable(assessment: Dict[str, Any]) -> bool:
    return assessment.get("suitability") == UNSUITABLE


def competition_key(title: str) -> str:
    """把标题归一化成赛事名，用于把不同届次归到同一比赛。"""
    name = str(title or "")
    name = re.sub(r"[（(【\[].*?[)）】\]]", " ", name)
    name = re.sub(r"20\d{2}\s*[-—~至]\s*(?:20)?\d{2}\s*年?(?:度)?", " ", name)
    name = re.sub(r"20\d{2}\s*年?(?:度)?", " ", name)
    name = re.sub(r"第\s*[0-9一二三四五六七八九十百零〇两]+\s*届", " ", name)
    name = name.replace("首届", " ")
    for prefix in ("关于举办", "关于组织参加", "关于组织", "关于", "举办"):
        name = name.replace(prefix, " ")
    name = name.replace("通知", " ").replace("公告", " ")
    name = re.sub(r"[\s\-—_|·•:：,，。.、/\\]+", "", name)
    name = re.sub(r"(的|等|暨|及)$", "", name)
    return name[:40]
