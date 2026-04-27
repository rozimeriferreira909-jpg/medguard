// 用药守护 · Demo 数据层（剧本 + 种子数据）

// ========== 剧本路径（演示 demo 时确保命中）==========
const SCRIPTED_SCENARIOS = {
  // 6 药真实高危场景（演示主剧本）
  "6-drug-real": {
    matcher: ["替米沙坦", "螺内酯", "布洛芬", "华法林", "氟康唑", "辛伐他汀"],
    result: {
      drug_count: 6,
      recognized_drugs: ["替米沙坦", "螺内酯", "布洛芬", "华法林", "氟康唑", "辛伐他汀"],
      conflicts: [
        {
          id: "c1",
          type: "pairwise",
          drugs: ["布洛芬", "华法林"],
          severity: "Major",
          mechanism: "双重抗栓叠加，显著增加大出血风险",
          management: "立即停布洛芬，改用对乙酰氨基酚；必须联用严密监测 INR、便潜血",
          consumer_version: "⚠️ 布洛芬和华法林一起吃，消化道和脑出血风险会大增。立刻停掉布洛芬，换成对乙酰氨基酚（扑热息痛）止痛。",
          professional_version: "NSAID + 华法林显著增加大出血风险（OR~4），布洛芬抑制血小板并加重 GI 黏膜损伤。立即换用对乙酰氨基酚，避免所有 NSAID。",
          brief: "出血风险大增，立即停布洛芬"
        },
        {
          id: "c2",
          type: "metabolic",
          drugs: ["氟康唑", "华法林"],
          severity: "Major",
          mechanism: "氟康唑抑制 CYP2C9，使华法林血药浓度飙升",
          management: "联用期间华法林减量 20-50% 并每 3-5 天复查 INR",
          consumer_version: "⚠️ 氟康唑让华法林的药效变得特别强，可能出血。这段时间要经常查 INR。",
          professional_version: "氟康唑强效抑制 CYP2C9，华法林清除率降低 30-50%，INR 可飙至 >5。建议联用期间华法林初始减量 20-50%，每 3-5 天监测 INR 直至稳定。",
          brief: "INR 会飙升，这段时间每周查血"
        },
        {
          id: "c3",
          type: "metabolic",
          drugs: ["氟康唑", "辛伐他汀"],
          severity: "Major",
          mechanism: "氟康唑抑制 CYP3A4，使辛伐他汀血药浓度显著升高",
          management: "立即停用辛伐他汀至抗真菌疗程结束，或改用普伐他汀",
          consumer_version: "⚠️ 氟康唑会让辛伐他汀的药效变强好几倍，可能导致肌肉溶解。这段时间暂停辛伐他汀，或换成普伐他汀。",
          professional_version: "氟康唑抑制 CYP3A4，辛伐他汀 AUC 可升高 4-10 倍，横纹肌溶解风险显著。抗真菌疗程期间建议停辛伐他汀或换为普伐他汀/瑞舒伐他汀（非 CYP3A4 底物）。",
          brief: "肌肉溶解风险，暂停辛伐他汀"
        },
        {
          id: "c4",
          type: "cumulative",
          drugs: ["布洛芬", "替米沙坦", "螺内酯"],
          severity: "Major",
          mechanism: "NSAID + RAAS + 利尿剂三联打击肾功能（急性肾损伤经典组合）",
          management: "立即停布洛芬；复查肌酐、尿素氮，密切观察尿量",
          consumer_version: "⚠️ 这三种药一起吃对肾脏是三重打击，可能让肾功能急性变差。立刻停布洛芬，并查一次肾功能。",
          professional_version: "NSAID + RAAS 阻滞 + 利尿剂三联为经典 AKI 三打击组合，急性肾损伤风险增加 3 倍以上。立即停 NSAID，复查 sCr/BUN/尿量，必要时短期停用 ARB 或利尿剂。",
          brief: "肾脏三重打击，立即停布洛芬"
        },
        {
          id: "c5",
          type: "pairwise",
          drugs: ["替米沙坦", "螺内酯"],
          severity: "Moderate",
          mechanism: "ARB 与保钾利尿剂联用可致血钾中度升高",
          management: "初次联用或调整剂量后 1-2 周监测血钾",
          consumer_version: "这两种药合用可能让血钾升高，记得定期查一次血钾。",
          professional_version: "ARB + 保钾利尿剂联用血钾平均升高 0.3-0.5 mmol/L，老年人和 CKD 患者风险更高。建议 1-2 周复查血钾。",
          brief: "血钾可能升高，定期查血钾"
        }
      ],
      summary: "发现 5 条冲突（4 Major + 1 Moderate），当前用药组合存在多重高危风险，强烈建议立即调整用药方案"
    }
  },

  // 经典两药冲突（入门场景）
  "2-drug-classic": {
    matcher: ["阿司匹林", "华法林"],
    result: {
      drug_count: 2,
      recognized_drugs: ["阿司匹林", "华法林"],
      conflicts: [
        {
          id: "c1",
          type: "pairwise",
          drugs: ["阿司匹林", "华法林"],
          severity: "Major",
          mechanism: "双重抗栓叠加，显著增加大出血风险",
          management: "避免联用，必须联用时需监测 INR 并调整剂量",
          consumer_version: "⚠️ 这两种药一起吃，胃出血或脑出血的风险会大增。请立即告诉医生重新评估方案。",
          professional_version: "抗血小板 + 抗凝双重抗栓方案显著增加大出血事件风险（HR~2.5）。严格评估适应症，必要时仅保留抗凝单药，并密切监测 INR、便潜血、血红蛋白变化。",
          brief: "出血风险大增"
        }
      ],
      summary: "发现 1 条 Major 级出血风险冲突"
    }
  },

  // 三药累加（漏报区）
  "3-drug-cumulative": {
    matcher: ["替米沙坦", "螺内酯", "依那普利"],
    result: {
      drug_count: 3,
      recognized_drugs: ["替米沙坦", "螺内酯", "依那普利"],
      conflicts: [
        {
          id: "c1",
          type: "cumulative",
          drugs: ["替米沙坦", "螺内酯", "依那普利"],
          severity: "Major",
          mechanism: "三联 RAAS 抑制，协同升钾风险显著",
          management: "强烈不建议三联；必须联用需每月查血钾和肌酐",
          consumer_version: "⚠️ 这三种药一起吃，血钾会升得很高，严重时心脏可能出问题。请立即让医生重新评估方案。",
          professional_version: "三联 RAAS 阻滞（ARB+ACEI+保钾利尿剂）显著增加高血钾风险，ONTARGET 研究证实该组合无心血管获益但风险增加。建议调整为单 RAAS 阻滞 +/- 排钾利尿剂。",
          brief: "三药联用高血钾风险"
        }
      ],
      summary: "发现 Major 级三药累加高血钾风险"
    }
  }
};

// ========== 拍照识别剧本（mock）==========
const OCR_SCRIPTED_RESULT = {
  recognized_drugs: [
    {
      name_generic: "替米沙坦",
      name_trade: "美卡素",
      dose: "40mg",
      manufacturer: "勃林格殷格翰",
      package_features: "白色圆形片剂",
      confidence: 0.95
    },
    {
      name_generic: "螺内酯",
      name_trade: "安体舒通",
      dose: "20mg",
      manufacturer: "杭州民生药业",
      package_features: "黄色片剂",
      confidence: 0.88,
      alternatives: ["氨苯蝶啶"]
    },
    {
      name_generic: "",
      name_trade: "",
      dose: "",
      package_features: "图像模糊",
      confidence: 0.45
    }
  ]
};

// ========== 常用药 autocomplete 数据 ==========
const COMMON_DRUGS = [
  "替米沙坦", "氯沙坦", "缬沙坦", "坎地沙坦", "厄贝沙坦",
  "依那普利", "贝那普利", "雷米普利", "培哚普利",
  "螺内酯", "依普利酮", "氢氯噻嗪", "呋塞米",
  "二甲双胍", "格列美脲", "瑞格列奈", "西格列汀", "恩格列净",
  "阿司匹林", "氯吡格雷", "替格瑞洛",
  "华法林", "达比加群", "利伐沙班", "阿哌沙班",
  "辛伐他汀", "阿托伐他汀", "瑞舒伐他汀", "普伐他汀",
  "氨氯地平", "硝苯地平", "非洛地平",
  "美托洛尔", "比索洛尔", "阿替洛尔",
  "布洛芬", "双氯芬酸", "塞来昔布", "对乙酰氨基酚",
  "氟康唑", "伊曲康唑", "阿奇霉素", "克拉霉素", "环丙沙星", "左氧氟沙星",
  "奥美拉唑", "泮托拉唑", "兰索拉唑",
  "左甲状腺素", "甲巯咪唑",
  "钙剂", "维生素D", "阿仑膦酸钠"
];

// ========== 种子数据（演示用默认家庭）==========
const SEED_FAMILY_DATA = {
  family_id: "fam_demo_001",
  patient: {
    name: "王阿姨",
    age: 68,
    gender: "女",
    diseases: ["高血压", "糖尿病", "房颤"],
    phone_country: "CN",
    phone: "13812345678"
  },
  meds: [
    { name: "替米沙坦", dose: "40mg", frequency: "每日 2 次", time: ["08:00", "18:30"], days_left: 12 },
    { name: "螺内酯", dose: "20mg", frequency: "每晚 1 次", time: ["18:30"], days_left: 18 },
    { name: "布洛芬", dose: "300mg", frequency: "需要时", time: [], days_left: 5 },
    { name: "华法林", dose: "3mg", frequency: "每晚 1 次", time: ["18:30"], days_left: 3 },
    { name: "氟康唑", dose: "150mg", frequency: "每日 1 次（临时）", time: ["08:00"], days_left: 4 },
    { name: "辛伐他汀", dose: "20mg", frequency: "每晚 1 次", time: ["18:30"], days_left: 25 }
  ],
  conflicts: null, // 触发扫描后填充
  members: [
    { user_id: "u_demo_self", nickname: "小王 (你)", role: "主账号", joined_at: "刚刚" }
  ]
};

// ========== 国家/手机号格式 ==========
const COUNTRIES = [
  { code: "CN", flag: "🇨🇳", dial: "+86", name: "中国大陆", regex: /^1[3-9]\d{9}$/, format: (s) => s.replace(/(\d{3})(\d{4})(\d{4})/, "$1 $2 $3") },
  { code: "US", flag: "🇺🇸", dial: "+1", name: "美国", regex: /^\d{10}$/, format: (s) => s.replace(/(\d{3})(\d{3})(\d{4})/, "($1) $2-$3") },
  { code: "HK", flag: "🇭🇰", dial: "+852", name: "香港", regex: /^\d{8}$/, format: (s) => s.replace(/(\d{4})(\d{4})/, "$1 $2") },
  { code: "GB", flag: "🇬🇧", dial: "+44", name: "英国", regex: /^\d{10}$/, format: (s) => s },
  { code: "CA", flag: "🇨🇦", dial: "+1", name: "加拿大", regex: /^\d{10}$/, format: (s) => s.replace(/(\d{3})(\d{3})(\d{4})/, "($1) $2-$3") }
];

// ========== 全局数据管理器 ==========
const DB = {
  // 读写 user
  getUser() {
    return JSON.parse(localStorage.getItem("cm_user") || "null");
  },
  setUser(u) {
    localStorage.setItem("cm_user", JSON.stringify(u));
  },
  // 读写 familyData
  getFamily() {
    return JSON.parse(localStorage.getItem("cm_family") || "null");
  },
  setFamily(f) {
    localStorage.setItem("cm_family", JSON.stringify(f));
  },
  // 初始化种子数据（首次游客登录）
  seedDemo() {
    this.setUser({
      user_id: "u_demo_" + Math.random().toString(36).slice(2, 8),
      email: null,
      nickname: "小王",
      role: "子女",
      family_id: SEED_FAMILY_DATA.family_id,
      is_guest: true
    });
    this.setFamily(JSON.parse(JSON.stringify(SEED_FAMILY_DATA)));
  },
  // 清空（测试用）
  reset() {
    localStorage.removeItem("cm_user");
    localStorage.removeItem("cm_family");
  },
  // 匹配剧本
  matchScenario(drugs) {
    const normalized = [...drugs].sort();
    for (const [key, scenario] of Object.entries(SCRIPTED_SCENARIOS)) {
      const target = [...scenario.matcher].sort();
      if (JSON.stringify(target) === JSON.stringify(normalized)) {
        return scenario.result;
      }
    }
    return null;
  }
};

// Expose to window
window.DB = DB;
window.COMMON_DRUGS = COMMON_DRUGS;
window.COUNTRIES = COUNTRIES;
window.OCR_SCRIPTED_RESULT = OCR_SCRIPTED_RESULT;
