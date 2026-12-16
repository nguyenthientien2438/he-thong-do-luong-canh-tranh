import os
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# Cấu hình trang
st.set_page_config(
    page_title="Hệ thống Đo lường Cạnh tranh TMĐT",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Hệ thống Đo lường Chênh lệch Giá, Phí vận chuyển và Chất lượng Sản phẩm")
st.caption("Dựa trên bộ dữ liệu Retail Price Optimization (Kaggle) – So sánh cửa hàng với 3 đối thủ cạnh tranh")

# ==============================================================================
# BƯỚC 1: HÀM TẢI VÀ XỬ LÝ DỮ LIỆU
# ==============================================================================
@st.cache_data
def load_and_clean_data(file_source):
    if isinstance(file_source, str):
        df = pd.read_csv(file_source)
    elif file_source.name.endswith('.csv'):
        df = pd.read_csv(file_source)
    else:
        df = pd.read_excel(file_source)

    # Bỏ các dòng trùng lặp
    df = df.drop_duplicates()

    # Danh sách các cột bắt buộc theo bộ dữ liệu Retail Price Optimization
    required_cols = [
        'product_id', 'product_category_name', 'month_year',
        'qty', 'total_price', 'unit_price', 'freight_price', 'product_score',
        'comp_1', 'comp_2', 'comp_3',
        'fp1', 'fp2', 'fp3',
        'ps1', 'ps2', 'ps3'
    ]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        return None, f"Tệp dữ liệu bị thiếu các cột bắt buộc: {', '.join(missing_cols)}"

    # Xử lý giá trị thiếu ở các cột số bằng trung vị (median)
    num_cols = [
        'qty', 'total_price', 'unit_price', 'freight_price', 'product_score',
        'comp_1', 'comp_2', 'comp_3', 'fp1', 'fp2', 'fp3', 'ps1', 'ps2', 'ps3'
    ]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        df[col] = df[col].fillna(df[col].median())

    # Tính trung bình 3 đối thủ
    df['avg_comp_price'] = df[['comp_1', 'comp_2', 'comp_3']].mean(axis=1)
    df['avg_comp_freight'] = df[['fp1', 'fp2', 'fp3']].mean(axis=1)
    df['avg_comp_score'] = df[['ps1', 'ps2', 'ps3']].mean(axis=1)

    # Tính 3 chỉ số chênh lệch cốt lõi
    df['price_diff'] = df['unit_price'] - df['avg_comp_price']
    df['freight_diff'] = df['freight_price'] - df['avg_comp_freight']
    df['score_diff'] = df['product_score'] - df['avg_comp_score']

    return df, None

# ==============================================================================
# THANH ĐIỀU KHIỂN (SIDEBAR)
# ==============================================================================
st.sidebar.header("⚙️ Cấu hình & Dữ liệu")
uploaded_file = st.sidebar.file_uploader(
    "Tải lên tệp dữ liệu khác (CSV hoặc Excel)",
    type=["csv", "xlsx", "xls"],
    help="Tải tệp retail_price.csv từ Kaggle hoặc dữ liệu cùng cấu trúc"
)

default_path = "retail_price.csv"
if uploaded_file is not None:
    df_raw, error_msg = load_and_clean_data(uploaded_file)
elif os.path.exists(default_path):
    st.sidebar.success("Đang sử dụng dữ liệu mặc định (retail_price.csv)")
    df_raw, error_msg = load_and_clean_data(default_path)
else:
    st.info("👈 Vui lòng tải tệp dữ liệu **retail_price.csv** ở thanh bên trái để bắt đầu phân tích.")
    st.stop()

if error_msg:
    st.error(error_msg)
    st.stop()

# Bộ lọc danh mục
categories = ["Tất cả"] + sorted(df_raw['product_category_name'].astype(str).unique().tolist())
selected_cat = st.sidebar.selectbox("Chọn danh mục sản phẩm", categories)

if selected_cat != "Tất cả":
    df = df_raw[df_raw['product_category_name'] == selected_cat].copy()
else:
    df = df_raw.copy()

# Bộ lọc trọng số chấm điểm (Tính năng 3.3)
st.sidebar.markdown("---")
st.sidebar.subheader("⚖️ Trọng số Chấm điểm Cạnh tranh")
w_price = st.sidebar.slider("Trọng số Giá (%)", 0, 100, 40, step=5)
w_freight = st.sidebar.slider("Trọng số Phí vận chuyển (%)", 0, 100, 20, step=5)
w_score = st.sidebar.slider("Trọng số Chất lượng (%)", 0, 100, 40, step=5)

total_w = w_price + w_freight + w_score
if total_w == 0:
    st.sidebar.error("Tổng trọng số phải lớn hơn 0.")
    st.stop()
elif total_w != 100:
    st.sidebar.warning(f"Tổng trọng số hiện là {total_w}%. Hệ thống sẽ tự động chuẩn hóa về 100%.")

wp, wf, ws = w_price / total_w, w_freight / total_w, w_score / total_w

# Tổng hợp dữ liệu theo từng sản phẩm (product_id) để xếp hạng và đề xuất
prod_df = df.groupby(['product_id', 'product_category_name'], as_index=False).agg({
    'qty': 'sum',
    'total_price': 'sum',
    'unit_price': 'mean',
    'freight_price': 'mean',
    'product_score': 'mean',
    'comp_1': 'mean', 'comp_2': 'mean', 'comp_3': 'mean',
    'fp1': 'mean', 'fp2': 'mean', 'fp3': 'mean',
    'ps1': 'mean', 'ps2': 'mean', 'ps3': 'mean',
    'avg_comp_price': 'mean',
    'avg_comp_freight': 'mean',
    'avg_comp_score': 'mean',
    'price_diff': 'mean',
    'freight_diff': 'mean',
    'score_diff': 'mean'
})

# ==============================================================================
# CÁC THẺ CHỨC NĂNG (TABS)
# ==============================================================================
tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ Tổng quan & Dữ liệu",
    "2️⃣ So sánh với từng đối thủ",
    "3️⃣ Chấm điểm & Xếp hạng",
    "4️⃣ Đề xuất giải pháp"
])

# ------------------------------------------------------------------------------
# TAB 1: TỔNG QUAN & CHÊNH LỆCH TRUNG BÌNH
# ------------------------------------------------------------------------------
with tab1:
    st.subheader("Chỉ số chênh lệch trung bình so với 3 đối thủ")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Số lượng sản phẩm", f"{prod_df['product_id'].nunique()}")
    col2.metric(
        "Chênh lệch Giá TB",
        f"{prod_df['price_diff'].mean():+.2f}",
        help="Âm (-) là rẻ hơn đối thủ, Dương (+) là đắt hơn đối thủ"
    )
    col3.metric(
        "Chênh lệch Phí ship TB",
        f"{prod_df['freight_diff'].mean():+.2f}",
        help="Âm (-) là phí ship thấp hơn đối thủ"
    )
    col4.metric(
        "Chênh lệch Chất lượng TB",
        f"{prod_df['score_diff'].mean():+.2f}",
        help="Dương (+) là điểm đánh giá cao hơn đối thủ"
    )

    st.markdown("### Bảng dữ liệu sau khi xử lý và tính chênh lệch (theo sản phẩm)")
    display_cols = [
        'product_id', 'product_category_name', 'qty',
        'unit_price', 'comp_1', 'comp_2', 'comp_3', 'avg_comp_price', 'price_diff',
        'freight_price', 'fp1', 'fp2', 'fp3', 'avg_comp_freight', 'freight_diff',
        'product_score', 'ps1', 'ps2', 'ps3', 'avg_comp_score', 'score_diff'
    ]
    st.dataframe(prod_df[display_cols].round(2), use_container_width=True)

# ------------------------------------------------------------------------------
# TAB 2: SO SÁNH CHI TIẾT VỚI TỪNG ĐỐI THỦ
# ------------------------------------------------------------------------------
with tab2:
    st.subheader("1. Biểu đồ cột nhóm so sánh theo danh mục")
    metric_choice = st.radio(
        "Chọn yếu tố so sánh:",
        ["Giá bán", "Phí vận chuyển", "Điểm chất lượng"],
        horizontal=True
    )

    if metric_choice == "Giá bán":
        cols_map = {'unit_price': 'Cửa hàng', 'comp_1': 'Đối thủ 1', 'comp_2': 'Đối thủ 2', 'comp_3': 'Đối thủ 3'}
    elif metric_choice == "Phí vận chuyển":
        cols_map = {'freight_price': 'Cửa hàng', 'fp1': 'Đối thủ 1', 'fp2': 'Đối thủ 2', 'fp3': 'Đối thủ 3'}
    else:
        cols_map = {'product_score': 'Cửa hàng', 'ps1': 'Đối thủ 1', 'ps2': 'Đối thủ 2', 'ps3': 'Đối thủ 3'}

    cat_comp = df_raw.groupby('product_category_name', as_index=False)[list(cols_map.keys())].mean()
    cat_comp_melt = cat_comp.melt(
        id_vars='product_category_name',
        value_vars=list(cols_map.keys()),
        var_name='Đơn vị',
        value_name='Giá trị'
    )
    cat_comp_melt['Đơn vị'] = cat_comp_melt['Đơn vị'].map(cols_map)

    fig_bar = px.bar(
        cat_comp_melt,
        x='product_category_name',
        y='Giá trị',
        color='Đơn vị',
        barmode='group',
        title=f"So sánh {metric_choice} trung bình theo danh mục sản phẩm",
        labels={'product_category_name': 'Danh mục'}
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("---")
    c_left, c_right = st.columns([1.2, 1])

    with c_left:
        st.subheader("2. Biểu đồ Radar 3 trục theo sản phẩm")
        selected_prod = st.selectbox("Chọn mã sản phẩm (product_id):", prod_df['product_id'].tolist())
        p_row = prod_df[prod_df['product_id'] == selected_prod].iloc[0]

        prices = [p_row['unit_price'], p_row['comp_1'], p_row['comp_2'], p_row['comp_3']]
        freights = [p_row['freight_price'], p_row['fp1'], p_row['fp2'], p_row['fp3']]
        scores = [p_row['product_score'], p_row['ps1'], p_row['ps2'], p_row['ps3']]

        def norm_lower_better(vals):
            mn, mx = min(vals), max(vals)
            return [100 if mx == mn else 20 + 80 * (mx - v) / (mx - mn) for v in vals]

        def norm_higher_better(vals):
            mn, mx = min(vals), max(vals)
            return [100 if mx == mn else 20 + 80 * (v - mn) / (mx - mn) for v in vals]

        n_price = norm_lower_better(prices)
        n_freight = norm_lower_better(freights)
        n_score = norm_higher_better(scores)

        entities = ['Cửa hàng', 'Đối thủ 1', 'Đối thủ 2', 'Đối thủ 3']
        fig_radar = go.Figure()
        for i, ent in enumerate(entities):
            fig_radar.add_trace(go.Scatterpolar(
                r=[n_price[i], n_freight[i], n_score[i], n_price[i]],
                theta=['Lợi thế Giá', 'Lợi thế Phí ship', 'Chất lượng', 'Lợi thế Giá'],
                fill='toself',
                name=ent
            ))
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            title=f"Tương quan 3 yếu tố - Sản phẩm {selected_prod} (Điểm càng cao càng tốt)"
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    with c_right:
        st.subheader("3. Bảng Thắng / Thua với từng đối thủ")
        st.caption("Số lượng sản phẩm cửa hàng có lợi thế (Thắng) hoặc kém hơn (Thua)")

        wt_rows = []
        for idx, name in enumerate(['Đối thủ 1', 'Đối thủ 2', 'Đối thủ 3'], start=1):
            p_win = (prod_df['unit_price'] < prod_df[f'comp_{idx}']).sum()
            p_lose = (prod_df['unit_price'] > prod_df[f'comp_{idx}']).sum()
            f_win = (prod_df['freight_price'] < prod_df[f'fp{idx}']).sum()
            f_lose = (prod_df['freight_price'] > prod_df[f'fp{idx}']).sum()
            s_win = (prod_df['product_score'] > prod_df[f'ps{idx}']).sum()
            s_lose = (prod_df['product_score'] < prod_df[f'ps{idx}']).sum()

            wt_rows.append({
                'Đối thủ': name,
                'Giá (Thắng/Thua)': f"{p_win} / {p_lose}",
                'Phí ship (Thắng/Thua)': f"{f_win} / {f_lose}",
                'Chất lượng (Thắng/Thua)': f"{s_win} / {s_lose}"
            })
        st.table(pd.DataFrame(wt_rows))

        st.subheader("4. Đối thủ nổi trội theo từng danh mục")
        leader_rows = []
        for cat, grp in df_raw.groupby('product_category_name'):
            p_means = {'Đối thủ 1': grp['comp_1'].mean(), 'Đối thủ 2': grp['comp_2'].mean(), 'Đối thủ 3': grp['comp_3'].mean()}
            f_means = {'Đối thủ 1': grp['fp1'].mean(), 'Đối thủ 2': grp['fp2'].mean(), 'Đối thủ 3': grp['fp3'].mean()}
            s_means = {'Đối thủ 1': grp['ps1'].mean(), 'Đối thủ 2': grp['ps2'].mean(), 'Đối thủ 3': grp['ps3'].mean()}
            leader_rows.append({
                'Danh mục': cat,
                'Giá thấp nhất': min(p_means, key=p_means.get),
                'Phí ship thấp nhất': min(f_means, key=f_means.get),
                'Chất lượng cao nhất': max(s_means, key=s_means.get)
            })
        st.dataframe(pd.DataFrame(leader_rows), use_container_width=True, hide_index=True)

# ------------------------------------------------------------------------------
# TAB 3: CHẤM ĐIỂM & XẾP HẠNG CẠNH TRANH
# ------------------------------------------------------------------------------
with tab3:
    st.subheader(f"Chấm điểm tổng hợp (Giá {wp*100:.0f}% – Phí ship {wf*100:.0f}% – Chất lượng {ws*100:.0f}%)")

    def scale_series(s, reverse=False):
        mn, mx = s.min(), s.max()
        if mx == mn:
            return pd.Series([50.0] * len(s), index=s.index)
        scaled = (s - mn) / (mx - mn) * 100
        return (100 - scaled) if reverse else scaled

    prod_df['diem_gia'] = scale_series(prod_df['price_diff'], reverse=True)
    prod_df['diem_ship'] = scale_series(prod_df['freight_diff'], reverse=True)
    prod_df['diem_chat_luong'] = scale_series(prod_df['score_diff'], reverse=False)

    prod_df['diem_tong_hop'] = (
        prod_df['diem_gia'] * wp +
        prod_df['diem_ship'] * wf +
        prod_df['diem_chat_luong'] * ws
    ).round(2)

    def classify_group(row):
        good_price = row['price_diff'] <= 0
        good_quality = row['score_diff'] >= 0
        if good_price and good_quality:
            return "Lợi thế toàn diện"
        elif good_price and not good_quality:
            return "Giá tốt nhưng chất lượng kém"
        elif not good_price and good_quality:
            return "Chất lượng tốt nhưng đắt"
        else:
            return "Yếu thế toàn diện"

    prod_df['nhom_canh_tranh'] = prod_df.apply(classify_group, axis=1)
    prod_df = prod_df.sort_values(by='diem_tong_hop', ascending=False).reset_index(drop=True)
    prod_df['Xếp hạng'] = prod_df.index + 1

    col_chart, col_tbl = st.columns([1, 1.3])
    with col_chart:
        group_counts = prod_df['nhom_canh_tranh'].value_counts().reset_index()
        group_counts.columns = ['Nhóm cạnh tranh', 'Số sản phẩm']
        fig_pie = px.pie(
            group_counts,
            names='Nhóm cạnh tranh',
            values='Số sản phẩm',
            title="Tỷ lệ phân bổ 4 nhóm cạnh tranh",
            hole=0.4
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    with col_tbl:
        st.markdown("### Bảng xếp hạng sản phẩm")
        rank_cols = [
            'Xếp hạng', 'product_id', 'product_category_name',
            'diem_tong_hop', 'nhom_canh_tranh'
        ]
        st.dataframe(prod_df[rank_cols], use_container_width=True, hide_index=True)

# ------------------------------------------------------------------------------
# TAB 4: ĐỀ XUẤT GIẢI PHÁP KINH DOANH
# ------------------------------------------------------------------------------
with tab4:
    st.subheader("Đề xuất hành động tự động theo tình huống cạnh tranh")
    median_qty = prod_df['qty'].median()

    def generate_recommendation(row):
        actions = []
        if row['price_diff'] > 0 and row['score_diff'] < 0:
            actions.append("Giảm giá hoặc cải thiện chất lượng sản phẩm.")
        elif row['price_diff'] > 0 and row['score_diff'] >= 0:
            actions.append("Giữ giá và nhấn mạnh ưu thế chất lượng trong truyền thông.")
        elif row['price_diff'] < 0 and row['qty'] >= median_qty:
            actions.append("Bán tốt với giá thấp hơn đối thủ: xem xét tăng giá nhẹ để tối ưu lợi nhuận.")
        elif row['price_diff'] <= 0 and row['freight_diff'] <= 0 and row['score_diff'] >= 0:
            actions.append("Các chỉ số đều tốt hơn đối thủ: duy trì và đẩy mạnh quảng bá.")

        if row['freight_diff'] > 0:
            actions.append("Phí vận chuyển cao hơn đối thủ: giảm/miễn phí vận chuyển hoặc đặt ngưỡng freeship.")

        if not actions:
            actions.append("Theo dõi thêm biến động giá của đối thủ và tối ưu đánh giá khách hàng.")
        return " | ".join(actions)

    prod_df['Đề xuất giải pháp'] = prod_df.apply(generate_recommendation, axis=1)

    rec_cols = [
        'product_id', 'product_category_name', 'nhom_canh_tranh',
        'price_diff', 'freight_diff', 'score_diff', 'qty', 'Đề xuất giải pháp'
    ]
    st.dataframe(prod_df[rec_cols].round(2), use_container_width=True, hide_index=True)

    csv_export = prod_df[rec_cols].to_csv(index=False).encode('utf-8-sig')
    st.download_button(
        label="📥 Tải xuống bảng đề xuất (CSV)",
        data=csv_export,
        file_name="de_xuat_canh_tranh.csv",
        mime="text/csv"
    )
