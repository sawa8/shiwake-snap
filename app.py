"""
ShiwakeSnap（シワケスナップ）
── 副業明細をパッと仕分け ──

副業の内容を入力し、明細CSVをアップロードすると、
ルールベースで「事業候補」「私用候補」「要判断」に自動仕分けします。
"""

import io
import unicodedata
from datetime import datetime

from pathlib import Path

import pandas as pd
import streamlit as st

# ──────────────────────────────────────────────
# パス解決
# ──────────────────────────────────────────────
APP_DIR = Path(__file__).resolve().parent
FAVICON_PATH = APP_DIR / "favicon.png"
LOGO_PATH = APP_DIR / "logo.png"

# ──────────────────────────────────────────────
# ページ設定
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="ShiwakeSnap",
    page_icon=str(FAVICON_PATH) if FAVICON_PATH.exists() else "⚡",
    layout="wide",
)

# ──────────────────────────────────────────────
# カスタムCSS
# ──────────────────────────────────────────────
st.markdown("""
<style>
    /* ロゴ中央配置 */
    .logo-wrapper {
        display: flex;
        justify-content: center;
        margin: 0.5rem 0 0.8rem 0;
    }
    .logo-wrapper a img {
        cursor: pointer;
        transition: opacity 0.2s;
    }
    .logo-wrapper a img:hover {
        opacity: 0.75;
    }

    /* ステップインジケーター */
    .step-container {
        display: flex;
        justify-content: center;
        gap: 8px;
        margin: 1.2rem 0 2rem 0;
        flex-wrap: wrap;
    }
    .step-badge {
        padding: 8px 18px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
        white-space: nowrap;
    }
    .step-active {
        background: #324851;
        color: #fff;
    }
    .step-done {
        background: #7DA3A1;
        color: #fff;
    }
    .step-todo {
        background: #C8DCD8;
        color: #7DA3A1;
    }

    /* 区分タグ */
    .tag-kehi {
        background: #DDE8C8; color: #3D5A1E;
        padding: 2px 10px; border-radius: 10px;
        font-weight: 600; font-size: 0.85rem;
    }
    .tag-shiyo {
        background: #F0D4D4; color: #842029;
        padding: 2px 10px; border-radius: 10px;
        font-weight: 600; font-size: 0.85rem;
    }
    .tag-handan {
        background: #F5EDCF; color: #664D03;
        padding: 2px 10px; border-radius: 10px;
        font-weight: 600; font-size: 0.85rem;
    }
    .tag-shuunyu {
        background: #CCDED9; color: #1B4040;
        padding: 2px 10px; border-radius: 10px;
        font-weight: 600; font-size: 0.85rem;
    }

    /* サマリーカード */
    .summary-card {
        background: #fff;
        border-radius: 12px;
        padding: 1.2rem;
        box-shadow: 0 1px 4px rgba(50,72,81,0.10);
        text-align: center;
    }
    .summary-card h3 {
        margin: 0 0 4px 0;
        font-size: 0.9rem;
        color: #7DA3A1;
    }
    .summary-card .num {
        font-size: 1.8rem;
        font-weight: 700;
    }
    .summary-card .sub {
        font-size: 0.85rem;
        color: #7DA3A1;
    }

    /* ボタン調整 */
    div.stButton > button {
        border-radius: 8px;
        border: 1px solid #7DA3A1;
        color: #324851;
    }
    /* プライマリボタン */
    div.stButton > button[kind="primary"],
    div.stButton > button[data-testid="stBaseButton-primary"] {
        background-color: #324851;
        border: 1px solid #324851;
        color: #fff;
    }
    div.stButton > button[kind="primary"]:hover,
    div.stButton > button[data-testid="stBaseButton-primary"]:hover {
        background-color: #3d5a65;
        border-color: #3d5a65;
    }
    /* セカンダリボタン */
    div.stButton > button[kind="secondary"],
    div.stButton > button[data-testid="stBaseButton-secondary"] {
        background-color: #7DA3A1;
        border: 1px solid #7DA3A1;
        color: #fff;
    }
    div.stButton > button[kind="secondary"]:hover,
    div.stButton > button[data-testid="stBaseButton-secondary"]:hover {
        background-color: #6b908e;
        border-color: #6b908e;
    }
    /* 編集・休止・削除ボタン → 薄いミント */
    button[data-testid="stBaseButton-secondary"][kind="secondary"] {
        background-color: #DDE9E7 !important;
        border: 1px solid #C8DCD8 !important;
        color: #4A6B6B !important;
    }
    button[data-testid="stBaseButton-secondary"][kind="secondary"]:hover {
        background-color: #C8DCD8 !important;
    }
    /* 注釈（st.info）→ new grass */
    div[data-testid="stAlert"] {
        background-color: #E8F0D8 !important;
        border-left-color: #86AC41 !important;
        color: #324851 !important;
    }
    /* ダウンロードボタン */
    div.stDownloadButton > button {
        background-color: #324851 !important;
        border: 1px solid #324851 !important;
        color: #fff !important;
        border-radius: 8px;
    }
    div.stDownloadButton > button:hover {
        background-color: #3d5a65 !important;
        border-color: #3d5a65 !important;
    }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
# セッションステート初期化
# ──────────────────────────────────────────────
DEFAULT_PROFILES = [
    {
        "name": "ライター",
        "text": "Webメディア向けの記事ライティング（平日の夜と週末に、月8〜10本）",
        "tools": "ノートPC、文章校正ツール、AIアシスト、画像素材サービス、参考資料の書籍",
        "place": "自宅、コワーキングスペース（月会費で利用）",
        "other": "取材のため、月1〜2回、都内へ電車で移動する。ポートフォリオサイトを自分で運営している（ドメインを契約）。報酬は編集部から銀行振込で受け取る。",
        "active": True,
    },
    {
        "name": "週末開発",
        "text": "週末にスマートフォンアプリを個人開発し、アプリストアで販売している",
        "tools": "開発用のノートPC、クラウドサーバー、AIアシスト、技術書（電子書籍を含む）、テスト用の端末",
        "place": "自宅、コワーキングスペース（月会費で利用）",
        "other": "ポートフォリオ兼アプリ紹介サイトを運営している（ドメインを契約）。売上はアプリストアから銀行振込で受け取る。",
        "active": True,
    },
]


def init_state():
    defaults = {
        "current_step": 1,
        "profiles": list(DEFAULT_PROFILES),  # 登録済みプロフィール一覧
        "selected_profile_idxs": set(),      # 選択中のプロフィールindex（複数）
        "show_profile_form": False,          # 新規登録フォーム表示フラグ
        "edit_profile_idx": None,            # 編集中のプロフィールindex
        "uploaded_df": None,
        "csv_format": None,
        "classified_df": None,
        "deleted_rows": set(),   # 削除済み行のインデックス
        "confirmed": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ──────────────────────────────────────────────
# ユーティリティ関数
# ──────────────────────────────────────────────

def han_to_zen_kata(text: str) -> str:
    """半角カタカナを全角カタカナに変換"""
    return unicodedata.normalize("NFKC", text)


def clean_amount(val) -> float | None:
    """金額文字列をfloatに変換。カンマ・円記号・全角数字を処理"""
    if pd.isna(val) or val == "":
        return None
    s = str(val).strip()
    s = unicodedata.normalize("NFKC", s)
    s = s.replace(",", "").replace("円", "").replace("¥", "").replace(" ", "")
    try:
        return float(s)
    except ValueError:
        return None


def normalize_date(val) -> str:
    """日付文字列をYYYY/MM/DD形式に統一"""
    if pd.isna(val):
        return ""
    s = str(val).strip()
    s = unicodedata.normalize("NFKC", s)
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y.%m.%d", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y/%m/%d")
        except ValueError:
            continue
    # 最後の手段: pandasでパース
    try:
        dt = pd.to_datetime(s)
        return dt.strftime("%Y/%m/%d")
    except Exception:
        return s


def detect_csv_format(df: pd.DataFrame) -> str:
    """CSVのフォーマットを自動判別"""
    cols = [c.strip() for c in df.columns]
    if "利用店名" in cols or "利用金額" in cols:
        return "card"
    if "摘要" in cols or "出金額" in cols:
        return "bank"
    # ヘッダが見つからない場合はカラム数で判別
    if len(cols) == 5 and any("日" in c for c in cols):
        if any("店" in c or "名" in c for c in cols):
            return "card"
        if any("要" in c or "摘" in c for c in cols):
            return "bank"
    return "unknown"


def parse_card_csv(df: pd.DataFrame) -> pd.DataFrame:
    """カード形式CSVを統一フォーマットに変換"""
    cols = [c.strip() for c in df.columns]
    df.columns = cols

    result = pd.DataFrame()
    result["日付"] = df.iloc[:, 0].apply(normalize_date)
    result["内容"] = df.iloc[:, 1].apply(lambda x: han_to_zen_kata(str(x).strip()) if pd.notna(x) else "")
    result["金額"] = df.iloc[:, 2].apply(clean_amount)
    result["備考"] = df.iloc[:, 4].apply(lambda x: han_to_zen_kata(str(x).strip()) if pd.notna(x) else "") if len(df.columns) > 4 else ""
    result["元形式"] = "カード"
    return result.dropna(subset=["金額"])


def parse_bank_csv(df: pd.DataFrame) -> pd.DataFrame:
    """銀行形式CSVを統一フォーマットに変換"""
    cols = [c.strip() for c in df.columns]
    df.columns = cols

    result = pd.DataFrame()
    result["日付"] = df.iloc[:, 0].apply(normalize_date)
    result["内容"] = df.iloc[:, 1].apply(lambda x: han_to_zen_kata(str(x).strip()) if pd.notna(x) else "")

    # 出金額・入金額を処理
    out_col = df.iloc[:, 2].apply(clean_amount)
    in_col = df.iloc[:, 3].apply(clean_amount)

    amounts = []
    is_income = []
    for o, i in zip(out_col, in_col):
        if i is not None and i > 0:
            amounts.append(i)
            is_income.append(True)
        elif o is not None:
            amounts.append(o)
            is_income.append(False)
        else:
            amounts.append(None)
            is_income.append(False)

    result["金額"] = amounts
    result["収入フラグ"] = is_income
    result["備考"] = ""
    result["元形式"] = "銀行"
    return result.dropna(subset=["金額"])


# ──────────────────────────────────────────────
# 仕分けエンジン
# ──────────────────────────────────────────────

# デフォルトキーワード辞書
KEHI_KEYWORDS = {
    "IT・クラウド": ["クラウド", "サーバー", "サーバ", "ホスティング", "API", "ポート"],
    "AI・ツール": ["AI", "エーアイ", "アシスト"],
    "ドメイン・サイト": ["ドメイン", "ポートフォリオ", "サイト管理"],
    "コワーキング": ["コワーキング", "レンタルオフィス", "ひだまり"],
    "画像素材": ["画像素材", "ストックフォト", "ピクセルバンク", "イメージソザイ"],
    "校正・編集": ["校正", "ヨミナオシ", "校閲", "編集"],
    "開発ツール": ["開発", "プログラミング", "エディタ", "IDE"],
}

SHIYO_KEYWORDS = {
    "食料品": ["スーパー", "ネットスーパー", "食卓", "食品", "食料", "ワカバ屋", "ワカバヤ"],
    "生活用品": ["ドラッグ", "薬局", "クリーニング", "日用品", "雑貨"],
    "美容": ["美容室", "理容", "ソレイユ"],
    "娯楽": ["シネマ", "映画", "ステラ"],
    "フィットネス": ["フィットネス", "ジム", "ゴリラ"],
    "家族": ["ベビー用品", "おもちゃ", "トイズ", "コロコロ"],
    "ペット": ["ペットショップ", "動物病院", "ポチ"],
    "保険": ["損害保険", "おまもり"],
    "自動車": ["ガソリン", "ガソリンスタンド"],
    "住居": ["家賃", "ヤチン", "不動産", "フドウサン"],
    "医療": ["医療", "クリニック", "イリョウヒ"],
    "漫画喫茶": ["マンガ", "漫画喫茶", "マンガキッサ"],
    "ATM": ["ATM", "ヒキダシ"],
    "パン・ベーカリー": ["ベーカリー", "パンノミミ"],
    "ホームセンター": ["ホームセンター", "ハナマサ"],
}

HANDAN_KEYWORDS = {
    "カフェ": ["カフェ", "コーヒー", "ルミエール", "コモレビ", "ブリッジ"],
    "書籍": ["書店", "ブックストア", "書籍", "書院", "みどり堂", "ぶんぶん堂",
             "ブンボウグヤ", "ニコニコ", "デジタル配信", "テクノ書院",
             "ギジュツショ", "デジタルハイシン"],
    "通信費": ["通信サービス", "モバイル", "ヒカリモバイル", "デンワツウワ",
               "ネットカイセン", "ファイバーリンク"],
    "電器・端末": ["電器店", "タブレット", "アクセサリー", "モバイルラボ",
                   "ケーブル", "デンキノナカハラ", "ICレコーダー", "オトミミ堂"],
    "交通費": ["交通系IC", "モバイル交通", "ICチャージ"],
    "飲食店": ["居酒屋", "定食", "とりまる", "みやび", "イザカヤ", "カクレガ"],
    "郵便": ["郵便", "切手", "キッテ", "ユウビン"],
    "文房具": ["文房具", "文具", "ブンボウグ"],
    "電気代": ["電気代", "エナジー", "デンキダイ", "ヒカリエナジー"],
}


def build_profile_rules_from_selected() -> dict:
    """選択中の全プロフィールを統合してキーワードルールを構築"""
    profiles = st.session_state.profiles
    selected = st.session_state.selected_profile_idxs
    # 全選択プロフィールのテキストを結合
    parts = []
    for i in selected:
        if i < len(profiles):
            p = profiles[i]
            parts.append(f"{p['text']} {p['tools']} {p['place']} {p['other']}")
    all_text = " ".join(parts)
    return _build_rules_from_text(all_text)


def _build_rules_from_text(all_text: str) -> dict:
    """テキストからキーワードルールを動的に構築"""
    all_text = han_to_zen_kata(all_text)

    # プロフィールに基づくルール拡張
    extra_kehi = {}
    promote_from_handan = []  # 要判断→事業候補に昇格するカテゴリ

    # 取材がある → 交通費を事業候補寄りに
    if any(w in all_text for w in ["取材", "移動", "出張", "訪問"]):
        promote_from_handan.append("交通費")
        extra_kehi["取材交通費"] = ["交通系IC", "モバイル交通", "ICチャージ", "電車", "バス"]

    # 画像素材に言及 → 画像素材を事業候補に
    if any(w in all_text for w in ["画像素材", "ストックフォト", "写真素材"]):
        extra_kehi["画像素材サービス"] = ["画像素材", "ストックフォト", "ピクセルバンク", "イメージソザイ"]

    # 書籍に言及 → 書籍系を事業候補寄りに
    if any(w in all_text for w in ["書籍", "参考資料", "技術書", "参考書"]):
        promote_from_handan.append("書籍")
        extra_kehi["参考書籍"] = ["書店", "ブックストア", "書籍", "書院", "みどり堂",
                                   "ぶんぶん堂", "テクノ書院", "ギジュツショ", "デジタルハイシン"]

    # コワーキングスペースに言及
    if any(w in all_text for w in ["コワーキング", "作業場所"]):
        extra_kehi["コワーキング利用"] = ["コワーキング", "ひだまり", "ヒダマリ"]

    # 校正ツールに言及
    if any(w in all_text for w in ["校正", "文章校正"]):
        extra_kehi["校正ツール"] = ["校正", "ヨミナオシ"]

    # ドメインに言及
    if any(w in all_text for w in ["ドメイン", "ポートフォリオサイト", "サイト運営"]):
        extra_kehi["ドメイン管理"] = ["ドメイン", "ネームポスト", "ポートフォリオ"]

    # 通信サービス (家事按分の可能性を示唆)
    if any(w in all_text for w in ["通信", "ネット回線"]):
        pass  # 要判断のまま（家事按分が必要）

    # ICレコーダーなど取材用機器
    if any(w in all_text for w in ["取材", "インタビュー", "録音"]):
        extra_kehi["取材用機器"] = ["ICレコーダー", "オトミミ堂"]

    # アプリ開発関連
    if any(w in all_text for w in ["アプリ", "開発", "プログラミング"]):
        extra_kehi["開発関連"] = ["開発", "テスト", "SDK"]
        promote_from_handan.append("電器・端末")

    return {
        "extra_kehi": extra_kehi,
        "promote_from_handan": promote_from_handan,
    }


def classify_single(description: str, amount: float, memo: str,
                    is_income: bool, profile_rules: dict) -> tuple[str, str]:
    """1件の明細を分類し、(区分, 理由) を返す"""
    desc = han_to_zen_kata(description)
    memo = han_to_zen_kata(memo) if memo else ""

    # 収入チェック
    if is_income:
        return "収入", "入金（報酬・売上等）"

    # 返金チェック
    if amount < 0 or "返金" in memo or "返金" in desc or "ヘンキン" in desc:
        return "返金", f"返金処理（{desc}）"

    extra_kehi = profile_rules.get("extra_kehi", {})
    promoted = profile_rules.get("promote_from_handan", [])

    # プロフィール由来の事業候補キーワード（優先度高）
    for category, keywords in extra_kehi.items():
        for kw in keywords:
            if kw in desc:
                return "事業候補", f"プロフィールの業務内容に該当（{category}: 「{kw}」にマッチ）"

    # デフォルト事業候補キーワード
    for category, keywords in KEHI_KEYWORDS.items():
        for kw in keywords:
            if kw in desc:
                return "事業候補", f"業務関連の支出（{category}: 「{kw}」にマッチ）"

    # 私用候補キーワード
    for category, keywords in SHIYO_KEYWORDS.items():
        for kw in keywords:
            if kw in desc:
                return "私用候補", f"生活費・私的支出（{category}: 「{kw}」にマッチ）"

    # 要判断キーワード（昇格チェック付き）
    for category, keywords in HANDAN_KEYWORDS.items():
        for kw in keywords:
            if kw in desc:
                if category in promoted:
                    return "事業候補", f"プロフィールに基づき事業候補と判定（{category}: 「{kw}」にマッチ）"
                return "要判断", f"業務・私用どちらの可能性もあり（{category}: 「{kw}」にマッチ）"

    # どのルールにもマッチしない
    return "要判断", "該当するキーワードが見つかりません。内容を確認してください"


def classify_all(df: pd.DataFrame, profile_rules: dict) -> pd.DataFrame:
    """全明細を分類"""
    results = []
    for _, row in df.iterrows():
        is_income = row.get("収入フラグ", False)
        kubun, reason = classify_single(
            row["内容"],
            row["金額"],
            row.get("備考", ""),
            is_income,
            profile_rules,
        )
        results.append({"ツール仕分け": kubun, "区分": kubun, "理由": reason})

    result_df = pd.DataFrame(results)
    return pd.concat([df.reset_index(drop=True), result_df], axis=1)


def detect_duplicates(df: pd.DataFrame) -> list[tuple[int, int]]:
    """重複明細を検出"""
    dupes = []
    seen = {}
    for idx, row in df.iterrows():
        key = (str(row["日付"]), str(row["内容"]), str(row["金額"]))
        if key in seen:
            dupes.append((seen[key], idx))
        else:
            seen[key] = idx
    return dupes


# ──────────────────────────────────────────────
# 表示ヘルパー
# ──────────────────────────────────────────────

def render_step_indicator(current: int):
    """ステップインジケーターを表示"""
    steps = [
        "STEP 1: プロフィール",
        "STEP 2: CSV読込",
        "STEP 3: 仕分け結果",
        "STEP 4: CSV出力",
    ]
    badges = []
    for i, label in enumerate(steps, 1):
        if i < current:
            badges.append(f'<span class="step-badge step-done">{label}</span>')
        elif i == current:
            badges.append(f'<span class="step-badge step-active">{label}</span>')
        else:
            badges.append(f'<span class="step-badge step-todo">{label}</span>')
    st.markdown(
        f'<div class="step-container">{"".join(badges)}</div>',
        unsafe_allow_html=True,
    )


def kubun_tag(kubun: str) -> str:
    """区分に応じたHTMLタグを返す"""
    tag_map = {
        "事業候補": "tag-kehi",
        "私用候補": "tag-shiyo",
        "要判断": "tag-handan",
        "収入": "tag-shuunyu",
        "返金": "tag-shuunyu",
    }
    cls = tag_map.get(kubun, "tag-handan")
    return f'<span class="{cls}">{kubun}</span>'


def format_amount(val) -> str:
    """金額をフォーマット"""
    if pd.isna(val):
        return "-"
    return f"{int(val):,}"


# ──────────────────────────────────────────────
# STEP 1: プロフィール入力
# ──────────────────────────────────────────────

def render_step1():
    st.markdown("### STEP 1: 副業プロフィールを選択")
    st.info("本ツールは明細の整理を補助するものです。経費への算入可否の判断は行いません。最終的な判断はご自身または税理士・税務署等にご確認ください。")
    st.markdown("仕分けに使う副業を選んでください（複数選択可）。選択した副業すべてに関連する支出が「事業候補」と判定されます。")

    profiles = st.session_state.profiles
    selected = st.session_state.selected_profile_idxs

    # ── アクティブなプロフィール ──
    active_profiles = [(i, p) for i, p in enumerate(profiles) if p.get("active", True)]
    paused_profiles = [(i, p) for i, p in enumerate(profiles) if not p.get("active", True)]

    if active_profiles:
        st.markdown("**副業一覧（クリックで選択/解除）:**")
        for i, p in active_profiles:
            is_selected = i in selected
            c1, c2, c3, c4, c5 = st.columns([3, 0.7, 0.7, 0.7, 0.7])
            with c1:
                btn_type = "primary" if is_selected else "secondary"
                if st.button(p["name"], key=f"prof_sel_{i}", type=btn_type, use_container_width=True):
                    if is_selected:
                        selected.discard(i)
                    else:
                        selected.add(i)
                    st.rerun()
            with c2:
                if st.button("編集", key=f"prof_edit_{i}", use_container_width=True):
                    st.session_state.edit_profile_idx = i
                    st.session_state.show_profile_form = False
                    st.rerun()
            with c3:
                if st.button("休止", key=f"prof_pause_{i}", use_container_width=True):
                    st.session_state.profiles[i]["active"] = False
                    selected.discard(i)
                    st.rerun()
            with c4:
                if st.button("削除", key=f"prof_del_{i}", use_container_width=True):
                    st.session_state.profiles.pop(i)
                    selected.discard(i)
                    st.session_state.selected_profile_idxs = {
                        (x - 1 if x > i else x) for x in selected if x != i
                    }
                    if st.session_state.edit_profile_idx == i:
                        st.session_state.edit_profile_idx = None
                    st.rerun()
            with c5:
                if is_selected:
                    st.markdown('<span class="tag-kehi">選択中</span>', unsafe_allow_html=True)
    else:
        st.info("アクティブな副業プロフィールがありません。追加するか、休止中を再開してください。")

    # ── 休止中プロフィール ──
    if paused_profiles:
        with st.expander(f"休止中（{len(paused_profiles)}件）", expanded=False):
            for i, p in paused_profiles:
                c1, c2, c3 = st.columns([3, 1, 1])
                with c1:
                    st.markdown(f"~~{p['name']}~~ <small style='color:#999;'>（休止中）</small>", unsafe_allow_html=True)
                with c2:
                    if st.button("再開", key=f"prof_resume_{i}", use_container_width=True):
                        st.session_state.profiles[i]["active"] = True
                        st.rerun()
                with c3:
                    if st.button("削除", key=f"prof_del_p_{i}", use_container_width=True):
                        st.session_state.profiles.pop(i)
                        st.session_state.selected_profile_idxs = {
                            (x - 1 if x > i else x) for x in selected if x != i
                        }
                        st.rerun()

    # ── 新規追加ボタン ──
    st.markdown("")
    if st.button("+ 新しい副業を追加", use_container_width=True):
        st.session_state.show_profile_form = True
        st.session_state.edit_profile_idx = None
        st.rerun()

    st.markdown("---")

    # ── プロフィール編集フォーム ──
    edit_idx = st.session_state.edit_profile_idx
    if edit_idx is not None and edit_idx < len(profiles):
        ep = profiles[edit_idx]
        st.markdown(f"#### 「{ep['name']}」を編集")

        edit_name = st.text_input("プロフィール名", value=ep["name"], key="edit_name")
        edit_text = st.text_area("副業の内容", value=ep["text"], height=80, key="edit_text")
        edit_tools = st.text_area("使うもの・ツール", value=ep.get("tools", ""), height=60, key="edit_tools")
        edit_place = st.text_input("作業場所", value=ep.get("place", ""), key="edit_place")
        edit_other = st.text_area("その他（特記事項）", value=ep.get("other", ""), height=80, key="edit_other")

        ecol1, ecol2 = st.columns(2)
        can_update = bool(edit_name.strip() and edit_text.strip())
        with ecol1:
            if st.button("保存する", type="primary", use_container_width=True, disabled=not can_update):
                st.session_state.profiles[edit_idx].update({
                    "name": edit_name.strip(),
                    "text": edit_text.strip(),
                    "tools": edit_tools.strip(),
                    "place": edit_place.strip(),
                    "other": edit_other.strip(),
                })
                st.session_state.edit_profile_idx = None
                st.rerun()
        with ecol2:
            if st.button("キャンセル", key="edit_cancel", use_container_width=True):
                st.session_state.edit_profile_idx = None
                st.rerun()

    # ── 新規登録フォーム ──
    elif st.session_state.show_profile_form:
        st.markdown("#### 新しい副業プロフィールを登録")

        new_name = st.text_input("プロフィール名（表示用）", placeholder="例: デザイナー、動画編集、コンサル")
        new_text = st.text_area("副業の内容", height=80, placeholder="例: Webメディア向けの記事ライティング")
        new_tools = st.text_area("使うもの・ツール", height=60, placeholder="例: ノートPC、文章校正ツール")
        new_place = st.text_input("作業場所", placeholder="例: 自宅、コワーキングスペース")
        new_other = st.text_area("その他（特記事項）", height=80, placeholder="例: 取材のために月1〜2回移動")

        fcol1, fcol2 = st.columns(2)
        can_save = bool(new_name.strip() and new_text.strip())
        with fcol1:
            if st.button("登録する", type="primary", use_container_width=True, disabled=not can_save):
                st.session_state.profiles.append({
                    "name": new_name.strip(),
                    "text": new_text.strip(),
                    "tools": new_tools.strip(),
                    "place": new_place.strip(),
                    "other": new_other.strip(),
                    "active": True,
                })
                new_idx = len(st.session_state.profiles) - 1
                st.session_state.selected_profile_idxs.add(new_idx)
                st.session_state.show_profile_form = False
                st.rerun()
        with fcol2:
            if st.button("キャンセル", use_container_width=True):
                st.session_state.show_profile_form = False
                st.rerun()

        if not can_save:
            st.info("「プロフィール名」と「副業の内容」を入力すると登録できます。")

    # ── 選択中プロフィールの詳細表示 ──
    elif selected:
        selected_names = [profiles[i]["name"] for i in sorted(selected) if i < len(profiles)]
        st.markdown(f"#### 選択中の副業: {' / '.join(selected_names)}")

        for i in sorted(selected):
            if i >= len(profiles):
                continue
            p = profiles[i]
            with st.expander(f"{p['name']}", expanded=False):
                st.markdown(f"**副業の内容:** {p['text']}")
                if p.get("tools"):
                    st.markdown(f"**使うもの:** {p['tools']}")
                if p.get("place"):
                    st.markdown(f"**作業場所:** {p['place']}")
                if p.get("other"):
                    st.markdown(f"**その他:** {p['other']}")

        st.markdown("---")
        if st.button("次へ: CSV読み込み", type="primary", use_container_width=True):
            st.session_state.current_step = 2
            st.rerun()
    else:
        st.info("上のボタンから仕分けに使う副業を1つ以上選択してください。")


# ──────────────────────────────────────────────
# STEP 2: CSV読み込み
# ──────────────────────────────────────────────

def render_step2():
    st.markdown("### STEP 2: 明細CSVを読み込む")
    st.markdown("クレジットカードや銀行の明細CSVをアップロードしてください。")

    st.markdown("""
    **対応フォーマット:**
    - **カード形式**: 利用日, 利用店名, 利用金額, 支払回数, 備考
    - **銀行形式**: 取引日, 摘要, 出金額, 入金額, 残高
    """)

    uploaded = st.file_uploader(
        "CSVファイルを選択",
        type=["csv"],
        help="UTF-8のCSVファイルをアップロードしてください",
    )

    if uploaded is not None:
        try:
            # CSVを読み込み
            content = uploaded.read()
            # UTF-8で試行、ダメならShift-JISで
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                try:
                    text = content.decode("utf-8")
                except UnicodeDecodeError:
                    try:
                        text = content.decode("cp932")
                    except UnicodeDecodeError:
                        text = content.decode("shift_jis")

            df = pd.read_csv(io.StringIO(text))

            # フォーマット判別
            fmt = detect_csv_format(df)
            if fmt == "card":
                st.success("カード形式のCSVを検出しました")
                parsed = parse_card_csv(df)
                st.session_state.csv_format = "カード形式"
            elif fmt == "bank":
                st.success("銀行形式のCSVを検出しました")
                parsed = parse_bank_csv(df)
                st.session_state.csv_format = "銀行形式"
            else:
                st.error("CSVの形式を判別できませんでした。カード形式または銀行形式のCSVをアップロードしてください。")
                return

            st.session_state.uploaded_df = parsed

            # プレビュー
            st.markdown(f"**読み込み結果: {len(parsed)}件**")
            preview_df = parsed[["日付", "内容", "金額"]].copy()
            preview_df["金額"] = preview_df["金額"].apply(format_amount)
            st.dataframe(preview_df, use_container_width=True, hide_index=True)

            # 重複チェック
            dupes = detect_duplicates(parsed)
            if dupes:
                st.warning(
                    f"同じ日付・内容・金額の明細が {len(dupes)} 組見つかりました。"
                    "重複の可能性があります。仕分け結果で確認してください。"
                )

        except Exception as e:
            st.error(f"CSVの読み込みに失敗しました: {e}")
            return

    col1, col2 = st.columns(2)
    with col1:
        if st.button("戻る: プロフィール入力"):
            st.session_state.current_step = 1
            st.rerun()
    with col2:
        if st.session_state.uploaded_df is not None:
            if st.button("次へ: 仕分け実行", type="primary", use_container_width=True):
                # 仕分け実行
                profile_rules = build_profile_rules_from_selected()
                classified = classify_all(st.session_state.uploaded_df, profile_rules)
                st.session_state.classified_df = classified
                st.session_state.judgments = {}
                st.session_state.deleted_rows = set()
                st.session_state.confirmed = False
                st.session_state.current_step = 3
                st.rerun()


# ──────────────────────────────────────────────
# STEP 3: 仕分け結果
# ──────────────────────────────────────────────

def render_step3():
    st.markdown("### STEP 3: 仕分け結果")
    st.markdown("区分が違う場合は、各行の右側のボタンで変更できます。")

    full_df = st.session_state.classified_df
    if full_df is None:
        st.warning("先にCSVを読み込んでください。")
        return

    deleted = st.session_state.deleted_rows

    # 削除済み行を除いた表示用DataFrame
    df = full_df[~full_df.index.isin(deleted)]

    # 重複インデックスを先に計算（削除済みを除いたdfで）
    dupes = detect_duplicates(df)
    dupe_indices = set()
    if dupes:
        for a, b in dupes:
            dupe_indices.add(a)
            dupe_indices.add(b)

    # 事業候補・私用候補・要判断（収入・返金は別カウント）
    kehi_df = df[df["区分"] == "事業候補"]
    shiyo_df = df[df["区分"] == "私用候補"]
    handan_df = df[df["区分"] == "要判断"]
    income_df = df[df["区分"] == "収入"]
    refund_df = df[df["区分"] == "返金"]

    # サマリーカード
    cols = st.columns(5)
    summaries = [
        ("事業候補", len(kehi_df), kehi_df["金額"].sum(), "#86AC41"),
        ("私用候補", len(shiyo_df), shiyo_df["金額"].sum(), "#B05A5A"),
        ("要判断", len(handan_df), handan_df["金額"].sum(), "#C4A030"),
        ("収入", len(income_df), income_df["金額"].sum(), "#34675C"),
        ("返金", len(refund_df), refund_df["金額"].sum(), "#7DA3A1"),
    ]
    for col, (label, count, total, color) in zip(cols, summaries):
        with col:
            st.markdown(f"""
            <div class="summary-card">
                <h3>{label}</h3>
                <div class="num" style="color:{color}">{count}件</div>
                <div class="sub">{format_amount(total)} 円</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("")

    if dupe_indices:
        st.warning(f"重複の可能性がある明細が {len(dupes)} 組あります。フィルタで「重複」を選ぶと該当行だけ表示できます。")

    # 要判断の残り件数（一括ボタン・進行判定で使用）
    handan_count = len(handan_df)

    # 一括変更ボタン（要判断が2件以上ある場合に表示）
    if handan_count >= 2:
        st.markdown("**要判断の一括変更:**")
        bc1, bc2, bc3 = st.columns([1, 1, 2])
        with bc1:
            if st.button("要判断をすべて → 事業候補", key="bulk_kehi", use_container_width=True):
                for idx in handan_df.index:
                    st.session_state.classified_df.at[idx, "区分"] = "事業候補"
                    orig = st.session_state.classified_df.at[idx, "理由"]
                    orig = orig.split("] ")[-1] if "] " in orig else orig
                    st.session_state.classified_df.at[idx, "理由"] = f"[一括変更→事業候補] {orig}"
                st.rerun()
        with bc2:
            if st.button("要判断をすべて → 私用候補", key="bulk_shiyo", use_container_width=True):
                for idx in handan_df.index:
                    st.session_state.classified_df.at[idx, "区分"] = "私用候補"
                    orig = st.session_state.classified_df.at[idx, "理由"]
                    orig = orig.split("] ")[-1] if "] " in orig else orig
                    st.session_state.classified_df.at[idx, "理由"] = f"[一括変更→私用候補] {orig}"
                st.rerun()

    # フィルタ
    filter_options = ["すべて", "事業候補", "私用候補", "要判断", "収入", "返金"]
    if dupe_indices:
        filter_options.append("重複")
    selected_filter = st.selectbox("表示する区分", filter_options, index=0)

    if selected_filter == "すべて":
        display_df = df
    elif selected_filter == "重複":
        display_df = df[df.index.isin(dupe_indices)]
    else:
        display_df = df[df["区分"] == selected_filter]

    # ページ切り替え
    total_display = len(display_df)

    if "s3_page" not in st.session_state:
        st.session_state.s3_page = 1
    if "s3_page_size" not in st.session_state:
        st.session_state.s3_page_size = 15

    # 表示件数選択
    s3h1, s3h2 = st.columns([3, 1])
    with s3h1:
        st.markdown(f"**全 {total_display} 件**")
    with s3h2:
        s3_size_options = [15, 50, 100]
        s3_cur_idx = s3_size_options.index(st.session_state.s3_page_size) if st.session_state.s3_page_size in s3_size_options else 0
        new_s3_size = st.selectbox(
            "表示件数", s3_size_options, index=s3_cur_idx,
            key="s3_page_size_select", label_visibility="collapsed",
            format_func=lambda x: f"{x} 件表示",
        )
        if new_s3_size != st.session_state.s3_page_size:
            st.session_state.s3_page_size = new_s3_size
            st.session_state.s3_page = 1
            st.rerun()

    s3_page_size = st.session_state.s3_page_size
    total_s3_pages = max(1, (total_display + s3_page_size - 1) // s3_page_size)
    if st.session_state.s3_page > total_s3_pages:
        st.session_state.s3_page = total_s3_pages

    # 結果テーブル — 削除数が変わるたびにキーを変えてDOM全体を再構築
    table_key = f"s3_table_{len(deleted)}"
    if total_display == 0:
        st.info("該当する明細はありません。")
    else:
        # ページ操作
        if total_s3_pages > 1:
            pc1, pc2, pc3, pc4, pc5 = st.columns([1, 1, 2, 1, 1])
            with pc1:
                if st.button("<<", key="s3p_first", use_container_width=True, disabled=st.session_state.s3_page <= 1):
                    st.session_state.s3_page = 1
                    st.rerun()
            with pc2:
                if st.button("< 前", key="s3p_prev", use_container_width=True, disabled=st.session_state.s3_page <= 1):
                    st.session_state.s3_page -= 1
                    st.rerun()
            with pc3:
                st.markdown(
                    f"<div style='text-align:center;padding:6px 0;font-weight:600;'>"
                    f"{st.session_state.s3_page} / {total_s3_pages} ページ（全 {total_display} 件）</div>",
                    unsafe_allow_html=True,
                )
            with pc4:
                if st.button("次 >", key="s3p_next", use_container_width=True, disabled=st.session_state.s3_page >= total_s3_pages):
                    st.session_state.s3_page += 1
                    st.rerun()
            with pc5:
                if st.button(">>", key="s3p_last", use_container_width=True, disabled=st.session_state.s3_page >= total_s3_pages):
                    st.session_state.s3_page = total_s3_pages
                    st.rerun()

        s3_start = (st.session_state.s3_page - 1) * s3_page_size
        s3_end = min(s3_start + s3_page_size, total_display)
        page_df = display_df.iloc[s3_start:s3_end]

        with st.container(key=table_key):
            # ヘッダー行
            hdr = st.columns([0.5, 0.5, 0.5, 1, 2.4, 0.8, 0.8, 2.4])
            hdr[3].markdown("**日付**")
            hdr[4].markdown("**内容**")
            hdr[5].markdown("**金額**")
            hdr[6].markdown("**区分**")
            hdr[7].markdown("**理由**")
            st.markdown("---")

            for idx, row in page_df.iterrows():
                is_dupe = idx in dupe_indices
                kubun = row["区分"]
                is_changeable = kubun in ("事業候補", "私用候補", "要判断")

                c1, c2, c3, c4, c5, c6, c7, c8 = st.columns([0.5, 0.5, 0.5, 1, 2.4, 0.8, 0.8, 2.4])

                # ボタン（左側に配置）
                if is_changeable:
                    with c1:
                        btn_type_k = "primary" if kubun == "事業候補" else "secondary"
                        if st.button("事業", key=f"s3k_{table_key}_{idx}", type=btn_type_k, use_container_width=True):
                            st.session_state.classified_df.at[idx, "区分"] = "事業候補"
                            if kubun != "事業候補":
                                orig = row["理由"].split("] ")[-1] if "] " in row["理由"] else row["理由"]
                                st.session_state.classified_df.at[idx, "理由"] = f"[手動変更→事業候補] {orig}"
                            st.rerun()
                    with c2:
                        btn_type_s = "primary" if kubun == "私用候補" else "secondary"
                        if st.button("私用", key=f"s3s_{table_key}_{idx}", type=btn_type_s, use_container_width=True):
                            st.session_state.classified_df.at[idx, "区分"] = "私用候補"
                            if kubun != "私用候補":
                                orig = row["理由"].split("] ")[-1] if "] " in row["理由"] else row["理由"]
                                st.session_state.classified_df.at[idx, "理由"] = f"[手動変更→私用候補] {orig}"
                            st.rerun()
                    with c3:
                        if is_dupe:
                            if st.button("削除", key=f"s3d_{table_key}_{idx}", use_container_width=True):
                                st.session_state.deleted_rows.add(idx)
                                st.rerun()

                with c4:
                    st.markdown(f"{row['日付']}")
                with c5:
                    dupe_tag = ' <span style="background:#FFD6D6;color:#A00;padding:1px 6px;border-radius:8px;font-size:0.75rem;font-weight:600;">重複</span>' if is_dupe else ""
                    st.markdown(f"{row['内容']}{dupe_tag}", unsafe_allow_html=True)
                with c6:
                    st.markdown(f"{format_amount(row['金額'])} 円")
                with c7:
                    st.markdown(kubun_tag(kubun), unsafe_allow_html=True)
                with c8:
                    st.markdown(f"<small>{row['理由']}</small>", unsafe_allow_html=True)

        if total_s3_pages > 1:
            st.caption(f"{s3_start + 1} 〜 {s3_end} 件目を表示中")

    st.markdown("---")

    if handan_count > 0:
        st.warning(f"「要判断」が {handan_count} 件残っています。すべて「事業候補」か「私用候補」に変更してください。")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("戻る: CSV読込"):
            st.session_state.current_step = 2
            st.rerun()
    with col2:
        if st.button(
            "次へ: CSV出力",
            type="primary",
            use_container_width=True,
            disabled=handan_count > 0,
        ):
            st.session_state.confirmed = True
            st.session_state.current_step = 4
            st.rerun()


# ──────────────────────────────────────────────
# STEP 4: CSV出力（旧STEP 5）
# ──────────────────────────────────────────────

PREVIEW_PAGE_SIZE = 15

def render_step4():
    st.markdown("### STEP 4: 結果CSVをダウンロード")

    full_df = st.session_state.classified_df
    if full_df is None:
        st.warning("先にCSVを読み込んでください。")
        return

    # 削除済み行を除外
    df = full_df[~full_df.index.isin(st.session_state.deleted_rows)]

    # 最終サマリー（テーブル + 円グラフ2つ）
    st.markdown("**仕分け結果サマリー**")
    summary_data = df.groupby("区分").agg(
        件数=("区分", "count"),
        合計金額=("金額", "sum"),
    ).reset_index()

    # 収入・支出の合計を計算（返金は支出のマイナス＝支出を減らす）
    income_total = summary_data.loc[summary_data["区分"] == "収入", "合計金額"].sum()
    refund_total = summary_data.loc[summary_data["区分"] == "返金", "合計金額"].sum()
    expense_raw = summary_data.loc[summary_data["区分"].isin(["事業候補", "私用候補"]), "合計金額"].sum()
    expense_total = expense_raw + refund_total  # 返金はマイナス値なので加算で支出が減る
    if expense_total < 0:
        expense_total = 0
    balance = income_total - expense_total

    # テーブルに合計行を追加
    display_summary = summary_data.copy()
    display_summary["合計金額"] = display_summary["合計金額"].apply(lambda x: f"{int(x):,} 円")

    income_count = int(summary_data.loc[summary_data["区分"] == "収入", "件数"].sum())
    expense_count = int(summary_data.loc[summary_data["区分"].isin(["事業候補", "私用候補", "返金"]), "件数"].sum())

    separator_row = pd.DataFrame([{"区分": "───", "件数": "", "合計金額": "───"}])
    income_row = pd.DataFrame([{"区分": "収入 合計", "件数": income_count, "合計金額": f"{int(income_total):,} 円"}])
    expense_row = pd.DataFrame([{"区分": "支出 合計", "件数": expense_count, "合計金額": f"{int(expense_total):,} 円"}])
    balance_row = pd.DataFrame([{"区分": "差引（収入−支出）", "件数": "", "合計金額": f"{int(balance):,} 円"}])
    display_summary = pd.concat(
        [display_summary, separator_row, income_row, expense_row, balance_row],
        ignore_index=True,
    )

    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.rcParams["font.family"] = "sans-serif"
    matplotlib.rcParams["font.sans-serif"] = [
        "Hiragino Sans", "Hiragino Kaku Gothic Pro",
        "Yu Gothic", "Meiryo", "sans-serif",
    ]
    pie_colors = {
        "事業候補": "#86AC41",
        "私用候補": "#B05A5A",
        "要判断": "#C4A030",
        "収入": "#34675C",
        "返金": "#7DA3A1",
    }

    sc1, sc2, sc3 = st.columns([2, 1, 1])
    with sc1:
        st.dataframe(display_summary, use_container_width=True, hide_index=True)

    # 支出内訳グラフ（事業候補・私用候補・要判断）
    expense_data = summary_data[summary_data["区分"].isin(["事業候補", "私用候補", "要判断"])]
    with sc2:
        if len(expense_data) > 0 and expense_data["件数"].sum() > 0:
            labels_e = expense_data["区分"].tolist()
            sizes_e = expense_data["合計金額"].tolist()
            colors_e = [pie_colors.get(l, "#999") for l in labels_e]
            fig_e, ax_e = plt.subplots(figsize=(2.5, 2.5))
            fig_e.patch.set_alpha(0)
            _, texts_e, autotexts_e = ax_e.pie(
                sizes_e, labels=labels_e, colors=colors_e,
                autopct=lambda p: f"{p:.0f}%" if p > 0 else "",
                startangle=90, textprops={"fontsize": 8, "color": "#324851"},
            )
            for t in autotexts_e:
                t.set_fontsize(7)
                t.set_color("#fff")
                t.set_fontweight("bold")
            ax_e.set_title("支出内訳（金額）", fontsize=10, color="#324851", pad=4)
            ax_e.set_aspect("equal")
            ax_e.legend(labels_e, loc="lower center", bbox_to_anchor=(0.5, -0.08),
                        ncol=len(labels_e), fontsize=7, frameon=False,
                        labelcolor="#324851")
            st.pyplot(fig_e, use_container_width=True)
            plt.close(fig_e)

    # 収入 vs 支出グラフ
    with sc3:
        if income_total > 0 or expense_total > 0:
            labels_i = ["収入", "支出"]
            sizes_i = [max(income_total, 0), max(expense_total, 0)]
            colors_i = ["#34675C", "#7DA3A1"]
            fig_i, ax_i = plt.subplots(figsize=(2.5, 2.5))
            fig_i.patch.set_alpha(0)
            _, texts_i, autotexts_i = ax_i.pie(
                sizes_i, labels=labels_i, colors=colors_i,
                autopct=lambda p: f"{p:.0f}%" if p > 0 else "",
                startangle=90, textprops={"fontsize": 8, "color": "#324851"},
            )
            for t in autotexts_i:
                t.set_fontsize(7)
                t.set_color("#fff")
                t.set_fontweight("bold")
            ax_i.set_title("収入 vs 支出", fontsize=10, color="#324851", pad=4)
            ax_i.set_aspect("equal")
            ax_i.legend(labels_i, loc="lower center", bbox_to_anchor=(0.5, -0.08),
                        ncol=2, fontsize=7, frameon=False,
                        labelcolor="#324851")
            st.pyplot(fig_i, use_container_width=True)
            plt.close(fig_i)

    # 出力CSV作成（要件: 日付/摘要/金額/ツール仕分け/最終区分/理由）
    output_df = df[["日付", "内容", "金額", "ツール仕分け", "区分", "理由"]].copy()
    output_df["金額"] = output_df["金額"].apply(lambda x: int(x) if pd.notna(x) else 0)
    kubun_to_final = {"事業候補": "事業", "私用候補": "私用", "収入": "収入", "返金": "返金"}
    output_df["最終区分"] = output_df["区分"].map(kubun_to_final).fillna(output_df["区分"])
    output_df = output_df.rename(columns={"内容": "摘要"})
    output_df = output_df[["日付", "摘要", "金額", "ツール仕分け", "最終区分", "理由"]]

    # ページ切り替え付き全件プレビュー
    total_rows = len(output_df)

    if "preview_page" not in st.session_state:
        st.session_state.preview_page = 1
    if "preview_page_size" not in st.session_state:
        st.session_state.preview_page_size = 15

    # 表示件数選択 + タイトル
    hcol1, hcol2 = st.columns([3, 1])
    with hcol1:
        st.markdown(f"**出力プレビュー（全 {total_rows} 件）**")
    with hcol2:
        page_size_options = [15, 50, 100]
        current_idx = page_size_options.index(st.session_state.preview_page_size) if st.session_state.preview_page_size in page_size_options else 0
        new_size = st.selectbox(
            "表示件数", page_size_options, index=current_idx,
            key="s4_page_size_select", label_visibility="collapsed",
            format_func=lambda x: f"{x} 件表示",
        )
        if new_size != st.session_state.preview_page_size:
            st.session_state.preview_page_size = new_size
            st.session_state.preview_page = 1
            st.rerun()

    page_size = st.session_state.preview_page_size
    total_pages = max(1, (total_rows + page_size - 1) // page_size)
    if st.session_state.preview_page > total_pages:
        st.session_state.preview_page = total_pages

    # ページ操作
    pcol1, pcol2, pcol3, pcol4, pcol5 = st.columns([1, 1, 2, 1, 1])
    with pcol1:
        if st.button("<<", use_container_width=True, disabled=st.session_state.preview_page <= 1):
            st.session_state.preview_page = 1
            st.rerun()
    with pcol2:
        if st.button("< 前", use_container_width=True, disabled=st.session_state.preview_page <= 1):
            st.session_state.preview_page -= 1
            st.rerun()
    with pcol3:
        st.markdown(
            f"<div style='text-align:center;padding:6px 0;font-weight:600;'>"
            f"{st.session_state.preview_page} / {total_pages} ページ</div>",
            unsafe_allow_html=True,
        )
    with pcol4:
        if st.button("次 >", use_container_width=True, disabled=st.session_state.preview_page >= total_pages):
            st.session_state.preview_page += 1
            st.rerun()
    with pcol5:
        if st.button(">>", use_container_width=True, disabled=st.session_state.preview_page >= total_pages):
            st.session_state.preview_page = total_pages
            st.rerun()

    start = (st.session_state.preview_page - 1) * page_size
    end = min(start + page_size, total_rows)
    st.dataframe(
        output_df.iloc[start:end],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(f"{start + 1} 〜 {end} 件目を表示中（{page_size} 件ずつ）")

    # CSV文字列を生成
    csv_buffer = io.StringIO()
    output_df.to_csv(csv_buffer, index=False, encoding="utf-8")
    csv_data = csv_buffer.getvalue()

    # ダウンロードボタン
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"仕分け結果_{now}.csv"

    st.download_button(
        label=f"CSVをダウンロード（{filename}）",
        data=csv_data.encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
        type="primary",
        use_container_width=True,
    )

    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("戻る: 仕分け結果へ"):
            st.session_state.confirmed = False
            st.session_state.current_step = 3
            st.rerun()
    with col2:
        if st.button("最初からやり直す"):
            saved_profiles = st.session_state.profiles
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.session_state.profiles = saved_profiles
            st.rerun()


# ──────────────────────────────────────────────
# メイン
# ──────────────────────────────────────────────

def main():
    # クエリパラメータでHOME遷移を検知
    if st.query_params.get("home"):
        st.query_params.clear()
        st.session_state.current_step = 1
        st.rerun()

    # ロゴ中央配置（ロゴクリックでSTEP1に戻る）
    if LOGO_PATH.exists():
        import base64
        logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode()
        st.markdown(
            f'<div class="logo-wrapper">'
            f'<a href="?home=1" target="_self">'
            f'<img src="data:image/png;base64,{logo_b64}" width="260" alt="ShiwakeSnap">'
            f'</a></div>',
            unsafe_allow_html=True,
        )

    render_step_indicator(st.session_state.current_step)

    step = st.session_state.current_step
    if step == 1:
        render_step1()
    elif step == 2:
        render_step2()
    elif step == 3:
        render_step3()
    elif step == 4:
        render_step4()


if __name__ == "__main__":
    main()
