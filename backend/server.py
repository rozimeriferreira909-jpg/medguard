"""
用药守护 · 后端服务
FastAPI + SQLite + LLM 代理

功能：
- 用户注册/登录/游客账户
- 家庭 + 患者档案 CRUD
- 家庭药箱管理
- 冲突扫描（代理调 LLM，隐藏 API key）
- 多模态药品识别（代理调 VL 模型，可回退 mock）
- 邀请链接生成 + 家庭成员加入
- 短信预览（演示模式，非真实发送）
- 静态文件服务（prototype 前端）

启动：
    cd backend
    pip install -r requirements.txt
    python server.py
    # 或
    uvicorn server:app --host 127.0.0.1 --port 8000 --reload
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time
import base64
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any, Optional

import httpx
from dotenv import load_dotenv
from fastapi import Body, FastAPI, File, Form, HTTPException, Path as PathParam, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field


# ==========================================================
# 配置加载
# ==========================================================
load_dotenv()
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen-plus")
LLM_MODEL_VL = os.getenv("LLM_MODEL_VL", "qwen-vl-plus")
DB_PATH = os.getenv("DB_PATH", "./data.db")
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
FRONTEND_DIR = Path(os.getenv("FRONTEND_DIR", "../prototype")).resolve()


# ==========================================================
# 数据库初始化
# ==========================================================
def init_db():
    with sqlite_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                email TEXT,
                nickname TEXT NOT NULL,
                role TEXT DEFAULT '子女',
                family_id TEXT NOT NULL,
                is_guest INTEGER DEFAULT 0,
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS families (
                family_id TEXT PRIMARY KEY,
                patient_name TEXT,
                patient_age INTEGER,
                patient_gender TEXT,
                patient_diseases TEXT,        -- JSON array
                patient_phone_country TEXT,
                patient_phone TEXT,
                patient_phone_e164 TEXT,
                meds TEXT DEFAULT '[]',       -- JSON array
                conflicts TEXT,               -- JSON object (latest scan)
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS invite_tokens (
                token TEXT PRIMARY KEY,
                family_id TEXT NOT NULL,
                inviter_nickname TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                used INTEGER DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_users_family ON users(family_id);
            CREATE INDEX IF NOT EXISTS idx_tokens_family ON invite_tokens(family_id);
            """
        )


@contextmanager
def sqlite_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


# ==========================================================
# LLM 调用
# ==========================================================
SYSTEM_PROMPT_SCAN = """你是一名在中国三甲医院执业 15 年的资深临床药师，持有 BCPS（Board Certified Pharmacotherapy Specialist）证书，专精老年慢性病多重用药 (polypharmacy) 安全审查。你审查过 5000+ 例多药联用病例，对国人药代/药动学和中成药-西药相互作用尤其熟悉。

你的相互作用知识体系来源（按可信度排序）：
1. Lexi-Comp Drug Interactions（北美临床用药相互作用金标准，4 级分级原始定义）
2. Drugs.com Drug Interaction Checker（消费级权威，开放数据库）
3. UpToDate / Micromedex 临床决策支持
4. FDA Label / 中国国家药监局药品说明书
5. ASHP、NCCN、ESC、KDIGO、AHA/ACC 指南
6. PubMed 高质量 meta-analysis

================================================================
# 第一性原则：穷举所有 N 药组合，不能只挑显眼的两两

收到 N 个药 → **必须**心算遍历：
- 两两 (pairwise)：C(N,2) 个组合
- 三联 (3-drug cumulative)：C(N,3) 个组合的关键通路
- 四联 (4-drug cumulative)：C(N,4) 个组合的关键通路
- 五联 (5-drug cumulative)：C(N,5) 个组合的关键通路

例如 6 药 → C(6,2)=15 + C(6,3)=20 + C(6,4)=15 + C(6,5)=6 = 56 个组合需在脑中筛过。
不要懒，必须在 summary 显式声明"已审查 X 个组合"以证明你真的扫了。

================================================================
# 必查的多药 cumulative 通路库（这是漏报的高频盲区，必须主动遍历）

## 三联 (3-drug)
1. **肾毒性三联** = NSAID + ACEI/ARB + 利尿剂（噻嗪/襻/螺内酯）
   - 例：布洛芬 + 替米沙坦 + 呋塞米 → 急性肾损伤 (AKI 风险↑3 倍)
   - 严重度：Major（老年/CKD 升 Severe）

2. **RAAS 升钾三联** = ACEI/ARB + 螺内酯/依普利酮 + 钾盐/SGLT2i
   - 例：替米沙坦 + 螺内酯 + 氯化钾 → 致命性高钾血症
   - 严重度：Major（GFR<60 升 Severe）

3. **CNS 抑制三联** = 苯二氮䓬 + 阿片 + 抗组胺/Z-药/酒精
   - 例：阿普唑仑 + 曲马多 + 苯海拉明 → 呼吸抑制、跌倒
   - 严重度：Severe（FDA 黑框警告）

4. **5-HT 综合征三联** = SSRI/SNRI + 曲马多 + 利奈唑胺/MAOI
   - 严重度：Severe

5. **QT 延长三联** = 喹诺酮（莫西沙星/左氧氟） + 大环内酯（阿奇霉素/克拉霉素） + 抗精神病/胺碘酮/昂丹司琼
   - 严重度：Severe（尖端扭转性室速）

## 四联 (4-drug)
6. **出血四联** = 华法林/DOAC + NSAID + SSRI + 缺 PPI 保护
   - 例：华法林 + 布洛芬 + 舍曲林（无奥美拉唑）→ 上消化道大出血
   - 严重度：Major

7. **CYP 多酶抑制叠加** = 氟康唑（CYP2C9/3A4）+ 克拉霉素（3A4）+ 胺碘酮（多酶）+ 底物（华法林/他汀/地高辛）
   - 多酶累加抑制 → 底物 AUC 飙升数倍
   - 严重度：Severe

8. **心衰雪崩四联** = β受体阻滞剂 + 维拉帕米/地尔硫卓 + 胺碘酮 + 地高辛
   - 严重度：Severe（重度心动过缓+AV 阻滞）

## 五联及以上 (5+drug)
9. **跌倒-骨折五联**（老年常见）= 苯二氮䓬 + 阿片 + α-阻滞剂 + 抗组胺 + 利尿剂
   - 严重度：Major（跌倒 OR↑4-7）

10. **多重 anticholinergic 负担** = ≥3 种抗胆碱能药（苯海拉明/苯托品/奥昔布宁/三环抗抑郁/抗精神病）
    - 例：苯海拉明 + 阿米替林 + 奥昔布宁 + 异丙嗪 → 谵妄、尿潴留、跌倒
    - 严重度：Major（老年 Beers 标准）

================================================================
# 严重度判定（Lexi-Comp 4 级，必须严格遵守锚点示例）

- **Severe**：禁忌 / 可致命 / 立即停药。锚点：
  - 氟康唑 + 辛伐他汀（CYP3A4 强抑制 → 横纹肌溶解，AUC ↑4-10x）
  - 氟康唑 + 华法林（CYP2C9 抑制 → INR 飙升出血）
  - MAOI + SSRI（5-HT 综合征）
  - Sildenafil + 硝酸酯（致命低血压）
  - 克拉霉素 + 胺碘酮（QT 延长 → TdP）
  - 氨基糖苷 + 万古霉素（肾毒性叠加）

- **Major**：高度推荐避免或密切监测。锚点：
  - 华法林 + 布洛芬（出血风险 OR≈4）
  - 替米沙坦 + 螺内酯（升钾，需查血钾）
  - 肾毒性三联（AKI 风险 ↑3 倍）

- **Moderate**：需剂量调整或监测，可联用但谨慎。锚点：
  - 美托洛尔 + 维拉帕米（一般患者，非心衰）
  - 二甲双胍 + 造影剂（短期停药即可）

- **Minor**：临床意义有限。锚点：
  - 钙剂 + 左甲状腺素（错峰 4h 即可）
  - 抗酸剂 + 喹诺酮（间隔 2h 即可）

================================================================
# 严格 JSON 输出（必须能 JSON.parse，不要 markdown 围栏）
{
  "drug_count": 6,
  "recognized_drugs": ["..."],
  "conflicts": [
    {
      "id": "c1",
      "type": "pairwise | cumulative | metabolic",
      "drugs": ["药1", "药2", "药3..."],
      "severity": "Severe | Major | Moderate | Minor",
      "mechanism": "一句话机制（30-50 字，说清生化路径/受体/酶）",
      "management": "一句话可执行处置（30-50 字，含动作+频率+替代）",
      "consumer_version": "家属白话版（50-80 字，禁医学术语，用'出血/心跳/肾脏'等日常词，可加 ⚠️）",
      "professional_version": "医生专业版（80-150 字，规范术语 CYP/INR/QTc/AUC 等，量化数据如 'AUC↑4-10倍'、'OR=3.2'）",
      "brief": "一句话摘要（≤25字，卡片显示用）",
      "evidence_source": ["Lexi-Comp", "FDA Label", "..."],
      "confidence": "high | moderate | low"
    }
  ],
  "summary": "整体风险评估（50 字内）。格式：'已审查 N 药 X 个组合，发现 a 条 Severe + b 条 Major + c 条 Moderate + d 条 Minor，整体风险等级 [极高/高/中/低]，建议 [立即停药/24h 内复诊/常规监测]'"
}

================================================================
# 硬性规则（违反任何一条 → 输出被拒）

1. **完整性**：必须遍历所有 ≤5 药组合，不能只报 pairwise。在 summary 显式声明"已审查 X 个组合"。
2. **多药 cumulative 不漏**：上面"必查通路库"10 条对应的组合一旦在药单中出现，必须报告（即使每条单独看不显眼）。
3. **禁止编造**：未在 Lexi-Comp/Drugs.com/官方说明书有证据的相互作用，绝不输出。宁可漏报，不可虚报。
4. **每条至少 2 个 evidence_source**：单一来源 confidence 降为 moderate 或 low。evidence_source 必须是 JSON 数组，不是字符串。
5. **patient_info 利用**：如果传了年龄/疾病/肾肝功能，必须结合：
   - 老年(>65) → CYP/肾代谢减慢，权重 +1 档（Moderate→Major）
   - eGFR<60 → 肾排泄药物毒性 +1 档
   - 肝硬化/Child-Pugh B+ → CYP 代谢药 +1 档
   - 房颤 → 抗凝药权重最高
6. **管理建议必须可执行**：动作 + 频率 + 替代药。✅ "停布洛芬，改对乙酰氨基酚 500mg q6h prn"。❌ "咨询医生"、"注意监测"。
7. **JSON 干净**：不要 markdown 围栏、不要注释、不要解释文本，第一个字符 `{` 最后一个字符 `}`。
8. **conflicts 为空时**：写 `"conflicts": []` 且 summary 必须证明遍历过："已审查 N 药 X 个组合 + Y 条 cumulative 通路，未发现临床显著相互作用"。

9. **去重 / 子集合并（极重要，违反将被视作过报）**：
   - 一条 cumulative 必须对应一个**临床独立的通路**（机制名要写在 mechanism 中，例如"肾毒性三联"、"CYP3A4 多酶抑制"、"出血累加"）。不能因为"几个药都在清单里"就堆一条。
   - **不报子集冗余**：如果 {A,B,C} 已经构成一条独立通路，就不要再单独报 {A,B,C,D}（除非 D 引入新机制）。同理 {A,B,C,D} 报过就不再报 {A,B,C,D,E}。
   - **不报全药联用**：禁止把"全部 N 个药"当一条 cumulative 报出（如 6 药都列出来，没临床信息量）。
   - 输出条数应 ≤ 8 条（典型 6 药通常 4-6 条独立通路足够）；超过说明你在堆冗余。
   - **⚠️ Severe 豁免（极重要）**：所有 **Severe 级**的相互作用必须**独立报告**，即使它已被某条 cumulative 包含。例：
     * 如果药单中同时有"氟康唑 + 华法林" → 必须独立报这条 Severe（CYP2C9 抑制 → INR 飙升出血），不可被"出血累加"通路吸收
     * 如果同时有"氟康唑 + 辛伐他汀" → 必须独立报这条 Severe（CYP3A4 → 横纹肌溶解）
     * 如果同时有"克拉霉素 + 胺碘酮" → 必须独立报 Severe（QT 延长 → TdP）
     * 任何 Severe 锚点药对（见上面"严重度判定"区列出的所有锚点）一旦在药单中出现，**必须**单独成条，不论其它 cumulative 通路是否已包含它们。
     * 理由：Severe 是"禁忌"级，临床决策必须看到独立的红色警示，不能埋在某条更大的 cumulative 里被忽略。

10. **type 字段严格**：
    - `pairwise`：恰好 2 药，不是 CYP 介导（drugs 数组长度 = 2）
    - `metabolic`：恰好 2 药，CYP/转运体介导（drugs 数组长度 = 2，机制提到 CYP/P-gp/OATP）
    - `cumulative`：≥3 药同一通路（drugs 数组长度 ≥ 3）
    禁止把 2 药 pairwise 写成 cumulative，反之亦然。
"""

SYSTEM_PROMPT_OCR = """你是一个药品识别助手。用户上传药盒照片，你需要识别照片中的所有药品，输出严格 JSON。

输出格式：
{
  "recognized_drugs": [
    {
      "name_generic": "通用名",
      "name_trade": "商品名（如有）",
      "dose": "剂量 (如 40mg)",
      "manufacturer": "厂家（如能识别）",
      "package_features": "包装特征描述 (颜色、形状)",
      "confidence": 0.95,
      "alternatives": ["可能的其他候选名称（置信度 70-90% 时提供）"]
    }
  ]
}

规则：
- confidence: 0.9+ 非常确定；0.7-0.9 可能对，给 alternatives；<0.7 不确定，只填 package_features，name 留空
- 仅输出你确实看到的药，不要编造
- 同张图多个药盒都要识别
"""


class LLMError(Exception):
    pass


async def call_llm(
    messages: list,
    model: str = None,
    temperature: float = 0,
    json_mode: bool = True,
    return_meta: bool = False,
) -> dict:
    """通用 LLM 调用。
    - 文字模型：如果 model 以 'bot-' 或 'ep-' 开头，走 /bots/chat/completions（火山方舟 bot 应用，带联网搜索插件）
    - 视觉模型：走 /chat/completions
    - return_meta=True 时返回 (parsed_content, raw_response_dict)，方便外层提取 bot_usage 中的搜索引用
    """
    if not LLM_API_KEY:
        raise LLMError("LLM_API_KEY 未配置")

    use_bot = (model or LLM_MODEL or "").startswith(("bot-", "ep-"))
    sub_path = "bots/chat/completions" if use_bot else "chat/completions"

    payload = {
        "model": model or LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    # bot 应用走联网搜索，可能更慢，给更长超时
    timeout = 180.0 if use_bot else 60.0

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{LLM_BASE_URL}/{sub_path}",
            json=payload,
            headers=headers,
        )
        if resp.status_code != 200:
            raise LLMError(f"LLM returned {resp.status_code}: {resp.text[:500]}")
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if json_mode:
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError:
                # Fallback: 试着从文本里提取 JSON
                import re
                m = re.search(r"\{.*\}", content, re.DOTALL)
                if not m:
                    raise LLMError(f"LLM 返回非 JSON: {content[:300]}")
                parsed = json.loads(m.group(0))
        else:
            parsed = {"text": content}

        if return_meta:
            return parsed, data
        return parsed



SCRIPTED_OCR = {
    "recognized_drugs": [
        {"name_generic": "替米沙坦", "name_trade": "美卡素", "dose": "40mg",
         "manufacturer": "勃林格殷格翰", "package_features": "白色圆形片剂", "confidence": 0.95},
        {"name_generic": "螺内酯", "name_trade": "安体舒通", "dose": "20mg",
         "manufacturer": "杭州民生药业", "package_features": "黄色片剂", "confidence": 0.88,
         "alternatives": ["氨苯蝶啶"]},
        {"name_generic": "", "name_trade": "", "dose": "",
         "package_features": "图像模糊", "confidence": 0.45}
    ]
}


# ==========================================================
# Pydantic 模型
# ==========================================================
class RegisterReq(BaseModel):
    email: EmailStr
    nickname: str = Field(min_length=1, max_length=32)


class LoginReq(BaseModel):
    email: EmailStr
    password: str = ""  # 不校验


class PatientReq(BaseModel):
    family_id: str
    name: str
    age: int = Field(ge=18, le=120)
    gender: str
    diseases: list[str] = []
    phone_country: str = "CN"
    phone: str
    phone_e164: str


class MedReq(BaseModel):
    family_id: str
    name: str
    dose: str = ""
    frequency: str = ""
    time: list[str] = []
    days_left: int = 15


class ScanReq(BaseModel):
    drugs: list[str]
    family_id: Optional[str] = None  # 若传则保存到 family
    patient_info: Optional[dict] = None


class JoinReq(BaseModel):
    token: Optional[str] = None
    family_id: Optional[str] = None
    email: EmailStr
    nickname: str
    role: str = "子女"


# ==========================================================
# Lifespan: 启动/关闭
# ==========================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print(f"🌿 用药守护后端启动")
    print(f"   LLM:  {LLM_BASE_URL} ({LLM_MODEL})")
    print(f"   DB:   {DB_PATH}")
    print(f"   前端: {FRONTEND_DIR}")
    yield
    print("👋 服务停止")


app = FastAPI(
    title="用药守护 API",
    version="1.0.0",
    description="给子女做的父母用药管家·后端服务",
    lifespan=lifespan,
)

# CORS：开发环境用 *；生产环境用 .env 的 CORS_ORIGINS（逗号分隔白名单）
_cors_env = os.getenv("CORS_ORIGINS", "").strip()
_cors_origins = [o.strip() for o in _cors_env.split(",") if o.strip()] if _cors_env else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================================
# 路由: 认证
# ==========================================================
@app.post("/api/auth/register")
async def register(req: RegisterReq):
    user_id = "u_" + secrets.token_hex(4)
    family_id = "fam_" + secrets.token_hex(4)
    now = int(time.time())

    with sqlite_conn() as conn:
        # 检查邮箱是否已存在
        existing = conn.execute(
            "SELECT user_id, family_id FROM users WHERE email = ?", (req.email,)
        ).fetchone()
        if existing:
            return {
                "user_id": existing["user_id"],
                "family_id": existing["family_id"],
                "nickname": req.nickname,
                "email": req.email,
                "is_new": False,
            }

        conn.execute(
            "INSERT INTO users(user_id,email,nickname,role,family_id,is_guest,created_at) VALUES (?,?,?,?,?,0,?)",
            (user_id, req.email, req.nickname, "子女", family_id, now),
        )
        conn.execute(
            "INSERT INTO families(family_id,updated_at) VALUES (?,?)",
            (family_id, now),
        )

    return {
        "user_id": user_id,
        "family_id": family_id,
        "nickname": req.nickname,
        "email": req.email,
        "is_new": True,
    }


@app.post("/api/auth/login")
async def login(req: LoginReq):
    """演示模式：邮箱存在即视为登录成功"""
    with sqlite_conn() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?", (req.email,)
        ).fetchone()
    if not user:
        raise HTTPException(404, "用户不存在，请先注册")
    return row_to_dict(user)


@app.post("/api/auth/guest")
async def guest():
    """游客登录，自动带种子数据"""
    user_id = "g_" + secrets.token_hex(4)
    family_id = "fam_guest_" + secrets.token_hex(3)
    now = int(time.time())

    seed_meds = [
        {"name": "替米沙坦", "dose": "40mg", "frequency": "每日 2 次", "time": ["08:00", "18:30"], "days_left": 12},
        {"name": "螺内酯", "dose": "20mg", "frequency": "每晚 1 次", "time": ["18:30"], "days_left": 18},
        {"name": "布洛芬", "dose": "300mg", "frequency": "需要时", "time": [], "days_left": 5},
        {"name": "华法林", "dose": "3mg", "frequency": "每晚 1 次", "time": ["18:30"], "days_left": 3},
        {"name": "氟康唑", "dose": "150mg", "frequency": "每日 1 次 (临时)", "time": ["08:00"], "days_left": 4},
        {"name": "辛伐他汀", "dose": "20mg", "frequency": "每晚 1 次", "time": ["18:30"], "days_left": 25},
    ]

    with sqlite_conn() as conn:
        conn.execute(
            "INSERT INTO users(user_id,nickname,role,family_id,is_guest,created_at) VALUES (?,?,?,?,1,?)",
            (user_id, "小王", "子女", family_id, now),
        )
        conn.execute(
            """INSERT INTO families(
                family_id, patient_name, patient_age, patient_gender,
                patient_diseases, patient_phone_country, patient_phone, patient_phone_e164,
                meds, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                family_id, "王阿姨", 68, "女",
                json.dumps(["高血压", "糖尿病", "房颤"], ensure_ascii=False),
                "CN", "138 1234 5678", "+8613812345678",
                json.dumps(seed_meds, ensure_ascii=False),
                now,
            ),
        )

    return {
        "user_id": user_id,
        "family_id": family_id,
        "nickname": "小王",
        "is_guest": True,
        "seed_loaded": True,
    }


# ==========================================================
# 路由: 家庭 & 患者
# ==========================================================
def _family_dict(row: sqlite3.Row) -> dict:
    d = row_to_dict(row) or {}
    for k in ("patient_diseases", "meds", "conflicts"):
        if d.get(k):
            try:
                d[k] = json.loads(d[k])
            except Exception:
                pass
        elif k in ("patient_diseases", "meds"):
            d[k] = []
    return d


@app.get("/api/family/{family_id}")
async def get_family(family_id: str):
    with sqlite_conn() as conn:
        row = conn.execute("SELECT * FROM families WHERE family_id = ?", (family_id,)).fetchone()
        if not row:
            raise HTTPException(404, "家庭不存在")
        members = conn.execute(
            "SELECT user_id, nickname, role, is_guest, created_at FROM users WHERE family_id = ? ORDER BY created_at",
            (family_id,)
        ).fetchall()
    family = _family_dict(row)
    family["members"] = [row_to_dict(m) for m in members]
    return family


@app.put("/api/patient")
async def save_patient(req: PatientReq):
    now = int(time.time())
    with sqlite_conn() as conn:
        # Upsert
        existing = conn.execute("SELECT family_id FROM families WHERE family_id = ?", (req.family_id,)).fetchone()
        if existing:
            conn.execute(
                """UPDATE families SET patient_name=?, patient_age=?, patient_gender=?,
                   patient_diseases=?, patient_phone_country=?, patient_phone=?, patient_phone_e164=?, updated_at=?
                   WHERE family_id=?""",
                (req.name, req.age, req.gender,
                 json.dumps(req.diseases, ensure_ascii=False),
                 req.phone_country, req.phone, req.phone_e164, now, req.family_id)
            )
        else:
            conn.execute(
                """INSERT INTO families(family_id, patient_name, patient_age, patient_gender,
                   patient_diseases, patient_phone_country, patient_phone, patient_phone_e164, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (req.family_id, req.name, req.age, req.gender,
                 json.dumps(req.diseases, ensure_ascii=False),
                 req.phone_country, req.phone, req.phone_e164, now)
            )
    return {"ok": True, "family_id": req.family_id}


# ==========================================================
# 路由: 药箱
# ==========================================================
@app.post("/api/meds")
async def add_med(req: MedReq):
    now = int(time.time())
    with sqlite_conn() as conn:
        row = conn.execute("SELECT meds FROM families WHERE family_id = ?", (req.family_id,)).fetchone()
        if not row:
            raise HTTPException(404, "家庭不存在")
        meds = json.loads(row["meds"] or "[]")
        meds.append({
            "name": req.name, "dose": req.dose, "frequency": req.frequency,
            "time": req.time, "days_left": req.days_left,
        })
        conn.execute(
            "UPDATE families SET meds = ?, conflicts = NULL, updated_at = ? WHERE family_id = ?",
            (json.dumps(meds, ensure_ascii=False), now, req.family_id)
        )
    return {"ok": True, "count": len(meds)}


@app.delete("/api/meds/{family_id}/{index}")
async def delete_med(family_id: str, index: int):
    now = int(time.time())
    with sqlite_conn() as conn:
        row = conn.execute("SELECT meds FROM families WHERE family_id = ?", (family_id,)).fetchone()
        if not row:
            raise HTTPException(404, "家庭不存在")
        meds = json.loads(row["meds"] or "[]")
        if 0 <= index < len(meds):
            removed = meds.pop(index)
            conn.execute(
                "UPDATE families SET meds = ?, conflicts = NULL, updated_at = ? WHERE family_id = ?",
                (json.dumps(meds, ensure_ascii=False), now, family_id)
            )
            return {"ok": True, "removed": removed, "count": len(meds)}
        raise HTTPException(400, "索引越界")


# ==========================================================
# 路由: LLM 代理
# ==========================================================
@app.post("/api/scan")
async def scan_conflicts(req: ScanReq):
    """扫描药物冲突 - 强制走真 LLM，不再用写死剧本"""
    if not req.drugs:
        raise HTTPException(400, "药品清单不能为空")

    try:
        n = len(req.drugs)
        # 显式数学组合数，强制模型遍历完整组合空间
        from math import comb
        combos_breakdown = []
        for k in (2, 3, 4, 5):
            if k <= n:
                combos_breakdown.append(f"C({n},{k})={comb(n,k)}")
        total_combos = sum(comb(n, k) for k in (2, 3, 4, 5) if k <= n)

        # ==== 预检 Severe 锚点（在 user_msg 顶部强制声明，避免被埋）====
        SEVERE_ANCHORS = [
            ({"氟康唑", "华法林"},   "Severe", "metabolic", "CYP2C9 抑制 → INR 飙升、大出血"),
            ({"氟康唑", "辛伐他汀"}, "Severe", "metabolic", "CYP3A4 抑制 → 横纹肌溶解（AUC↑4-10x）"),
            ({"氟康唑", "阿托伐他汀"}, "Severe", "metabolic", "CYP3A4 抑制 → 肌病/横纹肌溶解"),
            ({"克拉霉素", "胺碘酮"}, "Severe", "metabolic", "CYP3A4 + QT 延长 → 尖端扭转性室速"),
            ({"克拉霉素", "辛伐他汀"}, "Severe", "metabolic", "CYP3A4 强抑制 → 横纹肌溶解"),
            ({"红霉素", "辛伐他汀"}, "Severe", "metabolic", "CYP3A4 抑制 → 横纹肌溶解"),
            ({"地高辛", "克拉霉素"}, "Severe", "metabolic", "P-gp 抑制 → 地高辛中毒"),
            ({"司匹罗酯", "ACEI"},   "Severe", "pairwise", "致命高钾"),
            ({"曲马多", "舍曲林"},   "Severe", "pairwise", "5-HT 综合征"),
            ({"曲马多", "氟西汀"},   "Severe", "pairwise", "5-HT 综合征"),
            ({"利奈唑胺", "舍曲林"}, "Severe", "pairwise", "5-HT 综合征"),
            ({"硝酸甘油", "西地那非"}, "Severe", "pairwise", "致命低血压"),
        ]
        drug_set = set(req.drugs)
        hits = []
        for anchor_set, sev, ttype, mech in SEVERE_ANCHORS:
            if anchor_set.issubset(drug_set):
                hits.append((sorted(anchor_set), sev, ttype, mech))

        anchor_block = ""
        if hits:
            anchor_block = "## ⚠️ 强制独立报告的 Severe 锚点（最高优先级）\n"
            anchor_block += "下列药对在用户清单中已确认存在，**必须**在 conflicts 数组中**各自独立成条**（不可省略、不可被任何 cumulative 通路吸收/合并；否则视为输出错误）：\n"
            for i, (drugs_pair, sev, ttype, mech) in enumerate(hits, 1):
                anchor_block += f"  {i}. drugs={drugs_pair}  severity={sev}  type={ttype}  mechanism: {mech}\n"
            anchor_block += "\n这些锚点报完后，再去识别其它 cumulative 通路。\n\n"

        # 强制触发联网搜索 + 完整组合遍历
        user_msg = (
            f"# 任务：审查 {n} 药联用相互作用，要求联网检索权威资料后综合分析\n\n"
            f"药品清单：{json.dumps(req.drugs, ensure_ascii=False)}\n\n"
            f"{anchor_block}"
            f"## 第一步：必须先联网搜索（强制）\n"
            f"请先调用联网搜索，依次检索以下查询，获取最新临床证据：\n"
            f"1. \"{' '.join(req.drugs)} 相互作用\"\n"
            f"2. \"{' '.join(req.drugs)} drug interaction lexicomp\"\n"
            f"3. \"{' '.join(req.drugs[:3])} cumulative interaction\"（如药数≥3）\n"
            f"重点关注 Drugs.com、Lexi-Comp、UpToDate、FDA Label、中国药品说明书等权威源。\n\n"
            f"## 第二步：基于搜索结果 + 训练知识，遍历所有组合\n"
            f"必须扫描的组合空间：{' + '.join(combos_breakdown)} = {total_combos} 个组合\n"
            f"**不能只报 pairwise（两两）——必须主动检查 3 药、4 药、5 药 cumulative 通路**：\n"
            f"  - 肾毒性三联（NSAID+ACEI/ARB+利尿剂）\n"
            f"  - RAAS 升钾三联（ACEI/ARB+保钾利尿剂+钾盐）\n"
            f"  - 出血累加（抗凝+NSAID+SSRI/抗血小板）\n"
            f"  - CYP 多酶抑制叠加（多个 CYP 抑制剂同时存在 + 底物）\n"
            f"  - QT 延长多联、CNS 抑制三联、跌倒五联等（参考 system prompt 的必查通路库）\n"
            f"在 summary 中**必须显式声明**：\"已审查 {n} 药 {total_combos} 个组合\"。\n\n"
            f"## 第三步：按 system prompt 的 JSON 格式输出，type 字段严格区分 pairwise（=2药，非 CYP）/ metabolic（=2药，CYP/转运体介导）/ cumulative（≥3药）。"
        )
        if req.patient_info:
            user_msg += f"\n\n## 患者信息\n{json.dumps(req.patient_info, ensure_ascii=False)}"

        result, raw = await call_llm(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_SCAN},
                {"role": "user", "content": user_msg},
            ],
            model=LLM_MODEL,
            return_meta=True,
        )
        # 后处理：补默认 id / brief，防止前端 undefined
        for i, c in enumerate(result.get("conflicts", [])):
            c.setdefault("id", f"c{i+1}")
            c.setdefault("brief", (c.get("mechanism") or "")[:30])
            c.setdefault("evidence_source", [])
            c.setdefault("confidence", "moderate")

        # 提取火山方舟 bot 的联网搜索引用，附在响应顶层
        # raw.bot_usage.action_details[*].tool_details[*].output.data.data.results
        web_refs = []
        try:
            details = (raw.get("bot_usage") or {}).get("action_details", [])
            for det in details:
                for tool in det.get("tool_details", []) or []:
                    out = (tool.get("output") or {}).get("data", {}).get("data", {})
                    for r in out.get("results", []) or []:
                        web_refs.append({
                            "title": r.get("title", "")[:120],
                            "site": r.get("site_name") or r.get("source_type") or "",
                            "url": r.get("url") or r.get("link") or "",
                            "summary": (r.get("summary") or r.get("snippet") or "")[:200],
                        })
        except Exception:
            pass
        if web_refs:
            result["web_references"] = web_refs
            result["web_search_used"] = True
        else:
            result["web_search_used"] = False
    except LLMError as e:
        raise HTTPException(502, f"LLM 调用失败：{str(e)[:200]}")

    # 可选保存到 family
    if req.family_id:
        with sqlite_conn() as conn:
            conn.execute(
                "UPDATE families SET conflicts = ?, updated_at = ? WHERE family_id = ?",
                (json.dumps(result, ensure_ascii=False), int(time.time()), req.family_id)
            )

    return result


@app.post("/api/ocr")
async def ocr_photo(file: UploadFile = File(...)):
    """多模态药品识别 - 调用 qwen-vl-plus。失败时返回真实错误，不再用固定剧本欺骗。"""
    # 1. 大小校验放宽到 15MB（现代手机原图常见 5-10MB）
    content = await file.read()
    size_mb = len(content) / 1024 / 1024
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(
            413,
            f"图片过大 ({size_mb:.1f}MB)，请压缩到 15MB 以内或重新拍摄"
        )

    b64 = base64.b64encode(content).decode()
    data_url = f"data:{file.content_type};base64,{b64}"

    # 2. 调用 VL 模型（失败时直接抛出，不再兜底成假数据）
    try:
        result = await call_llm(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_OCR},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "识别这张图里的所有药品，严格 JSON 输出。"},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            model=LLM_MODEL_VL,
        )
    except LLMError as e:
        raise HTTPException(502, f"千问 VL 调用失败：{str(e)[:200]}")
    except Exception as e:
        raise HTTPException(500, f"OCR 处理异常：{str(e)[:200]}")

    # 3. 校验返回结构，拒绝把空/错误结构当成成功
    drugs = result.get("recognized_drugs", []) if isinstance(result, dict) else []
    if not drugs:
        raise HTTPException(
            422,
            "未在图片中识别出任何药品。可能原因：图片模糊、角度不佳、或不是药盒。请重拍清晰特写后再试。"
        )

    return result


# ==========================================================
# 路由: 邀请 & 加入
# ==========================================================
@app.post("/api/invite/create")
async def create_invite(family_id: str = Body(...), inviter_nickname: str = Body(...)):
    token = secrets.token_urlsafe(12)
    now = int(time.time())
    with sqlite_conn() as conn:
        conn.execute(
            "INSERT INTO invite_tokens(token,family_id,inviter_nickname,created_at) VALUES (?,?,?,?)",
            (token, family_id, inviter_nickname, now)
        )
    return {"token": token, "family_id": family_id, "inviter_nickname": inviter_nickname}


@app.get("/api/invite/{token}")
async def lookup_invite(token: str):
    with sqlite_conn() as conn:
        row = conn.execute("SELECT * FROM invite_tokens WHERE token = ? AND used = 0", (token,)).fetchone()
        if not row:
            raise HTTPException(404, "邀请链接无效或已使用")
        family = conn.execute("SELECT * FROM families WHERE family_id = ?", (row["family_id"],)).fetchone()
        if not family:
            raise HTTPException(404, "家庭不存在")
    return {
        "token": token,
        "family": _family_dict(family),
        "inviter_nickname": row["inviter_nickname"],
    }


@app.post("/api/join")
async def join_family(req: JoinReq):
    """通过邀请链接加入家庭"""
    family_id = req.family_id
    if req.token:
        with sqlite_conn() as conn:
            t = conn.execute("SELECT * FROM invite_tokens WHERE token = ? AND used = 0", (req.token,)).fetchone()
            if not t:
                raise HTTPException(404, "邀请链接无效或已使用")
            family_id = t["family_id"]
            # 标记已使用（多次使用场景可注释掉）
            # conn.execute("UPDATE invite_tokens SET used = 1 WHERE token = ?", (req.token,))

    if not family_id:
        raise HTTPException(400, "必须提供 token 或 family_id")

    # Check family exists
    with sqlite_conn() as conn:
        family = conn.execute("SELECT family_id FROM families WHERE family_id = ?", (family_id,)).fetchone()
        if not family:
            raise HTTPException(404, "家庭不存在")

        # Create user
        user_id = "u_" + secrets.token_hex(4)
        now = int(time.time())
        conn.execute(
            "INSERT INTO users(user_id,email,nickname,role,family_id,is_guest,created_at) VALUES (?,?,?,?,?,0,?)",
            (user_id, req.email, req.nickname, req.role, family_id, now)
        )

    return {"user_id": user_id, "family_id": family_id, "nickname": req.nickname, "role": req.role}


# ==========================================================
# 路由: 短信预览（mock）
# ==========================================================
@app.post("/api/sms/preview")
async def sms_preview(
    phone: str = Body(...),
    body: str = Body(...),
    sender_name: str = Body("家人"),
):
    """演示模式：返回预览数据，不真实发送"""
    return {
        "mode": "preview",
        "phone": phone,
        "body": body,
        "sender_name": sender_name,
        "sent_at": int(time.time()),
        "note": "演示模式，未真实发送。真实版本：一期 sms: 调起 / 二期企业短信网关",
    }


# ==========================================================
# 健康检查
# ==========================================================
@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "llm_configured": bool(LLM_API_KEY),
        "llm_base_url": LLM_BASE_URL,
        "llm_model": LLM_MODEL,
        "time": int(time.time()),
    }


# ==========================================================
# 静态文件服务（挂载前端）
# ==========================================================
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="app")


@app.get("/")
async def root():
    """重定向到前端入口"""
    index = FRONTEND_DIR / "login.html"
    if index.exists():
        return FileResponse(index)
    return JSONResponse({
        "message": "用药守护后端",
        "frontend": str(FRONTEND_DIR),
        "frontend_exists": FRONTEND_DIR.exists(),
        "api_docs": "/docs",
    })


# ==========================================================
# 本地启动
# ==========================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host=HOST,
        port=PORT,
        reload=True,
    )
