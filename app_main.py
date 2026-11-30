import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pdf2image import convert_from_path, convert_from_bytes
import io
import os

# ==========================================
# 1. ページ設定とUI
# ==========================================
st.set_page_config(page_title="おめぱん 団体チラシ貼り付けシステム", layout="centered")
st.title("📄 おめぱん 団体チラシ貼り付けシステム")
st.write("表紙と各団体のチラシをまとめ、各ページの左上に通し番号付きの団体名見出しを自動で入れます。")

A4_SIZE = (1654, 2339)  # A4 200dpi
FONT_PATH_TITLE = "NotoSansJP-Medium.ttf"

# ==========================================
# 2. プレビュー生成（キャッシュで高速化）
# ==========================================
@st.cache_data(show_spinner=False)
def get_preview_image(file_bytes, file_name):
    """アップロードされたPDF(1ページ目)または画像のサムネイルを生成して返す"""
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
    """プレビュー表示と上下ボタンでの並び替えを行い、並び替え済みのファイルリストを返す"""
    if not files:
        return []

    state_key = f"file_order_{key_prefix}"
    file_map = {f.file_id: f for f in files}

    # セッション状態の順序リストを現在のアップロード状況と同期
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

    st.caption("▼ プレビューと順番（複数ファイルは ⬆️ / ⬇️ で入れ替え可能）")

    for i, fid in enumerate(ordered_ids):
        f = file_map[fid]
        col_prev, col_info, col_up, col_down = st.columns([1.4, 3.6, 0.7, 0.7])

        with col_prev:
            preview = get_preview_image(f.getvalue(), f.name)
            if preview:
                st.image(preview, width=90)
            else:
                st.write("📄")

        with col_info:
            st.markdown(f"**{i + 1}.** `{f.name}`")
            if f.name.lower().endswith(".pdf"):
                st.caption("※PDFの1ページ目を表示中")

        if total > 1:
            with col_up:
                if st.button("⬆️", key=f"up_{key_prefix}_{fid}", disabled=(i == 0)):
                    ordered_ids[i], ordered_ids[i - 1] = ordered_ids[i - 1], ordered_ids[i]
                    st.session_state[state_key] = ordered_ids
                    st.rerun()
            with col_down:
                if st.button("⬇️", key=f"down_{key_prefix}_{fid}", disabled=(i == total - 1)):
                    ordered_ids[i], ordered_ids[i + 1] = ordered_ids[i + 1], ordered_ids[i]
                    st.session_state[state_key] = ordered_ids
                    st.rerun()

    return [file_map[fid] for fid in ordered_ids]

# ==========================================
# 3. 表紙・背景・見出しの設定
# ==========================================
st.header("1. 表紙・背景・見出しの設定")
cover_file = st.file_uploader(
    "📕 団体紹介の表紙（PDF / 画像・任意）※背景には貼らずそのまま先頭に結合されます",
    type=["pdf", "jpg", "jpeg", "png"]
)
if cover_file:
    cover_prev = get_preview_image(cover_file.getvalue(), cover_file.name)
    if cover_prev:
        st.image(cover_prev, caption="表紙プレビュー", width=120)

bg_file = st.file_uploader(
    "🖼️ チラシページの背景画像（JPG / PNG・任意）※未指定なら白紙A4",
    type=["jpg", "jpeg", "png"]
)
if bg_file:
    bg_prev = get_preview_image(bg_file.getvalue(), bg_file.name)
    if bg_prev:
        st.image(bg_prev, caption="背景プレビュー", width=120)

col_h1, col_h2 = st.columns(2)
with col_h1:
    header_mode = st.radio(
        "左上見出しの入れ方",
        ["全ページに入れる", "各団体の1ページ目だけ入れる", "入れない"]
    )
with col_h2:
    header_font_size = st.slider("見出しの文字サイズ", min_value=36, max_value=80, value=54, step=2)
    margin_pct = st.slider("左右・下の余白（％）", min_value=0, max_value=12, value=5, step=1)

# ==========================================
# 4. 団体ごとの提出枠
# ==========================================
st.header("2. 各団体のチラシをアップロード")
st.write("上から順番に結合されます。空の枠は自動でスキップされます。")

DEFAULT_GROUPS = ["名大祭", "生協", "体育会", "文サ連", "全学会", "その他"]

if "extra_groups" not in st.session_state:
    st.session_state.extra_groups = []

uploaded_data = []

# 固定の6枠
for group_name in DEFAULT_GROUPS:
    st.subheader(f"📁 {group_name}")
    display_name = st.text_input(
        "左上に印字する見出し名",
        value=group_name,
        key=f"display_{group_name}"
    )
    files = st.file_uploader(
        f"{group_name}のファイル（PDF / JPG / PNG・複数可）",
        type=["pdf", "jpg", "jpeg", "png"],
        accept_multiple_files=True,
        key=f"uploader_{group_name}"
    )
    ordered_files = manage_ordered_files(files, f"def_{group_name}")
    uploaded_data.append((display_name, ordered_files))

# 追加枠
for idx, extra_name in enumerate(st.session_state.extra_groups):
    st.subheader(f"📁 追加枠 {idx + 1}")
    col_name, col_del = st.columns([4, 1])
    with col_name:
        custom_name = st.text_input("左上に印字する見出し名", value=extra_name, key=f"extra_name_{idx}")
        st.session_state.extra_groups[idx] = custom_name
    with col_del:
        st.write("")
        st.write("")
        if st.button("削除", key=f"del_btn_{idx}"):
            st.session_state.extra_groups.pop(idx)
            st.rerun()

    files = st.file_uploader(
        f"{custom_name}のファイル（PDF / JPG / PNG・複数可）",
        type=["pdf", "jpg", "jpeg", "png"],
        accept_multiple_files=True,
        key=f"uploader_extra_{idx}"
    )
    ordered_files = manage_ordered_files(files, f"ext_{idx}")
    uploaded_data.append((custom_name, ordered_files))

if st.button("＋ 団体枠を追加"):
    st.session_state.extra_groups.append(f"追加団体{len(st.session_state.extra_groups) + 1}")
    st.rerun()

# ==========================================
# 5. 画像変換・見出し付き貼り付け処理
# ==========================================
def file_to_images(uploaded_file):
    """PDF（複数ページ対応）または画像をPIL画像のリストに変換"""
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

def paste_to_page(content_img, bg_img, margin_ratio, header_text=None, font_size=54):
    """背景（または白紙A4）にチラシを貼り付け、指定があれば左上に団体名を描画"""
    if bg_img is not None:
        page = bg_img.copy().resize(A4_SIZE, Image.Resampling.LANCZOS)
    else:
        page = Image.new("RGB", A4_SIZE, (255, 255, 255))

    w, h = page.size
    margin_x = int(w * margin_ratio)
    margin_bottom = int(h * margin_ratio)

    if header_text:
        draw = ImageDraw.Draw(page)
        header_y = int(h * 0.035)
        max_text_w = w - (margin_x * 2)

        cur_size = font_size
        font = ImageFont.truetype(FONT_PATH_TITLE, cur_size)
        while draw.textlength(header_text, font=font) > max_text_w and cur_size > 24:
            cur_size -= 2
            font = ImageFont.truetype(FONT_PATH_TITLE, cur_size)

        draw.text((margin_x, header_y), header_text, font=font, fill=(30, 30, 30))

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
    page.info["dpi"] = (200, 200)
    return page

def to_fullwidth_num(n):
    """半角数字を全角数字に変換する"""
    return str(n).translate(str.maketrans("0123456789", "０１２３４５６７８９"))

# ==========================================
# 6. PDF生成とダウンロード
# ==========================================
st.divider()
st.header("3. PDFの生成")
output_filename = st.text_input("保存するファイル名", value="おめぱん_団体紹介パート.pdf")

if st.button("🚀 団体紹介PDFを作成する"):
    has_any_file = (cover_file is not None) or any(len(files) > 0 for _, files in uploaded_data)

    if not has_any_file:
        st.warning("⚠️ 少なくとも1つのファイルをアップロードしてください。")
    elif header_mode != "入れない" and not os.path.exists(FONT_PATH_TITLE):
        st.error(f"⚠️ 見出しを描画するためのフォントファイル（{FONT_PATH_TITLE}）がリポジトリに見つかりません。")
    else:
        try:
            with st.spinner("PDFを作成しています..."):
                bg_image = Image.open(bg_file).convert("RGB") if bg_file else None
                margin_ratio = margin_pct / 100.0
                all_pages = []
                page_summary = []
                current_p = 1
                group_num = 1

                # 1. 表紙の処理
                if cover_file:
                    cover_imgs = file_to_images(cover_file)
                    for img in cover_imgs:
                        p = ImageOps.pad(img, A4_SIZE, color=(255, 255, 255), method=Image.Resampling.LANCZOS)
                        p.info["dpi"] = (200, 200)
                        all_pages.append(p)
                    page_summary.append(("表紙", 1, len(cover_imgs), len(cover_imgs)))
                    current_p += len(cover_imgs)

                # 2. 各団体のチラシを順番に処理
                for group_name, files in uploaded_data:
                    if not files:
                        continue

                    numbered_name = f"{to_fullwidth_num(group_num)}．{group_name}"
                    start_p = current_p
                    count = 0

                    for f in files:
                        for img in file_to_images(f):
                            if header_mode == "全ページに入れる":
                                h_text = numbered_name
                            elif header_mode == "各団体の1ページ目だけ入れる" and count == 0:
                                h_text = numbered_name
                            else:
                                h_text = None

                            page_img = paste_to_page(img, bg_image, margin_ratio, h_text, header_font_size)
                            all_pages.append(page_img)
                            count += 1

                    if count > 0:
                        end_p = start_p + count - 1
                        page_summary.append((numbered_name, start_p, end_p, count))
                        current_p += count
                        group_num += 1

                if all_pages:
                    out_path = "omepan_groups.pdf"
                    all_pages[0].save(
                        out_path,
                        save_all=True,
                        append_images=all_pages[1:],
                        resolution=200.0
                    )
                    st.success(f"✅ 全 {len(all_pages)} ページのPDFが完成しました！")

                    with st.expander("📋 ページ数内訳（手動での目次作成用）", expanded=True):
                        for g_name, s_p, e_p, cnt in page_summary:
                            if s_p == e_p:
                                st.write(f"- **{g_name}** ： {s_p}ページ目（計{cnt}ページ）")
                            else:
                                st.write(f"- **{g_name}** ： {s_p}〜{e_p}ページ目（計{cnt}ページ）")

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