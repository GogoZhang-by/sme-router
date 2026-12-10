"""全局配置。所有常量集中于此，禁止散落到各模块（见 PROJECT_CONTEXT.md 第 6.4 节）。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
GRAPH_DIR = DATA_DIR / "graph"
EXPERIMENTS_DIR = ROOT / "experiments"

SEED = 42
N_CUSTOMERS = 200          # 实验集客户数；前端仅展示前 8 个演示切片 K-01~K-08
PROFILE_DIM = 16           # 统一画像向量 z 的目标维度

# ---------------- 臂定义：3 类产品 x 4 种话术 = 12 臂 ----------------
PRODUCTS = ["经营周转贷", "设备升级贷", "供应链订单贷"]
STYLES = ["政策红利型", "同业对标型", "场景痛点型", "数据背书型"]

ARM_TABLE = []
_n = 1
for _p in PRODUCTS:
    for _s in STYLES:
        ARM_TABLE.append({"arm_id": f"A{_n:02d}", "product": _p, "style": _s})
        _n += 1
ARM_IDS = [a["arm_id"] for a in ARM_TABLE]
ARM_MAP = {a["arm_id"]: a for a in ARM_TABLE}
ARM_LABEL = {a["arm_id"]: f"{a['product']}·{a['style']}" for a in ARM_TABLE}

# ---------------- 三层奖励口径 ----------------
REWARD_WEIGHTS = {"weak": 0.3, "strong": 0.5, "post": 0.2}

# ---------------- Bandit 超参 ----------------
LINUCB_ALPHA = 0.2
EPSILON_START = 0.3
EPSILON_MIN = 0.05
T_ROUNDS = 6000            # 单次实验的决策轮数

# ---------------- 图通道 ----------------
GNN_HIDDEN = 32
GNN_OUT = 8
GNN_EPOCHS = 300
GNN_LR = 0.02

# ---------------- 文本通道 ----------------
TEXT_DIM = 8               # 占位版：手工信号编码维度；真实版替换为 FinBERT 句向量

# ---------------- 合规：禁止表述 --------------
BANNED_PHRASES = [
    "保证获批", "百分百", "一定通过", "包过", "无需审核", "利率最低",
    "先批下来", "先批好", "额度能做", "稳过", "必然通过",
]

# ---------------- 行业与区域 --------------
INDUSTRIES = ["制造业", "批零业", "物流", "软件服务", "餐饮", "建筑装饰", "农产品加工", "纺织服装"]
REGIONS = [
    "苏州工业园区", "杭州西湖区", "宁波北仑港区", "南京江北新区",
    "无锡新吴区", "温州瓯海区", "合肥蜀山区", "上海嘉定区",
]

# ---------------- 风险负面清单：10 项 --------------
RISK_ITEMS = [
    "司法涉诉", "失信被执行", "行政处罚", "经营异常", "欠税公告",
    "税收违法", "股权出质与质押", "动产抵押", "劳动仲裁", "政府约谈",
]
# 命中每一项对应的准入结论权重（用于生成准入结论，仅演示占位逻辑）
RISK_SEVERITY = {
    "司法涉诉": 2, "失信被执行": 3, "行政处罚": 1, "经营异常": 2, "欠税公告": 2,
    "税收违法": 3, "股权出质与质押": 1, "动产抵押": 1, "劳动仲裁": 1, "政府约谈": 1,
}

# 准入三档（与前端徽章、结论共用同一套命名）
ADMIT_LEVELS = ["可触达", "需留意", "需谨慎"]

# ---------------- 数据源（本地文件 / HBase），见 docs/adr/0005-storage-adapter.md ----------------
STORAGE_BACKEND = os.getenv("SME_STORAGE_BACKEND", "local")   # local | hbase
HBASE_HOST = os.getenv("SME_HBASE_HOST", "127.0.0.1")
HBASE_REST_PORT = int(os.getenv("SME_HBASE_REST_PORT", "18080"))
HBASE_TIMEOUT = int(os.getenv("SME_HBASE_TIMEOUT", "10"))
HBASE_CUSTOMER_TABLE = "sme_customer"
HBASE_EDGE_TABLE = "sme_edge"

# 仿真真值字段名（禁止作为模型特征，仅仿真器读取）
LATENT_KEYS = ["turnover", "equip", "supply", "policy", "peer", "pain", "data"]
