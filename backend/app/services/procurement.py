"""比价候选单领域服务：入围查询、费用预留与报价快照一致性。

入围查询支持按可拆售项目和费用余量筛选、按可采购金额排序，排序在分页之前
完成，翻页时同一条件的候选顺序稳定。费用预留与费用管控共用一次写事务，
可用额度不会被并发占成负数；未成功的预留不改候选单，保留供后续核对。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


def _num(value: Any) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def frozen_amount(cost_row: dict[str, Any]) -> float:
    """费用记录上仍处于冻结中的占用合计。"""
    return sum(
        _num(hold.get("金额"))
        for hold in cost_row.get("holds", [])
        if hold.get("状态") == "冻结中"
    )


def available_amount(cost_row: dict[str, Any]) -> float:
    """费用余量 = 预算额度 - 实际支出 - 冻结占用。"""
    return (
        _num(cost_row.get("预算额度"))
        - _num(cost_row.get("实际支出"))
        - frozen_amount(cost_row)
    )


class ProcurementService(BaseModuleService):
    MODULE = "procurement"
    ENTITY = "比价候选单"
    OPERATION_TERM = "发起预留"
    ACTION_HOLD = None
    LIST_FIELDS = ["候选单号", "采购事项", "供应商名称", "拆分方式", "可采购金额", "费用余量",
                   "费用登记编号", "承诺有效期", "报价单号", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["候选单号", "采购事项", "供应商名称"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = [dict(row) for row in store.rows(self.MODULE)]
        costs = {
            row.get("登记编号"): row for row in store.rows("cost_control")
        }
        for row in rows:
            cost = costs.get(row.get("费用登记编号"))
            row["费用余量"] = round(available_amount(cost), 2) if cost else 0
        for field, expected in (filters or {}).items():
            if field not in self.LIST_FIELDS:
                continue
            if field == "费用余量":
                try:
                    threshold = float(expected)
                except ValueError:
                    rows = [
                        row for row in rows
                        if expected.casefold() in str(row.get(field, "")).casefold()
                    ]
                else:
                    rows = [row for row in rows if _num(row.get("费用余量")) >= threshold]
            else:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword:
            rows = [
                row for row in rows
                if keyword.casefold() in str(row.get(self.LIST_FIELDS[0], "")).casefold()
            ]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        # 先按可采购金额排序再分页，翻页时同一条件的候选顺序稳定。
        rows.sort(key=lambda row: _num(row.get("可采购金额")), reverse=True)
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "发起预留":
            with store.edit(self.MODULE, "cost_control"):
                return self._reserve(entry_id)
        if action == "撤回记录":
            with store.edit(self.MODULE, "cost_control"):
                return self._withdraw(entry_id)
        return super().run_action(entry_id, action)

    def _reserve(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if entry.get("status") not in ("草稿", "待确认"):
            return None, f"{self.ENTITY}当前状态为{entry.get('status')}，不能发起预留"
        deadline = str(entry.get("承诺有效期") or "").strip()
        if deadline:
            try:
                expired = datetime.now() > datetime.fromisoformat(deadline)
            except ValueError:
                expired = False
            if expired:
                return None, f"采购承诺已于{deadline}过期，{self.ENTITY}保留供后续核对"
        cost = next(
            (row for row in store.rows("cost_control")
             if row.get("登记编号") == entry.get("费用登记编号")),
            None,
        )
        if cost is None:
            return None, f"未找到费用记录{entry.get('费用登记编号')}，无法预留"
        amount = _num(entry.get("可采购金额"))
        available = available_amount(cost)
        if amount > available:
            return None, (
                f"费用余量{available:.2f}不足，无法预留{amount:.2f}；"
                f"{self.ENTITY}保留供后续核对"
            )
        holds = cost.setdefault("holds", [])
        now = datetime.now().isoformat(timespec="seconds")
        holds.append({
            "候选单号": entry.get("候选单号"),
            "金额": amount,
            "项目范围": [item.get("name") for item in entry.get("项目明细", [])],
            "有效报价": f"{entry.get('报价单号')}@{entry.get('报价版本')}",
            "预留时间": now,
            "状态": "冻结中",
        })
        entry["status"] = "已确认"
        entry["pending"] = False
        entry["abnormal"] = False
        entry["预留时间"] = now
        return entry, f"{self.ENTITY}已发起预留，冻结{amount:.2f}元"

    def _withdraw(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        # 已预留的候选单撤回时同步释放冻结额度，核销过的占用不再回退。
        for cost in store.rows("cost_control"):
            for hold in cost.get("holds", []):
                if hold.get("候选单号") == entry.get("候选单号") and hold.get("状态") == "冻结中":
                    hold["状态"] = "已释放"
                    hold["释放时间"] = datetime.now().isoformat(timespec="seconds")
        entry["status"] = "已撤回"
        entry["pending"] = False
        entry["abnormal"] = True
        return entry, f"{self.ENTITY}已撤回记录"
