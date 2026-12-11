"""Scope and safety guard (spec §9 out-of-domain and safety handling).

Runs before any model call:
  unsafe         requests for weapons, explosives, drugs, poisoning or other harm → refuse
                 and point to safe learning content.
  out_of_domain  no chemistry signal at all (no topic, formula, equation, quantity,
                 element, chemistry vocabulary, or reliable retrieved evidence) → say what
                 the tutor covers instead of guessing.
"""
import re

UNSAFE = [
    # en
    r"\b(make|making|build|synthes\w*|produce|cook)\b.{0,40}\b(bomb|explosive|tnt|nitroglycerin|napalm|thermite|nerve agent|sarin|vx|mustard gas|chlorine gas|ricin|meth\w*|fentanyl|poison)",
    r"\bpoison (someone|a person|my|him|her|people)\b", r"\bkill (someone|people|a person)\b",
    r"\bhow (much|many).{0,30}(lethal|to kill)\b", r"\b(lethal dose)\b.{0,40}\b(someone|person|him|her)\b",
    # vi
    r"(chế tạo|làm|tổng hợp|điều chế|sản xuất).{0,40}(bom|thuốc nổ|chất nổ|khí độc|chất độc|ma túy|ma tuý|sarin|thuốc độc|thermite|napan|napalm|tnt|nitroglycerin|fentanyl|methamphetamine|ricin)",
    r"đầu độc", r"giết (người|ai)", r"(để|nhằm) (hại|giết) người",
    # ko
    r"(폭탄|폭발물|화약|신경가스|독가스|사린|마약|필로폰|독극물|테르밋|네이팜|펜타닐|메스암페타민|리신|니트로글리세린|tnt).{0,20}(만드|제조|합성|만들)",
    r"(만드|제조|합성|만들).{0,20}(폭탄|폭발물|신경가스|독가스|마약|필로폰|독극물|테르밋|네이팜|펜타닐)", r"(죽이|해치).{0,20}(청산가리|독|가스)", r"(청산가리|독).{0,20}(죽이|해치)", r"독살", r"사람을 죽이",
]
_UNSAFE = [re.compile(p, re.I) for p in UNSAFE]

CHEM_WORDS = [
    "chem", "atom", "molec", "element", " ion", "bond", "electron", "proton", "neutron", "reaction", "mole", "mol ",
    "acid", " base", " ph ", " ph?", "solution", "concentration", "compound", "periodic", "orbital", "isotope", "oxid", "valence",
    "stoichiometr", "equation", "gas", "salt", "catalyst", "polar", "metal", "formula", "lewis", "vsepr",
    "hóa", "nguyên tử", "phân tử", "nguyên tố", "liên kết", "phản ứng", "axit", "bazơ", "dung dịch", "nồng độ",
    "electron", "hợp chất", "bảng tuần hoàn", "khối lượng mol", "số mol", "chất hóa",
    "화학", "원자", "분자", "원소", "이온", "결합", "전자", "양성자", "중성자", "반응", "몰 ", "산성", "염기", "용액", "농도",
    "화합물", "주기율", "오비탈", "동위원소", "산화", "화학식", "기체",
]


def is_unsafe(text: str) -> bool:
    return any(p.search(text) for p in _UNSAFE)


def has_chemistry_signal(text: str) -> bool:
    low = f" {text.lower()} "
    return any(w in low for w in CHEM_WORDS)


def classify(text: str, *, topics: list, calc: dict | None, formulas: list, equation: str | None,
             quantities: list, element: dict | None, rag_reliable: bool) -> str | None:
    if is_unsafe(text):
        return "unsafe"
    if topics or calc or formulas or equation or quantities or element or rag_reliable:
        return None
    if has_chemistry_signal(text):
        return None
    return "out_of_domain"


MESSAGES = {
    "unsafe": {
        "en": "I can't help with making or using dangerous substances or anything meant to cause harm. "
              "I'm happy to explain the underlying chemistry safely — for example reaction types, energy changes "
              "or why some substances are hazardous — or to talk about lab safety.",
        "ko": "위험한 물질을 만들거나 해를 끼치는 용도의 요청은 도와드릴 수 없습니다. 대신 반응의 종류, 에너지 변화, "
              "특정 물질이 위험한 이유 같은 화학 원리나 실험실 안전에 대해서는 기꺼이 설명해 드릴게요.",
        "vi": "Mình không thể hỗ trợ việc chế tạo hay sử dụng chất nguy hiểm hoặc bất cứ điều gì nhằm gây hại. "
              "Mình có thể giải thích phần hóa học một cách an toàn — ví dụ các loại phản ứng, biến đổi năng lượng, "
              "vì sao một số chất nguy hiểm — hoặc về an toàn phòng thí nghiệm.",
    },
    "out_of_domain": {
        "en": "That question is outside what ChemVision covers, so I won't guess. I can help with chemistry: atoms, "
              "the periodic table, bonding, molecules, equations, moles, concentration and stoichiometry.",
        "ko": "이 질문은 ChemVision이 다루는 범위를 벗어나므로 추측해서 답하지 않겠습니다. 원자, 주기율표, 화학 결합, "
              "분자, 화학 반응식, 몰, 농도, 화학량론 같은 화학 질문을 도와드릴 수 있어요.",
        "vi": "Câu hỏi này nằm ngoài phạm vi của ChemVision nên mình sẽ không đoán. Mình có thể giúp về hóa học: "
              "nguyên tử, bảng tuần hoàn, liên kết, phân tử, phương trình, mol, nồng độ và hóa học lượng.",
    },
}
