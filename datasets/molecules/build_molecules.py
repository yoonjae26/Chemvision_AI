"""Build datasets/molecules/molecules.json from PubChem 3D conformers.

Run:  python build_molecules.py
Source: PubChem PUG REST (https://pubchem.ncbi.nlm.nih.gov/) — public domain data
(NCBI/NLM). 3D coordinates are PubChem computed conformers (MMFF94s), i.e. they are
computationally generated models, not experimental crystal structures.

NaCl has no PubChem 3D conformer (it is an ionic lattice, not a discrete molecule),
so a single Na+ Cl- ion pair is written by hand with the gas-phase NaCl bond length
(2.361 Å) and flagged as an illustrative model.
"""
import json
import time
import urllib.request
from pathlib import Path

OUT = Path(__file__).with_name("molecules.json")
API = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

MOLECULES = [
    # id, cid, formula, names, smiles, educational description (en/ko/vi)
    ("h2o", 962, "H2O", {"en": "Water", "ko": "물", "vi": "Nước"}, "O",
     {"en": "Bent molecule (about 104.5°) because oxygen has two lone pairs; it is polar and forms hydrogen bonds.",
      "ko": "산소의 비공유 전자쌍 2개 때문에 굽은형(약 104.5°) 구조를 가지며, 극성 분자로 수소 결합을 형성합니다.",
      "vi": "Phân tử có dạng góc (khoảng 104,5°) do oxi có hai cặp electron không liên kết; phân tử phân cực và tạo liên kết hiđro."}),
    ("co2", 280, "CO2", {"en": "Carbon dioxide", "ko": "이산화 탄소", "vi": "Cacbon đioxit"}, "C(=O)=O",
     {"en": "Linear molecule with two C=O double bonds; the bond dipoles cancel, so the molecule is non-polar.",
      "ko": "C=O 이중 결합 2개를 가진 직선형 분자로, 결합 쌍극자가 상쇄되어 무극성입니다.",
      "vi": "Phân tử thẳng với hai liên kết đôi C=O; các mômen lưỡng cực triệt tiêu nên phân tử không phân cực."}),
    ("o2", 977, "O2", {"en": "Oxygen", "ko": "산소", "vi": "Khí oxi"}, "O=O",
     {"en": "Diatomic molecule with a double bond (bond order 2). Molecular orbital theory explains why O2 is paramagnetic.",
      "ko": "이중 결합(결합 차수 2)을 가진 이원자 분자입니다. 분자 궤도 이론은 O2가 상자성인 이유를 설명합니다.",
      "vi": "Phân tử hai nguyên tử với liên kết đôi (bậc liên kết 2). Thuyết orbital phân tử giải thích vì sao O2 thuận từ."}),
    ("n2", 947, "N2", {"en": "Nitrogen", "ko": "질소", "vi": "Khí nitơ"}, "N#N",
     {"en": "Diatomic molecule with a very strong triple bond, which makes N2 relatively unreactive.",
      "ko": "매우 강한 삼중 결합을 가진 이원자 분자로, 그래서 N2는 반응성이 비교적 낮습니다.",
      "vi": "Phân tử hai nguyên tử với liên kết ba rất bền nên N2 khá trơ."}),
    ("h2", 783, "H2", {"en": "Hydrogen", "ko": "수소", "vi": "Khí hiđro"}, "[HH]",
     {"en": "The simplest molecule: two hydrogen atoms sharing one pair of electrons (single covalent bond).",
      "ko": "가장 간단한 분자로, 두 수소 원자가 전자쌍 하나를 공유합니다(단일 공유 결합).",
      "vi": "Phân tử đơn giản nhất: hai nguyên tử hiđro dùng chung một cặp electron (liên kết cộng hóa trị đơn)."}),
    ("nh3", 222, "NH3", {"en": "Ammonia", "ko": "암모니아", "vi": "Amoniac"}, "N",
     {"en": "Trigonal pyramidal molecule (about 107°) because nitrogen has one lone pair; it is a weak base.",
      "ko": "질소의 비공유 전자쌍 1개 때문에 삼각뿔형(약 107°) 구조를 가지며, 약염기입니다.",
      "vi": "Phân tử dạng chóp tam giác (khoảng 107°) do nitơ có một cặp electron không liên kết; là một bazơ yếu."}),
    ("ch4", 297, "CH4", {"en": "Methane", "ko": "메테인", "vi": "Metan"}, "C",
     {"en": "Tetrahedral molecule with H–C–H angles of about 109.5°; the main component of natural gas.",
      "ko": "H–C–H 결합각이 약 109.5°인 정사면체 분자로, 천연가스의 주성분입니다.",
      "vi": "Phân tử tứ diện đều với góc H–C–H khoảng 109,5°; thành phần chính của khí thiên nhiên."}),
    ("c2h5oh", 702, "C2H5OH", {"en": "Ethanol", "ko": "에탄올", "vi": "Etanol"}, "CCO",
     {"en": "Contains a hydroxyl (–OH) group, so it is polar and mixes with water through hydrogen bonding.",
      "ko": "하이드록시기(–OH)를 가져 극성이며, 수소 결합으로 물과 잘 섞입니다.",
      "vi": "Có nhóm hiđroxyl (–OH) nên phân cực và tan tốt trong nước nhờ liên kết hiđro."}),
    ("c6h12o6", 5793, "C6H12O6", {"en": "Glucose", "ko": "포도당", "vi": "Glucozơ"}, "C(C1C(C(C(C(O1)O)O)O)O)O",
     {"en": "A sugar that exists mainly as a six-membered ring in water; a primary energy source for cells.",
      "ko": "물속에서 주로 6원자 고리 형태로 존재하는 당으로, 세포의 주요 에너지원입니다.",
      "vi": "Một loại đường tồn tại chủ yếu ở dạng vòng sáu cạnh trong nước; nguồn năng lượng chính của tế bào."}),
    ("hcl", 313, "HCl", {"en": "Hydrogen chloride", "ko": "염화 수소", "vi": "Hiđro clorua"}, "Cl",
     {"en": "Polar diatomic molecule; dissolved in water it forms hydrochloric acid, a strong acid.",
      "ko": "극성 이원자 분자로, 물에 녹으면 강산인 염산이 됩니다.",
      "vi": "Phân tử hai nguyên tử phân cực; tan trong nước tạo axit clohiđric, một axit mạnh."}),
    ("h2so4", 1118, "H2SO4", {"en": "Sulfuric acid", "ko": "황산", "vi": "Axit sunfuric"}, "OS(=O)(=O)O",
     {"en": "Sulfur is surrounded tetrahedrally by four oxygen atoms; a strong diprotic acid.",
      "ko": "황 원자가 네 개의 산소 원자에 사면체로 둘러싸여 있으며, 2가 강산입니다.",
      "vi": "Nguyên tử lưu huỳnh được bao quanh bởi bốn nguyên tử oxi theo dạng tứ diện; là axit mạnh hai nấc."}),
    ("ch3cooh", 176, "CH3COOH", {"en": "Acetic acid", "ko": "아세트산", "vi": "Axit axetic"}, "CC(=O)O",
     {"en": "A carboxylic acid (–COOH); the weak acid that gives vinegar its sour taste.",
      "ko": "카복실산(–COOH)으로, 식초의 신맛을 내는 약산입니다.",
      "vi": "Một axit cacboxylic (–COOH); axit yếu tạo vị chua của giấm."}),
]

NACL = {
    "id": "nacl", "pubchem_cid": 5234, "formula": "NaCl",
    "name": {"en": "Sodium chloride", "ko": "염화 소듐", "vi": "Natri clorua"},
    "smiles": "[Na+].[Cl-]",
    "description": {
        "en": "An ionic compound. In a solid it forms a cubic lattice of Na+ and Cl- ions; there is no discrete NaCl molecule. The model shows one ion pair only.",
        "ko": "이온 화합물입니다. 고체에서는 Na+와 Cl- 이온이 입방 격자를 이루며, 독립된 NaCl 분자는 없습니다. 모델은 이온쌍 하나만 보여 줍니다.",
        "vi": "Hợp chất ion. Ở trạng thái rắn, các ion Na+ và Cl- tạo mạng tinh thể lập phương; không có phân tử NaCl riêng lẻ. Mô hình chỉ biểu diễn một cặp ion."},
    "atoms": [{"element": "Na", "x": -1.1805, "y": 0.0, "z": 0.0, "charge": 1},
              {"element": "Cl", "x": 1.1805, "y": 0.0, "z": 0.0, "charge": -1}],
    "bonds": [{"a": 0, "b": 1, "order": 1, "ionic": True}],
    "structure_type": "illustrative",
    "structure_note": "Hand-built ion pair at the gas-phase Na–Cl distance (2.361 Å). Illustrative model, not a lattice structure.",
    "source": {"name": "PubChem CID 5234 (identifiers); NIST CCCBDB (gas-phase bond length)", "license": "Public domain (NCBI); NIST public data"},
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "chemvision-dataset-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def parse_sdf(sdf: str):
    lines = sdf.splitlines()
    counts = lines[3]
    n_atoms, n_bonds = int(counts[0:3]), int(counts[3:6])
    atoms, bonds = [], []
    for ln in lines[4:4 + n_atoms]:
        atoms.append({"element": ln[31:34].strip(), "x": float(ln[0:10]), "y": float(ln[10:20]), "z": float(ln[20:30])})
    for ln in lines[4 + n_atoms:4 + n_atoms + n_bonds]:
        bonds.append({"a": int(ln[0:3]) - 1, "b": int(ln[3:6]) - 1, "order": int(ln[6:9])})
    return atoms, bonds


def main():
    out = []
    for mid, cid, formula, name, smiles, desc in MOLECULES:
        try:
            sdf = fetch(f"{API}/compound/cid/{cid}/SDF?record_type=3d")
            stype, note = "computed_3d", "PubChem computed 3D conformer (MMFF94s). Computationally generated model."
        except Exception:
            # Diatomics etc. may lack a 3D record; fall back to 2D record and flag it.
            sdf = fetch(f"{API}/compound/cid/{cid}/SDF")
            stype, note = "2d_layout", "PubChem 2D depiction coordinates (no 3D record available). Geometry not to scale."
        atoms, bonds = parse_sdf(sdf)
        if mid == "h2":
            # No 3D record for H2: use the experimental bond length 0.741 Å (NIST CCCBDB).
            atoms[0].update(x=-0.3705, y=0.0, z=0.0)
            atoms[1].update(x=0.3705, y=0.0, z=0.0)
            stype, note = "experimental_geometry", "Bond length 0.741 Å from NIST CCCBDB (PubChem has no 3D record for H2)."
        # centre the molecule
        for ax in "xyz":
            c = sum(a[ax] for a in atoms) / len(atoms)
            for a in atoms:
                a[ax] = round(a[ax] - c, 4)
        out.append({"id": mid, "pubchem_cid": cid, "formula": formula, "name": name, "smiles": smiles,
                    "description": desc, "atoms": atoms, "bonds": bonds, "structure_type": stype,
                    "structure_note": note,
                    "source": {"name": f"PubChem CID {cid}", "url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}",
                               "license": "Public domain (NCBI/NLM)"}})
        print(mid, stype, len(atoms), "atoms")
        time.sleep(0.3)
    out.insert(10, NACL)
    OUT.write_text(json.dumps({"source": "PubChem PUG REST, retrieved 2026-12-08", "molecules": out},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, len(out))


if __name__ == "__main__":
    main()
