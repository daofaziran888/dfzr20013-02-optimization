"""费用管控领域服务：预算额度、冻结占用与核销依据。

预留占用以 holds 明细挂在费用记录上，关联比价候选单号、项目范围和有效报价；
核销把冻结转为实际支出，明细保留，之后仍能查到当时的项目范围和有效报价。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.services.procurement import available_amount, frozen_amount
from app.store import store


def _num(value: Any) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def _enrich(row: dict[str, Any]) -> dict[str, Any]:
    """补出冻结/可用/关联候选单等派生字段，供列表、导出和详情核对。"""
    holds = row.get("holds", [])
    row["冻结金额"] = round(frozen_amount(row), 2)
    row["可用额度"] = round(available_amount(row), 2)
    row["关联候选单"] = "、".join(str(hold.get("候选单号")) for hold in holds) or "—"
    row["项目范围"] = "；".join(
        "+".join(str(name) for name in hold.get("项目范围", [])) for hold in holds
    ) or "—"
    row["有效报价"] = "、".join(str(hold.get("有效报价")) for hold in holds) or "—"
    return row


class CostControlService(BaseModuleService):
    MODULE = "cost_control"
    ENTITY = "支出记录"
    OPERATION_TERM = "核销支出"
    ACTION_HOLD = None
    LIST_FIELDS = ["费用项目", "预算额度", "实际支出", "冻结金额", "可用额度", "关联候选单",
                   "项目范围", "有效报价", "差额分析", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["费用项目", "预算额度", "实际支出"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"核销支出": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def list_entries(self, **kwargs: Any) -> tuple[list[dict[str, Any]], int]:
        items, total = super().list_entries(**kwargs)
        return [_enrich(dict(item)) for item in items], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        entry = super().get_entry(entry_id)
        return _enrich(dict(entry)) if entry is not None else None

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "核销支出":
            with store.edit(self.MODULE):
                return self._settle(entry_id)
        return super().run_action(entry_id, action)

    def _settle(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        now = datetime.now().isoformat(timespec="seconds")
        frozen = [
            hold for hold in entry.get("holds", []) if hold.get("状态") == "冻结中"
        ]
        amount = sum(_num(hold.get("金额")) for hold in frozen)
        if amount:
            entry["实际支出"] = round(_num(entry.get("实际支出")) + amount, 2)
            for hold in frozen:
                hold["状态"] = "已核销"
                hold["核销时间"] = now
            budget = _num(entry.get("预算额度"))
            entry["差额分析"] = (
                f"预算{budget:.2f}，实际{entry['实际支出']:.2f}，"
                f"结余{budget - entry['实际支出']:.2f}"
            )
        entry["status"] = "已确认"
        entry["pending"] = False
        entry["abnormal"] = False
        return entry, f"{self.ENTITY}已核销支出"
