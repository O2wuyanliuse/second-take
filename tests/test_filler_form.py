# -*- coding: utf-8 -*-
"""填表器（E3-0）的用例：DOM 解析＋JSON 规则岛，零 node 依赖、随处可复跑。

落点写码定（方案许 DOM 解析或 node 侧）：本机与 CI 都无 node，故用纯 Python
html.parser 解析 DOM；枚举/禁则/导出列的唯一来源＝filler-rules 数据岛。
行为断言走规则数据：N-V 的 forbid/combo_pattern 用 re 对坏/好样本实测。
"""

import json
import re
from html.parser import HTMLParser

from helpers import REPO

FILLER_REL = "Agent框架/[视图]调度精修填表器.html"
HTML = (REPO / FILLER_REL).read_text(encoding="utf-8")


class _Node:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []
        self.parts = []


class _DOM(HTMLParser):
    VOID = {"meta", "input", "br", "hr", "img", "link"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", [])
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(_Node(tag, attrs))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].parts.append(data)


DOM = _DOM()
DOM.feed(HTML)
DOM.close()

RULES = json.loads(re.search(r'<script[^>]*id="filler-rules"[^>]*>(.*?)</script>', HTML, re.S).group(1))

EXPECTED_ENUM = {
    "镜头运动": ["固定", "推", "拉", "摇", "移", "升", "降"],
    "速度": ["极慢", "慢", "中"],
    "主体运动": ["静止", "微动", "位移"],
    "光变化": ["无", "渐亮", "逐层亮"],
}


def _walk(node):
    yield node
    for child in node.children:
        yield from _walk(child)


def find_all(dom, tag=None, attrs=None):
    out = []
    for n in _walk(dom.root):
        if tag is not None and n.tag != tag:
            continue
        if attrs and any(n.attrs.get(k) != v for k, v in attrs.items()):
            continue
        out.append(n)
    return out


def text_of(node):
    return "".join(node.parts) + "".join(text_of(c) for c in node.children)


def _resolve_neg(pat):
    """R-15：把岛里的 {{NEG}} 占位换成 neg_chars 常量（与 JS negRe 同口径）。"""
    return pat.replace("{{NEG}}", RULES["neg_chars"])


def _hits(rule, text):
    """走真实判定路径（与 validate 同序）：forbid_pattern 优先，否则 forbid 子串；再 combo。"""
    fp = rule.get("forbid_pattern")
    if fp:
        if re.search(_resolve_neg(fp), text):
            return True
    elif any(w in text for w in rule.get("forbid", [])):
        return True
    pat = rule.get("combo_pattern")
    return bool(pat and re.search(_resolve_neg(pat), text))


def test_zero_external_links():
    low = HTML.lower()
    for bad in ("http://", "https://", "src=", "href=", "<link", "@import", "url("):
        assert bad not in low, bad


def test_four_required_columns_and_sections():
    assert RULES["required"] == ["多知道什么", "不承担什么", "判据", "运动六字段"]
    for col in RULES["required"]:
        assert find_all(DOM, "section", {"data-col": col}), col
    for tid in ("f-know", "f-not", "f-criterion"):
        assert find_all(DOM, "textarea", {"id": tid}), tid


def test_export_button_initially_disabled():
    btns = find_all(DOM, "button", {"id": "export"})
    assert len(btns) == 1
    assert "disabled" in btns[0].attrs


def test_enum_options_verbatim_and_single_select():
    for name, want in EXPECTED_ENUM.items():
        spec = RULES["fields"][name]
        assert spec["enum"] == want, name
        sels = find_all(DOM, "select", {"id": spec["id"]})
        assert len(sels) == 1, name
        assert "multiple" not in sels[0].attrs, name
        opts = [text_of(c).strip() for c in sels[0].children if c.tag == "option"]
        assert opts == want, name
    assert "快" not in EXPECTED_ENUM["速度"]


def test_six_fields_hints():
    f = RULES["fields"]
    assert set(f) == {"镜头运动", "镜头起止", "速度", "主体运动", "光变化", "时长"}
    assert f["镜头起止"]["hint"] == "起止都要能对上静态分镜的机位表"
    assert "变化必须在前 2/3 完成" in f["时长"]["hint"]
    assert "≤ 生成上限" in f["时长"]["hint"]
    assert f["速度"]["note"] == "无「快」这个档"
    assert f["镜头运动"]["note"] == "一次只许一个方向"
    assert "起止都要能对上静态分镜的机位表" in HTML
    assert "变化必须在前 2/3 完成" in HTML


def test_nv_rules_catch_bad_samples():
    nv = {r["id"]: r for r in RULES["nv"]}
    assert set(nv) == {"N-V1", "N-V2", "N-V3", "N-V4"}
    assert _hits(nv["N-V1"], "绕转主体一圈")
    assert _hits(nv["N-V1"], "orbit around the subject")
    assert _hits(nv["N-V2"], "推＋摇")
    assert _hits(nv["N-V2"], "升＋移")
    assert _hits(nv["N-V3"], "快推至面部")
    assert _hits(nv["N-V4"], "镜内切光换暖色温")


def test_nv_rules_pass_good_sample():
    good = "机位从全景缓缓推至中近景，主体肩背微动，光渐亮"
    for rule in RULES["nv"]:
        assert not _hits(rule, good), rule["id"]


def test_nv4_color_temp_combo_only():
    """R14-1：N-V4 按小句判否定（人格裁定第三节逐字）——前置小句边界＋小句否定守卫
    （小句含不别未无莫勿没整句不判）＋前缀吞吐（允许镜内/把在动词前）＋动词集含切/变/跳/换(到/至)?、
    调(到/至)、箭头；原外层单字后顾删（与小句守卫重复），色温后窗口排除字符类保留。验收只看表（51 句是尺子）。
    牙1 删小句守卫→不承担色温变化绿变红；牙2 删前缀吞吐→镜内切色温红变绿。"""
    nv4 = next(r for r in RULES["nv"] if r["id"] == "N-V4")
    assert nv4["forbid"] == ["切光"]
    # 必绿 35（人格裁定第四节逐字）
    for s in (
              "色温不变", "色温恒定", "色温一直没变", "色温不要变",
              "色温别乱变", "推到主体，色温恒定", "切换构图，色温不变", "切换到中景，色温恒定",
              "镜内不切到冷色温", "不切色温", "别换色温", "双色温分段",
              "不承担色温变化", "不承担色温变化，只做光比", "不切到冷色温", "不要把色温切到冷",
              "全程不做色温切换", "不承担色温跳变", "不许镜内变色温", "不做暖到冷的色温迁移",
              "不承担冷暖色温切换", "色温保持一致，不做跳变", "不要切到冷色温", "不能切到冷色温",
              "别再变色温", "不要切色温", "不可以切色温", "色调和色温一致",
              "冷色调，色温恒定", "暖色温铺底", "色温别变", "色温不变，主体在动",
              "别切到色温", "未切到色温", "不切到色温",):
        assert not _hits(nv4, s), s
    # 必红 16（人格裁定第四节逐字）
    for s in (
              "色温跳变，主体不动", "色温切到冷，无抖动", "镜内切色温", "色温从暖切到冷",
              "跳到冷色温", "切到冷色温", "镜内色温跳变", "色温由暖切到冷",
              "色温从暖调到冷", "把色温调到冷一点", "色温3200→5600", "色温跳变",
              "色温切变", "色温突变", "色温渐变", "机位横移，色温跳到冷",):
        assert _hits(nv4, s), s


def test_forbid_pattern_clause_negation():
    """R-15：forbid 子串也按小句判否定（与 combo 同一套守卫，字集补禁毋）。走真实判定
    路径：取岛 JSON 的 forbid_pattern/combo_pattern 经 neg_chars 解析交 re（_hits 同 validate 序）。
    必绿 11／必红 5（人格裁定＋增补逐字）。牙①删 N-V4 forbid 守卫→镜内不切光绿变红；
    牙②删 N-V3 forbid 守卫→不要快推绿变红。"""
    nv = {r["id"]: r for r in RULES["nv"]}
    green = [
        ("N-V4", "镜内不切光"), ("N-V4", "不要切光"), ("N-V1", "不绕转"),
        ("N-V1", "镜头不环绕"), ("N-V1", "禁止绕转"), ("N-V3", "不要快推"),
        ("N-V3", "不快推，匀速"), ("N-V4", "不承担什么：镜内不切光"),
        ("N-V4", "禁止切色温"), ("N-V4", "禁止换成冷色温"), ("N-V4", "毋须切光"),
    ]
    for rid, txt in green:
        assert not _hits(nv[rid], txt), (rid, txt)
    red = [
        ("N-V4", "镜内切光"), ("N-V1", "绕转"), ("N-V1", "环绕主体"),
        ("N-V3", "快推"), ("N-V3", "把机位快推上去"),
    ]
    for rid, txt in red:
        assert _hits(nv[rid], txt), (rid, txt)


def test_neg_chars_single_source():
    """R-15/R16-2：否定字集只在岛里一个常量 neg_chars 定义（派生式，不写死第二份字集）。
    从每条 pattern 解析后取守卫字集与窗口类字集，断言都 == RULES['neg_chars']；N-V4 combo
    两处字集都比。将来合法扩字只改岛常量，用例不误红（禁/毋的行为已由必绿三条钉住）。"""
    neg = RULES["neg_chars"]
    island = re.search(r'<script[^>]*id="filler-rules"[^>]*>(.*?)</script>', HTML, re.S).group(1)
    assert island.count(neg) == 1, "否定字集字面量只许出现一次（neg_chars 常量）"
    nv = {r["id"]: r for r in RULES["nv"]}
    guard_re = re.compile(r"\(\?!\[\^，。；、\\n\]\*\[([^\]]+)\]\)")
    window_re = re.compile(r"\[\^，。；、\\n([^\]]+)恒定\]")
    for rid in ("N-V1", "N-V3", "N-V4"):
        assert "{{NEG}}" in nv[rid]["forbid_pattern"], rid
        guards = guard_re.findall(_resolve_neg(nv[rid]["forbid_pattern"]))
        assert guards, rid + " 缺小句守卫字集"
        assert all(g == neg for g in guards), (rid, guards, neg)
    assert "{{NEG}}" in nv["N-V4"]["combo_pattern"]
    combo = _resolve_neg(nv["N-V4"]["combo_pattern"])
    guards = guard_re.findall(combo)
    windows = window_re.findall(combo)
    assert guards and all(g == neg for g in guards), ("combo 守卫字集", guards, neg)
    assert windows and all(w == neg for w in windows), ("combo 窗口类字集", windows, neg)


def test_export_columns_match_mirror_header():
    mir = (REPO / "templates" / "镜表示例.md").read_text(encoding="utf-8")
    header = next(ln for ln in mir.splitlines() if ln.startswith("| 格 |"))
    names = [c.strip() for c in header.strip().strip("|").split("|")]
    assert len(names) == 17, names
    four = ["多知道什么", "不承担什么", "判据", "运动六字段"]
    allowed = set(names) | set(four)
    cols = RULES["export"]["md_columns"]
    assert set(cols) <= allowed, cols
    for must in ["格", "景别", "呈现"] + four:
        assert must in cols, must
    assert RULES["export"]["json_copy"] is True


def test_project_words_absent():
    # 词表不进仓库，包内不按名单查（脱敏由 CI ⑤ 与打包器负责）；这里只钉固定三词。
    words = ["漫剧", "第二口", "本项目"]
    hit = [w for w in words if w in HTML]
    assert not hit, hit


def test_private_paths_absent():
    variants = ["proj-" + "mirror"]
    for sep in (chr(92), "/"):
        variants.append("C:" + sep + "Users" + sep + "02")
        variants.append("D:" + sep + "dev" + sep + "second-take")
    low = HTML.lower()
    hit = [v for v in variants if v.lower() in low]
    assert not hit, hit


def test_header_comment_sanitized():
    assert HTML.lstrip().startswith("<!--")
    head = HTML.split("-->", 1)[0]
    assert "取值来自项目内已定稿的 E3 四栏镜表" in head
    assert "样例见 templates/镜表示例.md" in head
    assert "抽取日期" in head
    assert "只取值不改写" in head


def test_js_single_source():
    js = _exec_script_code(HTML)   # R21-6：读所有可执行 script 拼接，不只第一段
    assert 'getElementById("filler-rules")' in js
    assert "JSON.parse" in js
    for ref in ("RULES.required", "RULES.nv", "RULES.exit_required", "RULES.fields", "RULES.export"):
        assert ref in js, ref
    assert "disabled" in js
    for v in ("极慢", "固定", "渐亮", "逐层亮"):
        assert ('"' + v + '"') not in js, v
    assert "RULES.ids" in js, "collect 须从规则岛 ids 取输入框 id"
    # R-9①-3：id 全集从岛派生（ids 值＋fields[*].id），岛外 JS 一个都不许出现——
    # 写死六 id 的旧断言漏了第七个 f-cap，派生式才钉得住「凡岛里的 id 都不在 JS」。
    all_ids = set(RULES["ids"].values()) | {spec["id"] for spec in RULES["fields"].values()}
    for fid in sorted(all_ids):
        assert fid not in js, "输入框 id 不该在 JS 写死（唯一来源＝规则岛）：" + fid
    # 更狠：岛外 JS 不许任何 f- 开头的引号字面量（防新增 id 又漏网）
    stray = re.findall(r"""["'`]f-[A-Za-z0-9_-]+["'`]""", js)
    assert not stray, "岛外 JS 出现 f- 字面量：" + str(stray)


def test_slot_ledger_registers_filler():
    assert (REPO / FILLER_REL).is_file()
    led = (REPO / "Agent框架" / "插槽挂载.md").read_text(encoding="utf-8")
    row = next(ln for ln in led.splitlines() if ln.startswith("| S3 |"))
    assert FILLER_REL in row, row


def test_export_escapes_cell_structure():
    """R-4/R-9②.2/F10：导出转义的结构断言（不是行为断言）。

    无 node／JS 引擎，CI 与本机都跑不了 escCell 真值，故只钉结构：定义存在、转义
    竖线、换行与孤立回车、null/undefined 归空串、导出路径对每单元格调用它。真值
    端到端是已知弱处（见维护方法），留人工在浏览器里验；不许纯源码串断言冒充行为。
    """
    assert re.search(r"function escCell\(", HTML), "缺 escCell 定义"
    fn = re.search(r"function escCell\(s\)\{.*?\}", HTML, re.S).group(0)
    assert r"/\|/g" in fn, "escCell 须转义竖线"
    assert r"/[\r\n]+/g" in fn, "escCell 须把换行与孤立回车都替换成空格"
    assert re.search(r's\s*==\s*null\s*\?\s*""', fn), "escCell 须把 null/undefined 归空串（返空串），不写字面 undefined"
    assert "escCell(row[c])" in HTML, "导出路径未对单元格套 escCell"


def test_no_local_wordlist_dependency():
    """R-8b/R-9②.1/F4：本文件不依赖本机才有的词表文件。扫的是本测试源码（不是 HTML
    产物）：词表文件名的整词不许出现在源码里——函数名、注释、断言都不写它的字面量，
    needle 现场拼接，避免本用例自己踩中自己。词表不进仓库，包内不按名单查。"""
    src = (REPO / "tests" / "test_filler_form.py").read_text(encoding="utf-8")
    needle = "deny" + "list"
    assert needle not in src, "test_filler_form 不该依赖本机才有的词表文件"


def _scan_string(code, i):
    """R19-1c：单/双引号串扫描，遇未转义换行即止（未闭合按行尾剥，防跨行吞代码）。
    返回串结束后的下标（闭合含引号，未闭合停在换行处）。"""
    q = code[i]
    j, n = i + 1, len(code)
    while j < n:
        c = code[j]
        if c == "\\":
            j += 2; continue
        if c == "\n":
            return j
        if c == q:
            return j + 1
        j += 1
    return n


def _scan_template(code, i):
    """R19-1a：反引号模板串按 ${} 深度解析，嵌套模板递归——里层内容一并剥，
    不留作代码（堵嵌套模板死串假绿）。返回闭合反引号之后的下标。"""
    j, n = i + 1, len(code)
    while j < n:
        c = code[j]
        if c == "\\":
            j += 2; continue
        if c == "`":
            return j + 1
        if c == "$" and j + 1 < n and code[j + 1] == "{":
            j = _scan_template_expr(code, j + 2); continue
        j += 1
    return n


def _scan_template_expr(code, j):
    """R19-1a：模板 ${...} 表达式态，按 } 深度回模板态；内嵌串/嵌套模板递归扫描。
    j 指向 ${ 之后，返回匹配 } 之后的下标。"""
    depth, n = 1, len(code)
    while j < n and depth > 0:
        c = code[j]
        if c == "\\":
            j += 2; continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "`":
            j = _scan_template(code, j); continue
        elif c in ('"', "'"):
            j = _scan_string(code, j); continue
        j += 1
    return j


def _scan_regex(code, i):
    """正则字面量扫描：[...] 字符类内 / 不终止、转义跳过、跨行未闭合返 None。
    闭合后吞 flags。返回结束下标或 None（认不准保守不剥）。"""
    j, n, in_class = i + 1, len(code), False
    while j < n:
        c = code[j]
        if c == "\n":
            return None
        if c == "\\":
            if j + 1 >= n or code[j + 1] == "\n":
                return None   # R21-3.2：反斜杠后是换行＝跨行，保守不剥（防 j+=2 吞掉换行）
            j += 2; continue
        if c == "[":
            in_class = True
        elif c == "]":
            in_class = False
        elif c == "/" and not in_class:
            j += 1
            while j < n and code[j].isalpha():
                j += 1
            return j
        j += 1
    return None


def _regex_start(prev, out, regex_prev):
    """R19-1b／R21-3：/ 是否正则起点——prev 属起点集（补 + - * % ~ ^ > < ) ）或文本首
    （prev=="" 只整段文本开头成立，不随换行重置），或前词是关键字（带词边界，防
    avoid→void／lowercase→case 误认）。值态哨兵不算。prev==")" 须分辨：控制流括号
    if(ok)/re/ 后是正则，分组括号 (a+b)/2 后是除法（R21-3.1，向前找匹配 ( 看前词）。"""
    if prev == ")":
        tail = "".join(out).rstrip()
        depth, k = 0, len(tail) - 1
        while k >= 0:
            if tail[k] == ")":
                depth += 1
            elif tail[k] == "(":
                depth -= 1
                if depth == 0:
                    break
            k -= 1
        if k >= 0 and re.search(r"\b(?:if|while|for|switch|catch|with)$", tail[:k].rstrip()):
            return True
        return False
    if prev == "" or prev in regex_prev:
        return True
    if prev.isalpha():
        tail = "".join(out).rstrip()
        return re.search(r"\b(?:return|typeof|case|delete|void|instanceof|yield|await)\s*$", tail) is not None
    return False


def _js_code_only(code, strip_strings=True):
    """R18-1/R19-1：字符扫描器（拆 helper，各≤80 行）。认双/单引号串、反引号模板串
    （${} 深度递归）、// 与 /* */ 注释、正则字面量（启发式起点集＋词边界关键字）。
    被剥字符替等长空格、换行保留（长度守恒，闭合}仍在列0）。串/正则后 prev 置值态哨兵
    （不可当正则起点）；串遇换行即止。strip_strings=False 保留串/模板/正则但仍先扫描
    跳过（防串内 // 与 /* 被当注释）、只剥注释。三边界见§9。"""
    out = []
    i, n = 0, len(code)
    prev = ""
    regex_prev = set("(,=:[!&|?{};+-*%~^><)")
    sent = "\x01"
    def blank(seg):
        return "".join(c if c == "\n" else " " for c in seg)
    while i < n:
        ch = code[i]
        two = code[i:i + 2]
        if ch in ('"', "'"):
            end = _scan_string(code, i)
            out.append(blank(code[i:end]) if strip_strings else code[i:end])
            i, prev = end, sent; continue
        if ch == "`":
            end = _scan_template(code, i)
            out.append(blank(code[i:end]) if strip_strings else code[i:end])
            i, prev = end, sent; continue
        if two == "//":
            j = code.find("\n", i)
            end = n if j < 0 else j
            out.append(blank(code[i:end])); i = end; continue
        if two == "/*":
            j = code.find("*/", i + 2)
            end = n if j < 0 else j + 2
            out.append(blank(code[i:end])); i = end; continue
        if ch == "/" and _regex_start(prev, out, regex_prev):
            end = _scan_regex(code, i)
            if end is not None:
                out.append(blank(code[i:end]) if strip_strings else code[i:end])
                i, prev = end, sent; continue
        out.append(ch)
        if not ch.isspace():
            prev = ch
        i += 1
    return "".join(out)


def _exec_script_code(html):
    """R21-6：所有可执行 script 按文档顺序拼接（跳 type=application/json 与 src=）。
    浏览器按文档顺序执行、后定义覆盖前定义——只读第一段会漏掉后续 script 里的覆盖
    （变异N：第二段 split("") negRe／O：第二段空壳覆盖）。拼接文本是唯一被检文本。"""
    pat = r'''<script(?![^>]*\btype\s*=\s*["']application/json["'])(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>'''
    scripts = re.findall(pat, html, re.S)
    assert len(scripts) >= 1, "页面至少须有一段可执行 script"
    joined = "\n".join(scripts)
    assert "function validate(d){" in joined, "拼接文本须含 validate 定义（取脚本没取全）"
    return joined

def test_export_map_single_source():
    """R-9③：三列对应（镜头方案←镜头运动／节奏←速度＋时长／机位建议←镜头起止）唯一来源
    ＝岛 export.map，exportRow 按它填、不在 JS 另写一份；三列键都在 md_columns（缺一列红）。"""
    mp = RULES["export"]["map"]
    cols = RULES["export"]["md_columns"]
    # F6：钉精确配对（哪列由哪几个字段填），不只键名——改 map 配对必红
    assert mp == {
        "镜头方案": ["镜头运动"],
        "节奏": ["速度", "时长"],
        "机位建议（参考）": ["镜头起止"],
    }, mp
    for col, srcs in mp.items():
        assert col in cols, col
        assert srcs, col
        for f in srcs:
            assert f in RULES["fields"], (col, f)
    # R12-5b/R13-5：抓 exportRow 函数体，剥 // 与 /* */ 注释＋字符串字面量后真出现
    #    （移进块注释、或写成 var _unused="RULES.export.map" 字符串死变量都必红），不只搜子串
    er = re.search(r"function exportRow\(\)\{(.*?)\n\}", HTML, re.S).group(1)
    er_nc = _js_code_only(er)
    assert "RULES.export.map" in er_nc, "exportRow 函数体须真引用岛 export.map（不是死数据/注释/字符串死变量）"


def test_export_map_dead_forms_rejected():
    """R13-5：/* RULES.export.map */ 块注释与 var _unused="RULES.export.map"; 字符串死变量
    两种写法剥完后都不剩真引用——证明 R12-5b 的牙不是只搜子串（审码 D-2）。"""
    forms = [
        'function exportRow(){\n  /* RULES.export.map */\n  var x = 1;\n}',
        'function exportRow(){\n  var _unused="RULES.export.map";\n  var x = 1;\n}',
    ]
    for src in forms:
        body = re.search(r"function exportRow\(\)\{(.*?)\n\}", src, re.S).group(1)
        cleaned = _js_code_only(body)
        assert "RULES.export.map" not in cleaned, cleaned


def _path_variants(p):
    """F1/R-11b：一条私有路径的四形态，双向替换＋set 去重——原生、正斜杠、反斜杠、
    双反斜杠（JSON 转义）。git rev-parse 在 Windows 返正斜杠，只做「反→正」单向替换
    会让 repo 三形态同串、漏掉反斜杠原生形态，故两个方向都换。双反斜杠形态从基串派生
    （先正→反再翻倍）：正斜杠基串直接翻倍是空操作、会漏 JSON 转义形态（R12-2）。"""
    return {p, p.replace("\\", "/"), p.replace("/", "\\"), p.replace("/", "\\").replace("\\", "\\\\")}


def _local_path_hits(html_text, paths):
    """扫 html_text 里出现的私有路径形态，返回命中列表（空＝干净）。空路径跳过
    （非 git 工作树 repo 为空时，空串 in low 恒真会假红）。"""
    low = html_text.lower()
    hits = []
    for p in paths:
        if not p:
            continue
        for v in _path_variants(p):
            if v.lower() in low:
                hits.append(v)
    return hits


def _repo_root():
    """运行时取仓库根（git rev-parse --show-toplevel），源码不写字面量；取不到返空串。"""
    import subprocess
    from pathlib import Path
    return subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=str(Path(__file__).resolve().parents[1]),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()


def test_no_local_paths_in_html():
    """R-10/F1/R-11b：填表器产物里不许出现本机私有路径（home 目录／仓库根），跑谁机器查谁路径。

    路径运行时取（Path.home()／git rev-parse），源码不写字面量。每条路径查四形态
    （双向替换＋set 去重）：原生分隔符、正斜杠、反斜杠、双反斜杠（JSON 转义后落进
    HTML 的形态）。repo 取不到（非 git 工作树）时跳过该路径——空串 in low 恒真会假红。
    做不到（写明不做）：8.3 短名、UNC、混合分隔符归一——需平台 API 解析短名／枚举网络
    映射，纯字符串比对覆盖不到；产物里本就不该出现这些形态，留 CI 脱敏扫描兜。
    """
    from pathlib import Path
    hits = _local_path_hits(HTML, [str(Path.home()), _repo_root()])
    assert not hits, hits


def test_local_path_scan_catches_both_separator_directions():
    """R-11b：证明仓库根的反斜杠与正斜杠两形态都真查——把仓库根原生反斜杠形态塞进
    HTML 必红，正斜杠形态塞进也必红。git rev-parse 在 Windows 返正斜杠，单向「反→正」
    替换会漏掉反斜杠原生形态（HTML 真出现原生路径正是它），故两头变异都要被逮住。"""
    import pytest
    repo = _repo_root()
    if not repo:
        pytest.skip("非 git 工作树，取不到仓库根")
    back = repo.replace("/", "\\")   # 原生反斜杠形态
    fwd = repo.replace("\\", "/")    # 正斜杠形态
    for form in (back, fwd):
        injected = HTML + "\n<!-- " + form + " -->\n"
        assert _local_path_hits(injected, [repo]), form


def test_path_variants_double_backslash_from_forward_base():
    """R12-2：双反斜杠（JSON 转义）形态须从基串派生——正斜杠基串（git rev-parse 在 Windows
    返正斜杠）先转反斜杠再翻倍；旧第4形态对原生 p 直接翻倍，正斜杠基串时是空操作、漏掉
    JSON 转义形态。合成路径避本机真名。变异：第4形态还原直接翻倍→正斜杠基串双反形态缺→红。"""
    base = "Q:/work/demo"                   # 正斜杠基串（合成，非本机真路径）
    win = base.replace("/", "\\")           # 反斜杠形态
    dbl = win.replace("\\", "\\\\")         # 双反斜杠（JSON 转义）形态
    assert dbl in _path_variants(base), dbl
    injected = HTML + "\n<!-- " + dbl + " -->\n"
    assert _local_path_hits(injected, [base]), dbl
    posix = "/home/u/x"                     # POSIX 基串同理：翻倍形态须被派生
    pdbl = posix.replace("/", "\\").replace("\\", "\\\\")
    assert pdbl in _path_variants(posix), pdbl


def test_filler_chain_structural_closure():
    """F8：无 node 做不了 JS 端到端，改钉链式结构闭环四条——生成上限进岛 ids、
    collect 从岛 ids 取、HTML 有 f-cap 输入框、时长单位是秒。删任一条必红。
    JS 内校验无端到端测试（已知弱处，见维护方法）。"""
    assert "生成上限" in RULES["ids"], "生成上限须登记进规则岛 ids"
    body = re.search(r"function collect\(\)\{(.*?)\n\}", HTML, re.S).group(1)
    assert "Object.keys(RULES.ids)" in body, "collect 须从 RULES.ids 取 id"
    assert find_all(DOM, attrs={"id": "f-cap"}), "缺生成上限输入框 f-cap"
    assert RULES["fields"]["时长"]["unit"] == "秒", "时长单位须为秒"
    # R12-5a/R13-5：钉 validate() 真用「生成上限」做时长上限校验——先剥 // 与 /* */ 注释
    #    （移进注释必红），再用容空格、容单双引号的正则（整删/改写法必红）
    vbody = re.search(r"function validate\(d\)\{(.*?)\n\}", HTML, re.S).group(1)
    vbody = _js_code_only(vbody, strip_strings=False)
    assert re.search(r"d\[\s*[\"']生成上限[\"']\s*\]", vbody), "validate 须从 d 取生成上限"
    assert re.search(r"cap\s*>\s*0\s*&&\s*dur\s*>\s*cap", vbody), "validate 须判时长超生成上限"


def test_negre_definition_real():
    """R16-1 针1／R17／R18／R19-2／R20-1：negRe 是契约函数，body 只许一条 return 表达式。
    先对剥串文本钉记号（空壳死串骗不过），再从「剥注释保留串」文本取函数体钉契约
    （R20-1：行注释里的合法副本骗不过）：整段匹配
    return new RegExp(pat.split(占位{{NEG}}).join(RULES.neg_chars));／反引号0／
    除分隔串引号外无引号／无注释（fullmatch 之后的冗余断言）。R21-1：js 与 raw_src 都断言
    negRe 定义只此一处＋禁 negRe= 赋值覆盖。变异 C/D/F/G/H/I/J/K/L/M＋人格两载体→红。"""
    js = _js_code_only(_exec_script_code(HTML))
    # R21-1：negRe 只许定义一处（变异K：双声明后浏览器用后者、契约取前者＝假绿）＋禁赋值覆盖（变异L）
    assert js.count("function negRe(pat){") == 1, "negRe 只许定义一处（变异K：双声明后覆盖）"
    assert "negRe =" not in js and "negRe=" not in js, "negRe 只许函数声明，不许被赋值覆盖（变异L）"
    m = re.search(r"function negRe\(pat\)\{(.*?)\n?\}", js, re.S)
    assert m, "缺 negRe 定义（变异 C：删整行）"
    body = m.group(1)
    assert "RULES.neg_chars" in body, "negRe 须从岛常量 neg_chars 取字集（变异 D：空壳死串）"
    assert "split" in body and "join" in body, "negRe 须 split/join 解析 {{NEG}} 占位"
    # R19-2／R20-1：从「只剥注释、保留字符串」文本取契约函数体——行注释里的合法副本被剥掉
    #    不再骗过 raw_m（变异J）；保留字符串故真函数 split("{{NEG}}") 引号仍在，fullmatch 可判。
    #    } 后空格+换行/EOF 收，避 {{NEG}} 里 } 提前闭合。
    raw_src = _js_code_only(_exec_script_code(HTML), strip_strings=False)
    assert raw_src.count("function negRe(pat){") == 1, "negRe 原文只许定义一处（变异K）"
    raw_m = re.search(r"function negRe\(pat\)\{(.*?)\}[ \t]*(?:\n|$)", raw_src, re.S)
    assert raw_m, "缺 negRe 原文函数体"
    rbody = raw_m.group(1)
    body_re = r"""return\s+new\s+RegExp\(\s*pat\.split\(\s*(["'])\{\{NEG\}\}\1\s*\)\.join\(\s*RULES\.neg_chars\s*\)\s*\)\s*;"""
    assert re.fullmatch(body_re, rbody.strip()), "negRe body 只许一条 return new RegExp(pat.split(占位).join(RULES.neg_chars)); 表达式（人格两载体/加语句必红）"
    assert rbody.count("`") == 0, "negRe body 不许反引号（嵌套模板载体）"
    no_sep = re.sub(r"""(["'])\{\{NEG\}\}\1""", "", rbody)
    assert not any(q in no_sep for q in ('"', "'", "`")), "除分隔串引号外不许任何引号（死串载体）"
    assert "//" not in rbody and "/*" not in rbody, "negRe body 不许注释"

def test_validate_nv_dispatch_order():
    """R16-1 针2／R17-3：validate 的 nv 循环依序 negRe(forbid_pattern)→else if(forbid)→negRe(combo)。
    被检文本先剥注释再剥字符串字面量——三串写进死串骗不过（真 validate 里那三串不在字符串内，
    位置关系不变）。变异 B（else if 改 if）／E（三串死串＋new RegExp(p)）→ 本针红。"""
    js = _js_code_only(_exec_script_code(HTML))
    vbody = re.search(r"function validate\(d\)\{(.*?)\n\}", js, re.S).group(1)
    a = vbody.find("negRe(rule.forbid_pattern)")
    b = vbody.find("else if (rule.forbid)")
    c = vbody.find("negRe(rule.combo_pattern)")
    assert a >= 0 and b >= 0 and c >= 0, ("nv 分派三针缺位", a, b, c)
    assert a < b < c, "nv 分派须依序 forbid_pattern→else if forbid→combo：" + str((a, b, c))


def test_no_raw_regexp_on_patterns():
    """R16-1 针3：全文不许 new RegExp(rule.forbid_pattern)/new RegExp(rule.combo_pattern)——
    必须经 negRe 解析 {{NEG}}，直接 new RegExp 会让占位退化成 ASCII 类、守卫全失效。
    变异 A（negRe 换回 new RegExp）→ 本针红。对剥注释后文本。"""
    js = _js_code_only(_exec_script_code(HTML))
    assert "new RegExp(rule.forbid_pattern)" not in js, "forbid_pattern 须经 negRe，不许直接 new RegExp"
    assert "new RegExp(rule.combo_pattern)" not in js, "combo_pattern 须经 negRe，不许直接 new RegExp"

def test_js_code_only_keeps_real_code():
    """R18-4／R19-3：扫描器不吃真代码——对真 HTML 剥完仍含关键结构（全文含 function(el){／
    updateGate();，是全文子串非真锚），防整段吞代码致针反向误红/恒真。删任一分支（反引号/正则）→合成靶红，守卫仍须绿。"""
    js = _js_code_only(_exec_script_code(HTML))
    needles = (
        "function negRe(pat){", "function validate(d){", "RULES.neg_chars",
        "else if (rule.forbid)", "negRe(rule.forbid_pattern)", "negRe(rule.combo_pattern)",
        "RULES.export.map", "cap > 0 && dur > cap", "function(el){", "updateGate();",
    )
    for needle in needles:
        assert needle in js, needle


def _eq_len_newlines(src, out):
    """R19-4 等长不变量：输出输入同长、换行位置一致。"""
    assert len(out) == len(src), (len(src), len(out))
    assert [k for k, c in enumerate(src) if c == "\n"] == [k for k, c in enumerate(out) if c == "\n"]


def test_js_code_only_synthetic_targets():
    """R19-4：合成靶直接喂扫描器（不靠全量绿）。必被吃／必保留／等长不变量／两态。"""
    BT = "`"
    eaten = [
        "var x = " + BT + "RULES.neg_chars split join" + BT + ";",
        "var x = " + BT + "a${ " + BT + "dead" + BT + " }b" + BT + ";",
        "var x = /dead/;",
        "var x = 1 + /dead/;",
        "if (a) /dead/.test(b);",
        "var x = 1; // dead",
        "var x = 1; /* dead */",
    ]
    for src in eaten:
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        assert "dead" not in out and "RULES.neg_chars" not in out, (src, out)
    kept = [
        ("avoid / 2 / 3", ["avoid", "/ 2 / 3"]),
        ('return "a" / 2 / 3', ["return", "/ 2 / 3"]),
        ("function f(){ return 1; }", ["function f(){", "return 1;"]),
        ("var x = (a+b) / 2 / 3;", ["var x = (a+b)", "/ 2 / 3;"]),   # R21-3.1：分组括号后是除法，不许误剥
    ]
    for src, needles in kept:
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        for nd in needles:
            assert nd in out, (src, nd, out)
    false_cases = [
        ('var s = "http://x"; var y = 1;', ["http://x", "var y = 1;"]),
        ('var s = "a/*b*/c"; var y = 1;', ["a/*b*/c", "var y = 1;"]),
    ]
    for src, needles in false_cases:
        out = _js_code_only(src, strip_strings=False)
        _eq_len_newlines(src, out)
        for nd in needles:
            assert nd in out, (src, nd, out)
        out_t = _js_code_only(src)
        _eq_len_newlines(src, out_t)
        assert "http://x" not in out_t and "a/*b*/c" not in out_t
    # R21-3.4：六个起点 - * % ~ ^ > < 逐项证 /dead/ 被剥（删任一起点→该靶红）＋等长不变量
    for op in "-*%~^><":
        src = "var x = 1 " + op + " /dead/;"
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        assert "dead" not in out, (op, src, out)
    # R21-3.2：正则起点含 反斜杠+换行＝跨行未闭合，保守不剥，原样保留
    cross = "var x = /a" + chr(92) + chr(10) + "b/;"
    out = _js_code_only(cross)
    _eq_len_newlines(cross, out)
    assert out == cross, (cross, out)


def test_negre_dead_carriers_rejected(monkeypatch):
    """R19-2／R20-2／R21-2／R21-6：人格两载体（嵌套模板／加号后正则）＋体外死串对照＋变异J
    （行注释合法副本＋真 split("")）＋K 双声明／L 赋值覆盖／M 死语句＋N/O 第二段 script
    覆盖（split("")／空壳），注入后针1 必红。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    BT = "`"
    real = 'function negRe(pat){ return new RegExp(pat.split("{{NEG}}").join(RULES.neg_chars)); }'
    dead = 'pat.split("{{NEG}}").join(RULES.neg_chars)'
    split_empty = 'function negRe(pat){ return new RegExp(pat.split("").join(RULES.neg_chars)); }'
    carriers = [
        "function negRe(pat){ var _k = " + BT + "a${ " + BT + dead + BT + " }b" + BT + "; return new RegExp(pat); }",
        "function negRe(pat){ var _k = 1 + /" + dead + "/.source.length; return new RegExp(pat); }",
        "function negRe(pat){ return new RegExp(pat); } var _doc = '" + dead + "';",
        "// " + real + "\n" + split_empty,   # R20-2 变异J：行注释合法副本＋真函数 split("")
        real + "\n" + "function negRe(pat){ return new RegExp(pat); }",   # R21-2 K：双声明后覆盖
        real + "\n" + "negRe = function(pat){ return new RegExp(pat); };",   # R21-2 L：赋值覆盖
        'function negRe(pat){ var x = 1; return new RegExp(pat.split("{{NEG}}").join(RULES.neg_chars)); }',   # R21-2 M：死语句（R19-2 fullmatch 抓）
    ]
    base_html = HTML   # R20-2：每个载体都对原始 HTML 替换——monkeypatch 逐轮改 mod.HTML，
    assert real in base_html   #    若直接读 HTML 会累积上一轮替换、real 已不在，后续载体（含J）落空
    for carrier in carriers:
        mutated = base_html.replace(real, carrier)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod.test_negre_definition_real()
    # R21-6 变异N/O：</body> 前追加第二段可执行 script（浏览器后定义覆盖前定义，只读第一段会漏）
    for second in (
        '<script>\nfunction negRe(pat){ return new RegExp(pat.split("").join(RULES.neg_chars)); }\n</script>\n</body>',   # N
        '<script>\nfunction negRe(pat){ return new RegExp(pat); }\n</script>\n</body>',   # O：空壳覆盖
    ):
        mutated = base_html.replace("</body>", second)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod.test_negre_definition_real()
