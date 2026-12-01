# 贡献指南

感谢你愿意为 sme-router 贡献代码。请先阅读 [README.md](README.md) 与 [docs/DECISIONS.md](docs/DECISIONS.md)，理解三层架构与已踩过的坑。

## 三条不可妥协的架构红线

1. GNN 与 FinBERT 只准出现在 L1，**决策权只在 L2 的 Bandit**。
2. `Simulator` 必须保持纯函数，改动后需验证同种子重跑一致。
3. 图嵌入**不许**用转化标签训练——用了就是标签泄漏，消融表全部作废。

## 开发流程

```bash
# 1. 安装开发依赖
pip install -e ".[dev]"

# 2. 生成占位数据（固定种子，可复现）
python -m scripts.make_placeholder_data

# 3. 跑测试
pytest

# 4. 跑 lint 与类型检查
ruff check .
mypy sme_router
```

## 提交规范

- Commit message 使用 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/)：`<type>(<scope>): <描述>`。
- type 取 `feat` / `fix` / `refactor` / `docs` / `chore` / `test` / `build`。
- 一次提交只做一类改动；重构与格式化分开提交。
- 提交前通过 `make check`。

## 数据与隐私

- 公开材料不出现真实企业名、法人姓名、统一社会信用代码。
- 原始数据（`data/raw/`）永不入库，脱敏后数据才允许提交。
