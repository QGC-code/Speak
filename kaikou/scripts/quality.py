"""Synthetic quality cases. Check reported observations only. No storage or I/O."""

_IDS = ("qa-01", "qa-02", "qa-03")
_SUCCESS = "这部分核对一致。推理和独立掌握程度未观察，需结合实际说明另评。"


def lesson_ids():
    return list(_IDS)


def _case(lesson_id, transfer):
    if lesson_id not in _IDS:
        raise ValueError("Unknown quality lesson")
    if type(transfer) is not bool:
        raise ValueError("Expected a boolean transfer flag")
    if lesson_id == "qa-01":
        label, counts, more = (
            ("封套图案偏移", ((9, 300), (12, 1200)),
             "按表面类型复查，A 的哑面为 9/150，亮面为 0/150。B 的哑面为 12/200，亮面为 0/1000。")
            if transfer else
            ("装饰贴纸出现白点", ((12, 1200), (8, 200)),
             "按图案复查，A 的深色图案为 12/240，浅色为 0/960。B 的深色图案为 8/160，浅色为 0/40。"))
        (a, na), (b, nb) = counts
        question = (
            f"模拟抽检 · {label}\nA 线检了 {na} 张，{a} 张有问题。B 线检了 {nb} 张，{b} 张有问题。"
            "两条线判定标准相同，每张只计一次。\n"
            "如果先复查本次抽样中不良率更高的一条线，你选哪条？说出两条线的不良率和理由。")
        rates = {"A": 100 * a / na, "B": 100 * b / nb}
        return question, more + "分层后，你还会把总比例差异归因于产线吗？下一步查什么？", rates

    if lesson_id == "qa-02":
        if transfer:
            question = (
                "模拟试印 · 纸张与图案\n每组 200 张。A 用 P 纸印细线图，2 张模糊。"
                "B 用 Q 纸印实地图，10 张模糊。可补印 C（P 纸、实地图）或 D（Q 纸、细线图）。")
            conditions = {"A": "细线图", "B": "实地图", "C": "实地图", "D": "细线图"}
            more = "每组仍为 200 张。C 有 9 张模糊，D 有 2 张模糊。你会优先调查哪种差异？为什么？"
        else:
            question = (
                "模拟试印 · 纸张与设备\n每组 200 张。A 用一号机和 X 纸，2 张掉色。"
                "B 用二号机和 Y 纸，10 张掉色。可补印 C（一号机、Y 纸）或 D（二号机、X 纸）。")
            conditions = {"A": 1, "B": 2, "C": 1, "D": 2}
            more = "每组仍为 200 张。C 有 9 张掉色，D 有 3 张掉色。两个对照的方向一致吗？还需排除什么？"
        question += ("\n除题中列出的因素外，其他试印条件暂视为一致。若想单独比较纸张，"
                     "你会选哪一对组？说出两个字母，并说明为什么这对组有用。")
        return question, more, conditions

    label, counts, more = (
        ("调整封套套印参数", (80, 60, 70, 40),
         "记录显示两条线都更换了纸批，对照线还更换了图案。你会如何重新安排下一次验证？")
        if transfer else
        ("改用新版贴纸定位模板", (50, 20, 40, 30),
         "原来试点线同期还减少了复杂图案的比例。要判断模板是否有效，你想补看哪些数据？"))
    p0, p1, c0, c1 = counts
    question = (
        f"模拟改善 · {label}\n只有试点线采用新方案。每条线改动前、后各抽检 1000 张，判定标准一致。"
        f"试点线外观不良从 {p0} 张变成 {p1} 张，对照线从 {c0} 张变成 {c1} 张。\n"
        "两条线的不良率各下降了多少个百分点？试点降幅减去对照降幅是多少？"
        "据此是否建议向其他线推广？说一条理由。")
    values = {"pilot_pp": (p0 - p1) / 10, "control_pp": (c0 - c1) / 10,
              "net_pp": ((p0 - p1) - (c0 - c1)) / 10}
    return question, more, values


def prompt(lesson_id):
    return _case(lesson_id, False)[0]


def transfer_prompt(lesson_id):
    return _case(lesson_id, True)[0]


def evidence(lesson_id, transfer=False):
    """Only show after the learner has made and explained an initial judgment."""
    return "复查数据 · " + _case(lesson_id, transfer)[1]


def _result(ok, retry):
    return {"passed": ok, "feedback": _SUCCESS if ok else retry}


def _check(lesson_id, submission, transfer):
    values = _case(lesson_id, transfer)[2]
    if not isinstance(submission, dict):
        return _result(False, "没有可核对的字段。先看原答，缺失的部分请学习者自己补充。")
    if lesson_id == "qa-02":
        pair = submission.get("groups")
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) for x in pair):
            return _result(False, "选择两组后再比较。")
        left, right = (x.strip().upper() for x in pair)
        if left == right or left not in values or right not in values:
            return _result(False, "请从 A 到 D 里选两个不同的组。")
        return _result(values[left] == values[right], "列出这两组之间同时改变了哪些条件，再选一次。")

    for key, expected in values.items():
        observed = submission.get(key)
        if type(observed) not in (int, float) or observed != expected:
            return _result(False, "按各线抽检张数分别计算百分比，再检查分母。"
                           if lesson_id == "qa-01" else
                           "先用改动前的比例减去改动后的比例，最后检查两条线相减的顺序和单位。")
    if lesson_id == "qa-01":
        choice = submission.get("priority")
        return _result(isinstance(choice, str) and choice.strip().upper() == max(values, key=values.get),
                       "对比本次不良率，指出先复查哪条线。")
    return _result(True, "")


def check(lesson_id, submission):
    return _check(lesson_id, submission, False)


def check_transfer(lesson_id, submission):
    return _check(lesson_id, submission, True)
