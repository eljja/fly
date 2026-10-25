"""Page-local expansions, including terms drawn inside the figure images."""
import re
from PIL import ImageFont

# DTOX's D is not expanded in the preserved original README/schema. Do not invent it.
TERMS=[
 ('MLP',r'(?<![A-Za-z])MLP(?![A-Za-z])','MLP = Multilayer Perceptron · 다층 퍼셉트론'),
 ('TPE',r'(?<![A-Za-z])TPE(?![A-Za-z])','TPE = Tree-structured Parzen Estimator · 트리 구조 파르젠 추정기'),
 ('HV',r'(?<![A-Za-z])HV(?![A-Za-z])','HV = Hypervolume · 좋은 절충안이 차지하는 정규화 목적 공간의 부피'),
 ('PGM',r'(?<![A-Za-z])PGM(?![A-Za-z])','PGM = Program · 메모리 쓰기'),
 ('ERS',r'(?<![A-Za-z])ERS(?![A-Za-z])','ERS = Erase · 메모리 지우기'),
 ('EBD',r'(?<![A-Za-z])EBD(?![A-Za-z])','EBD (E_BD) = Breakdown Electric Field · 절연파괴 전계'),
 ('TCAD',r'(?<![A-Za-z])TCAD(?![A-Za-z])','TCAD = Technology Computer-Aided Design · 반도체 공정·소자 전산 설계'),
 ('CPU',r'(?<![A-Za-z])CPU(?![A-Za-z])','CPU = Central Processing Unit · 중앙처리장치'),
 ('CI',r'(?<![A-Za-z])CI(?![A-Za-z])','CI = Continuous Integration · 코드 변경 시 자동 통합 검사'),
 ('AI',r'(?<![A-Za-z])AI(?![A-Za-z])','AI = Artificial Intelligence · 인공지능'),
 ('DOI',r'(?<![A-Za-z])DOI(?![A-Za-z])','DOI = Digital Object Identifier · 자료의 영구 식별자'),
 ('JSON',r'(?<![A-Za-z])JSON(?![A-Za-z])','JSON = JavaScript Object Notation · 구조화된 데이터 기록 형식'),
 ('ID',r'(?<![A-Za-z])ID(?![A-Za-z])','ID = Identifier · 식별번호'),
 ('DTOX',r'(?<![A-Za-z])DTOX(?![A-Za-z])','DTOX = 질소 분포 조절 터널 산화막의 프로젝트 명칭 · 영문 원어는 원본에 미정의'),
 ('BOX',r'(?<![A-Za-z])BOX(?![A-Za-z])','BOX = Blocking Oxide · 이 구조의 전하 차단 산화막'),
 ('SiN',r'(?<![A-Za-z])SiN(?![A-Za-z])','SiN = Silicon Nitride · 질화규소'),
 ('SiO2',r'SiO[₂2]','SiO2 = Silicon Dioxide · 이산화규소'),
 ('Al2O3',r'Al[₂2]O[₃3]','Al2O3 = Aluminium Oxide · 산화알루미늄'),
 ('N',r'(?<![A-Za-z])N(?![A-Za-z])','N = Nitrogen · 질소'),
 ('Nt',r'(?<![A-Za-z])Nt(?![A-Za-z])','Nt = Electron Trap Density · 전자 포획 자리의 밀도'),
 ('R',r'(?<![A-Za-z])R(?![A-Za-z])','R = Radius · 원통형 채널 반경'),
 ('Ret.',r'\bRet\.','Ret. = Retention · 저장 상태의 장기 보존 지표'),
 ('retention',r'(?i)(?<![A-Za-z])retention(?![A-Za-z])','Retention = 저장 상태의 장기 보존 지표'),
 ('window',r'(?i)(?<![A-Za-z])(?:memory )?window(?![A-Za-z])','Window = Memory Window · 저장 상태를 구분하는 문턱전압의 폭'),
 ('trap',r'(?i)(?<![A-Za-z])trap(?![A-Za-z])','Trap = 전하를 붙잡는 포획 자리'),
 ('V',r'(?<![A-Za-z])V(?![A-Za-z])','V = Volt · 전압 단위'),
 ('nm',r'(?<![A-Za-z])nm(?![A-Za-z])','nm = Nanometer · 10^-9 미터'),
 ('um',r'[µμ]m','µm = Micrometer · 10^-6 미터'),
 ('us',r'[µμ]s','µs = Microsecond · 10^-6 초'),
 ('C',r'°C','°C = Degree Celsius · 섭씨 온도'),
 ('A',r'Å','Å = Ångström · 10^-10 미터'),
 ('cm3',r'cm[⁻−-]?³|cm\^-3','cm^-3 = Per Cubic Centimeter · 세제곱센티미터당 개수'),
 ('at%',r'at\.%','at.% = Atomic Percent · 원자 수 기준 백분율'),
 ('seed',r'(?i)(?<![A-Za-z])seed\d*','Seed = 난수의 시작값'),
 ('graph',r'(?i)(?<![A-Za-z])graph\d*','Graph = 노드와 연결로 이루어진 연결망'),
 ('log1p',r'log1p','log1p(x) = ln(1+x) · 1을 더한 값의 자연로그'),
 ('version',r'\bv\d+','v = Version · 데이터 버전'),
 ('B0',r'\bB0\b','B0 = 비교에 사용한 기준 설계의 식별번호'),
 ('F01',r'\bF\d{2}\b','F01–F10 = 선정 설계의 식별번호'),
 ('Sobol',r'\bSobol\b','Sobol = 설계 공간을 고르게 살피는 준난수 표본법 · 고유명'),
 ('coarse-refine',r'coarse[-_]refine','Coarse-refine = 넓게 탐색한 뒤 좋은 점 주변을 세밀히 탐색'),
 ('compact',r'(?i)\bcompact\b','Compact Model = 간략화한 소자 동작 계산 모델'),
 ('stack',r'(?i)\bgate stack\b','Gate Stack = 채널과 제어 전극 사이의 재료 적층'),
 ('NumPy',r'\bNumPy\b','NumPy = Python 수치 계산 라이브러리 · 고유명'),
 ('et al.',r'\bet al\.','et al. = et alii · 다른 공저자들'),
]
FIGURE_TERMS={
 'stack_F01.png':'DTOX SiN SiO2 Al2O3 BOX N nm at.% trap',
 'workflow.png':'DTOX Sobol',
 'official_graph.png':'',
 'candidate_gain.png':'B0 F01 V °C retention memory window',
 'comparison_hv.png':'MLP TPE HV Sobol coarse-refine',
 'targets_time.png':'MLP TPE CPU Sobol coarse-refine',
 'seed_dependence.png':'seed',
 'mechanism_scope.png':'N trap PGM ERS retention compact',
}

def visible_text(slide):
    texts=[]
    for sh in slide.shapes:
        if sh.has_text_frame and sh.name!='PAGE_GLOSSARY':texts.append(sh.text)
        if sh.has_table:texts.extend(c.text for row in sh.table.rows for c in row.cells)
    return '\n'.join(texts)

def entries_for(slide,figure=None):
    s=visible_text(slide)+'\n'+FIGURE_TERMS.get(figure,'')
    keys=[];entries=[]
    for key,pattern,definition in TERMS:
        if re.search(pattern,s):keys.append(key);entries.append(definition)
    if not entries:
        keys=['project_name'];entries=['FlyFlash = 이 프로젝트의 이름 · 약자가 아닌 고유명']
    return keys,entries

def wrap_entries(entries,width_pt=888,size_pt=10.5):
    # Measure Korean and Latin text at 4x resolution; wrap whole definitions when possible.
    f=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',int(size_pt*4))
    maxw=width_pt*4;lines=[];current='약자·기호·용어  |  '
    for entry in entries:
        add=('  /  ' if current not in ['', '약자·기호·용어  |  '] else '')+entry
        if f.getlength(current+add)>maxw and current:
            lines.append(current);current=entry
        else:current+=add
    if current:lines.append(current)
    assert all(f.getlength(x)<=maxw for x in lines),'definition too wide'
    return lines
