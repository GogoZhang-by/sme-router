# HANDOFF · 交接给 AI 编程助手（Trae）

> 交接时间：2026-12-01 22:10｜截止：2026-12-11 23:59:59
> 本文是开工前必读的第一份文件。读完再看 `docs/DECISIONS.md`（选型与坑）、
> `docs/EXPERIMENTS.md`（实验数字）、`docs/DATA_DICT.md`（字段与真实性声明）。

---

## 一、一句话现状

**内核已经跑通，不用你从零搭。** L1 三通道编码、L2 老虎机闭环、L3 话术与合规全部实现，
端到端 15 秒，消融表显示图谱 +1.59pp、文本 +1.57pp。剩下的是**换真实数据、组装交件、做路演**，
不是补算法。

## 二、先做这三件事验证环境（约 1 分钟）

```bash
python -m scripts.make_placeholder_data   # 应输出 customers: 200 / edges: 573
python -m sme_router.pipeline --stage all        # 应输出四行消融表
python -m sme_router.generate.script_gen         # 应输出 4 条话术
```

四条消融的预期数字（差太多说明环境被改坏了）：

```
full          avg=0.6457  efficiency=87.86%
no_graph      avg=0.6297  efficiency=85.67%
no_text       avg=0.6300  efficiency=85.72%
structured    avg=0.6221  efficiency=84.64%
```

## 三、已完成且已验证

| 模块 | 文件 | 验证方式 |
| --- | --- | --- |
| 占位数据与构图 | `scripts/make_placeholder_data.py` | 200 客户 / 573 边 / 平均度 5.73 |
| 结构化通道 | `sme_router/encode/structured.py` | 27 维，缺失填充比例记入 meta |
| 文本通道 | `sme_router/encode/text_channel.py` | 8 维，手工语义编码（**待换 FinBERT**） |
| 图通道 | `sme_router/encode/graph_channel.py` | 两层传播 + L2 归一化 + 链接预测，10 维（8 GNN + 2 拓扑） |
| 画像合成 | `sme_router/encode/pipeline.py` | 52 维 → PCA/截断到 16 维 |
| 仿真器 | `sme_router/decide/simulator.py` | 纯函数，固定种子可复现 |
| LinUCB / ε-greedy | `sme_router/decide/bandit.py` | Sherman-Morrison 增量更新 |
| 评估与消融 | `sme_router/decide/evaluate.py` | 后悔值按期望算，不含噪声 |
| 话术 + 合规 | `sme_router/generate/script_gen.py`、`compliance.py` | 可拦"先批下来"类软承诺 |
| 灵珠前端 | 平台侧 | 四栏联动、风险面板、字段风险卡已上线预览 |

## 四、未完成清单（按优先级，做完一项划掉一项）

### P0 · 替换真实数据（最高优先，12/2 完成）
1. 下载 Kaggle `Synthetic SME Credit Pre-Scoring Dataset`，写 `scripts/import_kaggle.py` 映射到 `docs/DATA_DICT.md` 第三节字段表。
2. 用企查查接口采样 30 家同园区/同产业链企业，**采样时立即脱敏**，只留代号与关系类型。
3. 替换后重跑 `python -m sme_router.pipeline --stage all`，确认四条消融数字没有崩。
   **验收**：新数据下 full 仍优于 no_graph 与 no_text。

### P0b · 前后端数据对齐（12/2）
前端展示的 K-01~K-08 字段（行业/规模/年限/区域/信号/风险项）必须与 `data/processed/customers.json` 的
前 8 条**完全一致**。当前是对齐的，换真实数据时别把这 8 条冲掉——前端整份演示都挂在这 8 个样本上。
**验收**：逐个字段比对，8 条零差异。

### P1 · 图通道继续调优（12/6 前，有余力再做）
当前链接预测损失 0.97，偏高（理想 <0.7）。可尝试：加大 epoch、调 lr、增加二阶邻居正样本。
**但如果 P0 之后 full 已经明显优于 no_graph，这项可以不做**——调优不是主线，别在这里耗时间。

### P2 · L3 接大模型（可选）
`generate_script(customer, arm_id)` 接口不变，把模板换成 LLM 调用。
**必须保留三重约束**：只输入脱敏画像、生成后强制过 `check_script`、失败重写最多 3 次。
没有 API key 就维持模板版，**模板版完全能满足交件要求**，不要为了"看起来高级"引入不稳定依赖。

### P3 · 录屏（12/8，3 分钟）
按这个脚本拍：
1. 打开前端，点一个**有风险**的客户（K-03 或 K-06）
2. 指准入筛查：行政处罚 1 条，结论"需谨慎"
3. 指策略推荐顶部：政策红利型因风险降权，排序 #3→#8
4. 拖探索强度滑块，指 12 组策略得分重排
5. 切换话术参数（口语→商务正式），指文案变化
6. 点风险字段卡，指"替代表述"
7. 切到本地终端，跑 `python -m sme_router.pipeline --stage all`，露出四条消融数字
8. 收尾一句："界面是演示切片，模型真实输出在本地链路，种子可复现。"

**第 7 步是关键**——它把"前端数字是写死的"这件事变成你的主动声明，而不是被评委问出来。

### P4 · ZIP 组装（12/9）
```
xiaowei-router.zip
├── README.md
├── docs/            # DECISIONS / DATA_DICT / EXPERIMENTS
├── sme_router/             # 全部代码
├── scripts/
├── data/processed/  # 脱敏后数据
├── data/graph/
├── experiments/     # 曲线图 + 消融表 + 逐轮轨迹
└── 演示录屏.mp4
```
**原始数据（data/raw/）不许进包。** 单包 ≤100MB。解压后必须能按 README 跑通。

### P5 · 路演稿（12/10）
开场用痛点，不讲技术："一个做五金件的小微老板，跑三家银行都被说材料不够。客户经理手里其实有他的工商信息、有他刚中标的公告，但没人把这些拼起来告诉他该推什么。"
技术后置。每讲一项技术，准备回答"去掉它会怎样"。

## 五、四个已经踩过的坑（别再踩）

| 坑 | 现象 | 根因 | 已修 |
| --- | --- | --- | --- |
| **嵌入未归一化** | 链接预测损失 0.91，比随机 0.693 还差 | 点积尺度大 → sigmoid 饱和 → 梯度消失 | 逐行 L2 归一化 + 对应反向传播 |
| **维度太高** | 64 维时 LinUCB 输给不看上下文的基线 | 每臂样本仅数百，64 维严重过参数化 | 降到 16 维 |
| **α 未按量纲标定** | α=1.0 时探索项 ≈5.66，压过 0–1 的奖励 | 公式对、标定错，退化为随机试探 | 降到 0.2 |
| **latent 没给图留决策价值** | 去图谱反而涨 1.1pp | 图通道编的信息在决策上无用，纯噪声 | 让 `peer` 偏好依赖同园区邻居数 |

**还有一条纪律**：图嵌入**不许**用转化标签训练。用了就是标签泄漏，消融表全部作废。

## 六、架构纪律（违反即返工）

1. GNN 与 FinBERT 只准出现在 L1，**决策权只在 L2 的 Bandit**。
2. 所有常量集中在 `sme_router/config.py`，不许散落。
3. `Simulator` 必须保持纯函数，任何人改动后都要验证同种子重跑一致。
4. 话术生成后必须过 `compliance.check_script`，不许为了演示效果关掉。
5. 公开材料不出现真实企业名、法人、统一社会信用代码。
6. 代码里不出现"用 FinBERT 理解企业经营"这类表述——它只读公开经营信号文本。

## 七、给 Trae 的第一条指令（可直接粘贴）

```
这是"普惠小微获客策略路由台"的内核代码，已跑通。请先做三件事：

1. 读 README.md、docs/DECISIONS.md、docs/EXPERIMENTS.md、docs/DATA_DICT.md、
   HANDOFF.md，理解三层架构与已踩过的四个坑，不要重复发明。
2. 运行 HANDOFF.md 第二节的三条命令，核对四条消融数字是否符合预期
   （full 0.6457 / no_graph 0.6297 / no_text 0.6300 / structured 0.6221）。
   数字对不上就先排查，不要往下写。
3. 然后按 HANDOFF.md 第四节的顺序推进，从 P0（替换真实数据）开始。
   每完成一项，在 docs/DECISIONS.md 追加一条：选了什么、放弃了什么、代价是什么。

约束：不要改动 sme_router/encode 与 sme_router/decide 的接口签名；不要在 L1 之外引入新模型；
不要用转化标签训练图嵌入。凡是我没明确要求的技术，不要自行添加。
```

## 八、时间账

内核已完成，原计划 12/6 才到这一步，现在提前了 5 天。剩余工作集中在**数据替换（1 天）+ 交件（1 天）+ 录屏路演（2 天）**。
**不要因为内核跑通就回头重构它。** 现在的数字已经够写进答辩，把时间花在数据真实性和路演表达上，那里才是评审打分的地方。
