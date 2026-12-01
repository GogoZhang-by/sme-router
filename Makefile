# sme-router 人类入口。Windows 用户可直接执行对应的 python / pytest / ruff 命令。
PY ?= python

.PHONY: data run test check lint type smoke clean

## 生成占位数据（固定种子）
data:
	$(PY) -m scripts.make_placeholder_data

## 端到端跑通 + 消融
run:
	$(PY) -m sme_router.pipeline --stage all

## 单元测试
test:
	pytest

## 一键体检：lint + 类型 + 测试
check: lint type test

## 代码风格与静态检查
lint:
	ruff check .

## 类型检查
type:
	mypy sme_router

## CI 冒烟：断言 LinUCB 效率 > 0.85
smoke:
	$(PY) -m sme_router.pipeline --stage p2

## 清理生成产物
clean:
	rm -rf experiments/*.csv experiments/*.png experiments/*.json
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
