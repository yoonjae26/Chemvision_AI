"""Virtual lab: what happens when two substances are mixed (school-level aqueous chemistry).

Deterministic rules, no LLM:
  * ion exchange in solution: a reaction happens only if a precipitate, a gas or water forms
    (solubility rules + gas-forming ion pairs + neutralisation);
  * metal + acid (activity series, H2 evolution; dilute HNO3 gives NO);
  * metal + salt solution (displacement, activity series);
  * insoluble carbonate / basic oxide + acid.
Every molecular equation is balanced by the ChemVision equation engine.  Combinations whose real
chemistry is outside these rules (hydrolysis, redox with Fe3+/I-, amphoteric metals ...) are reported
as "unsupported" instead of guessed.
"""
from math import gcd

from app.services.chemistry import equation
from app.services.chemistry.errors import ChemistryError

# ---------------------------------------------------------------- ions
# id: (formula, charge, polyatomic)
IONS = {
    "H": ("H", 1, False), "Na": ("Na", 1, False), "K": ("K", 1, False), "NH4": ("NH4", 1, True),
    "Ag": ("Ag", 1, False), "Ba": ("Ba", 2, False), "Ca": ("Ca", 2, False), "Mg": ("Mg", 2, False),
    "Cu": ("Cu", 2, False), "Fe2": ("Fe", 2, False), "Fe3": ("Fe", 3, False), "Zn": ("Zn", 2, False),
    "Al": ("Al", 3, False), "Pb": ("Pb", 2, False),
    "OH": ("OH", -1, True), "Cl": ("Cl", -1, False), "Br": ("Br", -1, False), "I": ("I", -1, False),
    "NO3": ("NO3", -1, True), "CH3COO": ("CH3COO", -1, True), "HCO3": ("HCO3", -1, True),
    "SO4": ("SO4", -2, True), "CO3": ("CO3", -2, True), "S": ("S", -2, False), "CrO4": ("CrO4", -2, True),
    "PO4": ("PO4", -3, True), "O": ("O", -2, False),
}
SOLUTION_COLOR = {"Cu": "#3b82f6", "Fe3": "#d97706", "Fe2": "#a3c99a", "CrO4": "#facc15"}
ALKALI = {"Na", "K", "NH4"}

# ---------------------------------------------------------------- substances
def _s(kind, ions, names, state="aq", hazard=None):
    return {"kind": kind, "ions": ions, "names": dict(zip(("en", "ko", "vi"), names)), "state": state, "hazard": hazard}


SUBSTANCES = {
    # acids
    "HCl": _s("acid", ("H", "Cl"), ("hydrochloric acid", "염산", "axit clohiđric"), hazard="corrosive"),
    "H2SO4": _s("acid", ("H", "SO4"), ("sulfuric acid (dilute)", "묽은 황산", "axit sunfuric loãng"), hazard="corrosive"),
    "HNO3": _s("acid", ("H", "NO3"), ("nitric acid (dilute)", "묽은 질산", "axit nitric loãng"), hazard="corrosive"),
    "CH3COOH": _s("acid", ("H", "CH3COO"), ("acetic acid", "아세트산", "axit axetic")),
    # bases
    "NaOH": _s("base", ("Na", "OH"), ("sodium hydroxide", "수산화 나트륨", "natri hiđroxit"), hazard="corrosive"),
    "KOH": _s("base", ("K", "OH"), ("potassium hydroxide", "수산화 칼륨", "kali hiđroxit"), hazard="corrosive"),
    "Ca(OH)2": _s("base", ("Ca", "OH"), ("limewater (calcium hydroxide)", "석회수 (수산화 칼슘)", "nước vôi trong (canxi hiđroxit)")),
    "Ba(OH)2": _s("base", ("Ba", "OH"), ("barium hydroxide", "수산화 바륨", "bari hiđroxit"), hazard="toxic"),
    # salts
    "NaCl": _s("salt", ("Na", "Cl"), ("sodium chloride", "염화 나트륨", "natri clorua")),
    "KCl": _s("salt", ("K", "Cl"), ("potassium chloride", "염화 칼륨", "kali clorua")),
    "KBr": _s("salt", ("K", "Br"), ("potassium bromide", "브로민화 칼륨", "kali bromua")),
    "KI": _s("salt", ("K", "I"), ("potassium iodide", "아이오딘화 칼륨", "kali iotua")),
    "AgNO3": _s("salt", ("Ag", "NO3"), ("silver nitrate", "질산 은", "bạc nitrat"), hazard="irritant"),
    "BaCl2": _s("salt", ("Ba", "Cl"), ("barium chloride", "염화 바륨", "bari clorua"), hazard="toxic"),
    "Ba(NO3)2": _s("salt", ("Ba", "NO3"), ("barium nitrate", "질산 바륨", "bari nitrat"), hazard="toxic"),
    "CaCl2": _s("salt", ("Ca", "Cl"), ("calcium chloride", "염화 칼슘", "canxi clorua")),
    "Na2SO4": _s("salt", ("Na", "SO4"), ("sodium sulfate", "황산 나트륨", "natri sunfat")),
    "CuSO4": _s("salt", ("Cu", "SO4"), ("copper(II) sulfate", "황산 구리(II)", "đồng(II) sunfat"), hazard="irritant"),
    "CuCl2": _s("salt", ("Cu", "Cl"), ("copper(II) chloride", "염화 구리(II)", "đồng(II) clorua"), hazard="irritant"),
    "FeCl3": _s("salt", ("Fe3", "Cl"), ("iron(III) chloride", "염화 철(III)", "sắt(III) clorua"), hazard="irritant"),
    "FeSO4": _s("salt", ("Fe2", "SO4"), ("iron(II) sulfate", "황산 철(II)", "sắt(II) sunfat")),
    "MgSO4": _s("salt", ("Mg", "SO4"), ("magnesium sulfate", "황산 마그네슘", "magie sunfat")),
    "ZnSO4": _s("salt", ("Zn", "SO4"), ("zinc sulfate", "황산 아연", "kẽm sunfat")),
    "AlCl3": _s("salt", ("Al", "Cl"), ("aluminium chloride", "염화 알루미늄", "nhôm clorua")),
    "Pb(NO3)2": _s("salt", ("Pb", "NO3"), ("lead(II) nitrate", "질산 납(II)", "chì(II) nitrat"), hazard="toxic"),
    "Na2CO3": _s("salt", ("Na", "CO3"), ("sodium carbonate", "탄산 나트륨", "natri cacbonat")),
    "NaHCO3": _s("salt", ("Na", "HCO3"), ("sodium hydrogen carbonate (baking soda)", "탄산수소 나트륨 (베이킹 소다)", "natri hiđrocacbonat (baking soda)")),
    "Na2S": _s("salt", ("Na", "S"), ("sodium sulfide", "황화 나트륨", "natri sunfua"), hazard="toxic"),
    "NH4Cl": _s("salt", ("NH4", "Cl"), ("ammonium chloride", "염화 암모늄", "amoni clorua")),
    "Na3PO4": _s("salt", ("Na", "PO4"), ("sodium phosphate", "인산 나트륨", "natri photphat")),
    "K2CrO4": _s("salt", ("K", "CrO4"), ("potassium chromate", "크로뮴산 칼륨", "kali cromat"), hazard="toxic"),
    # insoluble solids
    "CaCO3": _s("solid", ("Ca", "CO3"), ("calcium carbonate (marble chips)", "탄산 칼슘 (대리석)", "canxi cacbonat (đá vôi)"), state="s"),
    "CuO": _s("solid", ("Cu", "O"), ("copper(II) oxide", "산화 구리(II)", "đồng(II) oxit"), state="s"),
    # metals
    "Mg": _s("metal", ("Mg",), ("magnesium ribbon", "마그네슘 리본", "dây magie"), state="s"),
    "Al": _s("metal", ("Al",), ("aluminium", "알루미늄", "nhôm"), state="s"),
    "Zn": _s("metal", ("Zn",), ("zinc granules", "아연 조각", "kẽm viên"), state="s"),
    "Fe": _s("metal", ("Fe2",), ("iron nail", "철못", "đinh sắt"), state="s"),
    "Cu": _s("metal", ("Cu",), ("copper wire", "구리선", "dây đồng"), state="s"),
    "Ag": _s("metal", ("Ag",), ("silver", "은", "bạc"), state="s"),
    "H2O": _s("water", (), ("water", "물", "nước"), state="l"),
}
# activity series (most reactive first); Fe dissolves as Fe2+ in non-oxidising acids
ACTIVITY = ["K", "Na", "Ca", "Mg", "Al", "Zn", "Fe2", "Pb", "H", "Cu", "Ag"]
METAL_SYMBOL = {"Fe2": "Fe", "Fe3": "Fe"}

# ---------------------------------------------------------------- precipitates
PPT_COLOR = {  # formula: (hex, en, ko, vi)
    "AgCl": ("#f8fafc", "white", "흰색", "trắng"), "AgBr": ("#fef3c7", "pale yellow", "연한 노란색", "vàng nhạt"),
    "AgI": ("#fde047", "yellow", "노란색", "vàng"), "PbI2": ("#facc15", "bright yellow", "선명한 노란색", "vàng tươi"),
    "PbCl2": ("#f8fafc", "white", "흰색", "trắng"), "PbBr2": ("#f8fafc", "white", "흰색", "trắng"),
    "Cu(OH)2": ("#38bdf8", "light blue", "푸른색", "xanh lam"), "Fe(OH)3": ("#b45309", "red-brown", "적갈색", "nâu đỏ"),
    "Fe(OH)2": ("#86a98a", "greenish white", "녹백색", "trắng xanh"), "Ag2O": ("#57534e", "dark brown", "흑갈색", "nâu đen"),
    "CuS": ("#111827", "black", "검은색", "đen"), "PbS": ("#111827", "black", "검은색", "đen"),
    "Ag2S": ("#111827", "black", "검은색", "đen"), "FeS": ("#1f2937", "black", "검은색", "đen"),
    "ZnS": ("#f8fafc", "white", "흰색", "trắng"), "Ag3PO4": ("#fde047", "yellow", "노란색", "vàng"),
    "CuCO3": ("#5eead4", "blue-green", "청록색", "xanh lục lam"), "Ag2CO3": ("#fef9c3", "pale yellow", "연한 노란색", "vàng nhạt"),
    "Ag2CrO4": ("#b91c1c", "brick red", "적갈색", "đỏ gạch"), "PbCrO4": ("#eab308", "yellow", "노란색", "vàng"),
    "BaCrO4": ("#fde047", "yellow", "노란색", "vàng"), "Cu3(PO4)2": ("#7dd3fc", "light blue", "연한 푸른색", "xanh nhạt"),
    "FeCO3": ("#d6d3d1", "greyish white", "회백색", "trắng xám"), "FePO4": ("#fef3c7", "pale yellow", "연한 노란색", "vàng nhạt"),
}
WHITE = ("#f8fafc", "white", "흰색", "trắng")

GAS = {  # formula: (description en/ko/vi, test en/ko/vi, hazard)
    "CO2": (("colourless, odourless gas", "무색무취 기체", "khí không màu, không mùi"),
            ("turns limewater milky", "석회수를 뿌옇게 흐린다", "làm vẩn đục nước vôi trong"), None),
    "H2": (("colourless gas", "무색 기체", "khí không màu"),
           ("burns with a squeaky pop", "불꽃을 대면 '퍽' 소리를 내며 탄다", "cháy với tiếng nổ nhỏ 'pop'"), "flammable"),
    "H2S": (("colourless gas smelling of rotten eggs", "썩은 달걀 냄새가 나는 무색 기체", "khí không màu, mùi trứng thối"),
            ("blackens lead acetate paper", "아세트산 납 종이를 검게 만든다", "làm đen giấy tẩm chì axetat"), "toxic"),
    "NH3": (("colourless gas with a sharp smell (gentle warming)", "자극적인 냄새의 무색 기체 (약하게 가열)",
             "khí không màu, mùi khai (khi đun nhẹ)"),
            ("turns damp red litmus blue", "젖은 붉은 리트머스 종이를 푸르게 한다", "làm quỳ tím ẩm hóa xanh"), "irritant"),
    "NO": (("colourless gas that turns brown (NO2) in air", "공기 중에서 갈색(NO2)으로 변하는 무색 기체",
            "khí không màu, hóa nâu (NO2) trong không khí"),
           ("brown fumes at the mouth of the tube", "시험관 입구에 갈색 기체", "khí màu nâu ở miệng ống nghiệm"), "toxic"),
}


def _ion_text(ion: str, n: int = 1) -> str:
    f, ch, _ = IONS[ion]
    sup = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
    mag = "" if abs(ch) == 1 else str(abs(ch))
    return (f"{n}" if n > 1 else "") + _sub(f) + (mag + ("+" if ch > 0 else "-")).translate(sup)


def _sub(formula: str) -> str:
    return formula.translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def compound(cat: str, an: str) -> str:
    cf, cc, cp = IONS[cat]
    af, ac, ap = IONS[an]
    g = gcd(cc, -ac)
    nc, na = -ac // g, cc // g
    piece = lambda f, n, poly: f if n == 1 else (f"({f}){n}" if poly else f"{f}{n}")
    if an == "CH3COO":  # acetates are written anion first
        return "CH3COOH" if cat == "H" else piece("CH3COO", na, True) + piece(cf, nc, cp)
    return piece(cf, nc, cp) + piece(af, na, ap)


def solubility(cat: str, an: str) -> str:
    """'soluble' | 'insoluble' | 'slight' | 'complex' (outside the simple rules)."""
    if cat in ALKALI or cat == "H" or an in ("NO3", "CH3COO"):
        return "soluble"
    if an in ("Cl", "Br", "I"):
        return "insoluble" if cat in ("Ag", "Pb") else "soluble"
    if an == "SO4":
        return "insoluble" if cat in ("Ba", "Pb") else "slight" if cat in ("Ca", "Ag") else "soluble"
    if an == "OH":
        return "soluble" if cat == "Ba" else "slight" if cat == "Ca" else "insoluble"
    if an == "CrO4":
        return "insoluble" if cat in ("Ag", "Pb", "Ba") else "soluble"
    if an == "S":
        if cat in ("Ba", "Ca", "Mg"):
            return "soluble"
        return "complex" if cat in ("Al", "Fe3") else "insoluble"
    if an == "CO3":
        return "complex" if cat in ("Al", "Fe3") else "insoluble"
    if an == "HCO3":
        return "soluble"
    if an == "PO4":
        return "insoluble"
    if an == "O":
        return "insoluble"
    return "soluble"


# ---------------------------------------------------------------- messages
T = {
    "ppt": {"en": "A {c} precipitate of {f} forms.", "ko": "{f}의 {c} 앙금이 생긴다.", "vi": "Xuất hiện kết tủa {f} màu {c}."},
    "ppt_slight": {"en": "A little {c} solid ({f}, slightly soluble) may appear.",
                   "ko": "{f}({c}, 물에 약간 녹음)이 조금 생길 수 있다.", "vi": "Có thể xuất hiện ít chất rắn {f} màu {c} (ít tan)."},
    "gas": {"en": "Bubbles of {f} are given off: {d}.", "ko": "{f} 기체가 발생하며 거품이 생긴다: {d}.",
            "vi": "Sủi bọt khí {f}: {d}."},
    "heat": {"en": "The mixture warms up (neutralisation is exothermic); no visible change.",
             "ko": "혼합물이 따뜻해진다 (중화 반응은 발열 반응); 눈에 보이는 변화는 없다.",
             "vi": "Hỗn hợp nóng lên (phản ứng trung hòa tỏa nhiệt); không có hiện tượng nhìn thấy."},
    "dissolve": {"en": "The solid {f} dissolves.", "ko": "고체 {f}이(가) 녹는다.", "vi": "Chất rắn {f} tan dần."},
    "deposit": {"en": "{f} metal is deposited on the surface of {m}.", "ko": "{m} 표면에 금속 {f}이(가) 석출된다.",
                "vi": "Kim loại {f} bám lên bề mặt {m}."},
    "color": {"en": "The solution turns {c}.", "ko": "용액이 {c}으로 변한다.", "vi": "Dung dịch chuyển sang màu {c}."},
    "fade": {"en": "The {c} colour of the solution fades.", "ko": "용액의 {c}이 옅어진다.", "vi": "Màu {c} của dung dịch nhạt dần."},
    "none": {"en": "No reaction: no precipitate, gas or water forms, so the ions simply stay mixed in solution.",
             "ko": "반응하지 않는다: 앙금, 기체, 물이 생기지 않아 이온들이 용액 속에 섞여 있을 뿐이다.",
             "vi": "Không phản ứng: không tạo kết tủa, chất khí hay nước, các ion chỉ trộn lẫn trong dung dịch."},
    "same": {"en": "Mixing a substance with itself gives no reaction.", "ko": "같은 물질끼리는 반응하지 않는다.",
             "vi": "Trộn một chất với chính nó không xảy ra phản ứng."},
    "water": {"en": "{f} simply dissolves in / dilutes with water; no new substance forms.",
              "ko": "{f}이(가) 물에 녹거나 묽어질 뿐 새로운 물질은 생기지 않는다.",
              "vi": "{f} chỉ tan/được pha loãng trong nước, không tạo chất mới."},
    "metal_inert": {"en": "{m} is below hydrogen in the activity series, so it does not react with this acid.",
                    "ko": "{m}은(는) 반응성 계열에서 수소보다 아래에 있어 이 산과 반응하지 않는다.",
                    "vi": "{m} đứng sau hiđro trong dãy hoạt động hóa học nên không phản ứng với axit này."},
    "metal_less": {"en": "{m} is less reactive than {x}, so it cannot displace it from the solution.",
                   "ko": "{m}은(는) {x}보다 반응성이 작아 용액에서 {x}을(를) 밀어낼 수 없다.",
                   "vi": "{m} kém hoạt động hơn {x} nên không đẩy được {x} ra khỏi dung dịch."},
    "solid_inert": {"en": "{f} is insoluble, so it does not exchange ions with a neutral or basic solution.",
                    "ko": "{f}은(는) 물에 녹지 않아 중성·염기성 용액과 이온을 교환하지 않는다.",
                    "vi": "{f} không tan nên không trao đổi ion với dung dịch trung tính hay bazơ."},
    "complex": {"en": "This combination involves hydrolysis, redox or complex formation that the virtual lab does not model yet.",
                "ko": "이 조합은 가수 분해, 산화·환원 또는 착이온 형성이 일어나 가상 실험실에서 아직 다루지 않는다.",
                "vi": "Tổ hợp này có thủy phân, oxi hóa – khử hoặc tạo phức mà phòng thí nghiệm ảo chưa mô phỏng."},
    "why_ppt": {"en": "Ion exchange: {f} is insoluble in water, so it leaves the solution as a solid.",
                "ko": "이온 교환: {f}은(는) 물에 녹지 않으므로 고체로 가라앉는다.",
                "vi": "Phản ứng trao đổi ion: {f} không tan trong nước nên tách ra thành chất rắn."},
    "why_gas": {"en": "H⁺ from the acid reacts with {x} to form {f}, which escapes as a gas.",
                "ko": "산의 H⁺가 {x}와 반응하여 {f}가 생기고 기체로 빠져나간다.",
                "vi": "H⁺ của axit phản ứng với {x} tạo thành {f} thoát ra dạng khí."},
    "why_nh3": {"en": "OH⁻ takes H⁺ from NH₄⁺, releasing ammonia gas.", "ko": "OH⁻가 NH₄⁺에서 H⁺를 떼어 내 암모니아 기체가 나온다.",
                "vi": "OH⁻ lấy H⁺ của NH₄⁺, giải phóng khí amoniac."},
    "why_neut": {"en": "Acid + base → salt + water (H⁺ + OH⁻ → H₂O).", "ko": "산 + 염기 → 염 + 물 (H⁺ + OH⁻ → H₂O).",
                 "vi": "Axit + bazơ → muối + nước (H⁺ + OH⁻ → H₂O)."},
    "why_metal_acid": {"en": "{m} is above hydrogen in the activity series, so it displaces H₂ from the acid.",
                       "ko": "{m}은(는) 반응성 계열에서 수소보다 위에 있어 산에서 H₂를 발생시킨다.",
                       "vi": "{m} đứng trước hiđro trong dãy hoạt động nên đẩy H₂ ra khỏi axit."},
    "why_hno3": {"en": "Nitric acid is oxidising: instead of H₂ it is reduced to NO (dilute acid assumed).",
                 "ko": "질산은 산화성 산이라 H₂ 대신 NO로 환원된다 (묽은 질산 가정).",
                 "vi": "Axit nitric có tính oxi hóa: không giải phóng H₂ mà bị khử thành NO (giả sử axit loãng)."},
    "why_disp": {"en": "{m} is more reactive than {x}, so it gives electrons to {xi} and pushes {x} out of the solution.",
                 "ko": "{m}은(는) {x}보다 반응성이 커서 {xi}에 전자를 주고 {x}을(를) 석출시킨다.",
                 "vi": "{m} hoạt động mạnh hơn {x} nên nhường electron cho {xi} và đẩy {x} ra khỏi dung dịch."},
    "why_oxide": {"en": "A basic oxide reacts with acid to form a salt and water.", "ko": "염기성 산화물은 산과 반응하여 염과 물을 만든다.",
                  "vi": "Oxit bazơ tác dụng với axit tạo muối và nước."},
}
COLOR_NAMES = {"#3b82f6": ("blue", "파란색", "xanh lam"), "#d97706": ("yellow-brown", "황갈색", "vàng nâu"),
               "#a3c99a": ("pale green", "연한 초록색", "lục nhạt"), "#facc15": ("yellow", "노란색", "vàng")}
SAFETY = {
    "corrosive": {"en": "{f} is corrosive: goggles and gloves.", "ko": "{f}은(는) 부식성: 보안경과 장갑 착용.",
                  "vi": "{f} có tính ăn mòn: đeo kính và găng tay."},
    "toxic": {"en": "{f} is toxic: do not ingest, work in a fume hood, dispose as hazardous waste.",
              "ko": "{f}은(는) 독성: 삼키지 말고 흄 후드에서 다루며 유해 폐기물로 처리.",
              "vi": "{f} độc: không nuốt, làm trong tủ hút, thải bỏ như chất thải nguy hại."},
    "irritant": {"en": "{f} irritates skin and eyes.", "ko": "{f}은(는) 피부와 눈을 자극한다.", "vi": "{f} gây kích ứng da và mắt."},
    "flammable": {"en": "{f} is flammable: keep flames away (except for a small test).",
                  "ko": "{f}은(는) 가연성: 불꽃을 멀리할 것 (소량 확인 실험 제외).",
                  "vi": "{f} dễ cháy: tránh xa lửa (trừ thử nghiệm nhỏ)."},
}
LANG_IDX = {"en": 0, "ko": 1, "vi": 2}


def _t(key, lang, **kw):
    return T[key][lang].format(**kw)


def catalog(language: str = "en") -> list[dict]:
    return [{"formula": f, "kind": s["kind"], "state": s["state"], "name": s["names"][language],
             "color": _solution_color(s["ions"]) if s["state"] == "aq" else _solid_color(f), "hazard": s["hazard"]}
            for f, s in SUBSTANCES.items()]


def _solid_color(f):
    return {"CuO": "#1c1917", "CaCO3": "#f5f5f4", "Cu": "#b87333", "Mg": "#d4d4d8", "Al": "#cbd5e1", "Zn": "#a1a1aa",
            "Fe": "#57534e", "Ag": "#e5e7eb"}.get(f)


def _solution_color(ions) -> str | None:
    for i in ions:
        if i in SOLUTION_COLOR:
            return SOLUTION_COLOR[i]
    return None


def _color_name(hexc, lang):
    return COLOR_NAMES[hexc][LANG_IDX[lang]]


def _balance(reactants, products) -> dict | None:
    try:
        return equation.balance(" + ".join(reactants) + " -> " + " + ".join(products))
    except ChemistryError:
        return None


def mix(a: str, b: str, language: str = "en", amounts: dict | None = None) -> dict:
    """amounts = {"a": {"volume_ml": 10, "concentration": 0.1} | {"mass_g": 1.0}, "b": {...}}"""
    if a not in SUBSTANCES or b not in SUBSTANCES:
        raise ChemistryError("unknown_substance", f"Unknown substance: {a if a not in SUBSTANCES else b}")
    lang = language if language in LANG_IDX else "en"
    A, B = SUBSTANCES[a], SUBSTANCES[b]
    amt = {k: _amount(f, (amounts or {}).get(k)) for k, f in (("a", a), ("b", b))}
    res = {"a": a, "b": b, "reaction": False, "types": [], "equation": None, "net_ionic": [], "observations": [],
           "explanation": [], "safety": [], "solution_color": None,
           "verified_by": "ChemVision rule engine (solubility rules, activity series) + equation balancer"}
    for f, s in ((a, A), (b, B)):
        if s["hazard"]:
            res["safety"].append(SAFETY[s["hazard"]][lang].format(f=f))
    if a == b:
        res["explanation"].append(_t("same", lang))
        res["quantities"] = _quantities(a, b, amt, None, res, lang)
        return res
    if "water" in (A["kind"], B["kind"]):
        other = b if A["kind"] == "water" else a
        res["explanation"].append(_t("water", lang, f=other))
        res["solution_color"] = _solution_color(SUBSTANCES[other]["ions"]) if SUBSTANCES[other]["state"] == "aq" else None
        res["quantities"] = _quantities(a, b, amt, None, res, lang)
        return res
    if "metal" in (A["kind"], B["kind"]):
        m, o = (a, b) if A["kind"] == "metal" else (b, a)
        _metal(m, o, lang, res)
    else:
        _exchange(a, b, lang, res)
    for o in res["observations"]:
        if o["kind"] == "gas" and GAS[o["formula"]][2]:
            res["safety"].append(SAFETY[GAS[o["formula"]][2]][lang].format(f=o["formula"]))
    res["reaction"] = bool(res["types"]) and "unsupported" not in res["types"]
    eq = res.pop("_eq", None)
    if res["reaction"] and eq:
        res["equation"] = eq["balanced_equation"]
    res["quantities"] = _quantities(a, b, amt, eq if res["reaction"] else None, res, lang)
    # a coloured reagent left in excess keeps the solution coloured
    for e in res["quantities"]["excess"]:
        s = SUBSTANCES[e["formula"]]
        c = _solution_color(s["ions"]) if s["state"] == "aq" else None
        if c:
            res["solution_color"] = c
            res["observations"] = [o for o in res["observations"] if not (o["kind"] == "color" and o.get("color") is None)]
    return res


def _exchange(a, b, lang, res):
    A, B = SUBSTANCES[a], SUBSTANCES[b]
    (ca, aa), (cb, ab) = A["ions"], B["ions"]
    if ca == cb or aa == ab:
        res["explanation"].append(_t("none", lang))
        res["solution_color"] = _solution_color(A["ions"] + B["ions"])
        return
    solid = a if A["kind"] == "solid" else b if B["kind"] == "solid" else None
    if solid:
        other = b if solid == a else a
        if SUBSTANCES[other]["kind"] != "acid":
            res["explanation"].append(_t("solid_inert", lang, f=solid))
            return
    products, removed, types = [], set(), []
    for cat, an in ((ca, ab), (cb, aa)):
        pair = {cat, an}
        if pair == {"H", "OH"}:
            products.append("H2O"); types.append("neutralization"); removed |= pair
            res["net_ionic"].append("H⁺ + OH⁻ → H₂O")
            res["explanation"].append(_t("why_neut", lang))
        elif cat == "H" and an == "O":
            products.append("H2O"); types.append("acid_oxide"); removed |= pair
            res["explanation"].append(_t("why_oxide", lang))
        elif cat == "H" and an in ("CO3", "HCO3", "S"):
            gas = "H2S" if an == "S" else "CO2"
            products += [gas] if gas == "H2S" else ["CO2", "H2O"]
            types.append("gas_evolution"); removed |= pair
            _gas(res, gas, lang)
            res["explanation"].append(_t("why_gas", lang, x=_ion_text(an), f=_sub(gas)))
            if not solid:
                res["net_ionic"].append({"CO3": "2H⁺ + CO₃²⁻ → CO₂↑ + H₂O", "HCO3": "H⁺ + HCO₃⁻ → CO₂↑ + H₂O",
                                         "S": "2H⁺ + S²⁻ → H₂S↑"}[an])
        elif pair == {"NH4", "OH"}:
            products += ["NH3", "H2O"]; types.append("gas_evolution"); removed |= pair
            _gas(res, "NH3", lang)
            res["net_ionic"].append("NH₄⁺ + OH⁻ → NH₃↑ + H₂O")
            res["explanation"].append(_t("why_nh3", lang))
        elif cat == "Ag" and an == "OH":
            products += ["Ag2O", "H2O"]; types.append("precipitation"); removed |= pair
            _ppt(res, "Ag2O", lang, False)
            res["net_ionic"].append("2Ag⁺ + 2OH⁻ → Ag₂O↓ + H₂O")
        elif ({cat, an} & {"OH"} and cat == "H") or an == "HCO3" and cat != "H" and "OH" in (aa, ab):
            res["types"] = ["unsupported"]; res["explanation"] = [_t("complex", lang)]
            return
        else:
            sol = solubility(cat, an)
            if sol == "complex" or (cat == "Fe3" and an == "I") or (cat == "Cu" and an == "I"):
                res["types"] = ["unsupported"]; res["explanation"] = [_t("complex", lang)]
                return
            f = compound(cat, an)
            if sol in ("insoluble", "slight") and not (solid and cat == SUBSTANCES[solid]["ions"][0]
                                                     and an == SUBSTANCES[solid]["ions"][1]):
                types.append("precipitation"); removed |= pair
                _ppt(res, f, lang, sol == "slight")
                ic, ia = IONS[cat][1], -IONS[an][1]
                g = gcd(ic, ia)
                res["net_ionic"].append(f"{_ion_text(cat, ia // g)} + {_ion_text(an, ic // g)} → {_sub(f)}↓")
                res["explanation"].append(_t("why_ppt", lang, f=_sub(f)))
            products.append(f)
    if "OH" in (aa, ab) and "HCO3" in (aa, ab):
        res["types"] = ["unsupported"]; res["explanation"] = [_t("complex", lang)]; return
    if not types:
        res["explanation"].append(_t("none", lang))
        res["solution_color"] = _solution_color(A["ions"] + B["ions"])
        return
    if "neutralization" in types and not any(o["kind"] != "heat" for o in res["observations"]):
        res["observations"].append({"kind": "heat", "text": _t("heat", lang)})
    if solid:
        res["observations"].insert(0, {"kind": "dissolve", "formula": solid, "text": _t("dissolve", lang, f=_sub(solid))})
        sc, sa = SUBSTANCES[solid]["ions"]
        if sa == "O":
            res["net_ionic"].append(f"{_sub(solid)} + 2H⁺ → {_ion_text(sc)} + H₂O")
        else:
            res["net_ionic"].append(f"{_sub(solid)} + 2H⁺ → {_ion_text(sc)} + CO₂↑ + H₂O")
    left = [i for i in (ca, aa, cb, ab) if i not in removed or i == (SUBSTANCES[solid]["ions"][0] if solid else None)]
    col = _solution_color(left)
    res["solution_color"] = col
    before = _solution_color([i for f in (a, b) if SUBSTANCES[f]["state"] == "aq" for i in SUBSTANCES[f]["ions"]])
    if col and col != before:
        res["observations"].append({"kind": "color", "color": col, "text": _t("color", lang, c=_color_name(col, lang))})
    elif before and not col:
        res["observations"].append({"kind": "color", "color": None, "text": _t("fade", lang, c=_color_name(before, lang))})
    res["types"] = sorted(set(types))
    res["_eq"] = _balance([a, b], products)


def _metal(m, o, lang, res):
    M, O = SUBSTANCES[m], SUBSTANCES[o]
    mi = M["ions"][0]
    msym = METAL_SYMBOL.get(mi, IONS[mi][0])
    if O["kind"] in ("metal", "base", "solid"):
        res["explanation"].append(_t("complex", lang) if O["kind"] == "base" and m in ("Al", "Zn") else _t("none", lang))
        if O["kind"] == "base" and m in ("Al", "Zn"):
            res["types"] = ["unsupported"]
        return
    cat, an = O["ions"]
    if O["kind"] == "acid":
        if o == "HNO3":
            ion = "Fe3" if mi == "Fe2" else mi
            salt = compound(ion, "NO3")
            res["_eq"] = _balance([m, o], [salt, "NO", "H2O"])
            res["types"] = ["redox", "gas_evolution"]
            res["explanation"].append(_t("why_hno3", lang))
            res["observations"].append({"kind": "dissolve", "formula": m, "text": _t("dissolve", lang, f=m)})
            _gas(res, "NO", lang)
            col = _solution_color([ion])
            if col:
                res["observations"].append({"kind": "color", "color": col, "text": _t("color", lang, c=_color_name(col, lang))})
            res["solution_color"] = col
            return
        if ACTIVITY.index(mi) > ACTIVITY.index("H"):
            res["explanation"].append(_t("metal_inert", lang, m=m))
            return
        salt = compound(mi, an)
        res["_eq"] = _balance([m, o], [salt, "H2"])
        res["types"] = ["redox", "gas_evolution"]
        res["observations"].append({"kind": "dissolve", "formula": m, "text": _t("dissolve", lang, f=m)})
        _gas(res, "H2", lang)
        ch = IONS[mi][1]
        res["net_ionic"].append(f"{'2' if ch % 2 else ''}{m} + {ch * (2 if ch % 2 else 1)}H⁺ → "
                                f"{_ion_text(mi, 2 if ch % 2 else 1)} + {ch if ch % 2 else ch // 2}H₂↑"
                                .replace(" 1H", " H").replace("→ 1", "→ "))
        res["explanation"].append(_t("why_metal_acid", lang, m=m))
        col = _solution_color([mi])
        res["solution_color"] = col
        if col:
            res["observations"].append({"kind": "color", "color": col, "text": _t("color", lang, c=_color_name(col, lang))})
        return
    # salt solution: displacement
    if cat not in ACTIVITY or cat in ("H",) or cat == "Fe3":
        res["explanation"].append(_t("complex", lang) if cat == "Fe3" else _t("none", lang))
        if cat == "Fe3":
            res["types"] = ["unsupported"]
        return
    xsym = METAL_SYMBOL.get(cat, IONS[cat][0])
    if ACTIVITY.index(mi) >= ACTIVITY.index(cat) or mi in ("K", "Na", "Ca"):
        res["explanation"].append(_t("metal_less", lang, m=m, x=xsym) if ACTIVITY.index(mi) > ACTIVITY.index(cat)
                                  else _t("none", lang))
        res["solution_color"] = _solution_color(O["ions"])
        return
    salt = compound(mi, an)
    res["_eq"] = _balance([m, o], [salt, xsym])
    res["types"] = ["redox", "displacement"]
    res["observations"].append({"kind": "deposit", "formula": xsym, "color": _solid_color(xsym),
                                "text": _t("deposit", lang, f=xsym, m=m)})
    cm, cx = IONS[mi][1], IONS[cat][1]
    g = gcd(cm, cx)
    res["net_ionic"].append(f"{cx // g if cx // g > 1 else ''}{m} + {_ion_text(cat, cm // g)} → "
                            f"{_ion_text(mi, cx // g)} + {cm // g if cm // g > 1 else ''}{xsym}↓")
    res["explanation"].append(_t("why_disp", lang, m=m, x=xsym, xi=_ion_text(cat)))
    before, after = _solution_color([cat]), _solution_color([mi])
    res["solution_color"] = after
    if before and before != after:
        res["observations"].append({"kind": "color", "color": after,
                                    "text": _t("fade", lang, c=_color_name(before, lang)) if not after
                                    else _t("color", lang, c=_color_name(after, lang))})
    elif after and not before:
        res["observations"].append({"kind": "color", "color": after, "text": _t("color", lang, c=_color_name(after, lang))})


# ---------------------------------------------------------------- quantities
MOLAR_VOLUME = 24.79  # L/mol, ideal gas at 25 °C and 1 atm
STRONG = {"HCl": ("H", 1), "HNO3": ("H", 1), "H2SO4": ("H", 2), "NaOH": ("OH", 1), "KOH": ("OH", 1),
          "Ba(OH)2": ("OH", 2), "Ca(OH)2": ("OH", 2)}
LIMITS = {"volume_ml": (0.1, 1000.0), "concentration": (0.001, 6.0), "mass_g": (0.001, 500.0)}
QT = {
    "n_sol": {"en": "n({f}) = C × V = {c} mol/L × {v} L = {n} mol", "ko": "n({f}) = C × V = {c} mol/L × {v} L = {n} mol",
              "vi": "n({f}) = C × V = {c} mol/L × {v} L = {n} mol"},
    "n_mass": {"en": "n({f}) = m / M = {m} g ÷ {M} g/mol = {n} mol", "ko": "n({f}) = m / M = {m} g ÷ {M} g/mol = {n} mol",
               "vi": "n({f}) = m / M = {m} g ÷ {M} g/mol = {n} mol"},
    "limit": {"en": "Divide by the coefficients: {a} → {ra}, {b} → {rb}; the smaller value means {l} runs out first (limiting reagent).",
              "ko": "계수로 나누면 {a} → {ra}, {b} → {rb}; 작은 쪽인 {l}이(가) 먼저 소모된다 (한계 반응물).",
              "vi": "Chia cho hệ số: {a} → {ra}, {b} → {rb}; giá trị nhỏ hơn nên {l} hết trước (chất hạn chế)."},
    "exact": {"en": "Both reactants are used up exactly (stoichiometric amounts).", "ko": "두 반응물이 정확히 모두 소모된다 (화학량론적 양).",
              "vi": "Hai chất phản ứng vừa đủ với nhau."},
    "product": {"en": "n({f}) = {k} × {x} = {n} mol → m = {n} × {M} = {m} g", "ko": "n({f}) = {k} × {x} = {n} mol → m = {n} × {M} = {m} g",
                "vi": "n({f}) = {k} × {x} = {n} mol → m = {n} × {M} = {m} g"},
    "gas": {"en": "V({f}) = n × 24.79 L/mol = {n} × 24.79 = {v} mL (25 °C, 1 atm)",
            "ko": "V({f}) = n × 24.79 L/mol = {n} × 24.79 = {v} mL (25 °C, 1 atm)",
            "vi": "V({f}) = n × 24,79 L/mol = {n} × 24,79 = {v} mL (25 °C, 1 atm)"},
    "excess": {"en": "{f} left over: {n} mol ({q})", "ko": "남은 {f}: {n} mol ({q})", "vi": "{f} còn dư: {n} mol ({q})"},
    "ph": {"en": "pH after mixing ≈ {p} ({ion} excess {c} mol/L in {v} mL)", "ko": "혼합 후 pH ≈ {p} (과량 {ion} {c} mol/L, 전체 {v} mL)",
           "vi": "pH sau khi trộn ≈ {p} (dư {ion} {c} mol/L trong {v} mL)"},
    "neutral": {"en": "Acid and base neutralise exactly: pH ≈ 7", "ko": "산과 염기가 정확히 중화: pH ≈ 7",
                "vi": "Axit và bazơ trung hòa vừa đủ: pH ≈ 7"},
    "solid_left": {"en": "Undissolved {f} remains at the bottom: {m} g", "ko": "녹지 않은 {f}이(가) 바닥에 남는다: {m} g",
                   "vi": "Còn {m} g {f} chưa tan dưới đáy"},
}


def _amount(f: str, given: dict | None) -> dict:
    s = SUBSTANCES[f]
    given = given or {}
    if s["state"] == "aq":
        q = {"volume_ml": float(given.get("volume_ml", 10)), "concentration": float(given.get("concentration", 0.1))}
    elif s["kind"] == "water":
        q = {"volume_ml": float(given.get("volume_ml", 10))}
    else:
        q = {"mass_g": float(given.get("mass_g", 1.0))}
    for k, v in q.items():
        lo, hi = LIMITS[k]
        if not lo <= v <= hi:
            raise ChemistryError("out_of_range", f"{k} must be between {lo} and {hi}", field=k, min=lo, max=hi)
    return q


def _r(x: float, n: int = 4) -> float:
    return float(f"{x:.{n}g}") if x else 0.0


def _mm(f: str) -> float:
    from app.services.chemistry import engine
    return float(engine.molar_mass(f)["result"]["value"])


def _quantities(a, b, amt, eq, res, lang) -> dict:
    out = {"inputs": {}, "steps": [], "products": [], "excess": [], "limiting": None, "ph": None,
           "total_volume_ml": 0.0, "molar_volume_l_per_mol": MOLAR_VOLUME}
    n = {}
    for key, f in (("a", a), ("b", b)):
        q, s = amt[key], SUBSTANCES[f]
        if "volume_ml" in q:
            out["total_volume_ml"] += q["volume_ml"]
        if s["kind"] == "water":
            out["inputs"][key] = {"formula": f, **q}
            continue
        if "concentration" in q:
            n[f] = q["concentration"] * q["volume_ml"] / 1000
            out["steps"].append(QT["n_sol"][lang].format(f=f, c=_r(q["concentration"]), v=_r(q["volume_ml"] / 1000), n=_r(n[f])))
            out["inputs"][key] = {"formula": f, **q, "moles": _r(n[f])}
        else:
            M = _mm(f)
            n[f] = q["mass_g"] / M
            out["steps"].append(QT["n_mass"][lang].format(f=f, m=_r(q["mass_g"]), M=_r(M, 5), n=_r(n[f])))
            out["inputs"][key] = {"formula": f, **q, "molar_mass": _r(M, 5), "moles": _r(n[f])}
    out["total_volume_ml"] = _r(out["total_volume_ml"])
    if not eq:
        return out
    coef = {s["formula"]: s["coefficient"] for s in eq["reactants"]}
    ra, rb = n[a] / coef[a], n[b] / coef[b]
    x = min(ra, rb)
    exact = abs(ra - rb) <= 1e-9 * max(ra, rb)
    lim = None if exact else (a if ra < rb else b)
    out["limiting"] = lim
    out["extent_mol"] = _r(x)
    out["steps"].append(QT["exact"][lang] if exact else
                        QT["limit"][lang].format(a=a, b=b, ra=_r(ra), rb=_r(rb), l=lim))
    for p in eq["products"]:
        f, k = p["formula"], p["coefficient"]
        if f == "H2O":
            continue
        np_ = k * x
        M = _mm(f)
        item = {"formula": f, "moles": _r(np_), "mass_g": _r(np_ * M)}
        out["steps"].append(QT["product"][lang].format(f=f, k=k, x=_r(x), n=_r(np_), M=_r(M, 5), m=_r(np_ * M)))
        if f in GAS:
            item["volume_ml"] = _r(np_ * MOLAR_VOLUME * 1000)
            item["state"] = "gas"
            out["steps"].append(QT["gas"][lang].format(f=f, n=_r(np_), v=item["volume_ml"]))
        elif any(o.get("formula") == f and o["kind"] in ("precipitate", "deposit") for o in res["observations"]):
            item["state"] = "solid"
        else:
            item["state"] = "aq"
            if out["total_volume_ml"]:
                item["concentration"] = _r(np_ / (out["total_volume_ml"] / 1000))
        out["products"].append(item)
    for f in (a, b):
        left = n[f] - coef[f] * x
        if left > 1e-12 and not (exact):
            s = SUBSTANCES[f]
            if s["state"] == "aq":
                qtxt = f"{_r(left / (out['total_volume_ml'] / 1000))} mol/L" if out["total_volume_ml"] else ""
            else:
                qtxt = f"{_r(left * _mm(f))} g"
            out["excess"].append({"formula": f, "moles": _r(left), "detail": qtxt})
            out["steps"].append(QT["excess"][lang].format(f=f, n=_r(left), q=qtxt))
            if s["state"] == "s":
                out["steps"].append(QT["solid_left"][lang].format(f=f, m=_r(left * _mm(f))))
    # pH when a strong acid/base is left over (or exact neutralisation)
    if "neutralization" in res["types"] and out["total_volume_ml"]:
        V = out["total_volume_ml"] / 1000
        ex = {e["formula"]: e["moles"] for e in out["excess"]}
        import math
        ph = None
        for f, m in ex.items():
            if f in STRONG:
                ion, k = STRONG[f]
                c = m * k / V
                ph = -math.log10(c) if ion == "H" else 14 + math.log10(c)
                out["steps"].append(QT["ph"][lang].format(p=round(ph, 2), ion="H⁺" if ion == "H" else "OH⁻", c=_r(c), v=_r(V * 1000)))
        if not ex and all(f in STRONG for f in (a, b)):
            ph = 7.0
            out["steps"].append(QT["neutral"][lang])
        out["ph"] = round(ph, 2) if ph is not None else None
    return out


def _ppt(res, f, lang, slight):
    hexc, *names = PPT_COLOR.get(f, WHITE)
    c = names[LANG_IDX[lang]]
    res["observations"].append({"kind": "precipitate", "formula": f, "color": hexc, "slight": slight,
                                "text": _t("ppt_slight" if slight else "ppt", lang, c=c, f=_sub(f))})


def _gas(res, f, lang):
    d, test, _ = GAS[f]
    res["observations"].append({"kind": "gas", "formula": f, "test": test[LANG_IDX[lang]],
                                "text": _t("gas", lang, f=_sub(f), d=d[LANG_IDX[lang]])})


SUGGESTED = [("AgNO3", "NaCl"), ("BaCl2", "Na2SO4"), ("CuSO4", "NaOH"), ("FeCl3", "NaOH"), ("Pb(NO3)2", "KI"),
             ("Na2CO3", "HCl"), ("CaCO3", "HCl"), ("Zn", "HCl"), ("Mg", "H2SO4"), ("Fe", "CuSO4"),
             ("Cu", "AgNO3"), ("NH4Cl", "NaOH"), ("Na2S", "HCl"), ("CuO", "H2SO4"), ("HCl", "NaOH"),
             ("Ca(OH)2", "Na2CO3"), ("AgNO3", "K2CrO4"), ("Cu", "HNO3"), ("Cu", "HCl"), ("NaCl", "KNO3")]
SUGGESTED = [p for p in SUGGESTED if p[0] in SUBSTANCES and p[1] in SUBSTANCES]
