"""台本データ: U.S. News Best Colleges 2027 トップ10 ショート動画(2本)

各ナレーション行:
  t      字幕として表示する文
  y      読み上げ用の文(省略時は t)。「、」の数は t と揃える
  chip   その行で出す要点ラベル(文字列か、そのリスト。任意)
  people その行で出す出身者カード(P のキー。任意)。chip と同じ行には置かない
"""

SOURCE_LABEL = "U.S. News Best Colleges 2027"

P = {  # 出身者: 表示名, ひとこと, 英語版Wikipedia記事名
    "nadella": ("サティア・ナデラ", "マイクロソフト経営者", "Satya_Nadella"),
    "sagan": ("カール・セーガン", "天文学者", "Carl_Sagan"),
    "grrm": ("ジョージ・R・R・マーティン", "作家", "George_R._R._Martin"),
    "meghan": ("メーガン妃", "英王室・元俳優", "Meghan,_Duchess_of_Sussex"),
    "bloomberg": ("マイケル・ブルームバーグ", "ブルームバーグ創業者", "Michael_Bloomberg"),
    "nitobe": ("新渡戸稲造", "教育者・『武士道』", "Nitobe_Inazō"),
    "cook": ("ティム・クック", "アップル経営者", "Tim_Cook"),
    "melinda": ("メリンダ・フレンチ・ゲイツ", "慈善家", "Melinda_French_Gates"),
    "trump": ("ドナルド・トランプ", "第45・47代大統領", "Donald_Trump"),
    "musk": ("イーロン・マスク", "テスラ / スペースX", "Elon_Musk"),
    "pichai": ("スンダー・ピチャイ", "グーグル経営者", "Sundar_Pichai"),
    "moore": ("ゴードン・ムーア", "インテル共同創業者", "Gordon_Moore"),
    "pauling": ("ライナス・ポーリング", "ノーベル賞を2度受賞", "Linus_Pauling"),
    "page": ("ラリー・ペイジ", "グーグル共同創業者", "Larry_Page"),
    "woods": ("タイガー・ウッズ", "プロゴルファー", "Tiger_Woods"),
    "hatoyama": ("鳩山由紀夫", "第93代内閣総理大臣", "Yukio_Hatoyama"),
    "bclinton": ("ビル・クリントン", "第42代大統領", "Bill_Clinton"),
    "hclinton": ("ヒラリー・クリントン", "元国務長官", "Hillary_Clinton"),
    "streep": ("メリル・ストリープ", "俳優", "Meryl_Streep"),
    "obama": ("バラク・オバマ", "第44代大統領", "Barack_Obama"),
    "gates": ("ビル・ゲイツ", "マイクロソフト創業(中退)", "Bill_Gates"),
    "zuck": ("マーク・ザッカーバーグ", "フェイスブック創業(中退)", "Mark_Zuckerberg"),
    "bezos": ("ジェフ・ベゾス", "アマゾン創業者", "Jeff_Bezos"),
    "mobama": ("ミシェル・オバマ", "元ファーストレディ", "Michelle_Obama"),
    "aldrin": ("バズ・オルドリン", "月面を歩いた宇宙飛行士", "Buzz_Aldrin"),
    "feynman": ("リチャード・ファインマン", "物理学者・ノーベル賞", "Richard_Feynman"),
    "albright": ("マデレーン・オルブライト", "初の女性国務長官", "Madeleine_Albright"),
    "ike": ("アイゼンハワー", "第34代大統領", "Dwight_D._Eisenhower"),
    "macarthur": ("マッカーサー", "陸軍元帥", "Douglas_MacArthur"),
    "chamberlin": ("ドナルド・チェンバリン", "SQLの共同開発者", "Donald_D._Chamberlin"),
    "nelson": ("ジョージ・ネルソン", "宇宙飛行士", "George_Nelson_(astronaut)"),
    "carter": ("ジミー・カーター", "第39代大統領", "Jimmy_Carter"),
    "shepard": ("アラン・シェパード", "米国初の宇宙飛行士", "Alan_Shepard"),
    "lovell": ("ジム・ラヴェル", "アポロ13号船長", "Jim_Lovell"),
    "mather": ("ジョン・マザー", "ノーベル物理学賞", "John_C._Mather"),
    "baltimore": ("デビッド・ボルティモア", "ノーベル生理学・医学賞", "David_Baltimore"),
    "doudna": ("ジェニファー・ダウドナ", "ノーベル化学賞", "Jennifer_Doudna"),
    "roydisney": ("ロイ・E・ディズニー", "ディズニー元副会長", "Roy_E._Disney"),
    "kravis": ("ヘンリー・クラビス", "KKR共同創業者", "Henry_Kravis"),
    "hawthorne": ("ナサニエル・ホーソーン", "作家『緋文字』", "Nathaniel_Hawthorne"),
    "longfellow": ("ロングフェロー", "詩人", "Henry_Wadsworth_Longfellow"),
    "hastings": ("リード・ヘイスティングス", "ネットフリックス共同創業者", "Reed_Hastings"),
    "niijima": ("新島襄", "同志社の創立者", "Joseph_Hardy_Neesima"),
    "uchimura": ("内村鑑三", "思想家", "Uchimura_Kanzō"),
    "clark": ("クラーク博士", "「少年よ大志を抱け」", "William_S._Clark"),
    "garfield": ("ガーフィールド", "第20代大統領", "James_A._Garfield"),
    "sondheim": ("スティーヴン・ソンドハイム", "ミュージカル作曲家", "Stephen_Sondheim"),
}


def S(key, rank, tie, ja, en, loc, founded, wiki, lines, short=None):
    return dict(key=key, rank=rank, tie=tie, ja=ja, en=en, loc=loc, founded=founded,
                wiki=wiki, lines=lines, short=short)


def L(t, y=None, chip=None, people=None):
    chips = [chip] if isinstance(chip, str) else list(chip or [])
    assert not (chips and people), t
    return dict(t=t, y=y or t, chips=chips, people=people or [])


NATIONAL = dict(
    id="national",
    header="総合大学編",
    title_top="アメリカ大学ランキング",
    title_main="TOP10",
    title_sub="総合大学編",
    intro_photos=["harvard", "stanford", "mit", "yale", "princeton"],
    thumb_hook=["1位はハーバード", "じゃない!?"],
    titles=["アメリカの大学ランキング最新TOP10|1位はハーバードじゃない【U.S. News 2027】 #Shorts",
            "MITが首位に。アメリカ名門大学TOP10を出身者つきで一気見【U.S. News 2027】 #Shorts",
            "ハーバードは3位。アメリカ大学ランキング2027 総合大学編 #Shorts"],
    summary="アメリカで最もよく参照される大学ランキング「U.S. News Best Colleges」2027年版(2026年9月発表)の総合大学(National Universities)部門トップ10を、カウントダウンで紹介します。各大学の特徴と、主な出身者もあわせてどうぞ。",
    tags="アメリカ大学ランキング,大学ランキング,US News,ハーバード大学,MIT,マサチューセッツ工科大学,プリンストン大学,スタンフォード大学,イェール大学,アイビーリーグ,海外大学,留学,アメリカ留学,海外進学,受験,教育,VOICEVOX,四国めたん,Shorts",
    hashtags="#アメリカ大学 #大学ランキング #ハーバード #MIT #留学 #海外大学 #Shorts",
    intro=[
        L("アメリカの大学ランキング、最新トップ10を知っていますか?"),
        L("基準は、1983年から続く一番有名なランキング、「USニューズ」。",
          chip="U.S. News|1983年から続く定番"),
        L("研究と大学院がそろった「総合大学」を、卒業率や卒業後の収入などで採点します。",
          chip=["総合大学|研究+大学院まである大学", "採点|卒業率・収入・評判など"]),
        L("2027年版を、カウントダウンでどうぞ!"),
    ],
    schools=[
        S("uchicago", 9, True, "シカゴ大学", "University of Chicago", "イリノイ州シカゴ", 1890,
          "University_of_Chicago", [
              L("同率9位は3校。まずはシカゴ大学。", chip="ロックフェラーが創設に出資"),
              L("経済学の「シカゴ学派」で知られ、世界初の原子炉もここで生まれました。",
                chip=["経済学の「シカゴ学派」", "世界初の原子炉(1942年)"]),
              L("マイクロソフトのサティア・ナデラ、天文学者カール・セーガンが出身です。",
                people=["nadella", "sagan"]),
          ]),
        S("northwestern", 9, True, "ノースウェスタン大学", "Northwestern University",
          "イリノイ州エバンストン", 1851, "Northwestern_University", [
              L("同じく9位、ノースウェスタン大学。シカゴ近郊にあります。",
                chip="シカゴ近郊・ミシガン湖畔"),
              L("ジャーナリズムと経営、そして演劇が看板です。",
                chip="ジャーナリズム・経営・演劇"),
              L("「ゲーム・オブ・スローンズ」の原作者マーティンや、メーガン妃が卒業生です。",
                people=["grrm", "meghan"]),
          ]),
        S("jhu", 9, True, "ジョンズ・ホプキンス大学", "Johns Hopkins University",
          "メリーランド州ボルチモア", 1876, "Johns_Hopkins_University", [
              L("9位の3校目は、ジョンズ・ホプキンス大学。"),
              L("アメリカ初の研究大学で、医学と公衆衛生は世界トップクラス。研究費は全米1位です。",
                chip=["アメリカ初の研究大学", "医学・公衆衛生が世界トップ級", "研究費は全米1位"]),
              L("卒業生にブルームバーグ創業者。新渡戸稲造もここで学びました。",
                people=["bloomberg", "nitobe"]),
          ]),
        S("duke", 8, False, "デューク大学", "Duke University", "ノースカロライナ州ダーラム", 1838,
          "Duke_University", [
              L("8位、デューク大学。南部ノースカロライナ州の名門です。",
                chip="南部を代表する名門"),
              L("医学に強く、バスケットボールは全米屈指の強豪。",
                chip=["医学に強い", "バスケは全米屈指の強豪"]),
              L("アップルのティム・クック、慈善家メリンダ・フレンチ・ゲイツが学びました。",
                people=["cook", "melinda"]),
          ]),
        S("penn", 7, False, "ペンシルベニア大学", "University of Pennsylvania",
          "ペンシルベニア州フィラデルフィア", 1740, "University_of_Pennsylvania", [
              L("7位、ペンシルベニア大学。創設者はベンジャミン・フランクリン。",
                chip="創設者はB・フランクリン"),
              L("世界初の大学ビジネススクール、ウォートン校が有名です。",
                chip="ビジネスの名門ウォートン校"),
              L("トランプ大統領、イーロン・マスク、グーグルのピチャイが学びました。",
                people=["trump", "musk", "pichai"]),
          ]),
        S("caltech", 5, True, "カリフォルニア工科大学", "California Institute of Technology",
          "カリフォルニア州パサデナ", 1891, "California_Institute_of_Technology", [
              L("同率5位、カリフォルニア工科大学。通称カルテック。",
                chip="通称 Caltech(カルテック)"),
              L("学部生は1学年わずか250人ほど。NASAのジェット推進研究所を運営しています。",
                chip=["1学年 約250人の少数精鋭", "NASAのJPLを運営"]),
              L("インテル創業者ゴードン・ムーア、ノーベル賞を2度受賞したポーリングが出身です。",
                people=["moore", "pauling"]),
          ], short="Caltech"),
        S("stanford", 5, True, "スタンフォード大学", "Stanford University",
          "カリフォルニア州スタンフォード", 1885, "Stanford_University", [
              L("同じく5位、スタンフォード大学。シリコンバレーの中心です。",
                chip="シリコンバレーの中心"),
              L("卒業生が起こした会社は、グーグル、ナイキ、ネットフリックスなど数えきれません。",
                chip="グーグル・ナイキを生んだ"),
              L("タイガー・ウッズ、そして鳩山由紀夫元総理もここで学びました。",
                people=["page", "woods", "hatoyama"]),
          ]),
        S("yale", 4, False, "イェール大学", "Yale University", "コネチカット州ニューヘイブン", 1701,
          "Yale_University", [
              L("4位、イェール大学。1701年創立の名門です。", chip="1701年創立"),
              L("法律と芸術に強く、大統領を5人輩出しています。",
                chip=["法律・芸術に強い", "大統領を5人輩出"]),
              L("クリントン夫妻や、メリル・ストリープも卒業生です。",
                people=["bclinton", "hclinton", "streep"]),
          ]),
        S("harvard", 3, False, "ハーバード大学", "Harvard University",
          "マサチューセッツ州ケンブリッジ", 1636, "Harvard_University", [
              L("3位、ハーバード大学。1636年創立、アメリカ最古の大学です。",
                chip="アメリカ最古の大学"),
              L("大統領を8人も輩出。研究力で比べる世界ランキングでは、今も1位です。",
                chip=["大統領を8人輩出", "研究系の世界ランクは1位"]),
              L("オバマ元大統領が卒業生。ゲイツとザッカーバーグは中退組です。",
                people=["obama", "gates", "zuck"]),
          ]),
        S("princeton", 2, False, "プリンストン大学", "Princeton University",
          "ニュージャージー州プリンストン", 1746, "Princeton_University", [
              L("2位、プリンストン大学。去年まで15年連続で1位でした。",
                chip="去年まで15年連続1位"),
              L("法科大学院も医学部も持たず、学部教育に力を注ぎます。",
                chip="学部教育を重視"),
              L("アマゾン創業者ジェフ・ベゾス、ミシェル・オバマが卒業生です。",
                people=["bezos", "mobama"]),
          ]),
        S("mit", 1, False, "マサチューセッツ工科大学", "Massachusetts Institute of Technology",
          "マサチューセッツ州ケンブリッジ", 1861, "Massachusetts_Institute_of_Technology", [
              L("そして1位は、マサチューセッツ工科大学、MIT!", chip="通称 MIT"),
              L("理工系の世界最高峰で、ノーベル賞の関係者は100人以上。",
                chip=["理工系の世界最高峰", "ノーベル賞関係者100人超"]),
              L("月面を歩いたオルドリン、物理学者ファインマンが出身です。",
                people=["aldrin", "feynman"]),
          ], short="MIT"),
    ],
    outro=[
        L("今年は「専攻別の収入」という新しい指標が加わり、順位が動きました。"),
        L("順位は指標と配点しだい。あくまで一つの物差しです。"),
        L("少人数教育の名門、リベラルアーツ・カレッジ編もぜひ見てくださいね。"),
    ],
)

LIBERAL = dict(
    id="liberal-arts",
    header="リベラルアーツ編",
    title_top="アメリカ大学ランキング",
    title_main="TOP10",
    title_sub="リベラルアーツ・カレッジ編",
    intro_photos=["williams", "amherst", "swarthmore", "pomona", "wellesley"],
    thumb_hook=["日本ではほぼ無名の", "超名門大学"],
    titles=["日本ではほぼ無名の超名門。アメリカのリベラルアーツ・カレッジTOP10【U.S. News 2027】 #Shorts",
            "ハーバード級なのに知られていない大学ランキング|新島襄やクラーク博士の母校も #Shorts",
            "アメリカ大学ランキング2027 リベラルアーツ・カレッジ編TOP10 #Shorts"],
    summary="大学院をほぼ持たず、少人数の学部教育に特化した「リベラルアーツ・カレッジ」。U.S. News Best Colleges 2027年版(2026年9月発表)のNational Liberal Arts Colleges部門トップ10を、カウントダウンで紹介します。各大学の特徴と、主な出身者もあわせてどうぞ。",
    tags="アメリカ大学ランキング,大学ランキング,US News,リベラルアーツ,リベラルアーツカレッジ,ウィリアムズ大学,アマースト大学,スワースモア大学,ポモナ大学,ウェルズリー大学,新島襄,クラーク博士,海外大学,留学,アメリカ留学,海外進学,教育,VOICEVOX,四国めたん,Shorts",
    hashtags="#アメリカ大学 #大学ランキング #リベラルアーツ #留学 #海外大学 #Shorts",
    intro=[
        L("ハーバード級なのに、日本ではほとんど知られていない名門大学があります。"),
        L("それが、リベラルアーツ・カレッジ。大学院をほぼ持たず、学部教育に特化した大学です。",
          chip="リベラルアーツ・カレッジ|学部教育に特化"),
        L("学生は2000人ほど。授業は少人数で、教授が直接教えます。",
          chip=["規模|学生は2000人ほど", "授業|少人数で教授が直接教える"]),
        L("「USニューズ」2027年版のトップ10を、カウントダウン!"),
    ],
    schools=[
        S("wellesley", 10, False, "ウェルズリー大学", "Wellesley College",
          "マサチューセッツ州ウェルズリー", 1870, "Wellesley_College", [
              L("10位、ウェルズリー大学。ボストン近郊の名門女子大です。",
                chip="ボストン近郊の名門女子大"),
              L("近くのMITの授業も履修できます。", chip="MITの授業も取れる"),
              L("ヒラリー・クリントン、初の女性国務長官オルブライトが卒業生です。",
                people=["hclinton", "albright"]),
          ]),
        S("westpoint", 9, False, "陸軍士官学校", "U.S. Military Academy (West Point)",
          "ニューヨーク州ウェストポイント", 1802, "United_States_Military_Academy", [
              L("9位、陸軍士官学校。通称ウェストポイント。", chip="通称ウェストポイント"),
              L("学費は無料で給与も出ますが、卒業後は軍務につく義務があります。",
                chip=["学費無料・給与あり", "卒業後は軍務の義務"]),
              L("アイゼンハワー大統領や、マッカーサー元帥の母校です。",
                people=["ike", "macarthur"]),
          ], short="ウェストポイント"),
        S("hmc", 8, False, "ハーヴェイ・マッド大学", "Harvey Mudd College",
          "カリフォルニア州クレアモント", 1955, "Harvey_Mudd_College", [
              L("8位、ハーヴェイ・マッド大学。理工系に特化した異色のカレッジです。",
                chip="理工系に特化"),
              L("卒業生の収入は全米トップクラス。", chip="卒業生の収入が全米トップ級"),
              L("データベース言語SQLを生んだチェンバリンや、宇宙飛行士が出身です。",
                "データベース言語、SQLを生んだチェンバリンや、宇宙飛行士が出身です。",
                people=["chamberlin", "nelson"]),
          ]),
        S("usna", 3, True, "海軍兵学校", "U.S. Naval Academy", "メリーランド州アナポリス", 1845,
          "United_States_Naval_Academy", [
              L("ここからは同率3位が5校。まずは海軍兵学校、アナポリス。", chip="通称アナポリス"),
              L("こちらも学費は無料。卒業後は海軍や海兵隊の士官になります。",
                chip=["学費無料", "海軍・海兵隊の士官を養成"]),
              L("カーター元大統領のほか、宇宙飛行士を50人以上も輩出しています。",
                people=["carter", "shepard", "lovell"]),
          ], short="アナポリス"),
        S("swarthmore", 3, True, "スワースモア大学", "Swarthmore College",
          "ペンシルベニア州スワースモア", 1864, "Swarthmore_College", [
              L("スワースモア大学。フィラデルフィア近郊にあります。", chip="フィラデルフィア近郊"),
              L("少人数ゼミで議論を重ねる「優等プログラム」が名物。工学も学べます。",
                chip=["少人数ゼミの優等プログラム", "工学も学べる"]),
              L("ノーベル賞受賞者を何人も生んだ、学究肌の大学です。",
                people=["mather", "baltimore"]),
          ]),
        S("pomona", 3, True, "ポモナ大学", "Pomona College", "カリフォルニア州クレアモント", 1887,
          "Pomona_College", [
              L("ポモナ大学。ロサンゼルス近郊にあります。", chip="ロサンゼルス近郊"),
              L("隣り合う大学どうしで授業を取り合える、「クレアモント・カレッジズ」の創設校です。",
                chip="クレアモント連合の創設校"),
              L("ゲノム編集でノーベル賞を受賞した、ジェニファー・ダウドナが卒業生です。",
                people=["doudna", "roydisney"]),
          ]),
        S("cmc", 3, True, "クレアモント・マッケナ大学", "Claremont McKenna College",
          "カリフォルニア州クレアモント", 1946, "Claremont_McKenna_College", [
              L("そのお隣が、クレアモント・マッケナ大学。", chip="ポモナ大学のお隣"),
              L("経済と政治、リーダーの育成に力を入れています。",
                chip="経済・政治・リーダー育成"),
              L("投資ファンドKKRを創業した、ヘンリー・クラビスが出身です。",
                "投資ファンド、KKRを創業した、ヘンリー・クラビスが出身です。",
                people=["kravis"]),
          ]),
        S("bowdoin", 3, True, "ボウディン大学", "Bowdoin College", "メイン州ブランズウィック", 1794,
          "Bowdoin_College", [
              L("3位の5校目は、メイン州のボウディン大学。", chip="北東部メイン州の名門"),
              L("『緋文字』の作家ホーソーンと、詩人ロングフェローは同級生でした。",
                "ヒモンジの作家ホーソーンと、詩人ロングフェローは同級生でした。",
                people=["hawthorne", "longfellow"]),
              L("ネットフリックス創業者のヘイスティングスも卒業生です。",
                people=["hawthorne", "longfellow", "hastings"]),
          ]),
        S("amherst", 2, False, "アマースト大学", "Amherst College", "マサチューセッツ州アマースト", 1821,
          "Amherst_College", [
              L("2位、アマースト大学。必修科目がほとんどない、自由なカリキュラムが特徴です。",
                chip="必修ほぼなしの自由な履修"),
              L("実は、日本と縁が深い大学です。", chip="日本と縁が深い"),
              L("同志社を創立した新島襄、内村鑑三、そして「少年よ大志を抱け」のクラーク博士が学びました。",
                people=["niijima", "uchimura", "clark"]),
          ]),
        S("williams", 1, False, "ウィリアムズ大学", "Williams College",
          "マサチューセッツ州ウィリアムズタウン", 1793, "Williams_College", [
              L("そして1位は、ウィリアムズ大学!20年以上、首位を守り続けています。",
                chip="20年以上連続で1位"),
              L("教授1人に学生2人で学ぶ、「チュートリアル」が名物です。",
                chip="教授1人に学生2人の授業"),
              L("ガーフィールド大統領や、ミュージカルの巨匠ソンドハイムを輩出しました。",
                people=["garfield", "sondheim"]),
          ]),
    ],
    outro=[
        L("知名度よりも、教育の中身で選ばれる大学たちです。"),
        L("研究大学が並ぶ総合大学編も、あわせてどうぞ!"),
    ],
)

VIDEOS = [NATIONAL, LIBERAL]


def all_schools():
    for v in VIDEOS:
        for s in v["schools"]:
            yield v, s


def people_used():
    seen = []
    for v in VIDEOS:
        for s in v["schools"]:
            for ln in s["lines"]:
                for k in ln["people"]:
                    if k not in seen:
                        seen.append(k)
    return seen
