"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.proposal import ProposalService
from app.services.venue import VenueService
from app.services.vendor_quote import VendorQuoteService
from app.services.procurement import ProcurementService
from app.services.runway import RunwayService
from app.services.cost_control import CostControlService
from app.services.guest_list import GuestListService
from app.services.ceremony_flow import CeremonyFlowService
from app.services.catering import CateringService
from app.services.decoration import DecorationService
from app.services.dress_fitting import DressFittingService
from app.services.makeup import MakeupService
from app.services.photo_video import PhotoVideoService
from app.services.entertainment import EntertainmentService
from app.services.transport import TransportService
from app.services.emergency import EmergencyService
from app.services.rehearsal_schedule import RehearsalScheduleService
from app.services.contract import ContractService
from app.services.post_wedding import PostWeddingService

SERVICES: dict[str, BaseModuleService] = {
    "proposal": ProposalService(),
    "venue": VenueService(),
    "vendor_quote": VendorQuoteService(),
    "procurement": ProcurementService(),
    "runway": RunwayService(),
    "cost_control": CostControlService(),
    "guest_list": GuestListService(),
    "ceremony_flow": CeremonyFlowService(),
    "catering": CateringService(),
    "decoration": DecorationService(),
    "dress_fitting": DressFittingService(),
    "makeup": MakeupService(),
    "photo_video": PhotoVideoService(),
    "entertainment": EntertainmentService(),
    "transport": TransportService(),
    "emergency": EmergencyService(),
    "rehearsal_schedule": RehearsalScheduleService(),
    "contract": ContractService(),
    "post_wedding": PostWeddingService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
