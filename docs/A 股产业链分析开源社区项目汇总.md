A 股产业链分析开源社区项目汇总
重要提示：全部项目仅用于投研学习，不构成投资建议；大部分 Skill 只是分析框架，不自带付费金融数据库，需要自行对接 AKShare、Tushare、研报文本等数据源；部分项目需要 Claude Code / CodeBuddy / OpenClaw 这类 Agent 环境运行GitHub。
一、LLM‑Agent Skill（提示词 / 工作流，直接给大模型用）
1. industry‑chain‑research（v4.1）⭐重点推荐GitHub
Github：ivanyinjc‑blip/industry‑chain‑research
定位：成熟的 A 股 / 港股产业链研究 Skill，流水线完整
核心能力：赛道口径拆解、上中下游拆分、供需缺口识别、产业周期定位、反证校验，内置chain‑radar行业雷达扫描 ETF 赛道，强制加入证伪环节，避免单边乐观。
运行环境：Claude Code、OpenAI Codex CLI；也可以直接复制 prompt 到豆包使用。
2. Serenity‑Skill（InvestAgent 内置）GitHub
Github：tohnee/investagent
定位：供应链瓶颈识别 Skill
核心能力：8 层价值链映射，专门挖掘赛道卡脖子环节、壁垒、扩产约束，输出候选标的池，强调以公告、纪要、招股书作为证据来源，适合半导体、机器人、算力等高景气赛道。
3. macro‑chain‑research‑skillGitHub
Github：wenxin‑27‑11/macro‑chain‑research‑skill
定位：轻量化行业主题研究 Skill
核心能力：目录化 prompt 模板，支持赛道研究、个股业务拆解、候选池更新；自带示例文档（人形机器人 demo），输出结构化 markdown 报告，适合二次修改自定义。
4. invest（CodeBuddy Skill）GitHub
Github：harrischen/invest
定位：A 股港股一体化投研 skill
核心能力：趋势雷达扫描、完整产业链拆解、瓶颈环节定位、基本面 + 技术面综合输出；完整工作流：大趋势确认→产业链拆解→供需验证→定性选股。
5. china‑stock‑research‑skillsGitHub
Github：spikehongg/china‑stock‑research‑skills
定位：A 股完整投研技能集
核心能力：业务拆分、竞争格局、护城河、产业链竞争、风险催化剂；母 skill orchestrator 自动编排整套分析链路。
二、产业链知识图谱 & 可视化项目（数据、图谱渲染）
1. ChainKnowledgeGraph（数据集）⭐重点推荐GitHub
Github：liuhuanyong/ChainKnowledgeGraph
定位：开源 A 股产业链知识图谱数据集
核心能力：4600+A 股上市公司、511 个行业、9 万 + 产品实体；包含上游原材料、下游产品、主营产品、行业从属关系；拿到原始关系数据，可以自己做二次开发。
注意：数据偏静态，需要自己更新迭代。
2. AI‑ChainGraph（ai‑chaingraph）
Github：judefluen‑coder/ai‑chaingraph
定位：可溯源 AI 产业链研究地图
核心能力：从赛道出发找公司，而不是从公司找赛道；每一条上下游关系附带来源依据，不做打分、不荐股，适合 AI、算力相关产业链。
3. brainmap‑pandora 3D 星空产业链可视化GitHub
Github：ciuyity‑lgtm/brainmap‑pandora
定位：交互式 3D 可视化，单 HTML 开箱即用
核心能力：565 只 A 股、1807 条产业链关系；点击个股自动展开上下游星系视图，无需部署后端，浏览器直接打开。
4. stock‑industry‑chain（Claude Code 插件）GitHub
Github：naghceuz/stock‑industry‑chain
定位：输入股票，生成交互式产业链图谱
核心能力：输入个股代码，渲染上下游图谱卡片，附带 K 线；零 API Key，适合快速查看单公司供应链。
三、完整本地工具项目（后端 + 前端，可本地部署）
1. a‑share‑industry‑research‑tool A 股产业链龙头分析器GitHub
Github：Alchvon/a‑share‑industry‑research‑tool
定位：本地完整工作台
核心能力：FastAPI 后端 + SQLite 本地库；对接 AKShare、Tushare、efinance 数据源；LLM 产业链拆解，可手动编辑产业链节点，导出 Markdown 研究报告，内置 AI、机器人、光伏、半导体等赛道知识库。
2. industry‑research 行业研究引擎GitHub
Github：geekjourneyx/industry‑research
定位：Go 语言研究引擎 + Agent Skill
核心能力：强调证据台账、反证记录、置信度评估；输出可复核的行业研究报告，避免大模型 “幻觉式产业链”，适配 Claude Code、OpenClaw。
四、选型建议
普通用户，不想写代码：直接复制 Skill 里的 system prompt，粘贴给豆包使用，优先参考industry‑chain‑research的分析框架。
想做图谱、拿原始上下游关系：下载ChainKnowledgeGraph数据集。
使用 Claude Code / OpenClaw Agent 环境：直接 clone industry‑chain‑research、Serenity‑Skill。
本地部署完整工作台：选a‑share‑industry‑research‑tool。
开源项目共同局限
公开开源项目没有 Wind 一致预期、权威产能数据，只能做逻辑框架；精确产业数据需要商业数据源。
部分项目维护活跃度不同，部分仅为原型 demo。
LLM 存在幻觉，产业链输出务必对照财报、招股书、行业公开资料交叉核验。