# 用药守护

> 给子女做的父母用药管家——让子女替父母管好每天的药，不麻烦老人，不漏吃、不吃错。

---

## 🎯 产品定位

**两个核心能力**：

1. **用药冲突检查**（差异化亮点）— 三层混合架构：结构化知识图谱 + RAG 向量检索 + LLM 合成，识别 pairwise / cumulative / metabolic 三类冲突，四档严重度 + 家属/医生双版本输出
2. **服药提醒**（老人零操作）— 短信通道，老人 100% 收得到，零打卡

---

## 🗂 目录结构

```
用药守护/
├── CLOUDMAP.md                   项目活账本（跨窗口续传）
├── README.md                     本文件
│
├── prototype/                    前端（10 页 · Tailwind + Vanilla JS）
│   ├── login.html                P0 登录页
│   ├── setup-patient.html        P0.5 患者信息录入
│   ├── index.html                P1 首页看板
│   ├── add-med.html              P2 录药（拍照 + 手动双输入）
│   ├── confirm-med.html          P2.5 OCR 识别确认（可点改）
│   ├── conflicts.html            P3 扫描结果
│   ├── detail.html               P4 冲突详情（家属/医生版 Tab）
│   ├── invite.html               P5 邀请家人（复制链接）
│   ├── join.html                 P5.5 加入家庭
│   └── shared/
│       ├── style.css             设计系统（温润中式手札）
│       ├── demo-data.js          剧本 + 本地状态管理
│       └── app.js                工具函数 + 后端代理
│
├── backend/                      后端（FastAPI + SQLite）
│   ├── server.py                 主服务（单文件）
│   ├── requirements.txt          Python 依赖
│   └── .env                      API key & 配置（不提交 git）
│
└── prompts/                      Prompt 文档
    ├── 面试展示版.md              给面试官看的架构叙事版
    └── 生产运行版.md              真实部署用的 5-6 药优化版
```

---

## 🚀 快速启动

### 方式一：纯前端（最轻，localStorage 存数据）

不需要后端，直接双击打开 `prototype/login.html` 即可。

用"🎬 游客体验"一键进入，已预置王阿姨 6 药演示数据。

---

### 方式二：前端 + 后端（推荐 · 可调真实 LLM）

```bash
# 1. 安装 Python 依赖
cd backend
pip install -r requirements.txt

# 2. 启动服务
python server.py

# 3. 访问
# 浏览器打开 http://127.0.0.1:8000 → 自动跳转 login.html
# API 文档：http://127.0.0.1:8000/docs
```

后端会自动挂载 `../prototype` 作为静态文件。API key 已配置在 `backend/.env`，调用 **千问 DashScope** (`qwen-plus` + `qwen-vl-plus`)。

---

## 🎨 设计系统

- **美学方向**：温润中式手札（Warm Clinical Letters）
- **色系**：米纸底 + 深玉青主色 + 赭石点缀
- **字体**：Noto Serif SC (标题) + Noto Sans SC (正文)
- **严重度**：四档色标（Severe 深红 / Major 赭红 / Moderate 琥珀 / Minor 石灰）
- **遵循**：Vercel Web Interface Guidelines（ARIA、focus-visible、tabular-nums、reduced-motion）

---

## 🏗 技术架构

### 前端
- 纯 HTML + CSS + Vanilla JS（无构建步骤）
- 响应式：手机 / 桌面同一套代码，Tailwind 断点
- 数据层：优先后端 API → 降级 localStorage → 剧本兜底

### 后端
- FastAPI（异步）+ SQLite（单文件数据库）
- LLM 代理：API key 在后端，前端不暴露
- Endpoints：
  - `POST /api/auth/register` - 邮箱注册
  - `POST /api/auth/guest` - 游客登录（含种子数据）
  - `GET /api/family/{id}` - 获取家庭档案
  - `PUT /api/patient` - 保存患者信息
  - `POST /api/meds` - 添加药品
  - `DELETE /api/meds/{family}/{idx}` - 删除药品
  - `POST /api/scan` - 扫描冲突（LLM 代理）
  - `POST /api/ocr` - 药盒照片识别（VL 代理）
  - `POST /api/invite/create` - 生成邀请 token
  - `POST /api/join` - 通过邀请加入家庭
  - `POST /api/sms/preview` - 短信预览（mock）

### 冲突检测
- **三层架构**：
  - Layer 1 · 知识图谱（结构化，精度底线）
  - Layer 2 · RAG 向量检索（解释机制）
  - Layer 3 · LLM 合成（双版本输出）
- **Demo 实现**：剧本命中优先（6 种药组合确定性演示）→ LLM 兜底任意输入

---

## 🎬 演示剧本

### 黄金演示路径（3-5 分钟）

1. 登录页 → 点"🎬 游客体验"
2. 首页看到 王阿姨 + 今日用药时刻表 + 6 种药箱
3. 点"📱 立即发送测试短信"→ 桌面弹 iPhone 样式预览 / 手机调起短信 App
4. 点"查看全部冲突"→ 触发扫描（五阶段动画）→ 5 条风险卡片
5. 点 Major 级"布洛芬 × 华法林"→ 详情页 → 切换家属/医生版
6. 点"复制专业版"→ toast 提示已复制（真剪贴板）
7. 返回首页 → 点"邀请家人"→ 生成链接 → 一键复制到微信
8. 返回 add-med 演示"手动加药 + 拍照上传"

### 六药关键组合（触发 5 条冲突）

```
替米沙坦 + 螺内酯 + 布洛芬 + 华法林 + 氟康唑 + 辛伐他汀
```

会检出：
- Major × 4（布洛芬×华法林 / 氟康唑×华法林 / 氟康唑×辛伐他汀 / 肾毒性三联）
- Moderate × 1（替米沙坦×螺内酯）

---

## 📋 关键决策（已锁定）

1. **目标用户**：40+ 子女，替 60+ 父母管药（付费意愿最强群体）
2. **两件事**：提醒 + 冲突（砍掉购药、问诊、打卡）
3. **老人端零操作**：短信 only，无需回复
4. **用药冲突是核心差异化**：国内 C 端稀缺能力
5. **产品哲学**：陪伴式，不监视式
6. **推送通道**：一期子女手机 sms: 调起 / 二期企业短信网关

---

## 📎 相关文档

- 项目活账本：[CLOUDMAP.md](./CLOUDMAP.md)
- 生产 Prompt：[prompts/生产运行版.md](./prompts/生产运行版.md)
- 面试 Prompt：[prompts/面试展示版.md](./prompts/面试展示版.md)

---

## 📝 License

Demo 项目，面试与内部展示使用。
