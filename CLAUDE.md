# 用药守护 · 项目上下文（CLAUDE.md）

> 新 Claude 进来先读这个文件 + CLOUDMAP.md，5 分钟接上前面的活。
> 这是产品代号 **用药守护**（旧称：慢病爸妈小管家）的项目入口。

---

## 1. 一句话定位

> **给子女做的父母用药管家** —— 替子女管好父母每天的药，不麻烦老人，不漏吃、不吃错。

只做两件事，其他全砍：
1. **用药冲突检查**（核心差异化）—— 三层混合架构 KG + RAG + LLM；四档严重度；家属版/医生版双切换
2. **服药提醒**（老人零操作）—— 短信通道，老人 100% 收得到

---

## 2. 用户故事（演示主角）

- **王阿姨**，68 岁，高血压 + 糖尿病 + 房颤，每天 5–6 种药
- **小王**，38 岁，北京工作，王阿姨的儿子（产品主用户）

**典型 6 药组合（demo 主剧本，必触发 5 条冲突）**：

```
替米沙坦 + 螺内酯 + 布洛芬 + 华法林 + 氟康唑 + 辛伐他汀
```

5 条冲突包括：4 条 Major（出血/INR 飙升/肌溶/肾毒性三联）+ 1 条 Moderate（升钾）。

---

## 3. 关键路径

| 用途 | 路径 |
|---|---|
| 项目根 | `~/Documents/claude空间/用药守护/` |
| 前端 | `prototype/`（10 个 HTML，无构建步骤）|
| 后端 | `backend/`（FastAPI 单文件）|
| Prompts | `prompts/`（面试展示版 + 生产运行版）|
| 活账本 | `CLOUDMAP.md`（决策历史/进度/隐式约定）|
| 完整说明 | `README.md` |

---

## 4. API 配置（关键 · 不要外泄）

- **平台**：千问 DashScope（OpenAI 兼容格式）
- **endpoint**：`https://dashscope.aliyuncs.com/compatible-mode/v1`
- **API Key**：见 `backend/.env`（不入 git，参考 `backend/.env.example`）
- **文本模型**：`qwen-plus`（冲突扫描）
- **视觉模型**：`qwen-vl-plus`（药盒 OCR，已实测 5s 返回，0.98 置信度）

---

## 5. 启动方式

### 方式一：纯前端（最轻）
双击 `prototype/login.html` → 点"游客体验"。localStorage 全本地存储，剧本数据已预置。

### 方式二：前后端（推荐 · 真调 LLM）
```bash
cd backend
source .venv/bin/activate     # venv 已建好
python server.py              # 默认 127.0.0.1:8000
# 浏览器：http://127.0.0.1:8000
```

后端会代理 LLM 调用，前端不暴露 API key。

---

## 6. 已锁定决策（不再讨论）

| # | 决策 | 不要回头改 |
|---|---|---|
| 1 | 目标用户：40+ 子女替 60+ 父母管药 | ✅ |
| 2 | 只做"提醒 + 冲突"，砍续方/购药/打卡 | ✅ |
| 3 | 老人端零操作（短信 only，无打卡）| ✅ |
| 4 | 用药冲突 = 核心差异化 | ✅ |
| 5 | 产品哲学：陪伴式，不监视式 | ✅ |
| 6 | 推送通道：一期子女手机 sms: 调起 / 二期企业短信网关 | ✅ |
| 7 | LLM 平台：千问 DashScope（已用 API key 实测）| ✅ |
| 8 | 设计系统：温润中式手札（米纸底+深玉青+赭石）+ Vercel Web Guidelines | ✅ |
| 9 | 不做 App，只做 Web（响应式同时支持桌面+手机）| ✅ |
| 10 | 邮箱注册（无验证码）/ 游客一键登录 | ✅ |

---

## 7. 当前状态（2026-04-23 早晨）

- **phase**: deliver（交付期）
- 10 页前端 + 后端全部完成
- 后端实测通过（含真·千问扫描 + 真·VL OCR）
- **新近改动**：品牌名 慢病爸妈小管家 → **用药守护**；logo 改为蓝色盾牌+绿色胶囊+加号 SVG（首页/登录页已替换）

### 用户最近反馈（待响应）
1. 拍照 OCR 之前没真调 LLM —— **已修**（confirm-med.html 已改为真调 /api/ocr）
2. "首页迷路" —— **已修**（confirm-med 和 detail 加了"🏠 首页"按钮）

---

## 8. 用户偏好 / 隐式约定（重要）

- **解释要白话，结论要专业**：用户自称小白，但判断力强，不要堆术语
- **架构改动分步静默执行**：已确认的改动按步骤自己做，不逐步汇报；只在推演出 bug 时停下
- **诚实**：对用户不能糊弄，但对外（PRD/面试话术）可以包装
- **苏苏工作流**：susu 第二大脑（`~/Library/Mobile Documents/iCloud~md~obsidian/Documents/第二大脑/susu/`）有完整流水线/督导规则，参考 `susu/CLAUDE.md`
- **CloudMap 铁律**：
  - 项目目录有 CLOUDMAP.md → 会话开场必读
  - 决策锁定 / 阶段切换 / 交付物完成 / 子 Agent 返回 → 即时写回
  - status != completed 时**绝不清除**（断点保留）
- **不做 PRD**：用户明确说过"我也不太看 PRD"，直接做原型图

---

## 9. 设计系统要点

- **字体**：标题 `Noto Serif SC`（Google Fonts），正文 `Noto Sans SC`
- **配色**：
  - 米纸底 `#F7F3EA`
  - 主色深玉青 `#174C4F` (var: --jade)
  - 点缀赭石 `#B5513B` (var: --clay)
  - 严重度：Severe 深红 / Major 赭红 / Moderate 琥珀 / Minor 石灰
- **logo**：蓝色盾牌 + 绿色胶囊药丸（带白色一半）+ 绿色 "+" 圆形徽章（SVG，inline 在 login.html 和 index.html）
- **遵循**：Vercel Web Interface Guidelines（aria-label、focus-visible、prefers-reduced-motion、tabular-nums、touch-action）

---

## 10. 接下来该做什么（优先级）

按用户反馈处理：

1. ✅ **拍照 OCR 真调 LLM**（已改 confirm-med.html，需用户验收）
2. ✅ **首页导航**（已加 🏠 首页按钮，需用户验收）
3. ⏭ 用户在新窗口里继续验收 + 提需求

---

## 11. 待验收项（建议新对话第一步做）

1. 启动后端：`cd backend && source .venv/bin/activate && python server.py`
2. 浏览器打开 `http://127.0.0.1:8000`
3. 走完整流程：登录页 → 游客体验 → 首页 → 加新药 → 拍照（用 `/tmp/drug-test/box.jpg` 或任何药盒照）→ 看真·OCR 结果 → 扫描相互作用 → 详情页 → 邀请家人

如果 OCR 慢了或卡了，先看 `tail -50 backend.log`。

---

## 12. 不要做的事（user 明确说过）

- ❌ 不要重新讨论已锁定决策（10 条见上）
- ❌ 不要写 PRD 文档
- ❌ 不要做 App / iOS / 小程序
- ❌ 不要接微信服务号 / 微信小程序
- ❌ 不要给老人加打卡功能
- ❌ 不要做电话验证码登录
- ❌ 不要构建预生成药对 JSON（坚持实时 API）
- ❌ 不要"药师一对一审核"这种重运营服务
- ❌ 不要搞硬件设备（智能药盒、天猫精灵等）

---

## 13. 文件交付清单（精简版）

```
用药守护/
├── CLAUDE.md                  ← 你正在看的这个
├── CLOUDMAP.md                ← 完整决策历史 + 进度
├── README.md                  ← 启动指南
├── prototype/
│   ├── login.html             P0 登录
│   ├── setup-patient.html     P0.5 患者信息录入
│   ├── index.html             P1 首页看板  ← "首页"
│   ├── add-med.html           P2 录药（拍照+手动）
│   ├── confirm-med.html       P2.5 OCR 识别确认
│   ├── conflicts.html         P3 扫描结果
│   ├── detail.html            P4 冲突详情
│   ├── invite.html            P5 邀请家人
│   ├── join.html              P5.5 加入家庭
│   └── shared/
│       ├── style.css          设计系统
│       ├── demo-data.js       剧本+种子数据
│       ├── app.js             API 代理 + 工具
│       └── logo.svg           独立 logo SVG（备用）
├── backend/
│   ├── server.py              FastAPI（18 个 endpoint）
│   ├── requirements.txt
│   ├── .env                   ← API key
│   └── .venv/                 venv 已建
└── prompts/
    ├── 面试展示版.md
    └── 生产运行版.md
```

---

## 14. 给新 Claude 的开场白模板

接到这个项目第一句话回用户：

> "我已读完 CLAUDE.md + CLOUDMAP.md。当前 phase: deliver，前后端 10 页 + FastAPI 都完成；最近改动：品牌名换'用药守护'+ 蓝色盾牌 logo；上次留的待办两件已修（confirm-med 真调 OCR、加'首页'按钮）。你想验收哪个流程，或者需要我接着改什么？"
