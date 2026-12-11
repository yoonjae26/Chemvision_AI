"""Localized fixed strings used by the offline (verified-content) AI mode."""

STEP = {
    "step.element_contribution": {"en": "Contribution of {symbol}", "ko": "{symbol}의 기여", "vi": "Đóng góp của {symbol}"},
    "step.sum_molar_mass": {"en": "Add all contributions: M = Σ(atomic mass × count)", "ko": "모든 기여를 더합니다: M = Σ(원자량 × 개수)", "vi": "Cộng tất cả đóng góp: M = Σ(nguyên tử khối × số nguyên tử)"},
    "step.molar_mass": {"en": "Molar mass of {formula}", "ko": "{formula}의 몰질량", "vi": "Khối lượng mol của {formula}"},
    "step.convert_mass": {"en": "Convert the mass to grams", "ko": "질량을 그램으로 변환", "vi": "Đổi khối lượng sang gam"},
    "step.convert_mass_out": {"en": "Convert to the requested mass unit", "ko": "요청한 질량 단위로 변환", "vi": "Đổi sang đơn vị khối lượng yêu cầu"},
    "step.divide_mass": {"en": "Divide mass by molar mass: n = m / M", "ko": "질량을 몰질량으로 나눕니다: n = m / M", "vi": "Chia khối lượng cho khối lượng mol: n = m / M"},
    "step.particles": {"en": "Number of particles: N = n × NA", "ko": "입자 수: N = n × NA", "vi": "Số hạt: N = n × NA"},
    "step.convert_amount": {"en": "Convert the amount to mol", "ko": "물질의 양을 mol로 변환", "vi": "Đổi lượng chất sang mol"},
    "step.multiply_moles": {"en": "Multiply moles by molar mass: m = n × M", "ko": "몰수에 몰질량을 곱합니다: m = n × M", "vi": "Nhân số mol với khối lượng mol: m = n × M"},
    "step.atoms_per_particle": {"en": "Count atoms: each {formula} contains {count} atoms", "ko": "원자 수: {formula} 하나에 원자 {count}개", "vi": "Đếm nguyên tử: mỗi {formula} có {count} nguyên tử"},
    "step.particles_to_moles": {"en": "Divide particles by Avogadro's constant: n = N / NA", "ko": "입자 수를 아보가드로 수로 나눕니다: n = N / NA", "vi": "Chia số hạt cho hằng số Avogadro: n = N / NA"},
    "step.convert_volume": {"en": "Convert the volume to liters", "ko": "부피를 리터로 변환", "vi": "Đổi thể tích sang lít"},
    "step.concentration": {"en": "Divide moles by volume in liters: C = n / V", "ko": "몰수를 리터 단위 부피로 나눕니다: C = n / V", "vi": "Chia số mol cho thể tích (lít): C = n / V"},
    "step.mole_ratio": {"en": "Use the mole ratio from the balanced equation", "ko": "균형 반응식의 몰비를 이용", "vi": "Dùng tỉ lệ mol từ phương trình đã cân bằng"},
    "step.eq_parse": {"en": "Identify reactants and products", "ko": "반응물과 생성물 확인", "vi": "Xác định chất phản ứng và sản phẩm"},
    "step.eq_elements": {"en": "List every element and count atoms on both sides", "ko": "각 원소의 원자 수를 양쪽에서 셉니다", "vi": "Liệt kê nguyên tố và đếm số nguyên tử hai vế"},
    "step.eq_solve": {"en": "Find the smallest whole-number coefficients that conserve every element", "ko": "모든 원소가 보존되는 가장 작은 정수 계수를 찾습니다", "vi": "Tìm hệ số nguyên nhỏ nhất bảo toàn mọi nguyên tố"},
    "step.eq_check": {"en": "Check conservation of atoms", "ko": "원자 보존 확인", "vi": "Kiểm tra bảo toàn nguyên tử"},
}

T = {
    "calc_intro": {
        "en": "The Chemistry Engine calculated this result: {result}.",
        "ko": "화학 엔진이 계산한 결과: {result}.",
        "vi": "Chemistry Engine đã tính được kết quả: {result}.",
    },
    "calc_concept": {
        "en": "Formula used: {formula}. Numbers come from IUPAC standard atomic weights and exact decimal arithmetic.",
        "ko": "사용한 공식: {formula}. 수치는 IUPAC 표준 원자량과 정확한 십진 연산으로 계산되었습니다.",
        "vi": "Công thức sử dụng: {formula}. Các số liệu dựa trên nguyên tử khối chuẩn IUPAC và phép tính thập phân chính xác.",
    },
    "eq_intro": {
        "en": "Balanced equation: {eq}.",
        "ko": "균형 맞춘 반응식: {eq}.",
        "vi": "Phương trình đã cân bằng: {eq}.",
    },
    "eq_concept": {
        "en": "Atoms are neither created nor destroyed in a chemical reaction, so each element must have the same number of atoms on both sides. Only coefficients change — never the subscripts inside a formula.",
        "ko": "화학 반응에서 원자는 생성되거나 소멸되지 않으므로, 각 원소의 원자 수가 양쪽에서 같아야 합니다. 계수만 바꾸고 화학식의 아래 첨자는 절대 바꾸지 않습니다.",
        "vi": "Trong phản ứng hóa học, nguyên tử không tự sinh ra hay mất đi, nên số nguyên tử mỗi nguyên tố ở hai vế phải bằng nhau. Chỉ thay đổi hệ số, không bao giờ thay đổi chỉ số trong công thức.",
    },
    "eq_feasibility": {
        "en": "Balancing shows conservation of atoms only; it does not prove the reaction actually happens under given conditions.",
        "ko": "균형 맞추기는 원자 보존만 보여 줄 뿐, 실제로 그 조건에서 반응이 일어난다는 증거는 아닙니다.",
        "vi": "Việc cân bằng chỉ thể hiện sự bảo toàn nguyên tử; nó không chứng minh phản ứng thực sự xảy ra trong điều kiện đã cho.",
    },
    "eq_verified": {
        "en": "This reaction is in ChemVision's curated library ({type}). Conditions: {conditions}.",
        "ko": "이 반응은 ChemVision 검증 라이브러리에 있습니다({type}). 조건: {conditions}.",
        "vi": "Phản ứng này có trong thư viện đã kiểm chứng của ChemVision ({type}). Điều kiện: {conditions}.",
    },
    "eq_misconception": {
        "en": "Changing subscripts (e.g. writing H2O2 instead of 2H2O) changes the substance itself — it is not balancing.",
        "ko": "아래 첨자를 바꾸면(예: 2H2O 대신 H2O2) 물질 자체가 바뀝니다. 이것은 균형 맞추기가 아닙니다.",
        "vi": "Thay đổi chỉ số (ví dụ viết H2O2 thay vì 2H2O) làm thay đổi chính chất đó — đó không phải là cân bằng.",
    },
    "eq_followup": {
        "en": "Can you verify the atom count for each element in the balanced equation yourself?",
        "ko": "균형 맞춘 반응식에서 각 원소의 원자 수를 직접 확인해 볼 수 있나요?",
        "vi": "Bạn có thể tự kiểm tra số nguyên tử của từng nguyên tố trong phương trình đã cân bằng không?",
    },
    "calc_misconception": {
        "en": "Mass and amount of substance are different quantities: 1 g of different substances contains different numbers of moles because their molar masses differ.",
        "ko": "질량과 물질의 양은 다른 물리량입니다. 물질마다 몰질량이 다르므로 같은 1 g이라도 몰수가 다릅니다.",
        "vi": "Khối lượng và lượng chất là hai đại lượng khác nhau: 1 g của các chất khác nhau chứa số mol khác nhau vì khối lượng mol khác nhau.",
    },
    "calc_followup": {
        "en": "What would happen to the number of moles if you doubled the mass?",
        "ko": "질량을 두 배로 늘리면 몰수는 어떻게 될까요?",
        "vi": "Nếu tăng gấp đôi khối lượng thì số mol sẽ thay đổi thế nào?",
    },
    "no_source": {
        "en": "I could not find verified ChemVision content that matches this question, so I won't guess.",
        "ko": "이 질문과 일치하는 ChemVision 검증 자료를 찾지 못해 추측하지 않겠습니다.",
        "vi": "Mình không tìm thấy nội dung đã kiểm chứng của ChemVision phù hợp với câu hỏi này, nên sẽ không đoán.",
    },
    "no_source_hint": {
        "en": "Try asking about one of these topics: {topics}. You can also give a formula and quantity, e.g. \"How many moles are in 36 g of H2O?\"",
        "ko": "다음 주제 중 하나를 물어보세요: {topics}. 화학식과 양을 함께 입력할 수도 있습니다. 예: \"H2O 36 g은 몇 몰인가요?\"",
        "vi": "Hãy thử hỏi về một trong các chủ đề: {topics}. Bạn cũng có thể nhập công thức và lượng chất, ví dụ: \"36 g H2O là bao nhiêu mol?\"",
    },
    "uncertainty_offline": {
        "en": "Offline mode: answer assembled from verified ChemVision content only; free-form questions outside it cannot be answered.",
        "ko": "오프라인 모드: ChemVision 검증 자료로만 구성한 답변이며, 범위를 벗어난 질문에는 답할 수 없습니다.",
        "vi": "Chế độ ngoại tuyến: câu trả lời chỉ được tổng hợp từ nội dung đã kiểm chứng của ChemVision; không thể trả lời câu hỏi ngoài phạm vi.",
    },
    "molecule_intro": {
        "en": "{name} ({formula}), molar mass {mm} g/mol. {desc}",
        "ko": "{name}({formula}), 몰질량 {mm} g/mol. {desc}",
        "vi": "{name} ({formula}), khối lượng mol {mm} g/mol. {desc}",
    },
    "formula_intro": {
        "en": "{formula} contains {atoms}. Its molar mass is {mm} g/mol.",
        "ko": "{formula}에는 {atoms}이(가) 있습니다. 몰질량은 {mm} g/mol입니다.",
        "vi": "{formula} gồm {atoms}. Khối lượng mol là {mm} g/mol.",
    },
    "element_intro": {
        "en": "{name} ({symbol}) is element number {z}: a {category} in period {period}{group}. Its standard atomic weight is {mass}.",
        "ko": "{name}({symbol})은(는) 원자 번호 {z}번 원소로, {period}주기{group}에 있는 {category}입니다. 표준 원자량은 {mass}입니다.",
        "vi": "{name} ({symbol}) là nguyên tố số {z}: thuộc nhóm {category}, chu kì {period}{group}. Nguyên tử khối chuẩn là {mass}.",
    },
    "element_concept": {
        "en": "A neutral {symbol} atom has {z} protons and {z} electrons, arranged in shells {shells}. Electron configuration: {config}. The outer electrons ({valence}) largely determine its chemical behaviour.",
        "ko": "중성 {symbol} 원자는 양성자 {z}개와 전자 {z}개를 가지며, 전자 껍질 배치는 {shells}입니다. 전자 배치: {config}. 가장 바깥 껍질의 전자({valence}개)가 화학적 성질을 주로 결정합니다.",
        "vi": "Nguyên tử {symbol} trung hòa có {z} proton và {z} electron, phân bố theo các lớp {shells}. Cấu hình electron: {config}. Các electron lớp ngoài cùng ({valence}) quyết định phần lớn tính chất hóa học.",
    },
    "element_example": {
        "en": "Common oxidation states: {ox}.", "ko": "일반적인 산화수: {ox}.", "vi": "Số oxi hóa thường gặp: {ox}.",
    },
    "element_followup": {
        "en": "Why do elements in the same group have similar chemical properties?",
        "ko": "같은 족 원소들은 왜 화학적 성질이 비슷할까요?",
        "vi": "Vì sao các nguyên tố cùng nhóm có tính chất hóa học tương tự nhau?",
    },
    "element_group": {"en": ", group {g}", "ko": " {g}족", "vi": ", nhóm {g}"},
    "practice_intro": {
        "en": "Here is a practice question for you:",
        "ko": "연습 문제입니다:",
        "vi": "Đây là một câu hỏi luyện tập cho bạn:",
    },
    "practice_followup": {
        "en": "Open Practice to submit your answer and get feedback.",
        "ko": "연습 화면에서 답을 제출하고 피드백을 받아 보세요.",
        "vi": "Mở mục Luyện tập để nộp câu trả lời và nhận phản hồi.",
    },
}


def t(key: str, lang: str, **kw) -> str:
    table = T[key]
    return table.get(lang, table["en"]).format(**kw)


def step_text(step: dict, lang: str) -> str:
    tpl = STEP.get(step.get("key", ""), {}).get(lang)
    desc = tpl.format(**{k: v for k, v in step.get("params", {}).items()}) if tpl else step.get("description", "")
    expr = step.get("expression", "")
    return f"{desc}: {expr}" if expr else desc
