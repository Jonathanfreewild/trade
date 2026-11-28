"""컨테이너 적재 계산 및 비교."""
import math

import pandas as pd

from config import CONTAINERS


def calculate_floor_pallets(container_length, container_width, pallet_l, pallet_w):
    """컨테이너 바닥에 놓을 수 있는 파레트 수 (두 방향 중 최대)."""
    layout_1 = int(container_length // pallet_l) * int(container_width // pallet_w)
    layout_2 = int(container_length // pallet_w) * int(container_width // pallet_l)
    return max(layout_1, layout_2)


def calculate_container(container_name, pallet, units_per_case, total_cases,
                        safety_margin=0, max_stack_levels=1):
    """
    pallet: calculate_pallet() 결과 dict
    safety_margin: 바닥 적재 여유율 (%)
    max_stack_levels: 파레트 단적 허용 단수 (1 = 단적 불가)
    """
    if not 0 <= safety_margin < 100:
        raise ValueError("안전 마진은 0 이상 100 미만이어야 합니다.")

    c = CONTAINERS[container_name]

    levels = min(int(max_stack_levels), int(c["height"] // pallet["pallet_height"]))
    if levels < 1:
        return None  # 파레트가 컨테이너 높이보다 큼

    floor_capacity = calculate_floor_pallets(
        c["length"], c["width"], pallet["pallet_l"], pallet["pallet_w"])
    safe_floor = math.floor(floor_capacity * (1 - safety_margin / 100))
    slot_capacity = safe_floor * levels
    weight_capacity = int(c["payload"] // pallet["pallet_total_weight"])

    pallet_capacity = min(slot_capacity, weight_capacity)
    if pallet_capacity <= 0:
        return None

    bpp = pallet["boxes_per_pallet"]
    cases_per_container = pallet_capacity * bpp
    cargo_weight = pallet_capacity * pallet["pallet_total_weight"]

    pallet_cbm = (pallet["pallet_l"] * pallet["pallet_w"] * pallet["pallet_height"]) / 1e9
    total_cbm = pallet_capacity * pallet_cbm

    total_pallets = math.ceil(total_cases / bpp)
    containers_required = math.ceil(total_pallets / pallet_capacity)
    last_container_pallets = total_pallets - (containers_required - 1) * pallet_capacity

    return {
        "container": container_name,
        "stack_levels": levels,
        "floor_capacity": floor_capacity,
        "weight_capacity": weight_capacity,
        "pallet_capacity": pallet_capacity,
        "limited_by": "중량" if weight_capacity < slot_capacity else "바닥 면적",
        "boxes_per_pallet": bpp,
        "cases_per_container": cases_per_container,
        "units_per_container": cases_per_container * units_per_case,
        "cargo_weight": cargo_weight,
        "weight_fill_pct": cargo_weight / c["payload"] * 100,
        "cbm": total_cbm,
        "cbm_fill_pct": total_cbm / c["cbm"] * 100,
        "total_pallets": total_pallets,
        "containers_required": containers_required,
        "last_container_pallets": last_container_pallets,
        "total_cases": total_cases,
        "total_units": total_cases * units_per_case,
    }


def compare_containers(pallet, units_per_case, total_cases,
                       safety_margin=0, max_stack_levels=1):
    results = []
    for name in CONTAINERS:
        r = calculate_container(name, pallet, units_per_case, total_cases,
                                safety_margin, max_stack_levels)
        if r is not None:
            results.append(r)
    return pd.DataFrame(results)
