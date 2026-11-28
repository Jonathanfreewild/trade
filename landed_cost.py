"""통합 Landed Cost 계산, 시나리오, 배부, 검증."""
import math

import pandas as pd


def calculate_landed_cost(total_cases, units_per_case, product_cost_krw,
                          pallet_result, container_result, logistics,
                          exchange_rate, duty_basis="FOB"):
    """
    product_cost_krw: Unit당 제조원가 (KRW)
    logistics: 컨테이너당 비용(공장운임/터미널/수출비/해상운임/보험/통관/미국내륙),
               파레트당 창고료, duty_pct
    duty_basis: 관세 과세표준 "FOB"(미국 기본, 국제운임·보험 제외) 또는 "CIF"
    """
    if exchange_rate <= 0:
        raise ValueError("환율은 0보다 커야 합니다.")
    if total_cases <= 0 or units_per_case <= 0:
        raise ValueError("제품 수량은 0보다 커야 합니다.")
    if duty_basis not in ("FOB", "CIF"):
        raise ValueError("관세 과세표준은 FOB 또는 CIF 이어야 합니다.")

    bpp = int(pallet_result["boxes_per_pallet"])
    cap = int(container_result["pallet_capacity"])
    if bpp <= 0 or cap <= 0:
        raise ValueError("파레트/컨테이너 적재 수량을 확인하세요.")

    fx = exchange_rate
    total_units = total_cases * units_per_case
    total_pallets = math.ceil(total_cases / bpp)
    containers = math.ceil(total_pallets / cap)

    # 제품 + 한국 물류
    product_total = total_units * product_cost_krw
    factory_truck = logistics["factory_truck"] * containers
    terminal = logistics["terminal_fee"] * containers
    export_fee = logistics["export_fee"] * containers
    domestic = factory_truck + terminal + export_fee

    # 국제 운송
    freight_usd = logistics["freight_usd"] * containers
    insurance_usd = logistics["insurance_usd"] * containers
    freight_krw = freight_usd * fx
    insurance_krw = insurance_usd * fx

    fob_total = product_total + domestic
    cif_total = fob_total + freight_krw + insurance_krw

    # 미국 도착 후
    customs_krw = logistics["customs_usd"] * containers * fx
    inland_krw = logistics["us_inland_usd"] * containers * fx
    warehouse_krw = logistics["warehouse_usd"] * total_pallets * fx
    destination = customs_krw + inland_krw + warehouse_krw

    # 관세
    duty_base = fob_total if duty_basis == "FOB" else cif_total
    duty = duty_base * logistics["duty_pct"] / 100

    landed_total = cif_total + destination + duty
    landed_unit = landed_total / total_units
    fob_unit = fob_total / total_units

    # (구분, 항목, 금액 KRW, 합계 포함 여부)
    rows = [
        ("제품", "제품 제조원가", product_total, True),
        ("한국 물류", "공장 내륙운임", factory_truck, True),
        ("한국 물류", "터미널 비용", terminal, True),
        ("한국 물류", "수출 부대비용", export_fee, True),
        ("국제 운송", "해상운임", freight_krw, True),
        ("국제 운송", "해상보험료", insurance_krw, True),
        ("미국 도착", "미국 통관비", customs_krw, True),
        ("미국 도착", "미국 내륙운임", inland_krw, True),
        ("미국 도착", "미국 창고 보관료", warehouse_krw, True),
        ("관세", f"미국 관세 ({duty_basis} 기준)", duty, True),
        ("참고", "FOB 금액", fob_total, False),
        ("참고", "CIF 금액", cif_total, False),
        ("참고", f"관세 과세표준 ({duty_basis})", duty_base, False),
    ]
    detail = pd.DataFrame(rows, columns=["구분", "비용 항목", "금액 KRW", "합계 포함"])

    return {
        "total_units": total_units,
        "total_cases": total_cases,
        "total_pallets": total_pallets,
        "containers_required": containers,
        "product_total_krw": product_total,
        "domestic_logistics_krw": domestic,
        "ocean_freight_usd": freight_usd,
        "insurance_usd": insurance_usd,
        "fob_total_krw": fob_total,
        "fob_unit_krw": fob_unit,
        "fob_unit_usd": fob_unit / fx,
        "cif_total_krw": cif_total,
        "duty_krw": duty,
        "destination_logistics_krw": destination,
        "landed_total_krw": landed_total,
        "landed_unit_krw": landed_unit,
        "landed_case_krw": landed_unit * units_per_case,
        "landed_unit_usd": landed_unit / fx,
        "landed_case_usd": landed_unit * units_per_case / fx,
        "exchange_rate": fx,
        "detail": detail,
    }


def freight_scenario_analysis(total_cases, units_per_case, product_cost_krw,
                              pallet_result, container_result, logistics,
                              exchange_rate, duty_basis="FOB",
                              steps=(-500, 0, 500)):
    """현재 해상운임 기준 ± steps 시나리오."""
    base = logistics["freight_usd"]
    rows = []
    for step in steps:
        freight = base + step
        if freight < 0:
            continue
        lg = {**logistics, "freight_usd": freight}
        r = calculate_landed_cost(total_cases, units_per_case, product_cost_krw,
                                  pallet_result, container_result, lg,
                                  exchange_rate, duty_basis)
        rows.append({
            "해상운임 USD/CNTR": freight,
            "필요 컨테이너": r["containers_required"],
            "총 해상운임 USD": r["ocean_freight_usd"],
            "Unit Landed KRW": r["landed_unit_krw"],
            "Case Landed KRW": r["landed_case_krw"],
            "총 Landed KRW": r["landed_total_krw"],
        })
    return pd.DataFrame(rows)


def exchange_rate_analysis(total_cases, units_per_case, product_cost_krw,
                           pallet_result, container_result, logistics,
                           exchange_rate, duty_basis="FOB",
                           steps=(-100, -50, 0, 50, 100)):
    rows = []
    for step in steps:
        rate = exchange_rate + step
        if rate <= 0:
            continue
        r = calculate_landed_cost(total_cases, units_per_case, product_cost_krw,
                                  pallet_result, container_result, logistics,
                                  rate, duty_basis)
        rows.append({
            "환율 KRW/USD": rate,
            "Unit Landed KRW": r["landed_unit_krw"],
            "Unit Landed USD": r["landed_unit_usd"],
            "Case Landed KRW": r["landed_case_krw"],
            "총 Landed KRW": r["landed_total_krw"],
        })
    return pd.DataFrame(rows)


def allocate_cost_per_unit(result):
    """비용 항목별 Unit당 KRW/USD 및 비중(%)."""
    units = result["total_units"]
    if units <= 0:
        raise ValueError("전체 Unit 수량이 없습니다.")
    d = result["detail"].copy()
    d["Unit당 KRW"] = d["금액 KRW"] / units
    d["Unit당 USD"] = d["Unit당 KRW"] / result["exchange_rate"]
    total = result["landed_total_krw"]
    d["비중 %"] = d["금액 KRW"] / total * 100
    d.loc[~d["합계 포함"], "비중 %"] = float("nan")
    return d


def validate_landed_cost(result, container_result=None):
    """계산 결과 검증. 결과 컬럼: 통과 / 경고."""
    d = result["detail"]
    detail_sum = d.loc[d["합계 포함"], "금액 KRW"].sum()
    checks = [
        ("전체 Unit 수량 > 0", result["total_units"] > 0),
        ("컨테이너 수량 > 0", result["containers_required"] > 0),
        ("Landed Cost > 0", result["landed_total_krw"] > 0),
        ("Unit 원가 > 0", result["landed_unit_krw"] > 0),
        ("상세 항목 합계 = 총 Landed Cost",
         math.isclose(detail_sum, result["landed_total_krw"], rel_tol=1e-9)),
    ]
    if container_result is not None:
        cap = container_result["pallet_capacity"]
        last = container_result["last_container_pallets"]
        checks.append((f"마지막 컨테이너 적재율 50% 이상 ({last}/{cap} 파레트)",
                       result["containers_required"] == 1 or last / cap >= 0.5))
    return pd.DataFrame(checks, columns=["검증 항목", "통과"])
