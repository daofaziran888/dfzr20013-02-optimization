"""供应商报价领域服务：报价更正与比价候选生成。

生成候选时应用入围判断：不可拆售的组合按整组生成一张候选单，单项可售的
报价按项目各生成一张，候选单上的金额和可拆售条件都快照自同一份报价，
供应商更正报价后原候选单仍可翻查。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class VendorQuoteService(BaseModuleService):
    MODULE = "vendor_quote"
    ENTITY = "报价单"
    OPERATION_TERM = "比价确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["供应商名称", "服务品类", "单价明细", "总报价额", "拆分方式", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["供应商名称", "服务品类", "单价明细"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"比价确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "生成候选":
            with store.edit(self.MODULE, "procurement"):
                return self._generate_candidates(entry_id)
        return super().run_action(entry_id, action)

    def _generate_candidates(self, entry_id: int) -> tuple[dict[str, Any] | None, str]:
        quote = store.find(self.MODULE, entry_id)
        if quote is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        items = quote.get("items") or []
        if not items:
            return None, "报价单缺少单价明细，无法生成候选"
        rows = store.rows("procurement")
        next_id = max((int(row.get("id", 0)) for row in rows), default=0)
        seq = max(
            (int(str(row.get("登记编号", "")).rsplit("-", 1)[-1])
             for row in rows if str(row.get("登记编号", "")).rsplit("-", 1)[-1].isdigit()),
            default=0,
        )
        # 不可拆售的组合按整组进入入围判断；单项可售的报价按项目各入一张候选。
        if quote.get("拆分方式") == "可拆售":
            groups = [[item] for item in items]
        else:
            groups = [items]
        created = []
        for group in groups:
            next_id += 1
            seq += 1
            amount = sum(float(item.get("amount", 0) or 0) for item in group)
            candidate = {
                "id": next_id,
                "status": "待确认",
                "pending": True,
                "abnormal": False,
                "候选单号": f"CAND-{seq:04d}",
                "采购事项": quote.get("服务品类"),
                "供应商名称": quote.get("供应商名称"),
                "拆分方式": quote.get("拆分方式"),
                "可采购金额": amount,
                "费用登记编号": quote.get("费用登记编号", ""),
                "承诺有效期": "",
                "报价单号": quote.get("登记编号"),
                "报价版本": quote.get("生效版本"),
                "登记编号": f"PROC-{seq:04d}",
                "负责人": quote.get("负责人"),
                "生效版本": quote.get("生效版本"),
                "备注说明": f"由报价单{quote.get('登记编号')}生成，金额与拆分条件快照自该报价",
                "项目明细": [
                    {"name": item.get("name"), "amount": item.get("amount")}
                    for item in group
                ],
            }
            rows.append(candidate)
            created.append(candidate["候选单号"])
        return quote, f"已生成{len(created)}张比价候选单：{'、'.join(created)}"
