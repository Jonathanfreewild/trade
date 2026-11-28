"""파레트 적재 계산."""
import math


def calculate_pallet(box_l, box_w, box_h, box_weight,
                     pallet_l, pallet_w, pallet_h, pallet_weight,
                     max_height, max_weight):
    """박스 1종을 파레트에 적재했을 때의 수량/높이/중량 (단위: mm, kg)."""
    if min(box_l, box_w, box_h, box_weight, pallet_l, pallet_w,
           pallet_h, max_height, max_weight) <= 0:
        raise ValueError("모든 규격과 중량은 0보다 커야 합니다.")
    if pallet_weight < 0:
        raise ValueError("빈 파레트 중량은 0 이상이어야 합니다.")
    if max_height <= pallet_h:
        raise ValueError("파레트 적재 제한 높이는 빈 파레트 높이보다 커야 합니다.")
    if max_weight <= pallet_weight:
        raise ValueError("파레트 최대 중량은 빈 파레트 중량보다 커야 합니다.")

    available_height = max_height - pallet_h
    available_weight = max_weight - pallet_weight

    layout_1 = int(pallet_l // box_l) * int(pallet_w // box_w)
    layout_2 = int(pallet_l // box_w) * int(pallet_w // box_l)  # 90도 회전
    layer_capacity = max(layout_1, layout_2)
    if layer_capacity <= 0:
        raise ValueError("박스가 파레트 바닥 면적에 들어가지 않습니다.")

    layers_by_height = int(available_height // box_h)
    if layers_by_height <= 0:
        raise ValueError("제한 높이 안에 박스를 1층도 쌓을 수 없습니다.")

    boxes_by_height = layer_capacity * layers_by_height
    boxes_by_weight = int(available_weight // box_weight)
    boxes_per_pallet = min(boxes_by_height, boxes_by_weight)
    if boxes_per_pallet <= 0:
        raise ValueError("중량 제한 때문에 파레트에 박스를 적재할 수 없습니다.")

    layers = math.ceil(boxes_per_pallet / layer_capacity)

    return {
        "pallet_l": pallet_l,
        "pallet_w": pallet_w,
        "layout_1": layout_1,
        "layout_2": layout_2,
        "orientation": "정방향" if layout_1 >= layout_2 else "90도 회전",
        "layer_capacity": layer_capacity,
        "layers": layers,
        "boxes_per_pallet": boxes_per_pallet,
        "limited_by": "중량" if boxes_by_weight < boxes_by_height else "높이",
        "pallet_height": pallet_h + layers * box_h,
        "pallet_total_weight": pallet_weight + boxes_per_pallet * box_weight,
    }


def make_pallet_report(pallet):
    import pandas as pd
    return pd.DataFrame([
        ("박스 배치 방향", pallet["orientation"]),
        ("파레트 층당 박스 수", pallet["layer_capacity"]),
        ("파레트 적재 층수", pallet["layers"]),
        ("파레트당 박스 수", pallet["boxes_per_pallet"]),
        ("적재 제한 요인", pallet["limited_by"]),
        ("파레트 총 높이 (mm)", round(pallet["pallet_height"], 1)),
        ("파레트 총중량 (kg)", round(pallet["pallet_total_weight"], 2)),
    ], columns=["항목", "결과"]).astype({"결과": str})
