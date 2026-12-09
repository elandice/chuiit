"""Generates the "chuiit" HoI4 mod (a value tuner) into ./chuiit.

To add, remove or move a value, edit CATEGORIES and run:  python gen.py
Then check the result against your game install:          python verify.py
"""
import pathlib
import re
import shutil

HERE = pathlib.Path(__file__).resolve().parent
# mod name: the launcher entry, the mod folder and the .mod file.
# Every file, id, variable and text key starts with chuiit_ so that no other mod can share a name with this one.
NAME = "chuiit"
OUT = HERE / NAME

# The game has no cap on most modifiers. Those get this ceiling (+50000%, x501).
# shortcut: a safety line against fixed-point overflow, not a game rule; change it here if you want another.
NOCAP = 500
# A multiplier cannot go below zero, so -100% is the floor unless the game sets its own.
ZERO = -1
# shortcut: plain-number modifiers have no game cap either; +-10000 is a safety line.
FLAT = 10000

# kind, min, max. kind is how a value is shown and stepped:
#   "+" percent, higher is better | "-" percent, lower is better | "n" whole number | "d" number with decimals
#   "f" percent in tenths, higher is better: for values the game itself sets in steps of 0.1% to 1%
P = ("+", ZERO, NOCAP)
M = ("-", ZERO, NOCAP)
N = ("n", -FLAT, FLAT)
D = ("d", -FLAT, FLAT)

# One decision and one window per category, in this order.
# Icons are limited to the ones the big overhaul mods also keep (verify.py lists what an installed mod lacks).
# (key, decision icon, English, Korean, rows); a row is (modifier, English, Korean, kind, min, max).
# Names follow the game's own English/Korean modifier names. Where the game has both a plain-number
# modifier and a percent one, both are listed as (base) and (%). Limits that are not P/M/N/D come from
# common/defines/00_defines.lua (HoI4 1.20); the define is named next to them.
# Only modifiers that vanilla itself sets outside the MIO files are listed (verify.py enforces this),
# because a name the game accepts can still do nothing on a country.
CATEGORIES = [
    ("production", "generic_factory", "Production", "생산", [
        ("industrial_capacity_factory", "Military Factory Output", "군수공장 생산량", *P),
        ("industrial_capacity_dockyard", "Dockyard Output", "조선소 생산량", *P),
        ("production_factory_start_efficiency_factor", "Production Efficiency Base", "기본 생산 효율", *P),
        ("production_factory_efficiency_gain_factor", "Production Efficiency Growth", "생산 효율 성장", *P),
        ("production_factory_max_efficiency_factor", "Production Efficiency Cap", "생산 효율 한도", *P),
        ("line_change_production_efficiency_factor", "Efficiency Retention", "생산 효율 유지", *P),
        ("production_lack_of_resource_penalty_factor", "Lack of Resources Penalty", "자원 부족 불이익", *M),
        ("equipment_conversion_speed", "Equipment Conversion Speed", "장비 전환 속도", *P),
        # a share of all factories: 0% to 100%
        ("consumer_goods_factor", "Consumer Goods Factories", "소비재 공장", "-", -1, 1),
    ]),
    ("industry", "generic_construction", "Industry & Construction", "산업 · 건설", [
        ("production_speed_buildings_factor", "Construction Speed", "건설 속도", *P),
        # MAX_SHARED_SLOTS = 25; +2400% takes a 1-slot state to the cap
        ("global_building_slots", "State Factory Slots (base)", "주 최대 공장 수 (기본)", "n", -25, 25),
        ("global_building_slots_factor", "State Factory Slots (%)", "주 최대 공장 수 (%)", "+", ZERO, 24),
        ("industry_repair_factor", "Factory Repair Speed", "공장 수리 속도", *P),
        ("conversion_cost_civ_to_mil_factor", "Civ. to Mil. Conversion Cost", "군수공장 전환 비용", *M),
    ]),
    ("resources", "generic_industry", "Resources & Fuel", "자원 · 연료", [
        ("local_resources_factor", "Resource Gain Efficiency", "자원 획득 효율", *P),
        ("fuel_gain_factor", "Fuel Gain per Oil", "석유당 연료 획득량", *P),
        ("max_fuel_factor", "Fuel Capacity", "연료 수용량", *P),
        ("factory_energy_consumption", "Factory Energy Consumption", "공장 에너지 소비량", *M),
    ]),
    ("research", "generic_research", "Research & Doctrine", "연구 · 교리", [
        # MIN_RESEARCH_SPEED = 0.1
        ("research_speed_factor", "Research Speed", "연구 속도", "+", -0.9, NOCAP),
        ("special_project_speed_factor", "Special Project Speed", "특별 프로젝트 속도", *P),
        ("land_doctrine_cost_factor", "Land Doctrine Cost", "육군 교리 비용", *M),
        ("naval_doctrine_cost_factor", "Naval Doctrine Cost", "해군 교리 비용", *M),
        ("air_doctrine_cost_factor", "Air Doctrine Cost", "공군 교리 비용", *M),
    ]),
    ("mio", "generic_fundraising", "Military Industrial Org.", "군수산업체", [
        ("military_industrial_organization_funds_gain", "Funds Gain", "자금 획득", *P),
        ("military_industrial_organization_research_bonus", "Research Bonus", "연구 혜택", *P),
        ("military_industrial_organization_size_up_requirement", "Size-Up Requirement", "규모 확장 요구치", *M),
        ("military_industrial_organization_design_team_assign_cost", "Design Team Assign Cost", "설계국 배정 비용", *M),
        ("military_industrial_organization_industrial_manufacturer_assign_cost", "Manufacturer Assign Cost", "산업 제조사 배정 비용", *M),
        ("military_industrial_organization_policy_cost", "Policy Cost", "정책 비용", *M),
    ]),
    ("army", "generic_tank", "Army", "육군", [
        ("army_attack_factor", "Division Attack", "사단 공격", *P),
        ("army_defence_factor", "Division Defense", "사단 방어", *P),
        ("army_org", "Division Org. (base)", "사단 조직력 (기본)", *N),
        ("army_org_factor", "Division Org. (%)", "사단 조직력 (%)", *P),
        ("army_morale", "Div. Recovery Rate (base)", "사단 회복률 (기본)", *D),
        ("army_morale_factor", "Div. Recovery Rate (%)", "사단 회복률 (%)", *P),
        ("army_speed_factor", "Division Speed", "사단 속도", *P),
        # MIN_SUPPLY_CONSUMPTION = 0.05
        ("supply_consumption_factor", "Supply Consumption", "보급 소비량", "-", -0.95, NOCAP),
        # a share of the population: 0% to 100%
        ("conscription", "Recruitable Pop. (base)", "모병 가능 인구 (기본)", "f", -1, 1),
        # +9900% turns the lowest conscription law (1%) into 100% of the population
        ("conscription_factor", "Recruitable Pop. (%)", "모병 가능 인구 (%)", "+", ZERO, 99),
        ("weekly_manpower", "Weekly Manpower", "매주 인력", *N),
        ("training_time_army_factor", "Division Training Time", "사단 훈련 시간", *M),
        ("experience_gain_army", "Army XP Gain (base)", "육군 경험치 획득 (기본)", *D),
        ("experience_gain_army_factor", "Army XP Gain (%)", "육군 경험치 획득 (%)", *P),
    ]),
    ("ops", "generic_trucks", "Army Operations & Supply", "육군 작전 · 보급", [
        ("army_core_attack_factor", "Attack on Core Territory", "핵심 영토 내 사단 공격", *P),
        ("army_core_defence_factor", "Defense on Core Territory", "핵심 영토 내 사단 방어", *P),
        ("breakthrough_factor", "Breakthrough", "돌파", *P),
        ("planning_speed", "Planning Speed", "계획 수립 속도", *P),
        ("max_planning", "Max Planning", "최대 계획", *P),
        ("dig_in_speed_factor", "Entrenchment Speed", "참호 부설 속도", *P),
        ("max_dig_in_factor", "Max Entrenchment", "참호 최대치", *P),
        ("land_reinforce_rate", "Reinforce Rate", "증원율", *P),
        ("attrition", "Division Attrition", "사단 손실", *M),
        ("out_of_supply_factor", "Out of Supply Penalties", "보급품 고갈 불이익", *M),
        ("supply_node_range", "Supply Range", "보급 범위", *P),
        ("special_forces_cap", "Special Forces Capacity", "특수부대 수용량 배율", *P),
        ("equipment_capture_factor", "Equipment Capture Ratio", "장비 노획률", *P),
    ]),
    ("navy", "generic_military", "Navy", "해군", [
        ("naval_damage_factor", "Naval Damage", "해군 피해", *P),
        ("naval_defense_factor", "Naval Defense", "해군 방어", *P),
        ("naval_speed_factor", "Naval Speed", "해군 속도", *P),
        ("navy_org", "Navy Organization (base)", "해군 조직력 (기본)", *N),
        ("navy_org_factor", "Navy Organization (%)", "해군 조직력 (%)", *P),
        ("naval_morale_factor", "Ship Recovery Rate", "함정 회복률", *P),
        ("naval_coordination", "Fleet Coordination", "함대 조직", *P),
        ("naval_detection", "Naval Detection", "해군 탐지", *P),
        ("navy_carrier_air_targetting_factor", "Carrier Air Targeting", "함재기 조준", *P),
        ("repair_speed_factor", "Ship Repair Speed", "함정 수리 속도", *P),
        ("navy_fuel_consumption_factor", "Navy Fuel Consumption", "해군 연료 소비량", *M),
        ("experience_gain_navy", "Navy XP Gain (base)", "해군 경험치 획득 (기본)", *D),
        ("experience_gain_navy_factor", "Navy XP Gain (%)", "해군 경험치 획득 (%)", *P),
    ]),
    ("air", "generic_air", "Air Force", "공군", [
        ("air_attack_factor", "Air Attack", "대공 공격", *P),
        ("air_defence_factor", "Air Defense", "대공 방어", *P),
        ("air_agility_factor", "Agility", "기동성", *P),
        ("air_range_factor", "Air Range", "공군 작전 범위", *P),
        ("air_mission_efficiency", "Air Mission Efficiency", "공군 임무 효율", *P),
        ("air_accidents_factor", "Air Accidents Chance", "항공기 사고 확률", *M),
        ("air_bombing_targetting", "Ground Bombing Targeting", "지상 폭격 조준 체계", *P),
        ("naval_strike_targetting_factor", "Naval Targeting", "해상 조준", *P),
        ("ace_effectiveness_factor", "Ace Effectiveness", "에이스 효율", *P),
        ("air_ace_generation_chance_factor", "Ace Generation Chance", "에이스 조종사 확률", *P),
        ("air_ace_bonuses_factor", "Ace Bonuses", "에이스 보너스", *P),
        ("experience_gain_air", "Air XP Gain (base)", "공군 경험치 획득 (기본)", *D),
        ("experience_gain_air_factor", "Air XP Gain (%)", "공군 경험치 획득 (%)", *P),
    ]),
    ("command", "generic_operation", "Command & Leaders", "지휘 · 지휘관", [
        # BASE_COMMAND_POWER_GAIN = 0.4 a day, BASE_MAX_COMMAND_POWER = 80
        ("command_power_gain", "Command Power Gain (base)", "지휘력 획득 (기본)", *D),
        ("command_power_gain_mult", "Command Power Gain (%)", "지휘력 획득 (%)", *P),
        ("max_command_power", "Max Command Power (base)", "최대 지휘력 (기본)", *N),
        ("max_command_power_mult", "Max Command Power (%)", "최대 지휘력 (%)", *P),
        # one modifier covers every unit leader: generals, field marshals and admirals
        ("experience_gain_factor", "General/Admiral XP Gain", "장군/제독 경험치 획득", *P),
        ("army_leader_cost_factor", "Army Leader Cost", "육군 지휘관 비용", *M),
        ("navy_leader_cost_factor", "Navy Leader Cost", "해군 지휘관 비용", *M),
        ("command_abilities_cost_factor", "Commander Abilities Cost", "지휘관 능력 비용", *M),
    ]),
    # <idea slot>_cost_factor: the game builds these names from the slot, so they are not in its modifier list
    ("costs", "generic_civil_support", "Advisor & Staff Costs", "고문 · 참모 비용", [
        ("political_advisor_cost_factor", "Political Advisor Cost", "정치 고문 비용", *M),
        ("industrial_concern_cost_factor", "Industrial Concern Cost", "산업 업체 비용", *M),
        ("army_chief_cost_factor", "Army Chief Cost", "육군참모총장 비용", *M),
        ("navy_chief_cost_factor", "Navy Chief Cost", "해군참모총장 비용", *M),
        ("air_chief_cost_factor", "Air Chief Cost", "공군참모총장 비용", *M),
        ("high_command_cost_factor", "High Command Cost", "최고사령부 비용", *M),
        ("theorist_cost_factor", "Theorist Cost", "이론가 비용", *M),
        ("army_advisor_cost_factor", "Army Advisor Cost", "육군 고문 비용", *M),
        ("navy_advisor_cost_factor", "Navy Advisor Cost", "해군 고문 비용", *M),
        ("air_advisor_cost_factor", "Air Advisor Cost", "공군 고문 비용", *M),
    ]),
    ("politics", "generic_political_discourse", "Politics", "정치", [
        ("political_power_gain", "Political Power (base)", "정치력 획득 (기본)", *D),
        ("political_power_factor", "Political Power (%)", "정치력 획득 (%)", *P),
        # MIN_STABILITY = 0, MAX_STABILITY = 1
        ("stability_factor", "Stability", "안정도", "+", -1, 1),
        ("stability_weekly", "Weekly Stability", "매주 안정도", "f", -1, 1),
        # MIN_WAR_SUPPORT = 0, MAX_WAR_SUPPORT = 1
        ("war_support_factor", "War Support", "전쟁 지지도", "+", -1, 1),
        ("war_support_weekly", "Weekly War Support", "매주 전쟁 지지도", "f", -1, 1),
        ("economy_cost_factor", "Economy Laws Cost", "경제법 비용", *M),
        ("mobilization_laws_cost_factor", "Conscription Laws Cost", "징병법 비용", *M),
        ("trade_laws_cost_factor", "Trade Laws Cost", "무역법 비용", *M),
        ("justify_war_goal_time", "Justify War Goal Time", "전쟁 명분 정당화 시간", *M),
        ("surrender_limit", "Surrender Limit", "항복 한계치", "+", -1, 1),
    ]),
    # Ideology drift is left out: its modifier names are built from the ideologies, which the big overhaul mods rename.
    ("diplomacy", "generic_break_treaty", "Diplomacy & Trade", "외교 · 무역", [
        ("opinion_gain_monthly_factor", "Improve Relations Opinion", "관계 및 의견 개선", *P),
        ("opinion_gain_monthly_same_ideology_factor", "Same Ideology Relations Opinion", "동일 이념 관계 개선 의견", *P),
        ("improve_relations_maintain_cost_factor", "Improve Relations Upkeep", "관계 개선 유지 비용", *M),
        ("trade_opinion_factor", "Trade Deal Opinion Factor", "무역 거래 의견 변동치", *P),
        # a share of your resources: 0% to 100%
        ("min_export", "Resources to Market", "시장으로 가는 자원", "-", -1, 1),
        ("license_purchase_cost", "License Purchase Cost", "면허 구매 비용", *M),
        ("license_production_speed", "License Production Speed", "면허 생산 속도", *P),
        ("drift_defence_factor", "Ideology Drift Defense", "이념 변화 방어", *P),
        ("foreign_subversive_activites", "Foreign Subversive Activities", "외세 전복 활동 효율", *M),
        ("guarantee_cost", "Guarantee Cost", "독립 보장 비용", *M),
        ("enemy_justify_war_goal_time", "Justify War Goal Time on Us", "우리에 대한 전쟁 명분 정당화 시간", *P),
        # world tension runs from 0% to 100%
        ("generate_wargoal_tension", "Justify War Goal Tension Limit", "전쟁 명분 정당화 긴장도 제한", "-", -1, 1),
        ("send_volunteers_tension", "Send Volunteers Tension Limit", "의용군 파병 긴장도 제한", "-", -1, 1),
        ("send_volunteer_size", "Max Volunteer Divisions", "최대 의용군 사단", *N),
    ]),
    # The first row acts on your subjects; the autonomy and overlord rows act on you while you are a subject.
    ("subjects", "generic_independence", "Subjects", "종속국", [
        ("subjects_autonomy_gain", "Subjects' Autonomy Gain", "종속국들의 자치도 획득", *D),
        ("autonomy_gain", "Own Autonomy Gain", "매일 자치권 진행도 획득", *D),
        ("autonomy_gain_global_factor", "All Autonomy Gain", "총 자치도 획득", *P),
        ("autonomy_manpower_share", "Subject Manpower Requirement", "종속국 인력 요건", "-", -1, 1),
        ("cic_to_overlord_factor", "Civilian Industry to Overlord", "종주국에 제공되는 민간산업", "-", -1, 1),
        ("mic_to_overlord_factor", "Military Industry to Overlord", "종주국에 제공되는 군수산업", "-", -1, 1),
        ("extra_trade_to_overlord_factor", "Extra Trade to Overlord", "종주국 추가 무역", "-", -1, 1),
        ("master_ideology_drift", "Master Ideology Drift", "종주국 이념 변화", *D),
        ("annex_subject_cost_factor", "Annex Subject Cost", "종속국 병합 비용", *M),
        ("puppet_cost_factor", "Puppet Cost", "괴뢰화 비용", *M),
    ]),
    # resistance and compliance run from 0 to 100
    ("occupation", "generic_scorched_earth", "Occupation", "점령지", [
        ("resistance_target", "Resistance Target", "저항도 목표", "-", -1, 1),
        ("resistance_growth", "Resistance Growth Speed", "저항도 증가 속도", *M),
        ("resistance_decay", "Resistance Decay Speed", "저항도 감소 속도", *P),
        ("resistance_activity", "Resistance Activity", "저항 활동", *M),
        ("resistance_damage_to_garrison", "Damage to Garrisons", "주둔군에 대한 피해", *M),
        ("required_garrison_factor", "Required Garrisons", "주둔군 수요", *M),
        ("compliance_gain", "Daily Compliance Gain", "매일 순응도 획득", "d", -100, 100),
        ("compliance_growth", "Compliance Growth Speed", "순응도 증가 속도", *P),
    ]),
    ("intel", "generic_intelligence_operation", "Intelligence", "정보", [
        # shortcut: the game sets no slot cap; 500 is far past what the agency screen can show
        ("operative_slot", "Operative Slots", "공작원 슬롯", "n", 0, 500),
        ("intel_network_gain", "Intel Network Gain (base)", "정보망 강도 증가 (기본)", *D),
        ("intel_network_gain_factor", "Intel Network Gain (%)", "정보망 강도 증가 (%)", *P),
        ("operation_cost", "Operation Cost", "작전 비용", *M),
        ("operation_outcome", "Operation Effectiveness", "작전 효율", *P),
        ("intelligence_agency_defense", "Counter Intelligence", "방첩 활동", *D),
        ("decryption", "Decryption (base)", "해독 (기본)", *N),
        ("decryption_factor", "Decryption (%)", "해독 (%)", *P),
        ("encryption", "Encryption (base)", "암호화 (기본)", *N),
        ("encryption_factor", "Encryption (%)", "암호화 (%)", *P),
        ("civilian_intel_factor", "Civilian Intelligence", "민간 정보", *P),
        ("army_intel_factor", "Army Intelligence", "육군 정보", *P),
        ("navy_intel_factor", "Navy Intelligence", "해군 정보", *P),
        ("airforce_intel_factor", "Air Intelligence", "공군 정보", *P),
    ]),
    # no modifiers: only the rows of ACTIONS["grant"]
    ("grant", "generic_political_rally", "Instant Grants", "즉시 지급", []),
]

# Special project breakthroughs have no country modifier, only an effect. (specialization, English, Korean)
BREAKTHROUGHS = [
    ("land", "Land Warfare", "육상전"),
    ("naval", "Naval Engineering", "조선공학"),
    ("air", "Aero. & Avionics", "공기역학 및 항공전자"),
    ("nuclear", "Nuclear Research", "핵 연구"),
]
# shortcut: points can only be read by asking "at least N?", so the display stops counting here.
BREAKTHROUGH_SHOWN_MAX = 10

# Rows that give or take something at once instead of changing a modifier. They sit under the modifier rows
# of their window, show the current amount, and Reset leaves them alone.
# window -> (id, English, Korean, text of the current amount, effect with $ for the amount,
#            amounts for click, shift+click and ctrl+click)
ACTIONS = {
    "research": [
        (f"bt_{spec}", f"Breakthrough: {en}", f"돌파구: {ko}", f"[GetChuiitBreakthrough_{spec}]",
         f"add_breakthrough_points = {{ specialization = specialization_{spec} value = $ }}", (1,))
        for spec, en, ko in BREAKTHROUGHS
    ],
    "grant": [
        ("pp", "Political Power (10 per click)", "정치력 (클릭당 10)", "[?political_power|0]", "add_political_power = $", (10, 100, 1)),
        ("cp", "Command Power (10 per click)", "지휘력 (클릭당 10)", "[?command_power|0]", "add_command_power = $", (10, 100, 1)),
        # the game's manpower and fuel variables are in thousands (the plain ones overflow)
        ("manpower", "Manpower (10K per click)", "인력 (클릭당 1만)", "[?manpower_k|0]K", "add_manpower = $", (10000, 100000, 1000)),
        ("stability", "Stability (5% per click)", "안정도 (클릭당 5%)", "[?stability|%1]", "add_stability = $", (0.05, 0.5, 0.01)),
        ("war_support", "War Support (5% per click)", "전쟁 지지도 (클릭당 5%)", "[?has_war_support|%1]", "add_war_support = $", (0.05, 0.5, 0.01)),
        ("army_xp", "Army Experience (10 per click)", "육군 경험치 (클릭당 10)", "[?army_experience|0]", "army_experience = $", (10, 100, 1)),
        ("navy_xp", "Navy Experience (10 per click)", "해군 경험치 (클릭당 10)", "[?navy_experience|0]", "navy_experience = $", (10, 100, 1)),
        ("air_xp", "Air Experience (10 per click)", "공군 경험치 (클릭당 10)", "[?air_experience|0]", "air_experience = $", (10, 100, 1)),
        ("fuel", "Fuel (1K per click)", "연료 (클릭당 1천)", "[?fuel_k|1]K", "add_fuel = $", (1000, 10000, 100)),
    ],
}

# key -> (English, Korean)
TEXT = {
    "chuiit_tuner_category": (NAME, NAME),
    "chuiit_tuner_category_desc": ("Pick a field to open its tuning window.", "분야를 고르면 해당 조절 창이 열립니다."),
    "chuiit_open_tt": ("Opens this tuning window.", "이 분야의 조절 창을 엽니다."),
    "chuiit_prev_tt": ("Previous field", "이전 분야"),
    "chuiit_next_tt": ("Next field", "다음 분야"),
    "chuiit_reset_text": ("Reset", "초기화"),
    "chuiit_reset_tt": (
        "Click: reset this window.\\nShift+Click: reset every window.",
        "클릭: 이 분야만 초기화\\nShift+클릭: 모든 분야 초기화",
    ),
    "chuiit_hint": ("+/-  Shift: x10 | Ctrl: fine step", "+/-  Shift: 10배 | Ctrl: 미세 조절"),
    "chuiit_edit_tt": (
        "Click, then type a number on the keyboard.\\nRight-click: back to 0.",
        "클릭한 뒤 키보드로 숫자를 입력하세요.\\n우클릭: 0으로 되돌리기",
    ),
    "chuiit_col_added": ("Added", "추가"),
    "chuiit_col_total": ("Total", "총합"),
    "chuiit_in_idle": (
        "Click a value box, then type a number.\\nPercent values are typed as %.",
        "값 상자를 클릭한 뒤 숫자를 입력하세요.\\n퍼센트 항목은 % 숫자로 입력합니다.",
    ),
    "chuiit_in_edit": (
        "[GetChuiitSelName]: §Y[GetChuiitTyped]§!\\nAllowed: [?chuiit_lo|0] to [?chuiit_hi|0]",
        "[GetChuiitSelName]: §Y[GetChuiitTyped]§!\\n허용 범위: [?chuiit_lo|0] ~ [?chuiit_hi|0]",
    ),
    "chuiit_typed_0": ("[?chuiit_in|0]",) * 2,
    "chuiit_typed_point": ("[?chuiit_in|0].",) * 2,
    "chuiit_typed_1": ("[?chuiit_in|1]",) * 2,
    "chuiit_typed_2": ("[?chuiit_in|2]",) * 2,
    "chuiit_key_sign": ("+/-", "+/-"),
    "chuiit_key_back": ("Erase", "지우기"),
    "chuiit_key_ok": ("Apply", "적용"),
    "chuiit_key_cancel": ("Cancel", "취소"),
}

# (button suffix, keyboard shortcuts, button text, effect). Key names are the engine's own; verify.py checks them.
# A button takes one shortcut, so every extra key is one more copy of the button in the same spot.
# The engine's key table has no names for the numpad digits or its point (only KP_RETURN, KP_PLUS, KP_MINUS), so those cannot be bound.
DIGITS = [(str(d), (str(d),), str(d), f"set_variable = {{ chuiit_d = {d} }} chuiit_type_digit = yes") for d in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0)]
WIDE_KEYS = [
    ("sign", ("-", "KP_MINUS"), "chuiit_key_sign", "chuiit_type_sign = yes"),
    ("point", (".",), ".", "chuiit_type_point = yes"),
    ("back", ("BACKSPACE",), "chuiit_key_back", "chuiit_type_back = yes"),
    ("ok", ("RETURN", "KP_RETURN"), "chuiit_key_ok", "chuiit_apply_typed = yes"),
    ("cancel", ("ESCAPE",), "chuiit_key_cancel", "chuiit_stop_edit = yes"),
]

# kind -> how the value is printed, and the step for click, shift+click, ctrl+click
# The last character is the number of decimals: shown, and accepted when typing.
FORMAT = {"+": "+%0", "-": "-%0", "f": "+%1", "n": "+0", "d": "+2"}  # "+" colours positive green, "-" negative green
STEPS = {"+": (0.05, 0.5, 0.01), "-": (0.05, 0.5, 0.01), "f": (0.005, 0.05, 0.001), "d": (0.1, 1, 0.01), "n": (1, 10, 1)}
CLICKS = ("click", "shift_click", "control_click")

# Layout, in pixels. Sprites are the game's own; BODY has a Korean version, checked by verify.py.
ROW_H, MARGIN, TOP = 32, 20, 68
# the list of fields down the left side: one thin button each
NAV, NAV_W, NAV_H = "GFX_button_211x20", 211, 22
LEFT = MARGIN + NAV_W + 16  # where the rows start
WIDTH = LEFT + 570 + MARGIN
BODY, SMALL, TITLE = "hoi_20bs", "hoi_18mbs", "hoi_24header"
BOX, MINUS, PLUS = "GFX_generic_box_125", "GFX_naval_decrease_amount", "GFX_naval_increase_amount"
SQUARE_KEY, WIDE_KEY, SMALL_KEY = "GFX_generic_square_button", "GFX_button_94x31", "GFX_empty_small_button"

# Shared effects. The buttons pass their number in chuiit_d.
# chuiit_in is what the player sees: the typed digits (chuiit_mag, a whole number) with the sign (chuiit_sgn)
# applied, divided by chuiit_div (1, 10 or 100: one zero per digit typed after the point).
# chuiit_grow is 1 before the point is typed and 10 after it; chuiit_dmax is the largest chuiit_div the value takes.
SHARED_EFFECTS = """\
chuiit_show_window = {
	set_country_flag = chuiit_open
	chuiit_stop_edit = yes
	if = {
		limit = { NOT = { has_dynamic_modifier = { modifier = chuiit_tuner } } }
		add_dynamic_modifier = { modifier = chuiit_tuner }
	}
}
chuiit_start_edit = { set_variable = { chuiit_mag = 0 } set_variable = { chuiit_sgn = 1 } set_variable = { chuiit_div = 1 } set_variable = { chuiit_grow = 1 } set_variable = { chuiit_in = 0 } set_country_flag = chuiit_editing }
chuiit_stop_edit = { clr_country_flag = chuiit_editing set_variable = { chuiit_sel = -1 } }
chuiit_sync_input = { set_variable = { chuiit_in = chuiit_mag } multiply_variable = { chuiit_in = chuiit_sgn } divide_variable = { chuiit_in = chuiit_div } }
chuiit_type_digit = {
	set_temp_variable = { chuiit_next = chuiit_div }
	multiply_temp_variable = { chuiit_next = chuiit_grow }
	if = {
		limit = { check_variable = { chuiit_mag < 100000 } NOT = { check_variable = { chuiit_next > chuiit_dmax } } }
		multiply_variable = { chuiit_mag = 10 }
		add_to_variable = { chuiit_mag = chuiit_d }
		set_variable = { chuiit_div = chuiit_next }
		chuiit_sync_input = yes
	}
}
chuiit_type_sign = { multiply_variable = { chuiit_sgn = -1 } chuiit_sync_input = yes }
chuiit_type_point = { if = { limit = { check_variable = { chuiit_dmax > 1 } } set_variable = { chuiit_grow = 10 } } }
chuiit_type_back = {
	if = {
		# a point with nothing after it: only the point goes
		limit = { check_variable = { chuiit_grow = 10 } check_variable = { chuiit_div = 1 } }
		set_variable = { chuiit_grow = 1 }
	}
	else = {
		set_temp_variable = { chuiit_last = chuiit_mag }
		modulo_temp_variable = { var = chuiit_last value = 10 }
		subtract_from_variable = { chuiit_mag = chuiit_last }
		divide_variable = { chuiit_mag = 10 }
		if = { limit = { check_variable = { chuiit_div > 1 } } divide_variable = { chuiit_div = 10 } }
		chuiit_sync_input = yes
	}
}
"""

# The number being typed, with as many decimals as were typed ("2", "2.", "2.5", "2.50").
TYPED_TEXT = """\
defined_text = {
	name = GetChuiitTyped
	text = { trigger = { check_variable = { chuiit_div = 100 } } localization_key = chuiit_typed_2 }
	text = { trigger = { check_variable = { chuiit_div = 10 } } localization_key = chuiit_typed_1 }
	text = { trigger = { check_variable = { chuiit_grow = 10 } } localization_key = chuiit_typed_point }
	text = { localization_key = chuiit_typed_0 }
}

"""


def text(name, x, y, font, key, width, height, align="left", extra=""):
    return (f'\t\tinstantTextBoxType = {{ name = "{name}" position = {{ x = {x} y = {y} }} font = "{font}" '
            f'text = "{key}" format = {align} maxWidth = {width} maxHeight = {height}{extra} }}')


def button(name, x, y, sprite, extra=""):
    return (f'\t\tbuttonType = {{ name = "{name}" position = {{ x = {x} y = {y} }} '
            f'quadTextureSprite = "{sprite}"{extra} clicksound = click_default }}')


def build():
    loc = dict(TEXT)
    windows, sguis, decisions, dyn = [], [], [], []
    row_effects, apply_typed, resets, sel_names = [], [], [], []
    x, i = LEFT, 0  # i numbers the values across all windows
    for tab, (cat, icon, cat_en, cat_ko, rows) in enumerate(CATEGORIES):
        loc[f"chuiit_cat_{cat}"] = loc[f"chuiit_open_{cat}"] = (cat_en, cat_ko)
        key_text = f' buttonFont = "{BODY}" buttonText = '
        gui = [
            # kept clear of the buttons left and right of it
            text("chuiit_title", 90, 16, TITLE, f"chuiit_cat_{cat}", WIDTH - 180, 30, "center"),
            button("chuiit_prev", 14, 12, SMALL_KEY, key_text + '"<" pdx_tooltip = "chuiit_prev_tt"'),
            button("chuiit_next", 48, 12, SMALL_KEY, key_text + '">" pdx_tooltip = "chuiit_next_tt"'),
            button("chuiit_close", WIDTH - 46, 12, "GFX_closebutton"),
        ]
        clicks = [
            "chuiit_close_click = { clr_country_flag = chuiit_open chuiit_stop_edit = yes }",
            f"chuiit_prev_click = {{ set_variable = {{ chuiit_tab = {(tab - 1) % len(CATEGORIES)} }} chuiit_stop_edit = yes }}",
            f"chuiit_next_click = {{ set_variable = {{ chuiit_tab = {(tab + 1) % len(CATEGORIES)} }} chuiit_stop_edit = yes }}",
        ]
        # every field, down the left side; the open one is greyed out
        triggers = [f"chuiit_nav_{tab}_click_enabled = {{ always = no }}"]
        for n, other in enumerate(CATEGORIES):
            gui.append(button(f"chuiit_nav_{n}", MARGIN, TOP + n * NAV_H, NAV, f' buttonFont = "{SMALL}" buttonText = "chuiit_cat_{other[0]}"'))
            clicks.append(f"chuiit_nav_{n}_click = {{ set_variable = {{ chuiit_tab = {n} }} chuiit_stop_edit = yes }}")
        if rows:
            gui += [
                text("chuiit_col_added", x + 294, TOP - 20, SMALL, "chuiit_col_added", 116, 20, "right"),
                text("chuiit_col_total", x + 486, TOP - 20, SMALL, "chuiit_col_total", 84, 20, "right"),
            ]
        reset = []
        y = TOP
        for mod, en, ko, kind, lo, hi in rows:
            loc[f"chuiit_name_{mod}"] = (en, ko)
            loc[f"chuiit_val_{mod}"] = (f"[?chuiit_{mod}|{FORMAT[kind]}]",) * 2
            # what the country has from every source; percent gets a decimal because other sources use fractions
            loc[f"chuiit_tot_{mod}"] = (f"[?modifier@{mod}|{FORMAT[kind].replace('%0', '%1')}]",) * 2
            gui += [
                text(f"chuiit_name_{i}", x, y + 4, BODY, f"chuiit_name_{mod}", 290, 24),
                # the value box is a button; the number is drawn over it and lets clicks through
                button(f"chuiit_edit_{i}", x + 294, y + 3, BOX, ' pdx_tooltip = "chuiit_edit_tt"'),
                text(f"chuiit_val_{i}", x + 294, y + 4, BODY, f"chuiit_val_{mod}", 116, 24, "right", " alwaystransparent = yes"),
                button(f"chuiit_dec_{i}", x + 424, y + 2, MINUS, " scale = 0.85"),
                button(f"chuiit_inc_{i}", x + 454, y + 2, PLUS, " scale = 0.85"),
                text(f"chuiit_tot_{i}", x + 486, y + 4, BODY, f"chuiit_tot_{mod}", 84, 24, "right"),
            ]
            for name, sign in (("dec", -1), ("inc", 1)):
                for click, step in zip(CLICKS, STEPS[kind]):
                    clicks.append(f"chuiit_{name}_{i}_{click} = {{ set_variable = {{ chuiit_d = {sign * step:g} }} chuiit_add_{i} = yes }}")
            # typed numbers are in the unit shown on screen: percent for percent rows
            unit = 100 if "%" in FORMAT[kind] else 1
            clicks += [
                f"chuiit_edit_{i}_click = {{ set_variable = {{ chuiit_sel = {i} }} set_variable = {{ chuiit_lo = {lo * unit:g} }} "
                f"set_variable = {{ chuiit_hi = {hi * unit:g} }} set_variable = {{ chuiit_dmax = {10 ** int(FORMAT[kind][-1])} }} chuiit_start_edit = yes }}",
                f"chuiit_edit_{i}_right_click = {{ set_variable = {{ chuiit_{mod} = 0 }} force_update_dynamic_modifier = yes }}",
            ]
            row_effects.append(
                f"chuiit_add_{i} = {{ add_to_variable = {{ chuiit_{mod} = chuiit_d }} "
                f"clamp_variable = {{ var = chuiit_{mod} min = {lo:g} max = {hi:g} }} force_update_dynamic_modifier = yes }}"
            )
            to_unit = " divide_variable = { chuiit_d = 100 }" if unit == 100 else ""
            apply_typed.append(
                f"\tif = {{ limit = {{ check_variable = {{ chuiit_sel = {i} }} }} "
                f"set_variable = {{ chuiit_d = chuiit_in }}{to_unit} set_variable = {{ chuiit_{mod} = 0 }} chuiit_add_{i} = yes }}"
            )
            reset.append(f"set_variable = {{ chuiit_{mod} = 0 }}")
            sel_names.append(f"\ttext = {{ trigger = {{ check_variable = {{ chuiit_sel = {i} }} }} localization_key = chuiit_name_{mod} }}")
            dyn.append(f"\t{mod} = chuiit_{mod}")
            i += 1
            y += ROW_H
        for act, en, ko, shown, effect, amounts in ACTIONS.get(cat, []):
            loc[f"chuiit_act_{act}"] = (en, ko)
            loc[f"chuiit_act_val_{act}"] = (shown,) * 2
            gui += [
                text(f"chuiit_act_name_{act}", x, y + 4, BODY, f"chuiit_act_{act}", 290, 24),
                f'\t\ticonType = {{ name = "chuiit_act_box_{act}" position = {{ x = {x + 294} y = {y + 3} }} spriteType = "{BOX}" }}',
                text(f"chuiit_act_val_{act}", x + 294, y + 4, BODY, f"chuiit_act_val_{act}", 116, 24, "right"),
                button(f"chuiit_act_dec_{act}", x + 424, y + 2, MINUS, " scale = 0.85"),
                button(f"chuiit_act_inc_{act}", x + 454, y + 2, PLUS, " scale = 0.85"),
            ]
            for name, sign in (("dec", -1), ("inc", 1)):
                for click, amount in zip(CLICKS, amounts):
                    clicks.append(f"chuiit_act_{name}_{act}_{click} = {{ {effect.replace('$', f'{sign * amount:g}')} }}")
            y += ROW_H
        resets.append(f"chuiit_reset_{cat} = {{ {' '.join(reset)} }}")

        y += 12
        if rows:
            # under the rows: input text, digit keys, wide keys, then hint and reset on one line
            digit_y, wide_y = y + 58, y + 110
            gui += [
                text("chuiit_in_idle", x, y, BODY, "chuiit_in_idle", WIDTH - x - MARGIN, 52),
                text("chuiit_in_edit", x, y, BODY, "chuiit_in_edit", WIDTH - x - MARGIN, 52),
            ]
            # this window's keys only work while it is the open one and a value is being typed,
            # so the number keys keep their normal game use the rest of the time
            typing = f"has_country_flag = chuiit_editing check_variable = {{ chuiit_tab = {tab} }}"
            triggers += ["chuiit_in_edit_visible = { has_country_flag = chuiit_editing }", "chuiit_in_idle_visible = { NOT = { has_country_flag = chuiit_editing } }"]
            for keys, key_y, sprite, font, step in ((DIGITS, digit_y, SQUARE_KEY, BODY, 48), (WIDE_KEYS, wide_y, WIDE_KEY, SMALL, 98)):
                for n, (suffix, shortcuts, label, effect) in enumerate(keys):
                    for copy, shortcut in enumerate(shortcuts):
                        name = f"chuiit_key_{suffix}" + (f"_{copy}" if copy else "")
                        gui.append(button(name, x + n * step, key_y, sprite,
                                          f' buttonFont = "{font}" buttonText = "{label}" shortcut = "{shortcut}"'))
                        # the point is greyed out on values without decimals
                        enabled = typing + (" check_variable = { chuiit_dmax > 1 }" if suffix == "point" else "")
                        triggers += [f"{name}_visible = {{ {typing} }}", f"{name}_click_enabled = {{ {enabled} }}"]
                        clicks.append(f"{name}_click = {{ {effect} }}")
            y = wide_y + 40
            gui.append(button("chuiit_reset", WIDTH - MARGIN - 148, y, "GFX_button_148x34",
                              f' buttonFont = "{SMALL}" buttonText = "chuiit_reset_text" pdx_tooltip = "chuiit_reset_tt"'))
            clicks += [
                f"chuiit_reset_click = {{ chuiit_reset_{cat} = yes force_update_dynamic_modifier = yes }}",
                "chuiit_reset_shift_click = { chuiit_reset_all = yes force_update_dynamic_modifier = yes }",
            ]
        gui.append(text("chuiit_hint", x, y + 6, SMALL, "chuiit_hint", 320, 22))
        height = max(y + 52, TOP + len(CATEGORIES) * NAV_H + MARGIN)

        windows.append(f"""	containerWindowType = {{
		name = "chuiit_win_{cat}"
		orientation = center
		origo = center
		position = {{ x = 0 y = 0 }}
		size = {{ width = {WIDTH} height = {height} }}
		moveable = yes
		background = {{ name = "Background" quadTextureSprite = "GFX_tiled_window_2b_border" }}

{chr(10).join(gui)}
	}}""")
        sguis.append(f"""	chuiit_gui_{cat} = {{
		context_type = player_context
		window_name = "chuiit_win_{cat}"
		visible = {{ has_country_flag = chuiit_open check_variable = {{ chuiit_tab = {tab} }} }}
		effects = {{
{chr(10).join(chr(9) * 3 + c for c in clicks)}
		}}
		triggers = {{
{chr(10).join(chr(9) * 3 + t for t in triggers)}
		}}
		ai_enabled = {{ always = no }}
	}}""")
        decisions.append(f"""	chuiit_open_{cat} = {{
		icon = {icon}
		cost = 0
		fire_only_once = no
		complete_effect = {{
			custom_effect_tooltip = chuiit_open_tt
			hidden_effect = {{ set_variable = {{ chuiit_tab = {tab} }} chuiit_show_window = yes }}
		}}
		ai_will_do = {{ factor = 0 }}
	}}""")

    # current breakthrough points, read by asking "at least N?" from the top down
    points = []
    for n in range(BREAKTHROUGH_SHOWN_MAX + 1):
        loc[f"chuiit_num_{n}"] = (f"{n}+" if n == BREAKTHROUGH_SHOWN_MAX else str(n),) * 2
    for spec, _, _ in BREAKTHROUGHS:
        tiers = "\n".join(
            f"\ttext = {{ trigger = {{ has_breakthrough_points = {{ specialization = specialization_{spec} value = {n} }} }} "
            f"localization_key = chuiit_num_{n} }}" for n in range(BREAKTHROUGH_SHOWN_MAX, 0, -1)
        )
        points.append(f"defined_text = {{\n\tname = GetChuiitBreakthrough_{spec}\n{tiers}\n\ttext = {{ localization_key = chuiit_num_0 }}\n}}\n")

    descriptor = f'version="1.6.0"\ntags={{\n\t"Utilities"\n}}\nname="{NAME}"\nsupported_version="1.20.*"\n'
    files = {
        "descriptor.mod": descriptor,
        "interface/chuiit_value_tuner.gui": "guiTypes = {\n\n" + "\n\n".join(windows) + "\n}\n",
        "common/scripted_guis/chuiit_scripted_guis.txt": "scripted_gui = {\n\n" + "\n\n".join(sguis) + "\n}\n",
        "common/scripted_effects/chuiit_scripted_effects.txt": (
            SHARED_EFFECTS
            + "\n# one per value: add chuiit_d, keep the value inside its limits, apply at once\n" + "\n".join(row_effects)
            + "\n\n# the Apply key: put the typed number into the selected value\nchuiit_apply_typed = {\n"
            + "\n".join(apply_typed) + "\n\tchuiit_stop_edit = yes\n}\n\n"
            + "\n".join(resets) + "\n"
            + "chuiit_reset_all = { " + " ".join(f"chuiit_reset_{c[0]} = yes" for c in CATEGORIES) + " }\n"
        ),
        "common/dynamic_modifiers/chuiit_dynamic_modifiers.txt": (
            "# Every value is read from a country variable that the windows change.\nchuiit_tuner = {\n"
            "\t# players only: a country that passes to the AI stops getting the values\n\tenable = { is_ai = no }\n"
            + "\n".join(dyn) + "\n}\n"
        ),
        "common/scripted_localisation/chuiit_scripted_localisation.txt": (
            "# Name of the value being typed into.\ndefined_text = {\n\tname = GetChuiitSelName\n" + "\n".join(sel_names) + "\n}\n\n"
            + TYPED_TEXT
            + "\n".join(points)
        ),
        "common/decisions/chuiit_decisions.txt": (
            "# Each decision opens one tuning window. Players only.\nchuiit_tuner_category = {\n\n" + "\n\n".join(decisions) + "\n}\n"
        ),
        "common/decisions/categories/chuiit_decision_categories.txt": (
            "chuiit_tuner_category = {\n\ticon = generic_industry\n\tvisible = { is_ai = no }\n}\n"
        ),
    }
    for lang, idx in (("english", 0), ("korean", 1)):
        files[f"localisation/{lang}/chuiit_l_{lang}.yml"] = f"l_{lang}:\n" + "".join(
            f' {key}:0 "{pair[idx]}"\n' for key, pair in loc.items()
        )

    check(files, loc)

    # the folder is only ever this script's output; a file left from an older run would load next to the new ones
    shutil.rmtree(OUT, ignore_errors=True)
    for rel, content in files.items():
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        # HoI4 only reads localisation saved as UTF-8 with BOM
        path.write_text(content, encoding="utf-8-sig" if rel.endswith(".yml") else "utf-8", newline="\n")
    # Launcher entry. The path is relative to Documents/Paradox Interactive/Hearts of Iron IV,
    # so this file and the mod folder both go into its mod folder, on any PC.
    (HERE / f"{NAME}.mod").write_text(descriptor + f'path="mod/{NAME}"\n', encoding="utf-8", newline="\n")
    print(f"wrote {len(files)} files: {i} values in {len(CATEGORIES)} windows")


def check(files, loc):
    """Internal consistency only; verify.py checks the result against the game."""
    gui = files["interface/chuiit_value_tuner.gui"]
    sgui = files["common/scripted_guis/chuiit_scripted_guis.txt"]
    effects = files["common/scripted_effects/chuiit_scripted_effects.txt"]
    sloc = files["common/scripted_localisation/chuiit_scripted_localisation.txt"]
    decisions = files["common/decisions/chuiit_decisions.txt"]
    for rel, content in files.items():
        assert content.count("{") == content.count("}"), f"unbalanced braces in {rel}"
    mods = [row[0] for cat in CATEGORIES for row in cat[4]]
    assert len(mods) == len(set(mods)), f"modifier listed twice: {sorted(m for m in set(mods) if mods.count(m) > 1)}"
    for cat in CATEGORIES:
        for mod, _, _, kind, lo, hi in cat[4]:
            assert kind in STEPS and lo <= 0 <= hi, f"bad kind or range for {mod}"
    assert set(ACTIONS) <= {cat[0] for cat in CATEGORIES}, "action rows have no window"
    used = re.findall(r'(?:text|buttonText|pdx_tooltip) = "(\w+)"', gui)
    used += re.findall(r"localization_key = (\w+)", sloc) + re.findall(r"custom_effect_tooltip = (\w+)", decisions)
    used += re.findall(r"^\t(\w+) = \{$", decisions, re.M)
    for key in used:
        assert key in loc or key.isdigit(), f"missing localisation: {key}"
    assert all('"' not in t for pair in loc.values() for t in pair), "quote inside a localisation string"
    elements = set(re.findall(r'Type = \{ name = "(\w+)"', gui))
    buttons = set(re.findall(r'buttonType = \{ name = "(\w+)"', gui))
    clicks = set(re.findall(r"^\t\t\t(\w+?)_(?:shift_|control_|right_)?click = ", sgui, re.M))
    assert buttons == clicks, f"buttons and effects differ: {buttons ^ clicks}"
    for target in re.findall(r"^\t\t\t(\w+?)_(?:visible|click_enabled) = ", sgui, re.M):
        assert target in elements, f"trigger for unknown element: {target}"
    for window in re.findall(r'window_name = "(\w+)"', sgui):
        assert f'name = "{window}"' in gui, f"missing window: {window}"
    defined = set(re.findall(r"^(chuiit_\w+) = \{", effects, re.M))
    for call in set(re.findall(r"(chuiit_\w+) = yes", sgui + effects + decisions)):
        assert call in defined, f"scripted effect is called but not defined: {call}"


if __name__ == "__main__":
    build()
