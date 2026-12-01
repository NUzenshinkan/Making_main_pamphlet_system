import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pdf2image import convert_from_path, convert_from_bytes
import io
import os

# ==========================================
# 1. ページ設定と定数
# ==========================================
st.set_page_config(page_title="おめぱん 全自動生成システム", layout="centered")
st.title("📖 おめぱん 全自動生成システム")
st.write("表紙・自動目次・主幹ページ・団体紹介（第1部/第2部）を、背景合成＆右下ページ番号付きで1冊のPDFにまとめます。")

A4_SIZE = (1654, 2339)  # A4 200dpi
DEFAULT_FONT_BOLD = "NotoSansJP-Medium.ttf"
DEFAULT_FONT_REG = "NotoSansJP-Regular.ttf" if os.path.exists("NotoSansJP-Regular.ttf") else DEFAULT_FONT_BOLD

# ==========================================
# 2. プレビュー＆並び替えUI（共通パーツ）
# ==========================================
@st.cache_data(show_spinner=False)
def get_preview_image(file_bytes, file_name):
    ext = file_name.lower().split(".")[-1]
    try:
        if ext == "pdf":
            pages = convert_from_bytes(file_bytes, dpi=72, first_page=1, last_page=1)
            img = pages[0].convert("RGB")
        else:
            img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        img.thumbnail((240, 240))
        return img
    except Exception:
        return None

def manage_ordered_files(files, key_prefix):
    """プレビュー表示＋↑↓ボタンでの並び替え"""
    if not files:
        return []

    state_key = f"file_order_{key_prefix}"
    file_map = {f.file_id: f for f in files}

    if state_key not in st.session_state:
        st.session_state[state_key] = list(file_map.keys())
    else:
        current_ids = [fid for fid in st.session_state[state_key] if fid in file_map]
        for fid in file_map:
            if fid not in current_ids:
                current_ids.append(fid)
        st.session_state[state_key] = current_ids

    ordered_ids = st.session_state[state_key]
    total = len(ordered_ids)

    for i, fid in enumerate(ordered_ids):
        f = file_map[fid]
        col_prev, col_info, col_up, col_down = st.columns([1.3, 3.7, 0.7, 0.7])
        with col_prev:
            prev = get_preview_image(f.getvalue(), f.name)
            if prev:
                st.image(prev, width=85)
            else:
                st.write("📄")
        with col_info:
            st.markdown(f"**{i + 1}.** `{f.name}`")
        if total > 1:
            with col_up:
                if st.button("↑", key=f"up_{key_prefix}_{fid}", disabled=(i == 0)):
                    ordered_ids[i], ordered_ids[i - 1] = ordered_ids[i - 1], ordered_ids[i]
                    st.session_state[state_key] = ordered_ids
                    st.rerun()
            with col_down:
                if st.button("↓", key=f"down_{key_prefix}_{fid}", disabled=(i == total - 1)):
                    ordered_ids[i], ordered_ids[i + 1] = ordered_ids[i + 1], ordered_ids[i]
                    st.session_state[state_key] = ordered_ids
                    st.rerun()

    return [file_map[fid] for fid in ordered_ids]

# ==========================================
# 3. タブ構成のUI
# ==========================================
tab1, tab2, tab3, tab4 = st.tabs([
    "⚙️ 1. 表紙・背景・設定",
    "📝 2. 主幹ページ",
    "🏫 3. 団体紹介",
    "🚀 4. 生成・ダウンロード"
])

# --- タブ1：表紙・背景・共通設定 ---
with tab1:
    st.header("表紙と背景画像")
    cover_main = st.file_uploader(
        "📕 冊子の表紙（PDF / 画像・任意）※背景なし・ページ番号なしで先頭に結合",
        type=["pdf", "jpg", "jpeg", "png"],
        key="cover_main"
    )
    if cover_main:
        p = get_preview_image(cover_main.getvalue(), cover_main.name)
        if p:
            st.image(p, caption="表紙プレビュー", width=120)

    col_bg1, col_bg2 = st.columns(2)
    with col_bg1:
        bg_common = st.file_uploader(
            "🖼️ 本文の共通背景（JPG / PNG・任意）",
            type=["jpg", "jpeg", "png"],
            key="bg_common"
        )
        if bg_common:
            p = get_preview_image(bg_common.getvalue(), bg_common.name)
            if p:
                st.image(p, caption="共通背景", width=100)
    with col_bg2:
        bg_toc = st.file_uploader(
            "🖼️ 目次専用の背景（JPG / PNG・任意）※未指定なら共通背景",
            type=["jpg", "jpeg", "png"],
            key="bg_toc"
        )
        if bg_toc:
            p = get_preview_image(bg_toc.getvalue(), bg_toc.name)
            if p:
                st.image(p, caption="目次背景", width=100)

    st.divider()
    st.header("目次・見出し・ページ番号の設定")
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        enable_toc = st.checkbox("📑 目次ページを自動生成する", value=True)
        toc_title = st.text_input("目次の見出し", value="― 目次 ―", disabled=not enable_toc)
        page_num_start_mode = st.radio(
            "右下ページ番号の数え方",
            ["主幹ページの最初を「1」とする", "表紙・目次を含めた通し番号にする"]
        )
    with col_s2:
        header_mode = st.radio(
            "団体紹介の左上見出し",
            ["全ページに入れる", "各団体の1ページ目だけ入れる"]
        )
        numbering_mode = st.radio(
            "第2部（その他団体）の通し番号",
            ["第2部で「１．」から振り直す", "第1部から連番を続ける（６．〜）"]
        )
        header_font_size = st.slider("左上見出しの文字サイズ", 36, 80, 54, 2)
        margin_pct = st.slider("左右