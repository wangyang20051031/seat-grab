# -*- coding: utf-8 -*-
"""招聘公告判定：只保留「招聘/引才机会」本身，排除过程环节通知与资讯文章。

单一真相源：所有站点抓取结果在 main 汇合处统一过 is_job_ad，
避免各站各自过滤导致规则漂移。

规则：
  1. 标题必须命中「招聘机会信号词」之一（白名单）；
  2. 命中「排除词」之一则丢弃（黑名单，优先级高于白名单）——
     覆盖笔试/面试/成绩/资格复审/体检/考察/公示/递补等过程通知，
     以及银行站的备考资讯文章。
"""
import re

# 招聘机会信号：标题含任一才可能是招聘公告
JOB_SIGNAL = (
    # 招聘动作
    "招聘", "公开招聘", "校园招聘", "社会招聘", "招聘启事", "招聘公告",
    "招引", "招募", "招录", "招考", "考录", "考试录用",
    # 引才
    "引进", "引才", "人才引进", "引进人才", "急需紧缺", "高层次",
    "公费师范生", "青年人才",
    # 选拔/编制
    "遴选", "选调", "选聘", "比选", "竞争性比选",
    # 基层项目/特定岗位
    "三支一扶", "社区民生", "留置看护", "辅警", "就业援助",
    # 其他招聘表述
    "社招", "校招",
)

# 排除词：命中即丢弃（优先级最高）
EXCLUDE_KW = (
    # —— 考试过程环节通知 ——
    "温馨提示", "温馨提醒", "注意事项", "考生须知", "考场", "考点", "准考证",
    "笔试", "面试", "加试", "退费", "查分", "得分",
    "笔试成绩", "面试成绩", "总成绩", "成绩查询", "合格分数线", "最低合格分数线",
    "资格复审",
    "体检", "考察", "政审",
    "公示", "拟聘用", "拟录用", "拟引进", "拟补贴", "拟试用",
    "递补", "入围", "名单",
    "取消岗位", "取消部分岗位", "核减岗位", "取消比选", "达不到开考比例",
    # —— 补贴/考核/举报等非招聘 ——
    "租房补贴", "生活补贴", "体检费", "考核结果", "举报",
    # —— 引才评估环节（已报名后的评估，非新机会）——
    "评估认定", "人岗相适评估", "评估成绩",
    # —— 政府门户非招聘资讯（与招聘词共现时仍排除）——
    "党建", "党日", "廉政", "安全生产", "招商引资", "年度报表",
    "岗位练兵", "技能竞赛", "资格考试", "资格（水平）", "建设工作",
    # —— 银行等备考资讯文章（非公告）——
    "一文读懂", "收好这份", "快来领取", "免费预约", "网申模板",
    "加油包", "无领导", "情况预测", "时间表", "时间节点", "汇总",
    "简历加分", "上岸", "怎么备考", "怎么准备", "时间定了", "最后机会",
)


def is_job_ad(title: str) -> bool:
    """判定标题是否为「招聘机会公告」。"""
    if not title:
        return False
    t = title.strip()
    # 资讯文体：带问号的是答疑/预测文，不是公告
    if "？" in t or "?" in t:
        return False
    if any(k in t for k in EXCLUDE_KW):
        return False
    return any(k in t for k in JOB_SIGNAL)


# ===== 标题补全：列表页常把标题截断为 "..."，导致尾部关键词（如"资格复审"）丢失 =====
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}
_TITLE_TAG_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def _looks_truncated(title: str) -> bool:
    if not title:
        return False
    t = title.rstrip()
    return "…" in t or t.endswith("...") or t.endswith("..")


def enrich_titles(items, timeout: int = 12):
    """对列表页被截断（结尾 ... / …）的标题，抓详情页 <title> 补全。

    目的：让 is_job_ad 能看到完整标题里的尾部排除词（资格复审/总成绩/体检…）。
    best-effort：抓取失败则保留原标题，不影响主流程。原地修改 item.title。
    """
    import html as _html
    import requests
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    for it in items:
        if not _looks_truncated(it.title):
            continue
        try:
            r = requests.get(it.url, headers=_HEADERS, timeout=timeout, verify=False)
            r.encoding = r.apparent_encoding or r.encoding
            m = _TITLE_TAG_RE.search(r.text)
            if not m:
                continue
            full = _html.unescape(_TAG_RE.sub(" ", m.group(1)))
            full = re.sub(r"\s+", " ", full).strip()
            if full:
                it.title = full
        except Exception:
            pass
    return items
