import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pdf2image import convert_from_path, convert_from_bytes
import io
import os

# ==========================================
# 1. ページ設定と定数
# ==========================================
st.set_page_config(page_title="おめぱん 全自動生成システム", layout="centered")
st.title("📖 おめぱん（全体パンフ）　自動生成システム")
st.write("表紙・自動目次・基本ページ・団体紹介（第1部/第2部）を、背景合成＆右下ページ番号付きで1冊のPDFにまとめます。")
if os.path.exists("omepan_manual.pdf"):
    with open("omepan_manual.pdf", "rb") as manual_file:
        st.download_button(
            label="📘 運用・保守マニュアル（PDF）をダウンロード",
            data=manual_file,
            file_name="おめぱん_運用保守マニュアル.pdf",
            mime="application/pdf"
        )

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
    "📝 2. 基本ページ",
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
            ["基本ページの最初を「1」とする", "表紙・目次を含めた通し番号にする"]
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
        margin_pct = st.slider("左右の余白（％）", 0, 12, 5, 1)

    with st.expander("🎨 配色設定（目次・見出し・ページ番号）", expanded=False):
        st.caption("目次の背景パネルは、共通背景の上にビラと同じサイズで配置されます。")
        toc_bg_opacity = st.slider(
            "目次の背景パネルの不透明度（％）※0%で完全透明・100%で透けなし",
            min_value=0, max_value=100, value=85, step=5,
            disabled=not enable_toc
        )
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            toc_bg_color = st.color_picker("目次の背景パネルの色", value="#FFFFFF", disabled=not enable_toc)
            toc_title_color = st.color_picker("目次タイトル・セクション見出しの色", value="#141414", disabled=not enable_toc)
            header_text_color = st.color_picker("団体紹介の左上見出しの色", value="#1E1E1E")
        with col_c2:
            toc_item_color = st.color_picker("目次項目・ページ番号の色", value="#282828", disabled=not enable_toc)
            toc_dot_color = st.color_picker("目次の点線（・・・）の色", value="#AFAFAF", disabled=not enable_toc)
            page_num_color = st.color_picker("右下ページ番号の色", value="#3C3C3C")

    with st.expander("🔤 フォントの変更（任意・未指定ならデフォルトを使用）", expanded=False):
        st.caption("変えたいときだけ .ttf / .otf ファイルをアップロードしてください。")
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            custom_font_bold = st.file_uploader("見出し・太字用フォント", type=["ttf", "otf"], key="font_bold")
        with col_f2:
            custom_font_reg = st.file_uploader("目次項目・ページ番号用フォント", type=["ttf", "otf"], key="font_reg")

# --- タブ2：基本ページ（上にページ名なし・背景貼り付け＋右下ページ数） ---
with tab2:
    st.header("基本ページ（挨拶・細道・クラス結成会など）")
    st.write("目次の直後に入ります。タイトルの修正・削除・枠の追加が可能で、各枠に複数PDFを入れられます。")

    if "core_pages" not in st.session_state:
        st.session_state.core_pages = [
            "全新歓とは",
            "委員長挨拶",
            "名大生の１年",
            "細道の説明",
            "細道全体図",
            "クラス結成会について"
        ]

    core_data = []
    for idx, c_name in enumerate(st.session_state.core_pages):
        col_n, col_d = st.columns([4, 1])
        with col_n:
            title = st.text_input(
                f"基本枠 {idx + 1}（目次に載るタイトル）",
                value=c_name,
                key=f"core_name_{idx}"
            )
            st.session_state.core_pages[idx] = title
        with col_d:
            st.write("")
            st.write("")
            if st.button("削除", key=f"del_core_{idx}"):
                st.session_state.core_pages.pop(idx)
                st.rerun()

        files = st.file_uploader(
            f"「{title}」のファイル（PDF / 画像・複数可）",
            type=["pdf", "jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key=f"uploader_core_{idx}"
        )
        ordered = manage_ordered_files(files, f"core_{idx}")
        core_data.append((title, ordered))
        st.divider()

    if st.button("＋ 基本ページの枠を追加"):
        st.session_state.core_pages.append(f"基本ページ {len(st.session_state.core_pages) + 1}")
        st.rerun()

# --- タブ3：団体紹介（第1部：主幹五団体 / 第2部：その他団体） ---
with tab3:
    st.header("📕 団体紹介 全体の表紙（大扉）")
    groups_main_title = st.text_input("大扉のタイトル（目次・簡易扉用）", value="団体紹介")
    cover_groups_main = st.file_uploader(
        "📕 団体紹介の表紙（PDF / 画像・任意）※第1部の直前に挿入されます",
        type=["pdf", "jpg", "jpeg", "png"],
        key="cover_groups_main"
    )
    auto_div_groups_main = st.checkbox(
        "表紙未指定の場合、「団体紹介」の簡易扉ページを自動生成する",
        value=True,
        disabled=(cover_groups_main is not None)
    )

    st.divider()
    st.header("【第1部】主幹五団体")
    part1_title = st.text_input("第1部のセクション名（目次・扉ページ用）", value="学生五団体 紹介")
    cover_part1 = st.file_uploader(
        "📕 第1部の表紙（PDF / 画像・任意）※未指定でも下のチェックで簡易扉ページを自動生成できます",
        type=["pdf", "jpg", "jpeg", "png"],
        key="cover_part1"
    )
    auto_div_p1 = st.checkbox("表紙未指定の場合、第1部の簡易扉ページを自動生成する", value=True, disabled=(cover_part1 is not None))

    MAIN_GROUPS = ["名大祭", "生協", "体育会", "文サ連", "全学会"]
    part1_data = []
    for g_name in MAIN_GROUPS:
        st.subheader(f"📁 {g_name}")
        disp = st.text_input("左上に印字する団体名（目次にも反映）", value=g_name, key=f"disp_p1_{g_name}")
        files = st.file_uploader(
            f"{g_name}のファイル（PDF / 画像・複数可）",
            type=["pdf", "jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key=f"up_p1_{g_name}"
        )
        ordered = manage_ordered_files(files, f"p1_{g_name}")
        part1_data.append((disp, ordered))

    st.divider()
    st.header("【第2部】その他の学生団体・関連企画")
    part2_title = st.text_input("第2部のセクション名（目次・扉ページ用）", value="その他の学生団体・関連企画")
    cover_part2 = st.file_uploader(
        "📘 第2部の表紙（PDF / 画像・任意）",
        type=["pdf", "jpg", "jpeg", "png"],
        key="cover_part2"
    )
    auto_div_p2 = st.checkbox("表紙未指定の場合、第2部の簡易扉ページを自動生成する", value=True, disabled=(cover_part2 is not None))

    if "part2_groups" not in st.session_state:
        st.session_state.part2_groups = ["リユース市", "理学部自治会"]

    part2_data = []
    for idx, g_name in enumerate(st.session_state.part2_groups):
        st.subheader(f"📁 その他枠 {idx + 1}")
        col_n, col_d = st.columns([4, 1])
        with col_n:
            disp = st.text_input("左上に印字する団体名（目次にも反映）", value=g_name, key=f"p2_name_{idx}")
            st.session_state.part2_groups[idx] = disp
        with col_d:
            st.write("")
            st.write("")
            if st.button("削除", key=f"del_p2_{idx}"):
                st.session_state.part2_groups.pop(idx)
                st.rerun()

        files = st.file_uploader(
            f"{disp}のファイル（PDF / 画像・複数可）",
            type=["pdf", "jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key=f"up_p2_{idx}"
        )
        ordered = manage_ordered_files(files, f"p2_{idx}")
        part2_data.append((disp, ordered))

    if st.button("＋ 第2部に団体枠を追加"):
        st.session_state.part2_groups.append(f"その他団体{len(st.session_state.part2_groups) + 1}")
        st.rerun()

# ==========================================
# 4. 画像処理・描画エンジン
# ==========================================
def to_fullwidth_num(n):
    return str(n).translate(str.maketrans("0123456789", "０１２３４５６７８９"))

def hex_to_rgb(hex_color):
    """#RRGGBB形式の色コードを(R, G, B)のタプルに変換"""
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def load_font(font_source, size):
    """ファイルパス(str)またはアップロードされたbytesからImageFontを生成"""
    if isinstance(font_source, bytes):
        return ImageFont.truetype(io.BytesIO(font_source), size)
    return ImageFont.truetype(font_source, size)

def file_to_images(uploaded_file):
    ext = uploaded_file.name.lower().split(".")[-1]
    images = []
    if ext == "pdf":
        temp_path = "temp_input.pdf"
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())
        try:
            pages = convert_from_path(temp_path, dpi=200)
            images.extend([p.convert("RGB") for p in pages])
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
    else:
        images.append(Image.open(uploaded_file).convert("RGB"))
    return images

def draw_page_number(page, page_num, font_reg_src, color_rgb=(60, 60, 60)):
    """右下に控えめなページ番号を描画"""
    draw = ImageDraw.Draw(page)
    w, h = page.size
    font = load_font(font_reg_src, 36)
    num_str = str(page_num)
    tw = draw.textlength(num_str, font=font)
    x = w - tw - 75
    y = h - 85
    draw.text((x, y), num_str, font=font, fill=color_rgb)

def paste_to_page(content_img, bg_img, margin_ratio, font_bold_src, font_reg_src, header_text=None, font_size=54, page_num=None, header_rgb=(30, 30, 30), page_num_rgb=(60, 60, 60)):
    """背景にチラシを貼り付け、必要に応じて左上見出しと右下ページ番号を描画"""
    if bg_img is not None:
        page = bg_img.copy().resize(A4_SIZE, Image.Resampling.LANCZOS)
    else:
        page = Image.new("RGB", A4_SIZE, (255, 255, 255))

    w, h = page.size
    margin_x = int(w * margin_ratio)
    margin_bottom = max(int(h * margin_ratio), 105 if page_num is not None else int(h * margin_ratio))

    if header_text:
        draw = ImageDraw.Draw(page)
        header_y = int(h * 0.035)
        max_text_w = w - (margin_x * 2)

        cur_size = font_size
        font = load_font(font_bold_src, cur_size)
        while draw.textlength(header_text, font=font) > max_text_w and cur_size > 24:
            cur_size -= 2
            font = load_font(font_bold_src, cur_size)

        draw.text((margin_x, header_y), header_text, font=font, fill=header_rgb)
        line_y = header_y + cur_size + 18
        draw.line([(margin_x, line_y), (w - margin_x, line_y)], fill=(120, 120, 120), width=3)
        margin_top = line_y + 25
    else:
        margin_top = int(h * margin_ratio)

    slot_w = w - (margin_x * 2)
    slot_h = h - margin_top - margin_bottom

    fitted = ImageOps.pad(
        content_img,
        (slot_w, slot_h),
        color=(255, 255, 255),
        method=Image.Resampling.LANCZOS
    )
    page.paste(fitted, (margin_x, margin_top))

    if page_num is not None:
        draw_page_number(page, page_num, font_reg_src, color_rgb=page_num_rgb)

    page.info["dpi"] = (200, 200)
    return page

def create_section_divider(title_text, bg_img, font_bold_src, font_reg_src, page_num=None, page_num_rgb=(60, 60, 60)):
    """セクション表紙が未アップロードのときに自動生成する簡易扉ページ"""
    if bg_img is not None:
        page = bg_img.copy().resize(A4_SIZE, Image.Resampling.LANCZOS)
    else:
        page = Image.new("RGB", A4_SIZE, (255, 255, 255))

    draw = ImageDraw.Draw(page)
    w, h = page.size
    margin_x = int(w * 0.12)
    max_w = w - (margin_x * 2)

    cur_size = 90
    font = load_font(font_bold_src, cur_size)
    while draw.textlength(title_text, font=font) > max_w and cur_size > 36:
        cur_size -= 4
        font = load_font(font_bold_src, cur_size)

    y = int(h * 0.42)
    draw.text((margin_x, y), title_text, font=font, fill=(30, 30, 30))
    line_y = y + cur_size + 35
    draw.line([(margin_x, line_y), (w - margin_x, line_y)], fill=(80, 80, 80), width=5)

    if page_num is not None:
        draw_page_number(page, page_num, font_reg_src, color_rgb=page_num_rgb)

    page.info["dpi"] = (200, 200)
    return page

def generate_toc_page(toc_items, title_text, bg_img, margin_ratio, font_bold_src, font_reg_src, bg_rgb, bg_opacity, title_rgb, item_rgb, dot_rgb):
    if bg_img is not None:
        page = bg_img.copy().resize(A4_SIZE, Image.Resampling.LANCZOS)
    else:
        page = Image.new("RGB", A4_SIZE, (255, 255, 255))

    w, h = page.size

    # 共通背景の上に、指定した不透明度で単色パネルを合成する
    pad_x = int(w * margin_ratio)
    pad_y = int(h * margin_ratio)
    alpha = int(255 * (bg_opacity / 100.0))
    draw_rgba = ImageDraw.Draw(page, "RGBA")
    draw_rgba.rectangle([(pad_x, pad_y), (w - pad_x, h - pad_y)], fill=(*bg_rgb, alpha))

    draw = ImageDraw.Draw(page)
    font_title = load_font(font_bold_src, 78)
    font_sec = load_font(font_bold_src, 46)
    font_item = load_font(font_reg_src, 40)

    tw = draw.textlength(title_text, font=font_title)
    draw.text(((w - tw) / 2, pad_y + 90), title_text, font=font_title, fill=title_rgb)

    margin_x = pad_x + 80
    y_start = pad_y + 240
    max_y = h - pad_y - 90
    total_rows = max(1, len(toc_items))
    line_step = min(88, max(54, (max_y - y_start) // total_rows))

    y = y_start
    for row in toc_items:
        if y > max_y:
            break

        is_section = (row["type"] == "section")
        font = font_sec if is_section else font_item
        left_x = margin_x if is_section else margin_x + (30 if row.get("indent") else 0)
        p_num = row["page"]
        p_str = f"p.{p_num}" if p_num is not None else ""
        p_w = draw.textlength(p_str, font=font) if p_str else 0
        p_x = w - margin_x - p_w

        name = row["title"]
        max_name_w = (p_x - left_x - 60) if p_str else (w - margin_x - left_x)
        while draw.textlength(name, font=font) > max_name_w and len(name) > 2:
            name = name[:-2] + "…"

        if is_section:
            draw.text((left_x, y), f"■ {name}", font=font, fill=title_rgb)
            if p_str:
                draw.text((p_x, y), p_str, font=font, fill=title_rgb)
        else:
            draw.text((left_x, y), name, font=font, fill=item_rgb)
            if p_str:
                draw.text((p_x, y), p_str, font=font, fill=item_rgb)
                dot_start = left_x + draw.textlength(name, font=font) + 20
                dot_end = p_x - 20
                if dot_end > dot_start:
                    dot_w = draw.textlength("・", font=font)
                    cnt = int((dot_end - dot_start) / dot_w)
                    draw.text((dot_start, y), "・" * max(0, cnt), font=font, fill=dot_rgb)

        y += line_step

    page.info["dpi"] = (200, 200)
    return page

# ==========================================
# 5. タブ4：一括生成とダウンロード
# ==========================================
with tab4:
    st.header("PDFの一括生成")
    output_filename = st.text_input("保存するファイル名", value="おめぱん_完成版.pdf")

    if st.button("🚀 おめぱんPDFを一括生成する", type="primary"):
        has_core = any(len(f) > 0 for _, f in core_data)
        has_p1 = (cover_part1 is not None) or any(len(f) > 0 for _, f in part1_data)
        has_p2 = (cover_part2 is not None) or any(len(f) > 0 for _, f in part2_data)
        has_g_main = (cover_groups_main is not None)

        # 使用するフォントの決定（アップロードがあれば優先、なければデフォルト）
        font_bold_src = custom_font_bold.getvalue() if custom_font_bold else DEFAULT_FONT_BOLD
        if custom_font_reg:
            font_reg_src = custom_font_reg.getvalue()
        elif custom_font_bold:
            font_reg_src = custom_font_bold.getvalue()
        else:
            font_reg_src = DEFAULT_FONT_REG

        if not (cover_main or has_core or has_g_main or has_p1 or has_p2):
            st.warning("⚠️ 少なくとも1つのファイルをアップロードしてください。")
        elif isinstance(font_bold_src, str) and not os.path.exists(font_bold_src):
            st.error(f"⚠️ デフォルトのフォントファイル（{DEFAULT_FONT_BOLD}）が見つかりません。リポジトリに置くか、タブ1からフォントをアップロードしてください。")
        else:
            try:
                with st.spinner("全ページを展開し、目次・見出し・ページ番号を自動生成しています..."):
                    bg_img_common = Image.open(bg_common).convert("RGB") if bg_common else None
                    bg_img_toc = Image.open(bg_toc).convert("RGB") if bg_toc else bg_img_common
                    margin_ratio = margin_pct / 100.0

                    # 1. 表紙（背景なし・ページ番号なし）
                    cover_pages = []
                    if cover_main:
                        for img in file_to_images(cover_main):
                            p = ImageOps.pad(img, A4_SIZE, color=(255, 255, 255), method=Image.Resampling.LANCZOS)
                            p.info["dpi"] = (200, 200)
                            cover_pages.append(p)

                    # 2. 本文開始ページ番号の決定
                    toc_count = 1 if enable_toc else 0
                    if page_num_start_mode == "表紙・目次を含めた通し番号にする":
                        current_p = len(cover_pages) + toc_count + 1
                    else:
                        current_p = 1

                    body_pages = []
                    toc_items = []
                    header_rgb = hex_to_rgb(header_text_color)
                    page_num_rgb = hex_to_rgb(page_num_color)

                    # 3. 基本ページ（見出しなし・背景貼り付け＋右下ページ数）
                    for title, files in core_data:
                        if not files:
                            continue
                        start_p = current_p
                        for f in files:
                            for img in file_to_images(f):
                                p = paste_to_page(
                                    img, bg_img_common, margin_ratio,
                                    font_bold_src, font_reg_src,
                                    header_text=None, page_num=current_p,
                                    page_num_rgb=page_num_rgb
                                )
                                body_pages.append(p)
                                current_p += 1
                        toc_items.append({"type": "item", "title": title, "page": start_p, "indent": False})

                    # 4. 団体紹介セクションを処理する共通関数
                    def build_group_section(sec_title, sec_cover, auto_div, groups, start_num, current_p):
                        sec_start_p = current_p
                        g_num = start_num

                        if sec_cover:
                            for img in file_to_images(sec_cover):
                                p = paste_to_page(
                                    img, bg_img_common, margin_ratio,
                                    font_bold_src, font_reg_src,
                                    header_text=None, page_num=current_p,
                                    page_num_rgb=page_num_rgb
                                )
                                body_pages.append(p)
                                current_p += 1
                            toc_items.append({"type": "section", "title": sec_title, "page": sec_start_p})
                        elif auto_div:
                            p = create_section_divider(
                                sec_title, bg_img_common, font_bold_src, font_reg_src,
                                page_num=current_p, page_num_rgb=page_num_rgb
                            )
                            body_pages.append(p)
                            toc_items.append({"type": "section", "title": sec_title, "page": sec_start_p})
                            current_p += 1
                        else:
                            toc_items.append({"type": "section", "title": sec_title, "page": None})

                        for g_name, files in groups:
                            if not files:
                                continue
                            numbered_name = f"{to_fullwidth_num(g_num)}．{g_name}"
                            g_start_p = current_p
                            cnt = 0
                            for f in files:
                                for img in file_to_images(f):
                                    h_text = numbered_name if (header_mode == "全ページに入れる" or cnt == 0) else None
                                    p = paste_to_page(
                                        img, bg_img_common, margin_ratio,
                                        font_bold_src, font_reg_src,
                                        header_text=h_text,
                                        font_size=header_font_size,
                                        page_num=current_p,
                                        header_rgb=header_rgb,
                                        page_num_rgb=page_num_rgb
                                    )
                                    body_pages.append(p)
                                    current_p += 1
                                    cnt += 1
                            toc_items.append({"type": "item", "title": numbered_name, "page": g_start_p, "indent": True})
                            g_num += 1

                        return current_p, g_num

                    # 団体紹介 全体の表紙（大扉）の挿入
                    if has_g_main or has_p1 or has_p2:
                        g_main_start_p = current_p
                        if cover_groups_main:
                            for img in file_to_images(cover_groups_main):
                                p = paste_to_page(
                                    img, bg_img_common, margin_ratio,
                                    font_bold_src, font_reg_src,
                                    header_text=None, page_num=current_p,
                                    page_num_rgb=page_num_rgb
                                )
                                body_pages.append(p)
                                current_p += 1
                            toc_items.append({"type": "section", "title": groups_main_title, "page": g_main_start_p})
                        elif auto_div_groups_main:
                            p = create_section_divider(
                                groups_main_title, bg_img_common, font_bold_src, font_reg_src,
                                page_num=current_p, page_num_rgb=page_num_rgb
                            )
                            body_pages.append(p)
                            toc_items.append({"type": "section", "title": groups_main_title, "page": g_main_start_p})
                            current_p += 1

                    # 第1部：主幹五団体
                    next_num = 1
                    if has_p1:
                        current_p, next_num = build_group_section(part1_title, cover_part1, auto_div_p1, part1_data, 1, current_p)

                    # 第2部：その他団体
                    if has_p2:
                        p2_start_num = 1 if numbering_mode == "第2部で「１．」から振り直す" else next_num
                        current_p, _ = build_group_section(part2_title, cover_part2, auto_div_p2, part2_data, p2_start_num, current_p)

                    # 5. 目次ページの自動生成
                    toc_pages = []
                    if enable_toc and toc_items:
                        toc_pages.append(
                            generate_toc_page(
                                toc_items, toc_title, bg_img_toc, margin_ratio,
                                font_bold_src, font_reg_src,
                                hex_to_rgb(toc_bg_color),
                                toc_bg_opacity,
                                hex_to_rgb(toc_title_color),
                                hex_to_rgb(toc_item_color),
                                hex_to_rgb(toc_dot_color)
                            )
                        )

                    # 6. 最終結合（表紙 → 目次 → 基本ページ → 団体紹介）
                    all_pages = cover_pages + toc_pages + body_pages
                    if all_pages:
                        out_path = "omepan_complete.pdf"
                        all_pages[0].save(
                            out_path,
                            save_all=True,
                            append_images=all_pages[1:],
                            resolution=200.0
                        )
                        st.success(f"✅ 全 {len(all_pages)} ページの「おめぱん」が完成しました！")

                        with st.expander("📋 自動生成された目次の内容を確認", expanded=True):
                            for row in toc_items:
                                p_txt = f"p.{row['page']}" if row["page"] is not None else ""
                                if row["type"] == "section":
                                    st.markdown(f"**■ {row['title']}** {p_txt}")
                                else:
                                    prefix = " " if row.get("indent") else ""
                                    st.write(f"{prefix}- {row['title']} ： {p_txt}")

                        final_name = output_filename if output_filename.endswith(".pdf") else f"{output_filename}.pdf"
                        with open(out_path, "rb") as f:
                            st.download_button(
                                label=f"📥 {final_name} をダウンロード",
                                data=f,
                                file_name=final_name,
                                mime="application/pdf"
                            )
            except Exception as e:
                st.error(f"エラーが発生しました: {e}")