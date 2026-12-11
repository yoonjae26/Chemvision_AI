"""Build datasets/elements/elements.json for ChemVision AI.

Usage (in a throwaway venv):  pip install mendeleev==1.4.0 && python build_elements.py
Numeric data come from the `mendeleev` package (MIT); names in Korean/Vietnamese,
categories, radioactive mass numbers and property sentences are curated below.
"""
import json, math, os, re, warnings
warnings.filterwarnings("ignore")
from importlib.metadata import version
from mendeleev import element

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "elements.json")

KO = """수소 헬륨 리튬 베릴륨 붕소 탄소 질소 산소 플루오린 네온 소듐 마그네슘 알루미늄 규소 인 황 염소 아르곤
포타슘 칼슘 스칸듐 타이타늄 바나듐 크로뮴 망가니즈 철 코발트 니켈 구리 아연 갈륨 저마늄 비소 셀레늄 브로민 크립톤
루비듐 스트론튬 이트륨 지르코늄 나이오븀 몰리브데넘 테크네튬 루테늄 로듐 팔라듐 은 카드뮴 인듐 주석 안티모니 텔루륨 아이오딘 제논
세슘 바륨 란타넘 세륨 프라세오디뮴 네오디뮴 프로메튬 사마륨 유로퓸 가돌리늄 터븀 디스프로슘 홀뮴 어븀 툴륨 이터븀 루테튬
하프늄 탄탈럼 텅스텐 레늄 오스뮴 이리듐 백금 금 수은 탈륨 납 비스무트 폴로늄 아스타틴 라돈
프랑슘 라듐 악티늄 토륨 프로트악티늄 우라늄 넵투늄 플루토늄 아메리슘 퀴륨 버클륨 캘리포늄 아인슈타이늄 페르뮴 멘델레븀 노벨륨 로렌슘
러더포듐 더브늄 시보귬 보륨 하슘 마이트너륨 다름슈타튬 뢴트게늄 코페르니슘 니호늄 플레로븀 모스코븀 리버모륨 테네신 오가네손""".split()

VI = [s.strip() for s in """Hiđro,Heli,Liti,Beri,Bo,Cacbon,Nitơ,Oxi,Flo,Neon,Natri,Magie,Nhôm,Silic,Photpho,Lưu huỳnh,Clo,Agon,
Kali,Canxi,Scanđi,Titan,Vanađi,Crom,Mangan,Sắt,Coban,Niken,Đồng,Kẽm,Gali,Gemani,Asen,Selen,Brom,Kripton,
Rubiđi,Stronti,Ytri,Zirconi,Niobi,Molipđen,Tecneti,Rutheni,Rhođi,Palađi,Bạc,Cađimi,Indi,Thiếc,Antimon,Telu,Iot,Xenon,
Xesi,Bari,Lantan,Xeri,Praseođim,Neođim,Prometi,Samari,Europi,Gađolini,Tecbi,Đysprosi,Honmi,Ecbi,Tuli,Ytecbi,Luteti,
Hafini,Tantan,Vonfram,Reni,Osimi,Iriđi,Platin,Vàng,Thủy ngân,Tali,Chì,Bitmut,Poloni,Atatin,Rađon,
Franxi,Rađi,Actini,Thori,Protactini,Urani,Neptuni,Plutoni,Americi,Curi,Beckeli,Californi,Einsteini,Fermi,Menđelevi,Nobeli,Lawrenci,
Rutherfordi,Dubni,Seaborgi,Bohri,Hassi,Meitneri,Darmstadti,Roentgeni,Copernixi,Nihoni,Flerovi,Moscovi,Livermori,Tennessin,Oganesson""".split(",")]

CAT = {}
for z in [1, 6, 7, 8, 15, 16, 34]: CAT[z] = "nonmetal"
for z in [9, 17, 35, 53, 85, 117]: CAT[z] = "halogen"
for z in [5, 14, 32, 33, 51, 52]: CAT[z] = "metalloid"
for z in [13, 31, 49, 50, 81, 82, 83, 84, 113, 114, 115, 116]: CAT[z] = "post_transition_metal"
for z in [2, 10, 18, 36, 54, 86, 118]: CAT[z] = "noble_gas"
for z in [3, 11, 19, 37, 55, 87]: CAT[z] = "alkali_metal"
for z in [4, 12, 20, 38, 56, 88]: CAT[z] = "alkaline_earth_metal"
for z in range(57, 72): CAT[z] = "lanthanide"
for z in range(89, 104): CAT[z] = "actinide"
for z in range(1, 119): CAT.setdefault(z, "transition_metal")

# Elements without a IUPAC standard atomic weight: mass number of longest-lived isotope.
LONGEST_LIVED = {43: 98, 61: 145, 84: 209, 85: 210, 86: 222, 87: 223, 88: 226, 89: 227,
    93: 237, 94: 244, 95: 243, 96: 247, 97: 247, 98: 251, 99: 252, 100: 257, 101: 258,
    102: 259, 103: 266, 104: 267, 105: 268, 106: 269, 107: 270, 108: 269, 109: 278,
    110: 281, 111: 282, 112: 285, 113: 286, 114: 289, 115: 290, 116: 293, 117: 294, 118: 294}
# IUPAC abridged values for radioactive elements that do have standard weights.
ABRIDGED_OVERRIDE = {83: 208.98, 90: 232.04, 91: 231.04, 92: 238.03}
# Common oxidation states overrides (mendeleev lists are mostly good).
OX_OVERRIDE = {1: [-1, 1], 2: [], 10: [], 18: [], 26: [2, 3], 29: [1, 2], 6: [-4, 2, 4], 7: [-3, 3, 5], 8: [-2], 9: [-1], 92: [3, 4, 5, 6]}

# mendeleev returns None for multi-allotrope elements; standard reference form used (white P, rhombic S, grey Se, white Sn). Carbon sublimes, so left null.
ALLOTROPE_MPBP = {15: (317.3, 553.7), 16: (388.36, 717.8), 34: (494.0, 958.0), 50: (505.08, 2875.0)}
ORDER = "spdf"
def madelung(conf):
    return sorted(conf.items(), key=lambda kv: (kv[0][0] + ORDER.index(kv[0][1]), kv[0][0]))
def fmt(items): return " ".join(f"{n}{l}{c}" for (n, l), c in items)
NOBLE = [(86, "Rn"), (54, "Xe"), (36, "Kr"), (18, "Ar"), (10, "Ne"), (2, "He")]

def sig(x, n=5):
    if x == 0: return 0.0
    return round(x, -int(math.floor(math.log10(abs(x)))) + (n - 1))

# ---- chemical property sentences (en, ko, vi) ----
P = {
 1: ("Lightest element; a flammable diatomic gas that burns in oxygen to form water.", "가장 가벼운 원소로, 산소 속에서 타서 물을 만드는 가연성 이원자 기체이다.", "Nguyên tố nhẹ nhất; khí hai nguyên tử dễ cháy, cháy trong oxi tạo thành nước."),
 2: ("Chemically inert noble gas that forms no stable compounds.", "안정한 화합물을 만들지 않는 화학적으로 비활성인 비활성 기체이다.", "Khí hiếm trơ về mặt hóa học, không tạo hợp chất bền."),
 6: ("Forms four covalent bonds and is the backbone of all organic compounds; burns to CO2.", "4개의 공유 결합을 형성하여 모든 유기 화합물의 골격을 이루며, 연소하면 CO2가 된다.", "Tạo bốn liên kết cộng hóa trị, là khung của mọi hợp chất hữu cơ; cháy tạo CO2."),
 7: ("Fairly unreactive diatomic gas (N≡N triple bond) making up about 78% of air.", "공기의 약 78%를 차지하며 삼중 결합(N≡N) 때문에 반응성이 낮은 이원자 기체이다.", "Khí hai nguyên tử khá trơ (liên kết ba N≡N), chiếm khoảng 78% không khí."),
 8: ("Highly reactive oxidizing gas that supports combustion and forms oxides with most elements.", "연소를 돕고 대부분의 원소와 산화물을 만드는 반응성이 큰 산화성 기체이다.", "Khí có tính oxi hóa mạnh, duy trì sự cháy và tạo oxit với hầu hết các nguyên tố."),
 9: ("The most electronegative and reactive element; a toxic gas that reacts with almost everything.", "전기 음성도가 가장 크고 반응성이 가장 큰 원소로, 거의 모든 물질과 반응하는 독성 기체이다.", "Nguyên tố có độ âm điện lớn nhất và hoạt động mạnh nhất; khí độc phản ứng với hầu hết mọi chất."),
 11: ("Soft, highly reactive metal that reacts vigorously with water to form NaOH and hydrogen gas.", "무르고 반응성이 매우 큰 금속으로, 물과 격렬히 반응하여 NaOH와 수소 기체를 만든다.", "Kim loại mềm, rất hoạt động, phản ứng mãnh liệt với nước tạo NaOH và khí hiđro."),
 12: ("Reactive light metal that burns with a bright white flame to form MgO.", "밝은 흰색 불꽃을 내며 타서 MgO를 만드는 반응성 있는 가벼운 금속이다.", "Kim loại nhẹ hoạt động, cháy với ngọn lửa trắng sáng tạo MgO."),
 13: ("Light metal protected by a thin oxide layer; amphoteric, reacting with both acids and strong bases.", "얇은 산화막으로 보호되는 가벼운 금속으로, 산과 강염기 모두와 반응하는 양쪽성을 띤다.", "Kim loại nhẹ được bảo vệ bởi lớp oxit mỏng; lưỡng tính, phản ứng với cả axit và bazơ mạnh."),
 14: ("Semiconductor metalloid that forms SiO2 and silicates, the main components of rocks.", "암석의 주성분인 SiO2와 규산염을 이루는 반도체 준금속이다.", "Á kim bán dẫn, tạo SiO2 và silicat – thành phần chính của đất đá."),
 15: ("Reactive nonmetal; white phosphorus ignites in air, and phosphates are essential to life (DNA, ATP).", "반응성 있는 비금속으로, 흰인은 공기 중에서 발화하며 인산염은 생명(DNA, ATP)에 필수적이다.", "Phi kim hoạt động; photpho trắng tự bốc cháy trong không khí, photphat cần thiết cho sự sống (ADN, ATP)."),
 16: ("Yellow nonmetal that burns with a blue flame to form SO2 and forms sulfides with metals.", "파란 불꽃을 내며 타서 SO2를 만들고 금속과 황화물을 만드는 노란색 비금속이다.", "Phi kim màu vàng, cháy với ngọn lửa xanh tạo SO2 và tạo sunfua với kim loại."),
 17: ("Toxic yellow-green gas and strong oxidizer that forms chloride salts such as NaCl.", "NaCl 같은 염화물을 만드는 독성의 황록색 기체이며 강한 산화제이다.", "Khí độc màu vàng lục, chất oxi hóa mạnh, tạo muối clorua như NaCl."),
 19: ("Soft alkali metal that reacts violently with water, producing KOH and hydrogen that may ignite.", "물과 격렬히 반응하여 KOH와 수소를 내며 불이 붙을 수 있는 무른 알칼리 금속이다.", "Kim loại kiềm mềm, phản ứng mãnh liệt với nước tạo KOH và hiđro có thể bốc cháy."),
 20: ("Reactive metal that reacts with water to form Ca(OH)2; key component of bones, shells and limestone.", "물과 반응해 Ca(OH)2를 만드는 반응성 금속으로, 뼈·조개껍데기·석회암의 주성분이다.", "Kim loại hoạt động, tác dụng với nước tạo Ca(OH)2; thành phần chính của xương, vỏ sò và đá vôi."),
 26: ("Common structural metal that rusts (forms hydrated Fe2O3) in moist air; main oxidation states +2 and +3.", "습한 공기에서 녹(수화된 Fe2O3)이 스는 대표적 구조용 금속으로, 주요 산화수는 +2와 +3이다.", "Kim loại kết cấu phổ biến, bị gỉ (Fe2O3 ngậm nước) trong không khí ẩm; số oxi hóa chính +2 và +3."),
 29: ("Excellent electrical conductor that slowly forms a green patina; forms blue Cu2+ compounds.", "전기 전도성이 뛰어나며 천천히 녹청이 생기고, 파란색 Cu2+ 화합물을 만든다.", "Dẫn điện rất tốt, dần tạo lớp gỉ xanh; tạo các hợp chất Cu2+ màu xanh lam."),
 30: ("Metal used to galvanize steel against corrosion; reacts with acids to release hydrogen.", "강철의 부식 방지(아연 도금)에 쓰이며 산과 반응하여 수소를 낸다.", "Kim loại dùng mạ thép chống ăn mòn; tác dụng với axit giải phóng hiđro."),
 35: ("Red-brown volatile liquid nonmetal with a choking odor; a strong oxidizer.", "자극적인 냄새가 나는 적갈색 휘발성 액체 비금속으로, 강한 산화제이다.", "Phi kim lỏng màu nâu đỏ, dễ bay hơi, mùi hắc; chất oxi hóa mạnh."),
 47: ("Noble metal with the highest electrical conductivity; tarnishes black with sulfur compounds.", "전기 전도도가 가장 높은 귀금속으로, 황 화합물과 만나면 검게 변색된다.", "Kim loại quý dẫn điện tốt nhất; bị xỉn đen khi gặp hợp chất lưu huỳnh."),
 53: ("Dark solid that sublimes to violet vapor; turns starch blue-black.", "승화하여 보라색 증기가 되는 짙은 색 고체로, 녹말을 청흑색으로 변화시킨다.", "Chất rắn màu tím đen, thăng hoa thành hơi màu tím; làm hồ tinh bột hóa xanh đen."),
 79: ("Very unreactive noble metal that does not tarnish; dissolves only in aqua regia.", "변색되지 않는 매우 안정한 귀금속으로, 왕수에만 녹는다.", "Kim loại quý rất kém hoạt động, không bị xỉn; chỉ tan trong nước cường toan."),
 80: ("Only metal that is liquid at room temperature; its vapor and compounds are toxic.", "상온에서 액체인 유일한 금속으로, 증기와 화합물은 독성이 있다.", "Kim loại duy nhất ở thể lỏng ở nhiệt độ phòng; hơi và hợp chất của nó độc."),
 82: ("Dense, soft metal resistant to corrosion; toxic to humans.", "부식에 강한 밀도가 크고 무른 금속으로, 사람에게 유독하다.", "Kim loại nặng, mềm, chống ăn mòn; độc đối với con người."),
 92: ("Dense radioactive metal; uranium-235 undergoes nuclear fission and is used as nuclear fuel.", "밀도가 큰 방사성 금속으로, 우라늄-235는 핵분열을 하여 핵연료로 쓰인다.", "Kim loại phóng xạ nặng; urani-235 phân hạch hạt nhân, dùng làm nhiên liệu hạt nhân."),
}
CATP = {
 "alkali_metal": ("Soft, highly reactive alkali metal that reacts vigorously with water to form a hydroxide and hydrogen gas.", "무르고 반응성이 매우 큰 알칼리 금속으로, 물과 격렬히 반응하여 수산화물과 수소 기체를 만든다.", "Kim loại kiềm mềm, rất hoạt động, phản ứng mạnh với nước tạo hiđroxit và khí hiđro."),
 "alkaline_earth_metal": ("Reactive alkaline earth metal that forms +2 ions and basic oxides.", "+2 이온과 염기성 산화물을 만드는 반응성 있는 알칼리 토금속이다.", "Kim loại kiềm thổ hoạt động, tạo ion +2 và oxit bazơ."),
 "transition_metal": ("Transition metal with variable oxidation states that often forms colored compounds and complexes.", "다양한 산화수를 가지며 흔히 색을 띤 화합물과 착물을 만드는 전이 금속이다.", "Kim loại chuyển tiếp có nhiều số oxi hóa, thường tạo hợp chất và phức chất có màu."),
 "post_transition_metal": ("Relatively soft metal with low melting point whose oxides are often amphoteric.", "녹는점이 비교적 낮고 무른 금속으로, 산화물은 흔히 양쪽성을 띤다.", "Kim loại tương đối mềm, nhiệt độ nóng chảy thấp, oxit thường lưỡng tính."),
 "metalloid": ("Metalloid with properties between metals and nonmetals; often a semiconductor.", "금속과 비금속의 중간 성질을 가진 준금속으로, 흔히 반도체이다.", "Á kim có tính chất trung gian giữa kim loại và phi kim; thường là chất bán dẫn."),
 "nonmetal": ("Nonmetal that forms covalent compounds and acidic oxides.", "공유 결합 화합물과 산성 산화물을 만드는 비금속이다.", "Phi kim tạo hợp chất cộng hóa trị và oxit axit."),
 "halogen": ("Reactive halogen that gains one electron to form halide (−1) salts with metals.", "전자 하나를 얻어 금속과 할로젠화물(−1) 염을 만드는 반응성 있는 할로젠이다.", "Halogen hoạt động, nhận một electron tạo muối halogenua (−1) với kim loại."),
 "noble_gas": ("Very unreactive noble gas with a full valence shell; forms few or no compounds.", "원자가 껍질이 채워져 매우 안정한 비활성 기체로, 화합물을 거의 만들지 않는다.", "Khí hiếm rất kém hoạt động do lớp vỏ hóa trị bão hòa; hầu như không tạo hợp chất."),
 "lanthanide": ("Reactive lanthanide (rare-earth) metal that typically forms +3 ions and tarnishes in air.", "주로 +3 이온을 만들고 공기 중에서 변색되는 반응성 있는 란타넘족(희토류) 금속이다.", "Kim loại họ lantan (đất hiếm) hoạt động, thường tạo ion +3 và bị xỉn trong không khí."),
 "actinide": ("Radioactive actinide metal; handle only under strict radiation safety controls.", "방사성 악티늄족 금속으로, 엄격한 방사선 안전 관리 하에서만 다룬다.", "Kim loại họ actini có tính phóng xạ; chỉ được xử lý dưới kiểm soát an toàn bức xạ nghiêm ngặt."),
}
RADIO = ("Radioactive element with no stable isotopes; ", "안정 동위 원소가 없는 방사성 원소이다. ", "Nguyên tố phóng xạ, không có đồng vị bền; ")
SUPER = ("Synthetic, extremely short-lived element; its chemistry is largely unknown.", "인공적으로 합성된 매우 수명이 짧은 원소로, 화학적 성질은 대부분 알려져 있지 않다.", "Nguyên tố nhân tạo, tồn tại cực ngắn; tính chất hóa học phần lớn chưa được biết.")

def props(z, cat):
    if z >= 100: return SUPER
    if z in P: return P[z]
    en, ko, vi = CATP[cat]
    if z in LONGEST_LIVED and cat != "actinide":
        en = RADIO[0] + en[0].lower() + en[1:]; ko = RADIO[1] + ko; vi = RADIO[2] + vi[0].lower() + vi[1:]
    return en, ko, vi

def discovery(e):
    d = (e.discoverers or "").strip()
    if "ancient" in d.lower():
        return {"year": None, "ancient": True, "by": None}
    d = d.replace("Priestly", "Priestley").replace("Ramsey", "Ramsay").replace("Émillo", "Emilio")
    by = "; ".join(p.strip() for p in re.split(r",| and ", d) if p.strip()) or None
    return {"year": e.discovery_year, "ancient": False, "by": by}

def build():
    out = []
    for z in range(1, 119):
        e = element(z)
        cat = CAT[z]
        conf = dict(e.ec.conf)
        full = fmt(madelung(conf))
        core = next(((cz, s) for cz, s in NOBLE if cz < z), None)
        if core:
            cconf = dict(element(core[0]).ec.conf)
            rest = {k: v - cconf.get(k, 0) for k, v in conf.items() if v - cconf.get(k, 0) > 0}
            short = f"[{core[1]}] " + fmt(madelung(rest))
        else:
            short = full
        shells = list(e.ec.electrons_per_shell().values())
        if z in LONGEST_LIVED:
            mass, est, mnum = float(LONGEST_LIVED[z]), True, LONGEST_LIVED[z]
        else:
            mass, est, mnum = ABRIDGED_OVERRIDE.get(z, sig(e.atomic_weight)), False, e.mass_number
            if z in (90, 92): mnum = {90: 232, 92: 238}[z]
            if z == 91: mnum = 231
            if z == 83: mnum = 209
        superheavy = z >= 100
        mp, bp, dens = e.melting_point, e.boiling_point, e.density
        if z in ALLOTROPE_MPBP: mp, bp = ALLOTROPE_MPBP[z]
        if superheavy: mp = bp = dens = None
        if superheavy: phase = "unknown"
        elif z == 6 or (mp and mp > 273.15): phase = "solid"
        elif bp and bp < 273.15: phase = "gas"
        elif mp is not None: phase = "liquid"
        else: phase = "unknown"
        en = e.electronegativity_pauling()
        if superheavy: en = None
        grp = None if cat in ("lanthanide", "actinide") else e.group_id
        ox = OX_OVERRIDE.get(z, sorted(e.oxistates or []))
        en_s, ko_s, vi_s = props(z, cat)
        out.append({
            "atomic_number": z, "symbol": e.symbol,
            "name": {"en": e.name, "ko": KO[z - 1], "vi": VI[z - 1]},
            "atomic_mass": mass, "atomic_mass_is_estimate": est,
            "category": cat, "period": e.period, "group": grp, "block": e.block,
            "electron_configuration": short, "electron_configuration_full": full,
            "shells": shells, "mass_number_common": mnum, "oxidation_states": ox,
            "phase_stp": phase,
            "density_g_cm3": None if dens is None else round(dens, 6),
            "melting_point_k": None if mp is None else round(mp, 2),
            "boiling_point_k": None if bp is None else round(bp, 2),
            "electronegativity_pauling": en,
            "discovery": discovery(e),
            "chemical_properties": {"en": en_s, "ko": ko_s, "vi": vi_s},
        })
    return out

def validate(els):
    assert len(KO) == 118 and len(VI) == 118, (len(KO), len(VI))
    assert len(els) == 118
    assert [x["atomic_number"] for x in els] == list(range(1, 119))
    assert len({x["symbol"] for x in els}) == 118
    for x in els:
        assert sum(x["shells"]) == x["atomic_number"], x["symbol"]
        assert all(x["name"][k] for k in ("en", "ko", "vi")), x["symbol"]
        assert x["block"] in "spdf" and x["phase_stp"] in ("solid", "liquid", "gas", "unknown")
    print("VALIDATION OK: 118 elements, contiguous Z, unique symbols, shells sum == Z, names present")

if __name__ == "__main__":
    els = build(); validate(els)
    data = {"source": {
        "name": "ChemVision AI periodic table dataset",
        "references": ["IUPAC CIAAW standard atomic weights (abridged/conventional values)",
                       f"mendeleev python package v{version('mendeleev')} (MIT)",
                       "Korean Chemical Society (대한화학회) element names, 2014 revision",
                       "Vietnamese secondary-school chemistry textbook naming conventions"],
        "generated": "2026-12-08",
        "license_note": "Physical data derived from the MIT-licensed mendeleev package (which compiles public scientific data); names, categories and descriptions curated by the ChemVision AI project. Values are for education; verify critical values against primary sources."},
        "elements": els}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for s in ("H", "O", "Na", "Cl", "Fe", "U", "Og"):
        x = next(e for e in els if e["symbol"] == s)
        print(json.dumps({k: x[k] for k in ("symbol", "name", "atomic_mass", "category", "group", "electron_configuration", "shells", "oxidation_states", "phase_stp", "melting_point_k", "discovery")}, ensure_ascii=False))
    print("wrote", OUT)
