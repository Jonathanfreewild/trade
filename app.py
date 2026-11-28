"""Streamlit UI. 실행: streamlit run app.py"""
from io import BytesIO

import pandas as pd
import streamlit as st

import database as dbm
from config import CONTAINERS
from container import compare_containers
from landed_cost import (allocate_cost_per_unit, calculate_landed_cost,
                         exchange_rate_analysis, freight_scenario_analysis,
                         validate_landed_cost)
from pallet import calculate_pallet, make_pallet_report

st.set_page_config(page_title="미국 수출 통합 원가 시뮬레이터", page_icon="📦", layout="wide")
dbm.initialize_db()

NEW = "(신규 입력)"
PRODUCT_DEFAULT = dict(name="", units_per_case=12, box_l=400.0, box_w=300.0, box_h=250.0,
                       box_weight=10.0, cost_krw=5000.0)
LOGISTICS_DEFAULT = dict(name="", factory_truck=0.0, terminal_fee=0.0, export_fee=0.0,
                         freight_usd=0.0, insurance_usd=0.0, customs_usd=0.0,
                         us_inland_usd=0.0, warehouse_usd=0.0, duty_pct=0.0)

CONTAINER_COLS = {
    "container": "컨테이너", "stack_levels": "단적", "floor_capacity": "바닥 파레트",
    "weight_capacity": "중량 기준 파레트", "pallet_capacity": "적재 파레트",
    "limited_by": "제한 요인", "cases_per_container": "컨테이너당 Case",
    "units_per_container": "컨테이너당 Unit", "cargo_weight": "화물중량(kg)",
    "weight_fill_pct": "중량 적재율%", "cbm": "적재 CBM", "cbm_fill_pct": "CBM 적재율%",
    "total_pallets": "총 파레트", "containers_required": "필요 컨테이너",
    "last_container_pallets": "마지막 컨테이너 파레트",
}


def pick(df, name, default):
    """저장된 행이 있으면 dict로, 없으면 기본값."""
    if name != NEW and name in df["name"].values:
        row = df[df["name"] == name].iloc[0].to_dict()
        return {**default, **row}
    return dict(default)


def show(df, fmt=None):
    fmt = {k: v for k, v in (fmt or {}).items() if k in df.columns}
    st.dataframe(df.style.format(fmt), use_container_width=True, hide_index=True)


def to_excel(sheets):
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name[:31], index=False)
    return buf.getvalue()


# ------------------------------------------------------------------ 사이드바
products, logistics_df = dbm.load_products(), dbm.load_logistics()

with st.sidebar:
    st.header("저장된 데이터")
    prod_choice = st.selectbox("제품", [NEW] + products["name"].tolist())
    log_choice = st.selectbox("물류비 프로파일", [NEW] + logistics_df["name"].tolist())
    st.header("공통 조건")
    exchange_rate = st.number_input("환율 (KRW/USD)", min_value=1.0, value=1400.0, step=10.0,
                                    help="예시값입니다. 실제 적용 환율로 변경하세요.")
    duty_basis = st.radio("관세 과세표준", ["FOB", "CIF"], horizontal=True,
                          help="미국 관세는 일반적으로 해외 운임·보험을 제외한 FOB 성격의 거래가격 기준입니다.")

st.title("📦 미국 수출 통합 원가 시뮬레이터")
st.caption("모든 금액·치수 기본값은 예시입니다. 실제 값으로 수정해 사용하세요.")

# ------------------------------------------------------------------ 제품 입력
p = pick(products, prod_choice, PRODUCT_DEFAULT)
k = f"p_{prod_choice}"
st.subheader("1. 제품 / 박스 정보")
c = st.columns(4)
name = c[0].text_input("제품명", value=p["name"], key=f"{k}_name")
units_per_case = c[1].number_input("Case당 Unit 수", 1, value=int(p["units_per_case"]), key=f"{k}_u")
cost_krw = c[2].number_input("Unit당 제조원가 (KRW)", 0.0, value=float(p["cost_krw"]), step=100.0, key=f"{k}_c")
total_cases = c[3].number_input("총 발주 Case 수", 1, value=1000, step=10)
c = st.columns(4)
box_l = c[0].number_input("박스 길이 (mm)", 1.0, value=float(p["box_l"]), key=f"{k}_l")
box_w = c[1].number_input("박스 너비 (mm)", 1.0, value=float(p["box_w"]), key=f"{k}_w")
box_h = c[2].number_input("박스 높이 (mm)", 1.0, value=float(p["box_h"]), key=f"{k}_h")
box_weight = c[3].number_input("박스 중량 (kg)", 0.1, value=float(p["box_weight"]), key=f"{k}_kg")

b1, b2, _ = st.columns([1, 1, 4])
if b1.button("제품 저장"):
    try:
        dbm.save_product(dict(name=name, units_per_case=units_per_case, box_l=box_l, box_w=box_w,
                              box_h=box_h, box_weight=box_weight, cost_krw=cost_krw))
        st.success("저장했습니다.")
        st.rerun()
    except ValueError as e:
        st.error(str(e))
if prod_choice != NEW and b2.button("제품 삭제"):
    dbm.delete_product(prod_choice)
    st.rerun()

# ------------------------------------------------------------------ 파레트
st.subheader("2. 파레트 / 컨테이너 조건")
c = st.columns(4)
pallet_l = c[0].number_input("파레트 길이 (mm)", 1.0, value=1100.0)
pallet_w = c[1].number_input("파레트 너비 (mm)", 1.0, value=1100.0)
pallet_h = c[2].number_input("빈 파레트 높이 (mm)", 1.0, value=150.0)
pallet_weight = c[3].number_input("빈 파레트 중량 (kg)", 0.0, value=25.0)
c = st.columns(4)
max_height = c[0].number_input("적재 제한 높이 (mm, 파레트 포함)", 1.0, value=1800.0)
max_weight = c[1].number_input("파레트 최대 중량 (kg, 파레트 포함)", 1.0, value=1000.0)
safety_margin = c[2].number_input("바닥 적재 안전 마진 (%)", 0.0, 99.0, value=0.0)
max_stack = c[3].number_input("파레트 단적 허용 단수", 1, 3, value=1,
                              help="1 = 단적 불가. 2 이상이면 컨테이너 높이가 허용하는 범위 내에서 이중 적재를 계산합니다.")

if st.button("적재 계산 실행", type="primary"):
    try:
        pallet = calculate_pallet(box_l, box_w, box_h, box_weight, pallet_l, pallet_w,
                                  pallet_h, pallet_weight, max_height, max_weight)
        cdf = compare_containers(pallet, units_per_case, total_cases, safety_margin, max_stack)
        if cdf.empty:
            raise ValueError("어떤 컨테이너에도 파레트를 적재할 수 없습니다. 높이/중량 조건을 확인하세요.")
        st.session_state["calc"] = dict(
            pallet=pallet, cdf=cdf,
            snapshot=dict(total_cases=total_cases, units_per_case=units_per_case, cost_krw=cost_krw))
    except ValueError as e:
        st.session_state.pop("calc", None)
        st.error(str(e))

calc = st.session_state.get("calc")
if not calc or not {"pallet", "cdf", "snapshot"} <= calc.keys():
    st.info("입력 후 '적재 계산 실행'을 눌러주세요.")
    st.stop()

pallet, cdf, snap = calc["pallet"], calc["cdf"], calc["snapshot"]
if (snap["total_cases"], snap["units_per_case"], snap["cost_krw"]) != (total_cases, units_per_case, cost_krw):
    st.warning("수량/원가 입력이 마지막 계산 이후 변경되었습니다. '적재 계산 실행'을 다시 눌러야 반영됩니다.")

# ------------------------------------------------------------------ 적재 결과
st.subheader("3. 적재 결과")
left, right = st.columns([1, 3])
with left:
    st.dataframe(make_pallet_report(pallet), hide_index=True, use_container_width=True)
with right:
    show(cdf.rename(columns=CONTAINER_COLS)[list(CONTAINER_COLS.values())],
         {"화물중량(kg)": "{:,.0f}", "중량 적재율%": "{:.1f}", "적재 CBM": "{:.1f}", "CBM 적재율%": "{:.1f}"})

# ------------------------------------------------------------------ 물류비
lg = pick(logistics_df, log_choice, LOGISTICS_DEFAULT)
kl = f"l_{log_choice}"
st.subheader("4. 물류비 / 관세")
st.caption("공장운임·터미널·수출비(KRW)와 해상운임·보험·통관·미국 내륙(USD)은 컨테이너당, 창고료(USD)는 파레트당입니다.")
c = st.columns(5)
lname = c[0].text_input("프로파일명", value=lg["name"], key=f"{kl}_n")
f_truck = c[1].number_input("공장 내륙운임 (KRW/CNTR)", 0.0, value=float(lg["factory_truck"]), step=10000.0, key=f"{kl}_a")
f_term = c[2].number_input("터미널 비용 (KRW/CNTR)", 0.0, value=float(lg["terminal_fee"]), step=10000.0, key=f"{kl}_b")
f_exp = c[3].number_input("수출 부대비용 (KRW/CNTR)", 0.0, value=float(lg["export_fee"]), step=10000.0, key=f"{kl}_c")
f_duty = c[4].number_input("관세율 (%)", 0.0, value=float(lg["duty_pct"]), key=f"{kl}_d")
c = st.columns(5)
f_frt = c[0].number_input("해상운임 (USD/CNTR)", 0.0, value=float(lg["freight_usd"]), step=100.0, key=f"{kl}_e")
f_ins = c[1].number_input("보험료 (USD/CNTR)", 0.0, value=float(lg["insurance_usd"]), step=10.0, key=f"{kl}_f")
f_cus = c[2].number_input("미국 통관비 (USD/CNTR)", 0.0, value=float(lg["customs_usd"]), step=10.0, key=f"{kl}_g")
f_inl = c[3].number_input("미국 내륙운임 (USD/CNTR)", 0.0, value=float(lg["us_inland_usd"]), step=50.0, key=f"{kl}_h")
f_wh = c[4].number_input("창고 보관료 (USD/파레트)", 0.0, value=float(lg["warehouse_usd"]), step=1.0, key=f"{kl}_i")

logistics = dict(factory_truck=f_truck, terminal_fee=f_term, export_fee=f_exp, freight_usd=f_frt,
                 insurance_usd=f_ins, customs_usd=f_cus, us_inland_usd=f_inl,
                 warehouse_usd=f_wh, duty_pct=f_duty)

b1, b2, _ = st.columns([1, 1, 4])
if b1.button("물류비 저장"):
    try:
        dbm.save_logistics({"name": lname, **logistics})
        st.success("저장했습니다.")
        st.rerun()
    except ValueError as e:
        st.error(str(e))
if log_choice != NEW and b2.button("물류비 삭제"):
    dbm.delete_logistics(log_choice)
    st.rerun()

# ------------------------------------------------------------------ Landed Cost
st.subheader("5. Landed Cost")
selected = st.selectbox("Landed Cost 계산 컨테이너", cdf["container"].tolist(), key="landed_container_select")
container_result = cdf[cdf["container"] == selected].iloc[0].to_dict()

args = (snap["total_cases"], snap["units_per_case"], snap["cost_krw"], pallet, container_result,
        logistics, exchange_rate)
try:
    result = calculate_landed_cost(*args, duty_basis=duty_basis)
except ValueError as e:
    st.error(str(e))
    st.stop()

m = st.columns(4)
m[0].metric("총 Landed Cost", f"₩{result['landed_total_krw']:,.0f}")
m[1].metric("Unit Landed", f"₩{result['landed_unit_krw']:,.0f}", f"${result['landed_unit_usd']:,.2f}", delta_color="off")
m[2].metric("Case Landed", f"₩{result['landed_case_krw']:,.0f}", f"${result['landed_case_usd']:,.2f}", delta_color="off")
m[3].metric("필요 컨테이너", f"{result['containers_required']} × {selected}")
st.caption(f"FOB Unit: ₩{result['fob_unit_krw']:,.0f} (${result['fob_unit_usd']:,.2f}) · 총 파레트 {result['total_pallets']}")

allocated = allocate_cost_per_unit(result)
checks = validate_landed_cost(result, container_result)
if not checks["통과"].all():
    st.warning("검증 경고: " + ", ".join(checks.loc[~checks["통과"], "검증 항목"]))

tab1, tab2, tab3, tab4 = st.tabs(["비용 명세", "운임 시나리오", "환율 시나리오", "검증"])
with tab1:
    show(allocated, {"금액 KRW": "{:,.0f}", "Unit당 KRW": "{:,.1f}", "Unit당 USD": "{:,.3f}", "비중 %": "{:.1f}"})
with tab2:
    freight_df = freight_scenario_analysis(*args, duty_basis=duty_basis)
    show(freight_df, {c: "{:,.0f}" for c in freight_df.columns})
with tab3:
    fx_df = exchange_rate_analysis(*args, duty_basis=duty_basis)
    show(fx_df, {"환율 KRW/USD": "{:,.0f}", "Unit Landed KRW": "{:,.0f}", "Unit Landed USD": "{:,.2f}",
                 "Case Landed KRW": "{:,.0f}", "총 Landed KRW": "{:,.0f}"})
with tab4:
    st.dataframe(checks, hide_index=True, use_container_width=True)

st.download_button(
    "📥 결과 엑셀 다운로드",
    data=to_excel({"적재_파레트": make_pallet_report(pallet),
                   "적재_컨테이너": cdf.rename(columns=CONTAINER_COLS),
                   "비용명세": allocated, "운임시나리오": freight_df, "환율시나리오": fx_df}),
    file_name="landed_cost_result.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
