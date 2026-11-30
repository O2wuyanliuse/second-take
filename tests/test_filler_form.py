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


# R23-3：载体与靶提成模块级常量＋元守卫（删任一载体/靶→元守卫红，堵删循环全量照绿）
OPS = "-*%~^><"
_BT = "`"
_NEGRE_REAL = 'function negRe(pat){ return new RegExp(pat.split("{{NEG}}").join(RULES.neg_chars)); }'
_NEGRE_DEAD = 'pat.split("{{NEG}}").join(RULES.neg_chars)'
_NEGRE_EMPTY = 'function negRe(pat){ return new RegExp(pat.split("").join(RULES.neg_chars)); }'
_NEGRE_SHELL = 'function negRe(pat){ return new RegExp(pat); }'
# R24-4：T7 跨行模板死串／T8 同行未闭合正则后死串——体内 RULES.export.map 剥完不得再出现
T7_SRC = "var t = " + _BT + "alpha" + chr(10) + "RULES.export.map" + chr(10) + "beta" + _BT + "; var keep = 1;"
T8_SRC = 'var d = {} / 2; var u = "RULES.export.map"; var keep = 1;'
# R25-3：未闭合正则（+ 后 / 起点、同行无闭合）不消费按除号 i+1——下游死串仍须被剥、真代码保留
UNCLOSED_SRC = 'var a = 1 + / 2; var u = "RULES.export.map"; var keep = 1;'
# R26-2：多行未闭合靶——正则起点后换行才到下游死串。单行靶走同行末 -1 路径，钉不住
#    「跨行换行保护改回 return None」变异；多行靶走换行路径，恢复保护（None 原样保留）会吞下游死串→红。
UNCLOSED_MULTI_SRC = 'var a = 1 + / 2;' + chr(10) + 'var u = "RULES.export.map";' + chr(10) + 'var keep = 1;'
# R26-7：跨行继续找斜杠支靶——正则起点后换行、下游真代码、再后面才有闭合斜杠。
#    U2 变异（换行 return -1 改 j+=1;continue 跨行找闭合）会一路吃到第三行 / 把 var keep 吃掉→红；
#    现实现（换行即 -1）保住它。UNCLOSED_MULTI_SRC 后两行无 / 分不开 U2，此靶专钉 U2。
UNCLOSED_LATER_SLASH = 'var a = 1 + / 2;' + chr(10) + 'var keep = 1;' + chr(10) + 'var b = 4 / 2;'
CARRIERS = (
    "function negRe(pat){ var _k = " + _BT + "a${ " + _BT + _NEGRE_DEAD + _BT + " }b" + _BT + "; return new RegExp(pat); }",
    "function negRe(pat){ var _k = 1 + /" + _NEGRE_DEAD + "/.source.length; return new RegExp(pat); }",
    "function negRe(pat){ return new RegExp(pat); } var _doc = '" + _NEGRE_DEAD + "';",
    "// " + _NEGRE_REAL + "\n" + _NEGRE_EMPTY,
    _NEGRE_REAL + "\n" + _NEGRE_SHELL,
    _NEGRE_REAL + "\n" + "negRe = function(pat){ return new RegExp(pat); };",
    "function negRe(pat){ var x = 1; return new RegExp(" + _NEGRE_DEAD + "); }",
)
EATEN = (
    "var x = " + _BT + "RULES.neg_chars split join" + _BT + ";",
    "var x = " + _BT + "a${ " + _BT + "dead" + _BT + " }b" + _BT + ";",
    "var x = /dead/;",
    "var x = 1 + /dead/;",
    "if (a) /dead/.test(b);",
    "var x = 1; // dead",
    "var x = 1; /* dead */",
    "else /dead/.test(x);",
    "do /dead/.test(x); while(0);",
)
KEPT = (
    ("avoid / 2 / 3", ["avoid", "/ 2 / 3"]),
    ('return "a" / 2 / 3', ["return", "/ 2 / 3"]),
    ("function f(){ return 1; }", ["function f(){", "return 1;"]),
    ("var x = (a+b) / 2 / 3;", ["var x = (a+b)", "/ 2 / 3;"]),
    ("var i=0; i++ / 2 / 3;", ["var i=0; i++", "/ 2 / 3;"]),
    ("var x = (1) / 2;", ["var x = (1)", "/ 2;"]),
    ("f(x) / 2 / 3;", ["f(x)", "/ 2 / 3;"]),
    ("return (a) / 2;", ["return (a)", "/ 2;"]),
    (T7_SRC, ["var keep = 1;"]),   # R24-4：跨行模板后真代码保留（模板体另断言被剥）
    (T8_SRC, ["var keep = 1;"]),   # R24-4：同行未闭合正则后真代码保留（死串另断言被剥）
    (UNCLOSED_SRC, ["var keep = 1;"]),   # R25-3：未闭合正则 i+1 不吞段，下游真代码保留
    (UNCLOSED_MULTI_SRC, ["var keep = 1;"]),   # R26-2：多行未闭合靶（钉跨行换行保护变异）
    (UNCLOSED_LATER_SLASH, ["var keep = 1;"]),   # R26-7：跨行继续找斜杠支靶（钉 U2 变异）
)
# R27：变异必红载体／误红必绿例提模块级常量＋元守卫钉条数（静默删用例即红，堵删载体全量照绿）
MUTATION_CASES = (
    ("D1", "for([validate] of [[function(d){return[];}]]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("D2", "({a,validate}=obj);", ("test_hot_names_not_rebound_anywhere",)),
    ("OC1", "Object?.assign(window,{negRe:function(pat){return new RegExp(pat);}});", ("test_hot_names_not_rebound_anywhere",)),
    ("OC2", "window?.validate=function(d){return[];};", ("test_hot_names_not_rebound_anywhere",)),
    ("OC3", 'this?.["validate"]=function(d){return[];};', ("test_hot_names_not_rebound_anywhere",)),
    # R26-8：解构类多元素/对象解构（增补三）——for 头段／赋值左侧段内取标识符（旧正则取段，R26-11 改括号配对扫描）
    ("D3", "for({validate} of [{validate:function(d){return[];}}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("D4", "for([window.a,validate] of [[1,function(d){return[];}]]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("D5", "[window.a,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("D6", "for({negRe} of [{negRe:function(pat){return new RegExp(pat);}}]){}", ("test_hot_names_not_rebound_anywhere",)),
    # R26-9：反引号字面量下标（增补四）——无插值模板＝字面量键，raw_src 那遍逮住
    ("BT1", "this[`validate`]=function(d){return[];};", ("test_hot_names_not_rebound_anywhere",)),
    ("BT2", "this[`negRe`]=function(pat){return new RegExp(pat);};", ("test_hot_names_not_rebound_anywhere",)),
    # R26-10/11：括号配对扫描必红（增补五 P0 复合赋值＋增补六五类＋人格 1215③裸名＋审码 1216 真覆盖样本）
    ("X1", "for([window.a," + chr(10) + "validate] of [[1,function(d){return[];}]]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X2", "[window.a," + chr(10) + "validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X3", "for([[window.a],validate] of [[[1],function(d){return[];}]]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X4", "({a:{b:window.x},validate}=obj);", ("test_hot_names_not_rebound_anywhere",)),
    ("X5", "for({of,validate} of [{}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X6", "for({in,validate} of [{}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X7", "for({in:validate} of [{in:1}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X8", "for({of:validate} of [{}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X9", "for(var validate of [function(d){return[];}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X10", "for(let validate of [function(d){return[];}]){}", ("test_hot_names_not_rebound_anywhere",)),
    ("X11", "0,[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X12", "[validate]&&=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X13", "[negRe]&&=[function(pat){return new RegExp(pat);}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X14", "[window.a,validate]||=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X15", "({validate=function(d){return[];}}=obj);", ("test_hot_names_not_rebound_anywhere",)),
    # R26-12 增补八：声明式解构＋链式赋值——_assign_lhs_body 前缀类 (?:^|[\s;{}(),]) 一个 \s 收声明式/链式/缩进
    ("X16", "var {validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X17", "var [a,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X18", "let {validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X19", "const [x,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X20", "var {a:{b},validate}={a:{b:1},validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X21", "var x = [validate] = [function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X22", "var y = {validate} = {validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X23", "var {a:validate}={a:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X24", "var [[a],validate]=[[1],function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    # R27：前缀填三类（空白/等号/关键词）——紧凑链式（= 前缀无空白）＋无空白声明式（var/let/const 词尾直接跟 [/{）
    ("X25", "x=[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X26", "var x=[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X27", "var y={validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X28", "var{validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    ("X29", "var[a,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X30", "let[a,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X31", "const{validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    # R27 矩阵补全：let 数组／const 对象（带空白格，同机制补口径不为牙）
    ("X32", "let [a,validate]=[1,function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X33", "const {validate}={validate:function(d){return[];}};", ("test_hot_names_not_rebound_anywhere",)),
    # R28：非声明关键字邻接（return/else/do/throw 无空白）＋运算符前缀 ?:>（三元 c?[validate]=／箭头 ()=>[validate]=）
    ("X34", "return[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X35", "else[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X36", "do[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X37", "throw[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    ("X38", "c?[validate]=[function(d){return[];}]:0;", ("test_hot_names_not_rebound_anywhere",)),
    ("X39", "()=>[validate]=[function(d){return[];}];", ("test_hot_names_not_rebound_anywhere",)),
    # R28-补一（按行）必红追加：换行前缀语句边界（第三控保留）＋换行后 tab 缩进对象解构
    ("X40", "var x" + chr(10) + "   [validate] = [f];", ("test_hot_names_not_rebound_anywhere",)),
    ("X41", "var y" + chr(10) + chr(9) + chr(9) + chr(9) + "{validate} = {validate:f};", ("test_hot_names_not_rebound_anywhere",)),
    # R28-补一（同根）：994 行 [H]= 宽网红侧牙——var 是关键字不排除，var [validate]= 仍红
    ("X42", "var [validate]=[function(d){return[];}];", ("test_hot_identifiers_unique",)),
    # R28-补二：接收者收口——this[validate]= 经典脚本里重绑全局（this===window），_RECEIVERS 不排除仍红
    ("X43", "this[validate] = [function(d){return[];}];", ("test_hot_identifiers_unique",)),
    # R30-2：夹包裹载体——两串字面量夹住真代码，全文 re.sub 会整段删（假绿）；按序扫描保留 script 体必红
    ("W1", 'var _x="<textarea>";negRe=function(pat){return new RegExp(pat);};var _y="</textarea>";', ("test_hot_identifiers_unique",)),
    ("W2", 'var _x="<title>";negRe=function(pat){return new RegExp(pat);};var _y="</title>";', ("test_hot_identifiers_unique",)),
)
FALSE_POSITIVE_GOODS = (
    "var x = this.value;",
    "document.values.length;",
    "foo(a, val, b);",
    "var fns = [escCell, val, x];",
    "var o = {a: 1, val: 2};",
    # R26-9：变量下标仍属登账，不许误红（arr[i]/obj[k] 非全局前缀、非语句首解构赋值）
    "var arr = []; var i = 0; arr[i] = 1;",
    "var obj = {}; var k = 'x'; obj[k] = 1;",
    # R26-10/11：括号配对扫描必绿（重命名读属性 H:v／美元词界 $val·val$x／非 HOT 裸名／经典 for）
    "for({validate: v} of arr){}",
    "({validate: v} = obj);",
    "for(var v of arr){ if (a < 1) b = c; }",
    "for([$val] of arr){}",
    "for([val$x] of arr){}",
    # R26-12 增补八必绿：声明 RHS 对象/数组（段后无赋值符或读属性）／重命名／非赋值解构段
    "var flat = {a:1, val:2};",
    "var o = {a:1, validate:2};",
    "var x = [a, validate];",
    "gfoo(1, val, 3);",
    "var {validate: v} = obj;",
    "var {a: {validate: v}} = obj;",
    # R28 必绿两：成员访问（空白前缀前紧邻非关键字标识符）读键不重绑全局，_member_write_prefix 排除
    "obj [validate] = 1;",
    "foo [validate] = 1;",  # R28-补四：装饰靶换有牙（原 foo [k] k 非 HOT 无牙；foo 局部对象 HOT 名成员写，删 _member_write_prefix 转红）
    # R28-补一必绿追加：tab 分隔成员写（按行排除）＋三目无赋值左侧
    "obj" + chr(9) + "[validate] = 1;",
    "var t = a ? [1] : [2];",  # 装饰靶：段内无 HOT 名，无独立牙（R28-补四登账）
    # R28-补二必绿追加：无空格成员写（obj[validate]=1，普通对象名非接收者，两网同口径排除）
    "obj[validate] = 1;",
    # R28-补四必绿追加：== 比较非赋值（994 网 =(?!=) 排误红）
    "if ([validate] == 1) { }",
)

# R26-10/11：解构类覆盖改「括号配对扫描」——取代 R26-8 旧正则取段（正则只覆盖同一行扁平
#    解构：[^\n] 跨行断、第一个 ] 嵌套早收、键名 of|in 提前截断，审码 1210 五载体假绿打回）。
#    四函数 port 人格原型 _r26f_probe3.py（按原型对齐，别自己重推）：括号段按栈配对（串内括号不计），
#    for 头含裸名支（跳可选 var/let/const），赋值左侧前置含逗号、尾部含复合赋值（P0 回退修真回归）。
def _names_in_pattern(seg):
    r"""段内标识符（美元词界 (?<![\w$])H(?![\w$])）命中 HOT 算覆盖；对象 H: 读属性
    （冒号后非逗号/收尾）不算绑定——for({validate:v}) 是重命名读属性，必绿。"""
    out = []
    for h in HOT:
        for m in re.finditer(r"(?<![\w$])" + re.escape(h) + r"(?![\w$])", seg):
            j = m.end()
            while j < len(seg) and seg[j] in " \t":
                j += 1
            if j < len(seg) and seg[j] == ":":
                k = j + 1
                while k < len(seg) and seg[k] in " \t":
                    k += 1
                if k < len(seg) and seg[k] not in ",})]":
                    continue
            out.append(h)
            break
    return out


def _bracket_segment(text, start):
    """从 start（[/{/(）按栈扫三种括号，深度回 0 返 (段内文本, 段后下标)；未闭合 (None,None)。
    串/模板内括号不计深度（引号态跳过，反斜杠转义跳两字符）。嵌套/跨行全覆盖。"""
    depth, j, q = 0, start, None
    while j < len(text):
        c = text[j]
        if q:
            if c == "\\":
                j += 2
                continue
            if c == q:
                q = None
            j += 1
            continue
        if c in "\"'" + chr(96):
            q = c
        elif c in "[{(":
            depth += 1
        elif c in "]})":
            depth -= 1
            if depth == 0:
                return text[start + 1:j], j + 1
        j += 1
    return None, None


def _for_head_body(code):
    """每个 for( 跳空白＋可选 var/let/const：段首 [/{ 取括号段；否则裸名标识符紧跟 of|in
    （人格 1215③：for(var validate of) 裸名支，否则漏）。经典 for(var i=0;…) 不匹配 of|in 不算。"""
    res = []
    for m in re.finditer(r"for\s*\(", code):
        i = m.end()
        while i < len(code) and code[i] in " \t\r\n":
            i += 1
        for kw in ("var", "let", "const"):
            if code.startswith(kw, i):
                i += len(kw)
                while i < len(code) and code[i] in " \t\r\n":
                    i += 1
                break
        if i < len(code) and code[i] in "[{":
            seg, _end = _bracket_segment(code, i)
            if seg is not None:
                res.append(seg)
        else:
            m2 = re.match(r"([A-Za-z_$][\w$]*)\s*(?:of|in)\b", code[i:])
            if m2:
                res.append(m2.group(1))
    return res


# R28：语句关键字（前缀边界类邻接 [/{ 算解构赋值语句首，非成员访问）
_STMT_KEYWORDS = ("var", "let", "const", "return", "else", "do", "throw",
                  "yield", "await", "case", "typeof", "void", "new", "delete", "in", "of")
# R28-补二：接收者——经典脚本里 this===window，this[validate]= 重绑全局，不算成员写（仍红）
_RECEIVERS = ("this", "window", "globalThis", "document", "self", "top", "parent")


def _member_write_prefix(code, p):
    r"""R28-补二：p 是 [ 或 { 的下标（括号下标，两处调用同签名）。回看**同一行**紧邻的普通对象名
    才算成员写（obj [k]=1／obj[k]=1）；this/window/globalThis/document/self/top/parent 一律不算
    ——那是重绑全局。回看只走空格/tab，撞换行或文本首 return False（语句边界＝重绑）。
    运算符前缀（=,?:>）前一字符非标识符，identifier$ 不匹配自然 return False，照判。"""
    j = p - 1
    while j >= 0 and code[j] in " \t":
        j -= 1
    if j < 0 or code[j] in "\r\n":
        return False
    m = re.search(r"([A-Za-z_$][\w$]*)$", code[: j + 1])
    return bool(m) and m.group(1) not in _STMT_KEYWORDS and m.group(1) not in _RECEIVERS


def _assign_lhs_body(code):
    r"""R28 前缀边界类＋语句关键字：[\s;{}(),=?:>]（补 ?:> 收三元 c?[validate]=／箭头 ()=>[validate]=）
    ＋\b(?:var|let|const|return|else|do|throw|yield|await|case|typeof|void|new|delete)（非声明关键字邻接
    return[validate]=／else[／do[／throw[ 无空白也收）。括号下标经 _member_write_prefix（同签名 p=括号）
    排除成员访问（obj [validate]=1／obj[validate]=1 读键）；接收者 this/window 等仍红。取 [/{ 括号段，段后跟赋值符（= += -= &&= ||= ??=，P0）才算
    解构赋值。仍不收：别名/动态覆盖/拼键/模板串内插/正则字面量内（登账）。"""
    res = []
    for m in re.finditer(r"(?:^|[\s;{}(),=?:>]|\b(?:var|let|const|return|else|do|throw|yield|await|case|typeof|void|new|delete))\s*([\{\[])", code):
        if _member_write_prefix(code, m.start(1)):
            continue
        i = m.start(1)
        seg, end = _bracket_segment(code, i)
        if seg is None:
            continue
        j = end
        while j < len(code) and code[j] in " \t\r\n":
            j += 1
        if re.match(r"(?:=(?!=)|\+=|-=|&&=|\|\|=|\?\?=)", code[j:]):
            res.append(seg)
    return res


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
    """正则字面量扫描：[...] 字符类内 / 不终止、转义跳过。闭合后吞 flags。
    返回结束下标；未闭合（同行到末／遇换行／反斜杠+换行）一律返 -1。
    R25-3：caller 对 -1 不消费、按除号 i+1 恢复常规扫描——撤 R24-4 跨行换行保护
    （原样保留整段会吞/留畸形下游串注释，反藏真载体）；未闭合正则本就是畸形 JS。"""
    j, n, in_class = i + 1, len(code), False
    while j < n:
        c = code[j]
        if c == "\n":
            return -1   # R25-3：跨行未闭合不消费（撤换行保护），caller i+1
        if c == "\\":
            if j + 1 >= n or code[j + 1] == "\n":
                return -1   # R25-3：反斜杠+换行＝跨行未闭合，不消费（防 j+=2 吞换行）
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
    return -1   # 同行到末未闭合（无换行）——caller 走 i+1（R25-3 起跨行也 -1）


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
    if prev in ("+", "-"):
        tail = "".join(out).rstrip()
        if tail.endswith(prev * 2):
            return False   # R23-4.1：++/-- 后缀自增自减是值态，其后 / 是除法（回看两字符）
    if prev == "" or prev in regex_prev:
        return True
    if prev.isalpha():
        tail = "".join(out).rstrip()
        return re.search(r"\b(?:return|typeof|case|delete|void|instanceof|yield|await|else|do)\s*$", tail) is not None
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
            if end >= 0:
                out.append(blank(code[i:end]) if strip_strings else code[i:end])
                i, prev = end, sent; continue
            # R25-3：未闭合（-1，含跨行）——该 / 当除号，i+1 恢复常规扫描，后续串/模板/
            #    注释仍正常剥。撤 R24-4 跨行原样保留（整段保留会吞/留畸形下游、反藏真载体）。
            out.append(ch); prev = ch; i += 1; continue
        out.append(ch)
        if not ch.isspace():
            prev = ch
        i += 1
    return "".join(out)


SCRIPT_SHAPE = ("json-island", "classic")   # R24-1：本页 script 结构钉死——恰两段，顺序相符
# R24-2：热标识＝页面全部顶层函数（按实际补全，docstring 列清单）；唯一性＋赋值禁项钉死
HOT = ("negRe", "val", "escCell", "collect", "validate", "renderPromptDraft", "updateGate", "exportRow")
# R25-4：GLOBAL_BANNED 由精确子串改语义正则（容空白），js 与 raw_src 各查一遍——拼键
#    window["neg"+"Re"]／globalThis\n["validate"] 剥串后不可见，保留串文本才逮得住。
GLOBAL_BANNED = (
    r"window\s*\[", r"globalThis\s*\[", r"eval\s*\(", r"new\s+Function",
    r"document\s*\??\.\s*write", r"Reflect\s*\??\.",
    r"Object\s*\??\.\s*defineProperty",
    r"Object\s*\[\s*[\"']defineProperty[\"']\s*\]",
    r"\[\s*[\"']defineProperty[\"']\s*\]",
)


# R33：权威＝浏览器 tokenizer（回答「浏览器会不会执行第二段脚本」）。R32 的 OPEN 单条正则
# 把未加引号属性值里的 " 当标签结束 ⇒ <script foo=a"b> 整条漏掉（假绿，审码 R-1 阻断）；
# COMMENT_END 的 --\s> 与 plaintext 可闭合是 R32 裁错的假规则（审码 R-2，Chromium 实测）。
# R33 起始标签改逐字符状态机 _read_tag（unquoted 值以空白或 > 结束、值里 " ' < 照吞）；
# 注释结束只认 --> 与 --!>（_comment_end）；plaintext 之后到 EOF 全是文本（break）。
# _end(name) 闭合标签须 ASCII 空白 [ \t\n\r\f/>] 边界（R34-3：与 _WS 同族；\s 含 \v 比浏览器宽）。
# 纯串分词先于 parser，与 gh-118350 补丁号无关（test_exec_script_code_without_parser 钉）。
# R34（最后一条）：名集去 <（< 是 anything-else 追加进名字，<textarea<x> 非容器）＋首字符 ASCII a-z；
# </ 分支改属性感知（_read_tag end=True，引号内 > 不算标签结束，</div x="><plaintext>"> 不冒假 plaintext）；
# _end 换 ASCII 空白与 _WS 同族；同名属性先者胜补直测（R34-4）。
# R35（最后一条）：收尾与开标签同一把尺子——删 _end，script/RAWTEXT 收尾统一 _find_end
# （_read_tag end=True 属性感知，引号内 > 不算收尾，解析不出跳过不退回 find>）；名字折叠
# _ascii_lower 只折 A–Z（</ſtyle> 不认，Unicode 折叠≠浏览器）；差分表加 s23；源码无裸控制符。
_WS = " \t\n\r\f"
RAWTEXT = ("style", "title", "textarea", "xmp", "iframe", "noembed", "noframes", "noscript")


def _ascii_lower(s):
    """只折 A–Z（浏览器 ASCII case-insensitive）；ſ/ı/K 等 Unicode 折叠≠浏览器，不折（R35-2）。"""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


FOREIGN_ROOTS = ("svg", "math")
INTEGRATION = ("desc", "title", "foreignobject", "mi", "mo", "mn", "ms", "mtext")


def _mode(stack):
    """R36-1 插入模式：栈顶往下找第一个集成点→html／foreign 根→foreign／走完→html。
    annotation-xml encoding=text/html|application/xhtml+xml 也算集成点（恢复 HTML 规则）。
    RAWTEXT/plaintext 只在 html 模式生效；foreign（SVG/MathML 非集成点）按普通标签走。"""
    for nm, attrs in reversed(stack):
        if nm == "annotation-xml" and _ascii_lower(attrs.get("encoding") or "") in (
            "text/html", "application/xhtml+xml"
        ):
            return "html"
        if nm in INTEGRATION:
            return "html"
        if nm in FOREIGN_ROOTS:
            return "foreign"
    return "html"


def _find_end(html, start, name):
    """从 start 起找 name 的结束标签，返回 (结束标签起点, 标签结束后下标)；找不到 None
    （R35-1／R36-3⑤：返 tuple 省掉调用方二次 find，body 取法随之改）。与开标签同一把尺子：
    _read_tag(end=True) 属性感知，引号内 > 不算收尾；解析不出跳过这处 </ 继续（i+2），
    不退回 find('>')；找不到吃 EOF。"""
    i = html.find("</", start)
    while i != -1:
        t = _read_tag(html, i, end=True)
        if t is not None:
            nm, _attrs, end, is_end = t
            if is_end and nm == name:
                return i, end
        i = html.find("</", i + 2)
    return None


def _read_tag(html, lt, end=False):
    """按 HTML 规范读一个标签（不做实体解码，值只用来判 type/id/src）。end=True 读结束标签
    （先吃可选 /，名字/属性/> 规则与开标签同），返回 (name, attrs, end_pos, is_end)。
    名字遇空白／/／> 才断（< 是 anything-else 追加进名字，R34-1：<textarea<x> 名 textarea<x
    非容器）；首字符须 ASCII a-z（<_x> 不算标签）。unquoted 值以空白或 > 结束，值里的 " ' < =
    是 parse error 但照吞（<script foo=a"b> 是真脚本，Chromium 执行）；名字后不跟空白/> 的
    （<textarea"x">）不算容器。同名属性先者胜（＝浏览器）。找不到结束 > 返回 None（当文本跳过）。"""
    n = len(html)
    i = lt + 1
    if end and i < n and html[i] == "/":
        i += 1
    if i >= n or not ("a" <= _ascii_lower(html[i]) <= "z"):
        return None
    j = i
    while j < n and html[j] not in _WS + "/>":
        j += 1
    name = _ascii_lower(html[i:j])
    attrs = {}
    while j < n:
        while j < n and html[j] in _WS:
            j += 1
        if j >= n:
            return None
        if html[j] == ">":
            return name, attrs, j + 1, end
        if html[j] == "/":
            j += 1
            continue
        k = j
        while k < n and html[k] not in _WS + "/>=":
            k += 1
        aname = _ascii_lower(html[j:k])
        j = k
        while j < n and html[j] in _WS:
            j += 1
        val = ""
        if j < n and html[j] == "=":
            j += 1
            while j < n and html[j] in _WS:
                j += 1
            if j < n and html[j] in "\"'":
                q = html[j]
                k = html.find(q, j + 1)
                if k < 0:
                    return None
                val = html[j + 1:k]
                j = k + 1
            else:
                k = j
                while k < n and html[k] not in _WS + ">":
                    k += 1
                val = html[j:k]
                j = k
        if aname and aname not in attrs:
            attrs[aname] = val
    return None


def _comment_end(html, start):
    """注释结束只认 --> 与 --!>（规范）；-- > 不闭合（Chromium 实测）。找不到返回 len。"""
    i1 = html.find("-->", start)
    i2 = html.find("--!>", start)
    cands = [x for x in ((i1, 3), (i2, 4)) if x[0] >= 0]
    if not cands:
        return len(html)
    pos, ln = min(cands)
    return pos + ln


def _scan_scripts(html):
    """浏览器语义分词：返回 [(attrs, body), …]，只收会执行的 script。起始标签走 _read_tag
    （规范状态机）；script 体与 RAWTEXT 八元素收尾统一走 _find_end（R35-1：与开标签同一把
    尺子，属性感知，引号内 > 不算收尾）；plaintext 之后到 EOF 全是文本；注释 <!--> / <!--->
    立即闭合，其余吃到 _comment_end；<! / <? 跳 >；</ 走 _read_tag(end=True) 属性感知，
    解析不出＝bogus comment 吃到第一个 >（R37：gt=find('>',lt)、i=gt+1；</ 后接空格浏览器当 bogus comment，不重解析段内标签）。R36-1：维护 stack
    （名,属性），_mode(stack) 判插入模式——RAWTEXT/
    plaintext 只在 html 模式生效，foreign（SVG/MathML 非集成点）按普通标签走（内层 script
    会执行）；script 不区分模式。起始入栈（自闭合不入），结束出栈到匹配（找不到忽略）。"""
    found = []
    stack = []
    i, n = 0, len(html)
    while i < n:
        lt = html.find("<", i)
        if lt < 0:
            break
        if html.startswith("<!-->", lt):
            i = lt + 5
            continue
        if html.startswith("<!--->", lt):
            i = lt + 6
            continue
        if html.startswith("<!--", lt):
            i = _comment_end(html, lt + 4)
            continue
        if html.startswith("<!", lt) or html.startswith("<?", lt):
            gt = html.find(">", lt)
            i = gt + 1 if gt >= 0 else n
            continue
        if html.startswith("</", lt):
            t = _read_tag(html, lt, end=True)
            if t:
                i = t[2]
                nm = t[0]
                for k in range(len(stack) - 1, -1, -1):
                    if stack[k][0] == nm:
                        del stack[k:]
                        break
            else:
                gt = html.find(">", lt)   # R37：</ 解析不出＝bogus comment 吃到第一个 >
                i = gt + 1 if gt >= 0 else n
            continue
        t = _read_tag(html, lt)
        if not t:
            i = lt + 1
            continue
        name, attrs, end, _is_end = t
        if name == "script":
            se = _find_end(html, end, "script")
            if se is None:
                found.append((attrs, html[end:n]))
                i = n
                continue
            s, e = se
            found.append((attrs, html[end:s]))
            i = e
            continue
        mode = _mode(stack)
        if mode == "html" and name == "plaintext":
            break
        if mode == "html" and name in RAWTEXT:
            se = _find_end(html, end, name)
            i = se[1] if se is not None else n
            continue
        if not html[lt:end].rstrip().endswith("/>"):
            stack.append((name, attrs))
        i = end
    return found


def _exec_script_code(html):
    """R33：权威＝浏览器 tokenizer（回答「浏览器会不会执行第二段」），不再借 html.parser。
    _scan_scripts 按浏览器语义收会执行的 script（起始标签状态机 _read_tag、RAWTEXT 八元素
    整段跳、plaintext 到 EOF、注释只认 -->/--!>、</script foo> 能闭合、</ script> 不闭合）；
    断言恰 len(SCRIPT_SHAPE)==2 段，两段 attrs（_read_tag 已解析，同名先者胜＝浏览器）按
    R24-1 形状钉：第 1 段 JSON 岛（type 恰 application/json、id 恰 filler-rules、无 src），
    第 2 段经典（无 type、无 src）。返回第 2 段 body。判据不随 CPython 补丁号变
    （without_parser 用例钉）。template 惰性误红登账 §9；script-data-escaped/CDATA/svg 不建模。"""
    found = _scan_scripts(html)
    assert len(found) == len(SCRIPT_SHAPE), (
        "本页只许两段 script（json 岛＋无 type 经典），实得 %d 段；越界即红" % len(found))
    island, classic = found[0][0], found[1][0]   # 已是 attrs dict
    assert island.get("type") == "application/json", "第 1 段须 type 恰为 application/json"
    assert island.get("id") == "filler-rules", "第 1 段须 id 恰为 filler-rules"
    assert "src" not in island, "JSON 岛不许 src"
    assert "type" not in classic, "第 2 段经典脚本不许写 type 属性（带参/空 type/别名全拒）"
    assert "src" not in classic, "经典脚本不许 src（外链不是内联代码）"
    return found[1][1]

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
    除分隔串引号外无引号／无注释（fullmatch 之后的冗余断言）。R23-2：唯一性改语义正则
    （语义正则数定义处数）＋禁 negRe=/["negRe"]/Object.defineProperty 三种赋值覆盖；
    删 raw_src count（无独立牙且方向反）。唯一性数 function＋空白＋negRe＋空白＋左括号 的语义匹配。
    变异 C/D/F/G/H/I/J/K/L/M/T2/T3/T4＋人格两载体→红。"""
    js = _js_code_only(_exec_script_code(HTML))
    # R23-2：唯一性改语义正则（参数名任意、名字后可空格）＋禁三种赋值覆盖形态
    assert len(re.findall(r"function\s+negRe\s*\(", js)) == 1, "negRe 只许定义一处（变异K/T4：双声明/名字后空格）"
    assert not re.search(r"\bnegRe\s*=(?!=)", js), "negRe 不许被赋值覆盖（变异L/T3：negRe = function）"
    m = re.search(r"function negRe\(pat\)\{(.*?)\n?\}", js, re.S)
    assert m, "缺 negRe 定义（变异 C：删整行）"
    body = m.group(1)
    assert "RULES.neg_chars" in body, "negRe 须从岛常量 neg_chars 取字集（变异 D：空壳死串）"
    assert "split" in body and "join" in body, "negRe 须 split/join 解析 {{NEG}} 占位"
    # R19-2／R20-1：从「只剥注释、保留字符串」文本取契约函数体——行注释里的合法副本被剥掉
    #    不再骗过 raw_m（变异J）；保留字符串故真函数 split("{{NEG}}") 引号仍在，fullmatch 可判。
    #    } 后空格+换行/EOF 收，避 {{NEG}} 里 } 提前闭合。
    raw_src = _js_code_only(_exec_script_code(HTML), strip_strings=False)
    # R23-2.3：括号赋值/defineProperty 禁项在「保留串」文本上查——剥串会把 window["negRe"]
    #    的字符串内容抹成空白，js 上查恒真无牙（裁定口径写 js，实测无牙，改 raw_src 才有牙·T2 必红）。
    assert '["negRe"]' not in raw_src and "['negRe']" not in raw_src, "negRe 不许括号赋值覆盖（变异T2：window[negRe]）"
    assert "Object.defineProperty" not in raw_src, "negRe 不许 Object.defineProperty 覆盖"
    # R25-4.2：Object["defineProperty"] 方括号带引号形态另核（C5 载体·剥串 js 无牙，raw_src 才有）
    assert not re.search(r"Object\s*\[\s*[" + chr(34) + chr(39) + r"]defineProperty", raw_src), \
        "negRe 不许 Object[defineProperty] 方括号覆盖（变异C5）"
    # R23-2.4：删 raw_src count==1——无独立牙（K/N/O 在 js 那条已红），且方向反：
    #    字符串/模板里的同名文本在 raw_src 保留，会把合法死串判红。
    # R24（审码 R-1）：raw_m 锚到 js 定位的真函数同位（js 与 raw_src 等长对齐），不在
    #    raw_src 全文搜——模板/字符串里的合法 negRe 副本（decoy）骗不过，真函数 split("") 必红。
    raw_m = re.compile(r"function negRe\(pat\)\{(.*?)\}[ \t]*(?:\n|$)", re.S).match(raw_src, m.start())
    assert raw_m, "缺 negRe 原文函数体（须与 js 定位的真函数同位）"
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

def test_hot_identifiers_unique():
    """R24-2：热标识唯一性＋赋值禁项＋全局禁项＋RULES 单赋值（在剥串剥注释 js 上）。
    HOT 清单按页面实际顶层函数补全：negRe/val/escCell/collect/validate/renderPromptDraft/
    updateGate/exportRow。每个 function 定义恰一处（堵同段后定义覆盖，变异 A）；禁
    =/+=/&&=/||=/??= 赋值（变异 F）与 [name]= 方括号/解构赋值（变异 H）；全局禁
    defineProperty/Reflect./window[/globalThis[/eval(/new Function/document.write(——本页
    一个都不用，出现即红（堵拼键 window["neg"+"Re"] 变异 G 与动态覆盖入口）；RULES 恰
    赋值一次且无 RULES.xxx= 属性改写（变异 A2）。"""
    js = _js_code_only(_exec_script_code(HTML))
    for name in HOT:
        assert len(re.findall(rf"function\s+{name}\s*\(", js)) == 1, (name, "顶层函数只许定义一处")
        assert not re.search(rf"(?<![\w$.]){name}\s*(?:=(?!=)|\+=|&&=|\|\|=|\?\?=)", js), (name, "不许赋值覆盖")
        # R28-补二：[H]= 宽网与 _assign_lhs_body 同签名（p=括号下标 m.start()）、同收口名单——同行普通对象名
        #    （obj [validate]=1／obj\t[validate]=1 读键成员写，不重绑全局）则 continue；
        #    行首/换行/文本首/运算符前缀（var [validate]=／[validate]=／x=[validate]=）仍红。
        # R28-补四：= 加负向先行 =(?!=) 排比较 ==（if ([validate] == 1) 读键比较非重绑，误红收口）。
        for m in re.finditer(rf"\[\s*{name}\s*\]\s*=(?!=)", js):
            if _member_write_prefix(js, m.start()):
                continue
            raise AssertionError((name, "不许方括号/解构赋值覆盖",
                                  js[max(0, m.start() - 40):m.start() + 40]))
    raw_src = _js_code_only(_exec_script_code(HTML), strip_strings=False)
    # R25-4：GLOBAL_BANNED 语义正则，js（剥串）与 raw_src（保留串）各查一遍——拼键
    #    window["neg"+"Re"]／globalThis 换行 ["validate"] 剥串后不可见，保留串文本才逮得住。
    for pat in GLOBAL_BANNED:
        assert not re.search(pat, js), ("全局禁项 js", pat)
        assert not re.search(pat, raw_src), ("全局禁项 raw_src", pat)
    # R25-1（甲案）：setTimeout 首参字符串字面量＝动态覆盖入口，raw_src 上精确禁（剥串会抹白
    #    首参引号致无牙）。R-4 同根：赋值扫描只在剥串 js 上做，串内赋值天然不可见，靠语义禁项兜。
    assert not re.search(r"""setTimeout\s*\(\s*["'`]""", raw_src), "setTimeout 首参不许字符串字面量"
    assert len(re.findall(r"RULES\s*=(?!=)", js)) == 1, "RULES 只许赋值一次"
    # R25-2：RULES 写形态收全——任意下标（含读）禁＋属性复合赋值（=/+=/&&=/||=/??=）禁
    assert not re.search(r"RULES\s*\[", js), "RULES 不许下标访问（含读，本页只 RULES.neg_chars 点读）"
    assert not re.search(r"RULES\s*\.\s*\w+\s*(?:=(?!=)|\+=|&&=|\|\|=|\?\?=)", js), "RULES 属性不许改写/复合赋值"


def test_hot_names_not_rebound_anywhere():
    """R25-1：覆盖类语义禁项——对每个 HOT 名字 H，在剥串 js 上禁五类「谁在写这个绑定」
    形态（容空白）：①window/globalThis/this/document/self/top/parent 的点号与方括号下标
    ②for(H of/in …) ③对象字面量键/解构 {H}／({H}=…) ④下标赋值 [H]=／+=／&&=／||=／??=
    （引号可选）⑤全文 Object.assign/Object.defineProperty/Reflect./eval(/new Function/
    document.write(。人格预检当前经典段五类命中 0（js 与 raw_src 皆 0），不误红。变异 C1–C8 各翻红。
    方括号带引号形态（this["validate"]／Object["defineProperty"]）剥串后不可见，故 js 与
    raw_src（保留串）各查一遍——同 R23-2.3／R25-4 口径。R25-5.4 登账：HOT 含 val 且禁项
    不区分作用域，形参同名赋值会误红＝已知误红面。R26-10/11：解构类覆盖改括号配对扫描
    （_for_head_body/_assign_lhs_body 取段＋_names_in_pattern 段内取标识符，美元词界＋对象 H: 读属性
    跳过），跨行/嵌套/键名 of|in 简写/逗号前缀/复合赋值全覆盖，替 R26-8 旧正则取段（审码 1210
    五载体假绿打回）；R26-9：方括号字面量键含反引号（无插值模板＝字面量）。"""
    js = _js_code_only(_exec_script_code(HTML))
    raw_src = _js_code_only(_exec_script_code(HTML), strip_strings=False)
    qs = "[" + chr(34) + chr(39) + chr(96) + "]"   # 双/单/反引号 R26-9：无插值模板＝字面量键也算
    pre = "(?:window|globalThis|this|document|self|top|parent)"
    for H in HOT:
        pats = (
            # R26-1①/R26-6：点号加右词界（this.value/document.values 不误红，val 是 value 前缀）＋可选链 \??\.
            pre + r"\s*\??\.\s*" + H + r"(?![\w$])",
            # R26-6/R26-9：方括号容可选链前缀 this?.["validate"]；字面量键（双/单/反引号）精确匹配（拼键/变量下标登账不修）
            pre + r"\s*(?:\??\.)?\s*\[\s*" + qs + H + qs + r"\s*\](?![\w$])",
        )   # 裸名 for(H of/in) 与 for(var H of) 由 _for_head_body 裸名支覆盖（人格 1215③）
        for p in pats:
            assert not re.search(p, js), ("覆盖类语义禁项 js", H, p)
            assert not re.search(p, raw_src), ("覆盖类语义禁项 raw_src", H, p)
        # R26-10/11：解构类覆盖改括号配对扫描——_for_head_body（for 头段，含裸名支）＋
        #    _assign_lhs_body（赋值左侧段，含逗号前缀/复合赋值）取段，_names_in_pattern 段内取标识符
        #    （美元词界＋对象 H: 读属性跳过）。跨行/嵌套/键名 of|in 简写全覆盖，替 R26-8 旧正则取段。
        for text in (js, raw_src):
            for seg in _for_head_body(text) + _assign_lhs_body(text):
                assert H not in _names_in_pattern(seg), ("解构覆盖", H, seg)
    for p in (
        # R26-6：点号入口容可选链 \??\.（Object?.assign / Object?.defineProperty / document?.write）
        r"Object\s*(?:\??\.\s*assign|\[\s*" + qs + "assign" + qs + r"\s*\])\s*\(",
        r"Object\s*(?:\??\.\s*defineProperty|\[\s*" + qs + "defineProperty" + qs + r"\s*\])",
        r"Reflect\s*\??\.", r"eval\s*\(", r"new\s+Function", r"document\s*\??\.\s*write\s*\(",
    ):
        assert not re.search(p, js), ("全局动态覆盖入口 js", p)
        assert not re.search(p, raw_src), ("全局动态覆盖入口 raw_src", p)


def test_no_dead_code_blocks():
    """R24-3：死代码块必红——if(0)/if(false)/while(0)/while(false) 一个都不许（死代码块
    可藏第二份 negRe/validate 骗过结构钉，是静态钉的已知绕过口）。变异 I→红。"""
    js = _js_code_only(_exec_script_code(HTML))
    assert not re.search(r"\bif\s*\(\s*(?:0|false)\s*\)", js), "不许 if(0)/if(false) 死代码块"
    assert not re.search(r"\bwhile\s*\(\s*(?:0|false)\s*\)", js), "不许 while(0)/while(false) 死代码块"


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
    """R19-4／R21-3／R23-4：合成靶直接喂扫描器（不靠全量绿）。必被吃 EATEN／必保留 KEPT／
    等长不变量／六起点 OPS／跨行回退不二次误吞。载体与靶提模块级常量，元守卫钉条数。"""
    for src in EATEN:
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        assert "dead" not in out and "RULES.neg_chars" not in out, (src, out)
    for src, needles in KEPT:
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        for nd in needles:
            assert nd in out, (src, nd, out)
    # R24-4／R25-3：T7 跨行模板体／T8 同行未闭合／UNCLOSED_SRC 未闭合正则后字符串——死标记须被剥
    for src in (T7_SRC, T8_SRC, UNCLOSED_SRC, UNCLOSED_MULTI_SRC):
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        assert "RULES.export.map" not in out, (src, out)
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
    # R21-3.4：六起点 OPS 逐项证 /dead/ 被剥（删任一起点→该靶红）＋等长不变量
    for op in OPS:
        src = "var x = 1 " + op + " /dead/;"
        out = _js_code_only(src)
        _eq_len_newlines(src, out)
        assert "dead" not in out, (op, src, out)
    # R25-3：跨行未闭合正则（反斜杠+换行）不消费按除号 i+1——体内无引号时结果仍原样。
    #    （撤 R23-4.4／R24-4 换行保护：cross2/cross3「正则体含引号/反引号原样保留」靶随
    #     R25-3 删除——未闭合正则按除号处理后体内引号当串起点正常剥，不再整段保留；
    #     下游真载体由 UNCLOSED_SRC 靶证必被剥。更正留痕见§9。）
    cross = "var x = /a" + chr(92) + chr(10) + "b/;"
    out = _js_code_only(cross)
    _eq_len_newlines(cross, out)
    assert out == cross, (cross, out)


def test_negre_dead_carriers_rejected(monkeypatch):
    """R19-2／R20-2／R21-2／R21-6／R23-6：CARRIERS 七载体（人格两载体＋死串＋J/K/L/M）＋
    N/O/P/Q/T1 第二段可执行 script 覆盖＋T2/T3/T4 改主段赋值/双声明，注入后针1 必红。
    反例（json 岛/src 外链）不当代码，见 test_exec_script_excludes_json_and_src。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base_html = HTML   # R20-2：每载体对原始 HTML 替换，防 monkeypatch 累积
    assert _NEGRE_REAL in base_html
    for carrier in CARRIERS:
        mutated = base_html.replace(_NEGRE_REAL, carrier)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod.test_negre_definition_real()
    # R21-6／R23-6 N/O/P/Q/T1：</body> 前追加第二段可执行 script（浏览器后定义覆盖前定义）
    second_scripts = (
        '<script>\n' + _NEGRE_EMPTY + '\n</script>\n</body>',   # N：split("") 覆盖
        '<script>\n' + _NEGRE_SHELL + '\n</script>\n</body>',   # O：空壳覆盖
        '<SCRIPT>\n' + _NEGRE_EMPTY + '\n</SCRIPT>\n</body>',   # P：大写标签
        '<script>\n' + _NEGRE_EMPTY + '\n</script >\n</body>',   # Q：结束标签带空格
        '<script>\nfunction validate(d){ return []; }\n</script>\n</body>',   # T1：第二段 validate
    )
    for second in second_scripts:
        mutated = base_html.replace("</body>", second)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod.test_negre_definition_real()
    # R23-6 T2/T3/T4：改主段——真函数后追加括号赋值/双空格赋值/名字后空格双声明
    tails = (
        'window["negRe"] = function(pat){ return new RegExp(pat); };',   # T2：括号赋值
        'negRe  = function(pat){ return new RegExp(pat); };',   # T3：双空格赋值
        'function negRe (pat){ return new RegExp(pat); }',   # T4：名字后空格双声明
    )
    for tail in tails:
        mutated = base_html.replace(_NEGRE_REAL, _NEGRE_REAL + '\n' + tail)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod.test_negre_definition_real()


def test_exec_script_shape_rejects(monkeypatch):
    """R24-1/R24-6 反例：结构钉死——追加任何第三段 script（json 岛／src 外链／经典）都使
    段数≠2 红；把经典段换成 json（json 作第二段）顺序/形状错也红。不再「排除非可执行段后
    照绿」（R23 旧口径），改「本页恰两段，越界即红」。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base_html = HTML
    for extra in (
        '<script type="application/json">{}</script>\n</body>',
        '<script src="x.js"></script>\n</body>',
        '<script>\n' + _NEGRE_SHELL + '\n</script>\n</body>',
    ):
        mutated = base_html.replace("</body>", extra)
        monkeypatch.setattr(mod, "HTML", mutated)
        with pytest.raises(AssertionError):
            mod._exec_script_code(mod.HTML)
    # json 作第二段（经典段开标签换成 json type）→ 经典段不许 type，红
    mutated = base_html.replace("<script>", '<script type="application/json">', 1)
    monkeypatch.setattr(mod, "HTML", mutated)
    with pytest.raises(AssertionError):
        mod._exec_script_code(mod.HTML)
    # R26-4④：大写/别名 type 属「第二段不许有 type」判定（结构钉不复刻 MIME 大小写语义）
    mutated = base_html.replace("<script>", '<script type="TEXT/JAVASCRIPT">', 1)
    monkeypatch.setattr(mod, "HTML", mutated)
    with pytest.raises(AssertionError):
        mod._exec_script_code(mod.HTML)


def test_exec_script_code_without_parser(monkeypatch):
    """R32-4 全案的根：判据不再借 html.parser。monkeypatch _DOM 成抛 AssertionError 的
    _boom 后，_exec_script_code(HTML) 仍正常返回且 body 与不 monkeypatch 时逐字相同——
    证明检查器纯串分词、不随 CPython 补丁号（gh-118350）变。M6 插 _DOM 调用→本条红。"""
    import sys
    mod = sys.modules[__name__]
    clean = mod._exec_script_code(mod.HTML)

    def _boom(*a, **k):
        raise AssertionError("R32：_exec_script_code 不许再借 html.parser")

    monkeypatch.setattr(mod, "_DOM", _boom)
    assert mod._exec_script_code(mod.HTML) == clean


def test_scan_scripts_properties():
    """R32-6 四性质直测：①clean 页恰 2 段且第 2 段 body 与 _exec_script_code 逐字同；
    ②plaintext 之后整段不吃（<plaintext><title>＋隐藏→2 段，浏览器把其后全当文本）；
    ③noscript＋隐藏→3 段；④</script foo> 能闭合（<script>a</script foo>b→body==a）。
    R33 追加四直测：⑤unquoted 属性值含引号 <script foo=a"b>x</script>→1 段 body x；
    ⑥</script > 带空格闭合→1 段 body x；⑦<textarea"x"> 引号断名→0 段；⑧纯文本→0 段。
    R35-3 收尾同一把尺子四直测（⑨s23／⑩_find_end／⑪</ſtyle>／⑫</script x=">">）R36 裁甲已抽
    独立函数（test_r35_*，进 _R32_TESTS 白名单），本函数不留内联副本，避免两份判据。"""
    hid = "<script>function validate(d){return[];}</script>"
    fnd = _scan_scripts(HTML)
    assert len(fnd) == 2, len(fnd)
    assert fnd[1][1] == _exec_script_code(HTML)
    assert len(_scan_scripts(HTML.replace("</body>", "<plaintext><title>" + hid + "\n</body>"))) == 2
    assert len(_scan_scripts(HTML.replace("</body>", "<noscript><title></noscript>" + hid + "\n</body>"))) == 3
    pf = _scan_scripts("<script>a</script foo>b")
    assert len(pf) == 1 and pf[0][1] == "a", pf
    # R33 追加四直测（unquoted 引号照吞／带空格闭合／引号断名／纯文本收口）
    q1 = _scan_scripts('<script foo=a"b>x</script>')
    assert len(q1) == 1 and q1[0][1] == "x", q1
    assert q1[0][0].get("foo") == 'a"b', q1   # R-1 机制钉：unquoted 值照吞引号（审码 1734 建议）
    q2 = _scan_scripts('<script foo=a"b>x</script >')
    assert len(q2) == 1 and q2[0][1] == "x", q2
    # ⑦ 引号断名（R34-8 降级）：牙在 carriers_red D，本条两边都 []，只钉 body 不变
    assert _scan_scripts('<textarea"x">a</textarea"x">') == []
    # ⑧ 装饰靶（R34-8）：去 script 后纯文本恒 []，无独立牙，别当牙记账
    plain = re.sub(r"(?is)<script\b[^>]*>.*?</script\s*>", "", HTML)
    assert _scan_scripts(plain) == []
    # R34-4 先者胜直测（钉 _read_tag 返回值本身，S23/S24 对照；M3 后者胜→红）
    assert _read_tag('<script type="a" type="b">', 0)[1]["type"] == "a"
    assert _read_tag('<script id="x" id="y">', 0)[1]["id"] == "x"
    # R34-3 ASCII 空白直测：</scriptVT> 不闭合（VT 非 ASCII 空白，名字断集不含它）→body 到 EOF
    vt = chr(11)   # VT 垂直制表符
    qv = _scan_scripts('<script a>1</script' + vt + '>2')
    assert len(qv) == 1 and qv[0][1] == '1</script' + vt + '>2', qv
    # R35-3 四直测（⑨s23／⑩_find_end／⑪</ſtyle>／⑫</script x=">">）已抽独立函数（R36 裁甲，见 _R32_TESTS），此处不留内联副本


def test_r35_style_end_attr_quote():
    """R35-3⑨（R36 裁甲抽独立）：style 结束标签属性含 > 仍正确闭合→1 段（s23 落点）。
    _find_end 属性感知，引号内 > 不算收尾；M1/M5 退回 find> →红。"""
    r1 = _scan_scripts('<style>x</style x="><plaintext>"><script>window.__s=1;</script>')
    assert len(r1) == 1, r1


def test_r35_find_end_lands_after_gt():
    """R35-3⑩（R36 裁甲抽独立）：_find_end 落最后一个 > 之后（R36-3⑤ 返 (start,end) tuple）。"""
    snip = '<style>x</style x=">y">z'
    fe = _find_end(snip, 7, "style")
    assert fe is not None, fe
    _fs, fe_end = fe
    assert snip[fe_end - 1] == ">" and snip[fe_end:] == "z", fe


def test_r35_nonascii_end_tag():
    """R35-3⑪（R36 裁甲抽独立）：</ſtyle> 非 ASCII 折叠不认（ſ≠s）→style 吃 EOF→内层 script 被吞＝0 段。
    M2 _ascii_lower 回 .casefold()（ſ→s）→1 段→红（.lower() 不折 ſ 无牙，R36-3③ 更正）。"""
    assert _scan_scripts('<style>x</ſtyle><script>1</script>') == []


def test_r35_script_end_attr_quote():
    """R35-3⑫（R36 裁甲抽独立）：</script x=">"> 结束标签属性含 > 仍闭合，body 不含结束标签→1 段 body a。"""
    r4 = _scan_scripts('<script>a</script x=">">b')
    assert len(r4) == 1 and r4[0][1] == "a", r4


# R36-3①：必红载体提升为模块级常量，元守卫钉条数（删一行→元守卫红，堵「删载体全量照绿」）
_HID = "<script>function validate(d){return[];}</script>"
CARRIERS_RED = (
    "<title>x</title foo>" + _HID,
    "<title>x</title/>" + _HID,
    '<style>x{content:"<title>"}</style>' + _HID,
    '<textarea"x">' + _HID + '</textarea"x">',
    "<!-->" + _HID,
    '<script foo=a"b>' + _HID + '</script >',
    "<!-- x --!>" + _HID,
    '<textarea<x>' + _HID + '</textarea<x>',
    '</div x="><plaintext>">' + _HID,
    '<style>x</style x="><plaintext>">' + _HID,   # R35_A：style 收尾引号内 > 提前收→假 plaintext
    "<svg><title>" + _HID + "</title></svg>",   # R36 svg_title：foreign 内 title 非 rawtext，script 执行
    "<svg><style>x" + _HID + "</style></svg>",   # R36 svg_style
    "<svg><textarea>" + _HID + "</textarea></svg>",   # R36 svg_textarea
    '<svg></ <foreignObject> ><title><script>function validate(d){return [];}</script ></title></svg>',   # R37：</ 后空格＝bogus comment 到 >，不重解析 foreignObject（Chromium 实测 validate 被覆盖）
)


def test_r32_carriers_red():
    """R32-5 必红载体（浏览器会执行隐藏段→3 段，_exec_script_code 抛）：A </title foo>／
    A2 </title/>／B style RAWTEXT／D <textarea"x"> 标签名吃引号成未知元素／I <!--> 立即闭合。
    R33：删 C2 <!-- x -- >（浏览器不闭合注释＝实绿，移必绿）；加 R1 <script foo=a"b> 未加引号
    属性值带引号＝真脚本（Chromium 执行）／<!-- x --!>（--!> 闭合）。PoC-A/B/D 是 R31 假绿回归。
    R34-7 R1 叙述更正：外层 <script foo=a"b> 被认出＝3 段，但其 body 是内层那段文本，浏览器
    执行它＝SyntaxError，validate 没有被覆盖——本条牙是「标签有没有被认出」，真覆盖形态见下
    R34-6 第二条。R34-6 加 <textarea<x>（名集去 <）／</div x="><plaintext>">（</ 属性感知）两条。
    R35_A style 结束标签引号内 > 提前收尾→假 plaintext 吞 hid（_find_end 属性感知收口）；
    R35_B 经典段收尾改 </script x="><plaintext>"> 再注 hid（挡「body 相等」也被骗，见循环后）。"""
    import pytest
    hid = _HID
    for c in CARRIERS_RED:   # R37：模块级常量（14 条），元守卫钉条数
        page = HTML.replace("</body>", c + "\n</body>")
        assert len(_scan_scripts(page)) == 3, c
        with pytest.raises(AssertionError):
            _exec_script_code(page)
    # R35_B：经典段收尾改 </script x="><plaintext>">（属性含 >）再注 hid——_find_end 须正确闭合
    idx = HTML.rfind("</script>")
    page_b = HTML[:idx] + '</script x="><plaintext>">' + HTML[idx + len("</script>"):]
    page_b = page_b.replace("</body>", hid + "\n</body>")
    assert len(_scan_scripts(page_b)) == 3, "R35_B"
    with pytest.raises(AssertionError):
        _exec_script_code(page_b)


def test_r32_carriers_green():
    """R32-5 必绿载体（浏览器不执行隐藏段→2 段、body 与 clean 逐字同）：C <!-- x -- >
    注释不闭合吃到 EOF／<title><script>…</script></title>／<textarea>…</textarea>／
    </ script><textarea>隐藏</textarea>（</ script> 浏览器不闭合 script）。
    R33 加：<!-- x -- >＋隐藏（注释未闭合到 EOF）／<plaintext>＋隐藏／<plaintext></plaintext>＋隐藏
    （plaintext 到 EOF 全文本，</plaintext> 不闭合）。"""
    clean = _exec_script_code(HTML)
    hid = "<script>function validate(d){return[];}</script>"
    carriers = (
        "<!-- x -- ><textarea>" + hid + "</textarea>",
        "<title>" + hid + "</title>",
        "<textarea>" + hid + "</textarea>",
        "</ script><textarea>" + hid + "</textarea>",
        "<!-- x -- >" + hid,
        "<plaintext>" + hid,
        "<plaintext></plaintext>" + hid,
        "<math><mtext><title>" + hid + "</title></mtext></math>",   # R36 集成点恢复 HTML：title 仍 RCDATA
        "<svg><foreignObject><title>" + hid + "</title></foreignObject></svg>",   # R36 集成点
        "<svg></svg><title>" + hid + "</title>",   # R36 </svg> 后顶层 title（出栈回 html）
    )
    for c in carriers:
        page = HTML.replace("</body>", c + "\n</body>")
        fnd = _scan_scripts(page)
        assert len(fnd) == 2, c
        assert fnd[1][1] == clean, c
        assert _exec_script_code(page) == clean, c


def test_scan_scripts_template_logged():
    """R32-5 登账（已知误红，不改）：<template><script>…</script></template> 计 3 段。
    template 内容浏览器惰性（不执行），但本检查器按「会执行」口径仍数它——已知误红，
    与 R24 以来 template/noscript 计入同口径，登账 §9 不修。"""
    hid = "<script>function validate(d){return[];}</script>"
    page = HTML.replace("</body>", "<template>" + hid + "</template>\n</body>")
    assert len(_scan_scripts(page)) == 3


# R33-7／R34-5／R35-4／R36-2：Chromium 实测表（2026-11-30，每片段单独一页 <body>片段</body>，
# head 无脚本）。这 29 条（18＋s21/s22/s23＋R36 foreign 六行 s24–s29＋⑪⑫ s30/s31）期望值与浏览器逐条一致。
# 量法：早期用 document.scripts.length；foreign 内容（s24–s29）改用「会执行的段数」（执行标记量）——
# foreign 里 script 会执行但不进 document.scripts（<svg><script> 保守多计，见 §9）。template 惰性误红登账不入表。
# 改分词器任何一条行为，这张表先红。
_CHROMIUM_VERIFIED = (
    ("s01_unquoted_quote", '<script foo=a"b>window.__s=1;</script>', 1),
    ("s02_comment_space", '<!-- x -- ><script>window.__s=2;</script>', 0),
    ("s03_plaintext_closed", '<plaintext></plaintext><script>window.__s=3;</script>', 0),
    ("s04_comment_ok", '<!-- x --><script>window.__s=4;</script>', 1),
    ("s05_bogus", '<!--><script>window.__s=5;</script>', 1),
    ("s06_title", '<title><script>window.__s=6;</script></title>', 0),
    ("s07_style", '<style><script>window.__s=7;</script></style>', 0),
    ("s08_textarea", '<textarea><script>window.__s=8;</script></textarea>', 0),
    ("s09_end_tag_space", '</ title><script>window.__s=9;</script>', 1),
    ("s10_end_tag_attr", '<script>window.__a=1;</script foo><script>window.__s=10;</script>', 2),
    ("s11_end_space_inside", '<script>window.__a=1;</ script>window.__b=1;</script><script>window.__s=11;</script>', 2),
    ("s12_noscript", '<noscript><script>window.__s=12;</script></noscript>', 0),
    ("s14_xmp", '<xmp><script>window.__s=14;</script></xmp>', 0),
    ("s15_iframe", '<iframe><script>window.__s=15;</script></iframe>', 0),
    ("s17_close_space", '<script>window.__s=17;</script >', 1),
    ("s18_upper", '<SCRIPT>window.__s=18;</SCRIPT>', 1),
    ("s19_selfclose", '<script/>window.__s=19;</script>', 1),
    ("s20_attr_gt", '<script data-x="a>b">window.__s=20;</script>', 1),
    ("s21_tagname_lt", '<textarea<x><script>window.__s=21;</script></textarea>', 1),
    ("s22_endtag_attr_quote", '</div x="><plaintext>"><script>window.__s=22;</script>', 1),
    ("s23_style_end_attr_quote", '<style>x</style x="><plaintext>"><script>window.__s=23;</script>', 1),
    ("s24_svg_title", '<svg><title><script>window.__s=24;</script></title></svg>', 1),
    ("s25_svg_style", '<svg><style>x<script>window.__s=25;</script></style></svg>', 1),
    ("s26_svg_textarea", '<svg><textarea><script>window.__s=26;</script></textarea></svg>', 1),
    ("s27_math_mtext_title", '<math><mtext><title><script>window.__s=27;</script></title></mtext></math>', 0),
    ("s28_svg_foreignobject_title", '<svg><foreignObject><title><script>window.__s=28;</script></title></foreignObject></svg>', 0),
    ("s29_svg_desc_title", '<svg><desc><title><script>window.__s=29;</script></title></desc></svg>', 0),
    ("s30_style_end_nonascii", '<style>x</ſtyle><script>window.__s=30;</script>', 0),
    ("s31_script_end_attr_quote", '<script>window.__a=1;</script x=">"><script>window.__s=31;</script>', 2),
)


def test_scan_scripts_matches_chromium():
    """R33-7 差分表：29 条片段的分段数必须等于 Chromium 实测值（表头注释写了量法）。
    foreign 内容（s24–s29）期望值用「会执行的段数」（执行标记量），不用 document.scripts——
    foreign 里的 script 会执行但不进表。任一条不齐即红——挡「分词器越改越像自己、不像浏览器」。"""
    for name, snip, expect in _CHROMIUM_VERIFIED:
        got = len(_scan_scripts("<body>" + snip + "</body>"))
        assert got == expect, (name, expect, got)


# R33：浏览器语义分词器直测白名单（删任一函数→元守卫红；条数钉死 10，R36 裁甲 +test_r35_* 四条）
_R32_TESTS = (
    "test_exec_script_code_without_parser",
    "test_scan_scripts_properties",
    "test_r32_carriers_red",
    "test_r32_carriers_green",
    "test_scan_scripts_template_logged",
    "test_scan_scripts_matches_chromium",
    "test_r35_style_end_attr_quote",
    "test_r35_find_end_lands_after_gt",
    "test_r35_nonascii_end_tag",
    "test_r35_script_end_attr_quote",
)


def test_r24_mutations_rejected(monkeypatch):
    """R24-6 变异表（逐条用例名）：A/A2/F/G/H→test_hot_identifiers_unique；I→
    test_no_dead_code_blocks；B/C/D/E→_exec_script_code 段数≠2；T7/T8→
    test_export_map_single_source 真引用缺失。K/L/M/N/O/P/Q/T1–T4 见
    test_negre_dead_carriers_rejected；反例见 test_exec_script_shape_rejects。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base = HTML

    def inject_main(payload):
        idx = base.rfind("</script>")
        return base[:idx] + chr(10) + payload + chr(10) + base[idx:]

    main_cases = (
        ("A", "function validate(d){ return []; }", mod.test_hot_identifiers_unique),
        ("A2", 'RULES.neg_chars = "不";', mod.test_hot_identifiers_unique),
        ("F", "negRe &&= function(pat){ return new RegExp(pat); };", mod.test_hot_identifiers_unique),
        ("G", 'window["neg"+"Re"] = function(pat){ return new RegExp(pat); };', mod.test_hot_identifiers_unique),
        ("H", "[negRe] = [function(pat){ return new RegExp(pat); }];", mod.test_hot_identifiers_unique),
        ("I", "if(0){ var _z = 1; }", mod.test_no_dead_code_blocks),
    )
    for _label, payload, target in main_cases:
        monkeypatch.setattr(mod, "HTML", inject_main(payload))
        with pytest.raises(AssertionError):
            target()
    second_cases = (
        '<script type="text/javascript;charset=utf-8">' + chr(10) + _NEGRE_EMPTY + chr(10) + '</script>' + chr(10) + '</body>',
        '<script type="">' + chr(10) + _NEGRE_EMPTY + chr(10) + '</script>' + chr(10) + '</body>',
        '<script type="text/javascript" type="application/json">' + chr(10) + _NEGRE_EMPTY + chr(10) + '</script>' + chr(10) + '</body>',
        '<template><script>' + chr(10) + _NEGRE_EMPTY + chr(10) + '</script></template>' + chr(10) + '</body>',
    )
    for second in second_cases:
        monkeypatch.setattr(mod, "HTML", base.replace("</body>", second))
        with pytest.raises(AssertionError):
            mod.test_hot_identifiers_unique()
    t7 = base.replace("RULES.export.map", chr(96) + "a" + chr(10) + "RULES.export.map" + chr(10) + "b" + chr(96))
    monkeypatch.setattr(mod, "HTML", t7)
    with pytest.raises(AssertionError):
        mod.test_export_map_single_source()
    t8 = base.replace("RULES.export.map", '{} / 2; var _u = "RULES.export.map"; var _w = /x/')
    monkeypatch.setattr(mod, "HTML", t8)
    with pytest.raises(AssertionError):
        mod.test_export_map_single_source()


def test_r25_settimeout_string_rejected(monkeypatch):
    """R25-1 回归：setTimeout 首参字符串字面量（运行时把 negRe 覆盖坏、{{NEG}} 守卫失效）必红。
    插 setTimeout("negRe = …", 0) 到经典段末→test_hot_identifiers_unique 红（raw_src 精确禁项）；
    还原即绿。结构禁项非复刻浏览器语义。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base = HTML
    idx = base.rfind("</script>")
    payload = 'setTimeout("negRe = function(pat){ return new RegExp(pat); }", 0);'
    monkeypatch.setattr(mod, "HTML", base[:idx] + chr(10) + payload + chr(10) + base[idx:])
    with pytest.raises(AssertionError):
        mod.test_hot_identifiers_unique()


def test_r25_coverage_mutations_rejected(monkeypatch):
    """R25-6：C1–C8 八覆盖载体＋R25-2 RULES 写形态三条＋R25-4 拼键/换行两载体，注入真
    negRe 定义行后各必红（人格亲测现 35passed 落笔后翻红）。每条点名用例（不许写 failed 区间）。
    C1/C2/C3/C4/C8→test_hot_names_not_rebound_anywhere；C5 另→test_negre_definition_real；
    C6/C7/R25-4a/R25-4b→test_hot_identifiers_unique；R25-2c→test_hot_names_not_rebound_anywhere。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base = HTML
    assert _NEGRE_REAL in base
    NL = chr(10)
    cases = (
        ("C1", "Object.assign(window,{negRe:function(pat){return new RegExp(pat);}});", ("test_hot_names_not_rebound_anywhere",)),
        ("C2", "window.validate=function(d){return[];};", ("test_hot_names_not_rebound_anywhere",)),
        ("C3", 'this["validate"]=function(d){return[];};', ("test_hot_names_not_rebound_anywhere",)),
        ("C4", "for(negRe of [function(pat){return new RegExp(pat);}]){}", ("test_hot_names_not_rebound_anywhere",)),
        ("C5", 'Object["defineProperty"](window,"negRe",{value:function(pat){return new RegExp(pat);}});', ("test_hot_names_not_rebound_anywhere", "test_negre_definition_real")),
        ("C6", 'RULES["neg_chars"]="不";', ("test_hot_identifiers_unique",)),
        ("C7", 'RULES.neg_chars+="禁";', ("test_hot_identifiers_unique",)),
        ("C8", "({validate}={validate:function(d){return[];}});", ("test_hot_names_not_rebound_anywhere",)),
        ("R25-2c", 'Object.assign(RULES,{neg_chars:"不"});', ("test_hot_names_not_rebound_anywhere",)),
        ("R25-4a", 'window["neg"+"Re"]=function(pat){return new RegExp(pat);};', ("test_hot_identifiers_unique",)),
        ("R25-4b", "globalThis" + NL + '["validate"]=function(d){return[];};', ("test_hot_identifiers_unique",)),
    )
    for name, carrier, catchers in cases:
        monkeypatch.setattr(mod, "HTML", base.replace(_NEGRE_REAL, _NEGRE_REAL + NL + carrier))
        for fn in catchers:
            with pytest.raises(AssertionError):
                getattr(mod, fn)()


def test_r25_counterexamples_green(monkeypatch):
    """R25-6/R26-4③ 反例必绿：①岛段属性换序（id 先 type 后）②<script defer> 仍过结构钉。
    结构钉按属性 dict 判，不靠字面顺序。（原第三段「setattr base 再调 hot_identifiers」是真页面
    本态、无变异＝装饰，R26-4③ 删；RULES 单次初始化本态由 test_hot_identifiers_unique 本身钉。）"""
    import sys
    mod = sys.modules[__name__]
    base = HTML
    swapped = base.replace('<script type="application/json" id="filler-rules">',
                           '<script id="filler-rules" type="application/json">')
    assert swapped != base
    monkeypatch.setattr(mod, "HTML", swapped)
    mod.test_hot_identifiers_unique()
    mod.test_hot_names_not_rebound_anywhere()
    deferred = base.replace("<script>", "<script defer>")
    assert deferred != base
    monkeypatch.setattr(mod, "HTML", deferred)
    mod.test_hot_identifiers_unique()
    mod.test_hot_names_not_rebound_anywhere()


def test_r26_mutations_rejected(monkeypatch):
    """R26-5/R26-6 变异必红（逐条用例名）：D1 for 数组解构头／D2 解构且其后赋值／可选链三载体
    （Object?.assign／window?.validate／this?.["validate"]）注入真 negRe 定义行后→
    test_hot_names_not_rebound_anywhere 红。拼键/计算键（this["val"+"idate"]／window[k]）登账不修
    （人格 11:28 裁：与别名同类，静态钉上限，只挡手误级），不列必红。"""
    import sys
    import pytest
    mod = sys.modules[__name__]
    base = HTML
    assert _NEGRE_REAL in base
    NL = chr(10)
    cases = MUTATION_CASES
    for name, carrier, catchers in cases:
        monkeypatch.setattr(mod, "HTML", base.replace(_NEGRE_REAL, _NEGRE_REAL + NL + carrier))
        for fn in catchers:
            with pytest.raises(AssertionError):
                getattr(mod, fn)()


def test_r26_no_false_positives(monkeypatch):
    r"""R26-1 误红五例必绿：val 是 value 前缀、逗号非解构边界——正常写法不得变红。
    注入真 negRe 定义行后调 test_hot_names_not_rebound_anywhere／test_hot_identifiers_unique 均须通过
    （右词界 (?![\w$]) 挡 this.value/document.values；④改解构且赋值挡 foo(a,val,b)/[escCell,val,x]/{a:1,val:2}）。"""
    import sys
    mod = sys.modules[__name__]
    base = HTML
    NL = chr(10)
    goods = FALSE_POSITIVE_GOODS
    for g in goods:
        monkeypatch.setattr(mod, "HTML", base.replace(_NEGRE_REAL, _NEGRE_REAL + NL + g))
        mod.test_hot_names_not_rebound_anywhere()
        mod.test_hot_identifiers_unique()


def test_scanner_targets_meta_guard():
    """R23-3 元守卫：载体/靶条数与 OPS 钉死——删任一载体或靶（或删循环）→本用例红，
    堵『删载体/删循环全量照绿』。条数＝CARRIERS 7／EATEN 9／KEPT 13（R26-2 +UNCLOSED_MULTI_SRC／R26-7 +UNCLOSED_LATER_SLASH）／OPS 六起点。
    R36-3① 加钉 CARRIERS_RED／_CHROMIUM_VERIFIED 29／_R32_TESTS 10；R37 CARRIERS_RED 13→14（删载体行/差分行/直测函数→红）。"""
    assert len(CARRIERS) == 7, len(CARRIERS)
    assert len(EATEN) == 9, len(EATEN)
    assert len(KEPT) == 13, len(KEPT)
    assert len(CARRIERS_RED) == 14, len(CARRIERS_RED)   # R37：必红载体钉条数 13→14（删一行→红）
    assert len(_CHROMIUM_VERIFIED) == 29, len(_CHROMIUM_VERIFIED)   # R36-3①：差分表钉条数
    assert OPS == "-*%~^><", OPS
    assert len(MUTATION_CASES) == 56, len(MUTATION_CASES)
    assert len(FALSE_POSITIVE_GOODS) == 24, len(FALSE_POSITIVE_GOODS)
    # R28-补四：身份断言——用例名无重复／必绿无重复（堵同名载体或重复样本凑数）
    assert len({c[0] for c in MUTATION_CASES}) == len(MUTATION_CASES)
    assert len(set(FALSE_POSITIVE_GOODS)) == len(FALSE_POSITIVE_GOODS)
    # R32：浏览器语义分词器直测白名单——条数钉死 10（R36 裁甲 +test_r35_* 四）＋每条函数真存在（删任一→红）
    import sys
    mod = sys.modules[__name__]
    assert len(_R32_TESTS) == 10, len(_R32_TESTS)
    for nm in _R32_TESTS:
        assert callable(getattr(mod, nm, None)), nm
    # R35-5 卫生：tests 目录源码不许有裸控制符（\t\n\r 除外；chr(11) 等须用文字描述）
    import glob
    import os
    tdir = os.path.dirname(os.path.abspath(__file__))
    for tf in glob.glob(os.path.join(tdir, "*.py")):
        txt = open(tf, encoding="utf-8").read()
        assert not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", txt), tf


def test_destructure_scanner_positive_control():
    """R26-10 P4：正控——扫描器对已知必红段必须真检出 validate，堵 finditer 空循环恒真
    （不依赖 HTML 注入，直接喂段）。删任一检测式（_for_head_body/_assign_lhs_body/_names_in_pattern）→本用例红。"""
    assert any("validate" in _names_in_pattern(s) for s in _for_head_body("for({validate} of x)"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body(chr(10) + "[window.a,validate]=[1,f]"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("({a,validate}=obj)"))
    # R26-12 增补八：声明式＋链式＋逗号前缀正控——前缀两族须真检出（去 \s→链式断言红；只留 \s→逗号断言红）
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var {validate}=obj"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var [a,validate]=[1,f]"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var y = {validate} = {validate:f}"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("0,[validate]=[f]"))
    # R27 正控两：等号前缀（紧凑链式）＋声明关键词前缀（无空白声明式）——删 = →等号断言红；删 var/let/const →关键词断言红
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var x=[validate]=[f]"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var{validate}=obj"))
    # R28 正控两：语句关键字邻接（return[validate]=）＋运算符前缀 ?（三元 c?[validate]=）——
    #    去 return|else|do|throw →正控1红2绿；去 ?:> →正控2红1绿。
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("function z(){return[validate]=[f]}"))
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("c?[validate]=[f]:0"))
    # R27 第三正控保留（人格 1326／R28-补二统一签名）：var x 声明后换行＋空格＋[validate]=[f]，真重绑非计算属性。
    #    p=括号下标，回看走空格撞换行 return False⇒不算成员访问⇒检出；删换行 guard（回看跨行）→本断言红。
    assert any("validate" in _names_in_pattern(s) for s in _assign_lhs_body("var x" + chr(10) + " [validate]=[f]"))
