# -*- coding: utf-8 -*-
"""百物語 — 台本とタイムライン定義。

build(ep) で 1 本ぶんのイベント列を返す。ep は
  "1", "2", ...   第一話から順に語るシリーズ(百本の蝋燭が一話ごとに一本ずつ消える)
  "100"           最終回(語ってはならない百話目)
  "full"          最初に作った総集編「残り三話」(三話通し)

新しい話を足すには: build() の中に story_xxx() を書いて STORIES に番号と題を登録する。

イベントは上から順に時間が進む:
  ("scene", 名前)            ここから映像シーンを切り替える
  ("wait", 秒)               無音の間
  ("say", 話者, 字幕, 読み, 後ろの間, タグ)   読みが None なら字幕をそのまま読む。"@" で始まる読みは AquesTalk 風記法
  ("mark", 名前)             効果音・映像演出のきっかけ
  ("asset", 名前, 話者, 読み) 時間を進めずに声だけ合成しておく(効果音の素材)
話者: N=語り(青山龍星 しっとり) / W=語りの囁き / C=子供の声 / M=録画の中の男 / X=誰かの返事(字幕なし)
"""

# 話数 → (題, 台本の関数名)。ここに足していく
STORIES = {
    1: ("もういいかい", "mouiikai"),
    2: ("押し入れ", "oshiire"),
}

_D = "〇一二三四五六七八九"
def kanji(n):
    """1〜100 の漢数字"""
    if n == 100: return "百"
    t, o = divmod(n, 10)
    return ("" if t == 0 else ("十" if t == 1 else _D[t] + "十")) + (_D[o] if o else "")

_TSU = ["", "ひとつ", "ふたつ", "みっつ", "よっつ", "いつつ", "むっつ", "ななつ", "やっつ", "ここのつ"]
_TSU_K = ["", "一つ", "二つ", "三つ", "四つ", "五つ", "六つ", "七つ", "八つ", "九つ"]
_TALLY = ["", "いーーち。", "にーーい。", "さーーん。", "しーーい。", "ごーーお。", "ろーーく。", "しーーち。", "はーーち。", "きゅーーう。", "じゅーーう。"]

def candle_order():
    """百本の蝋燭(10 段 × 10 列。段 0 が手前)が消えていく順番。第 n 話で order[n-1] が消える"""
    import random
    cells = [(r, c) for r in range(10) for c in range(10)]
    first = [(0, 3), (0, 7), (1, 1), (0, 5), (2, 8), (1, 6), (0, 1), (2, 3)]   # 序盤は、よく見える手前から
    last = (0, 4)                                                              # 最後まで残る一本
    rest = [x for x in cells if x not in first and x != last]
    random.Random(100).shuffle(rest)
    return first + rest + [last]

def info(ep):
    """題字・札に出す文字など"""
    if ep == "full": return dict(no="", title="", rest="残り三話", slug="full", hall=False)
    n = int(ep)
    if n == 100: return dict(no="第百話", title="", rest="残り一話", slug="100", hall=False)
    nxt = n + 1
    return dict(no=f"第{kanji(n)}話", title=STORIES[n][0], rest=f"第{kanji(n)}話", slug=f"{n:03d}", hall=True, n=n,
                next_no=f"第{kanji(nxt)}話", next_title=STORIES.get(nxt, ("",))[0])


def build(ep="full"):
    E = []
    series = ep != "full"
    def scene(n): E.append(("scene", n))
    def wait(d): E.append(("wait", d))
    def mark(n): E.append(("mark", n))
    def say(who, text, read=None, after=0.55, tag=None): E.append(("say", who, text, read, after, tag))
    def asset(name, who, read): E.append(("asset", name, who, read))

    RULE1 = ("百本の蝋燭を灯し、怪談をひとつ語るたびに、一本ずつ、消していく。",
             "百本のろうそくをともし、怪談をひとつ語るたびに、一本ずつ、消していく。")
    RULE2 = ("百本目が消えたとき、本物の怪異が現れる。", "百本目が消えたとき、本物の怪異が、あらわれる。")

    def opening(told, told_read, left, left_read):
        """総集編・最終回の導入"""
        scene("warning"); wait(5.5 if not series else 4.5)
        scene("title"); mark("bell"); wait(7.0)
        scene("candles"); mark("drone_on"); wait(2.5)
        if ep == "full":
            say("N", "百物語を、ご存じでしょうか。", "ひゃくものがたりを、ご存じでしょうか。", 0.9)
        else:
            say("N", "百物語。", "ひゃくものがたり。", 1.0)
        say("N", RULE1[0], RULE1[1], 0.8)
        say("N", RULE2[0], RULE2[1], 1.1)
        pre = "今夜、すでに" if not series else "すでに、"
        say("N", f"{pre}{told}の話が語られました。", f"{'今夜、' if not series else ''}すでに、{told_read}の話が語られました。", 0.7)
        if left:
            say("N", f"残る蝋燭は、{left}。", f"残るろうそくは、{left_read}。", 1.0)
        if ep == "full":
            say("N", "どうぞ、最後まで、お付き合いください。", None, 2.0)
        else:
            wait(1.0)

    def episode(n):
        """第 n 話: 導入 → 一話 → 蝋燭が一本消える → 次回の札"""
        left = 101 - n                                   # この回の始まりに灯っている本数
        scene("warning"); wait(4.5)
        scene("title"); mark("bell"); wait(7.0)
        scene("candles"); mark("drone_on"); wait(2.5)
        if n == 1:
            say("N", "百物語を、ご存じでしょうか。", "ひゃくものがたりを、ご存じでしょうか。", 0.9)
            say("N", RULE1[0], RULE1[1], 0.8)
            say("N", RULE2[0], RULE2[1], 1.1)
            say("N", "今夜から、その百話を、一話ずつ、語ってまいります。", None, 0.8)
            say("N", "蝋燭は、百本。", "ろうそくは、百本。", 1.0)
            say("N", "どうぞ、最後の一本まで、お付き合いください。", None, 2.0)
        else:
            say("N", "百物語。", "ひゃくものがたり。", 1.0)
            say("N", RULE1[0], RULE1[1], 0.8)
            say("N", RULE2[0], RULE2[1], 1.1)
            told = n - 1
            say("N", f"すでに、{_TSU_K[told] if told < 10 else kanji(told)}の話が語られました。",
                f"すでに、{_TSU[told] if told < 10 else kanji(told)}の話が語られました。", 0.7)
            say("N", f"残る蝋燭は、{kanji(left)}本。", f"残るろうそくは、{kanji(left)}本。", 1.6)
        scene("card"); mark("clap"); wait(6.0)
        {"mouiikai": story_mouiikai, "oshiire": story_oshiire}[STORIES[n][1]]()
        mark("out"); wait(2.6)
        say("C", "", _TALLY[n] if n < len(_TALLY) else kanji(n) + "。", 1.4, "tally")   # 暗がりで、誰かが話数を数えている(字幕なし)
        say("N", f"残る蝋燭は、{kanji(left - 1)}本。", f"残るろうそくは、{kanji(left - 1)}本。", 1.2)
        say("N", "続きは、また、次の夜に。", None, 2.2)
        scene("next"); mark("endbell"); wait(8.5)
        scene("black4"); wait(1.2)

    # ───────── もういいかい ─────────
    def story_mouiikai():
        scene("candles"); wait(1.2)
        say("N", "小学生の夏、祖母の家に泊まった夜のことです。", "小学生の夏、祖母の家に泊まった、夜のことです。", 0.9)
        scene("corridor:0"); mark("insects_on"); wait(1.6)
        say("N", "夜中に、ふと目が覚めました。", None, 0.8)
        say("N", "廊下の奥から、子供の声が聞こえます。", None, 0.5)
        mark("insects_off"); wait(1.4)
        scene("corridor:1")
        say("C", "いーち。にーい。さーん。", "いーーち。にーーい。さーーん。", 1.0, "far")
        say("N", "数を、数えているのです。", "かずを、かぞえているのです。", 0.7)
        say("N", "この家に、子供は、私しかいません。", None, 1.0)
        scene("corridor:2"); mark("steps")
        say("N", "声は少しずつ、近づいてきます。", None, 0.9)
        say("C", "もう、いいかい。", "もーう、いーいかーい。", 1.4, "near")
        scene("shoji:0")
        say("N", "私は布団をかぶって、息を殺しました。", None, 1.2)
        scene("shoji:1"); mark("thud")
        say("C", "もう、いいかい。", "もーう、いーいかーい。", 1.5, "shoji")
        say("N", "返事をしてはいけない。なぜか、そう思いました。", None, 1.6)
        scene("candles")
        say("N", "やがて声は止み、気づけば、朝になっていました。", "やがて声はやみ、気づけば、朝になっていました。", 0.9)
        say("N", "祖母に話すと、祖母は顔色を変えて、言いました。", None, 0.5)
        say("N", "「返事は、しなかっただろうね」", "返事は、しなかっただろうね。", 0.9)
        say("N", "していない、と答えると、祖母はほっと息をつきました。", "していない、と答えると、祖母は、ほっと息をつきました。", 1.3)
        say("N", "帰りの車の中で、母が笑いながら言いました。", None, 0.5)
        say("N", "「あんた、ゆうべ、すごい寝言だったよ」", "あんた、ゆうべ、すごい寝言だったよ。", 0.6)
        mark("drone_dip")
        say("N", "「大きな声で、『もういいよ』って」", "大きな声で。もう、いいよ、って。", 3.0)
        say("N", "あれから、二十年。", "あれから、にじゅうねん。", 0.8)
        say("N", "声は今も、毎晩、聞こえます。", None, 0.8)
        say("N", "もう、数は数えません。", "もう、かずは、かぞえません。", 0.9)
        say("W", "耳もとで、ただ一言。", "耳もとで、ただ、ひとこと。", 1.6)
        scene("shoji:2"); mark("found")
        say("C", "みいつけた。", "みーいつけた。", 2.2, "found")
        scene("candles"); wait(2.0)

    # ───────── 押し入れ ─────────
    def story_oshiire():
        scene("candles"); wait(1.2)
        say("N", "これは、一人暮らしの男性から聞いた話です。", None, 0.8)
        say("N", "彼の部屋の押し入れは、毎朝、少しだけ開いているのだそうです。",
            "彼の部屋の押し入れは、毎朝、少しだけ、あいているのだそうです。", 0.8)
        say("N", "寝る前に、きちんと閉める。", "寝る前に、きちんとしめる。", 0.6)
        say("N", "それでも朝には、指一本ぶん、開いている。", "それでも朝には、指一本分、あいている。", 1.0)
        say("N", "気味が悪くなった彼は、ある晩、カメラを仕掛けて眠りました。", None, 0.9)
        say("N", "翌朝、映像を確かめます。", None, 0.8)
        scene("cctv:0"); mark("cam_on"); wait(1.5)
        say("N", "午前二時。", "ごぜん、にじ。", 1.0)
        say("N", "押し入れは、ひとりでに開いたのでは、ありませんでした。",
            "押し入れは、ひとりでに、あいたのでは、ありませんでした。", 0.9)
        scene("cctv:1")
        say("N", "映像の中で、眠っていたはずの彼自身が、起き上がったのです。", None, 1.0)
        scene("cctv:2"); mark("slide")
        say("N", "彼は押し入れの前に正座をして、襖を、指一本ぶん開けました。",
            "彼は押し入れの前に正座をして、ふすまを、指一本分、あけました。", 0.8)
        say("N", "そして、暗い隙間に向かって、何かを話しています。", "そして、暗いすきまに向かって、何かを話しています。", 0.9)
        mark("cam_up")
        say("N", "音量を上げると、聞こえました。", None, 1.4)
        say("M", "まだです。もう少し、待ってください。", None, 2.2)
        scene("candles"); mark("cam_off")
        say("N", "何を待たせているのか、彼には、まったく覚えがありません。", None, 0.9)
        say("N", "次の晩も、その次の晩も、彼は同じことを言っていました。", "次の晩も、その次の晩も、彼は、同じことを言っていました。", 1.0)
        say("N", "けれど、ゆうべの映像だけは、違っていたそうです。", None, 1.0)
        scene("cctv:3"); mark("cam_on2")
        say("N", "彼は隙間に向かって、深く頭を下げ、こう言いました。", "彼はすきまに向かって、深くあたまをさげ、こう言いました。", 1.5)
        say("M", "お待たせしました。明日で、結構です。", "お待たせしました。あしたで、結構です。", 2.6)
        scene("candles"); mark("cam_off2"); mark("drone_dip2"); wait(1.0)
        say("N", "私がこの話を聞いたのは、きのうのことです。", None, 1.3)
        say("N", "今日、彼に、電話はつながりません。", "きょう、彼に、電話はつながりません。", 1.2)
        scene("cctv:4"); mark("ring"); wait(6.2)
        scene("candles"); wait(2.2)

    # ───────── 第百話 ─────────
    def story100():
        asset("found", "C", "みーいつけた。")
        scene("card100"); mark("clap"); wait(6.0)
        scene("candles"); mark("final_start"); wait(1.5)
        say("N", "残る蝋燭は、一本になりました。", "残るろうそくは、いっぽんになりました。", 1.0)
        say("N", "百物語は、九十九話でやめるのが、作法です。", "ひゃくものがたりは、きゅうじゅうきゅうわでやめるのが、作法です。", 0.8)
        say("N", "百話目を語り終えると、本当に、出てしまうから。", "ひゃくわめを語り終えると、本当に、出てしまうから。", 1.2)
        say("N", "ですから、百話目は、語りません。", "ですから、ひゃくわめは、語りません。", 1.6)
        say("N", "ただ、ひとつだけ。", None, 1.0)
        say("N", "お気づきでしょうか。", None, 1.3)
        when = "今夜" if not series else "これまで"
        say("N", f"{when}、蝋燭を吹き消していたのは、私ではありません。", f"{when}、ろうそくを吹き消していたのは、私ではありません。", 1.0)
        say("N", "私はずっと、語っていただけです。", "私はずっと、語っていただけです。", 1.4)
        mark("heart_on")
        say("N", "話が終わるたび、ふっと、息を吹きかけていた方がいます。", "話が終わるたび、ふっと、息を吹きかけていた、お方がいます。", 1.6)
        say("W", "あなたの、すぐ後ろに。", "あなたの、すぐ、うしろに。", 2.4)
        say("W", "振り向かないでください。", None, 1.4)
        say("W", "振り向かなければ、まだ、大丈夫です。", None, 3.2)
        mark("out3"); wait(0.6)
        scene("black"); wait(4.5)
        say("W", "……消えましたね。", "消えましたね。", 3.0)
        scene("mirror"); mark("mirror"); wait(3.5)
        say("C", "きゅうじゅうはち。きゅうじゅうきゅう。", "@キュウジュウハチ'、キュウジュウキュ'ウ", 1.8, "count")
        say("C", "ひゃーく。", "ひゃーーく。", 2.6, "hyaku")
        say("C", "もう、いいかい。", "もーう、いーいかーい。", 1.6, "ear")
        scene("noreply"); wait(5.8)
        mark("answer")
        say("X", "もう、いいよ。", "もう、いいよ。", 0.9)   # 誰かが、返事をしてしまう(字幕なし)
        scene("black2"); wait(3.4)
        scene("face"); mark("scare"); wait(0.95)
        scene("black3"); wait(4.5)
        scene("end"); mark("endbell"); wait(9.0)
        scene("black4"); wait(1.5)

    pre = {}                       # この回が始まる前に、もう消えている蝋燭(総集編・最終回の三本の間)
    if ep == "full":
        opening("九十七", "きゅうじゅうなな", "三本", "さんぼん")
        scene("card98"); mark("clap"); wait(6.0); story_mouiikai(); mark("out1"); wait(4.5)
        scene("card99"); mark("clap"); wait(6.0); story_oshiire(); mark("out2"); wait(4.5)
        story100()
    elif ep == "100":
        pre = {"out1": -99.0, "out2": -99.0}
        opening("九十九", "きゅうじゅうきゅう", None, None)
        story100()
    elif ep.isdigit() and int(ep) in STORIES:
        episode(int(ep))
    else:
        raise SystemExit(f"unknown episode: {ep}")
    return E, dict(ep=ep, pre=pre, **info(ep))


def paths(ep, here):
    """(作業ディレクトリ, 完成動画のパス)"""
    import os
    b = os.path.join(here, "build", ep)
    if ep == "full":
        return b, os.path.join(here, "output", "nokori-sanwa", "hyakumonogatari_omnibus.mp4")
    return b, os.path.join(here, "output", "series", f"hyakumonogatari_{info(ep)['slug']}.mp4")
