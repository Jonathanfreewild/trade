"""전역 설정값 (컨테이너 규격, DB 경로)."""

DB_NAME = "export_landed_cost.db"

# 내부 치수 mm, payload kg, cbm m³
CONTAINERS = {
    "20ft": {"length": 5898, "width": 2352, "height": 2393, "payload": 28000, "cbm": 33.2},
    "40ft": {"length": 12032, "width": 2352, "height": 2393, "payload": 28800, "cbm": 67.7},
    "40ft HC": {"length": 12032, "width": 2352, "height": 2698, "payload": 28600, "cbm": 76.3},
}
