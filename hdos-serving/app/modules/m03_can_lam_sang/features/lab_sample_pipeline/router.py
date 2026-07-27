"""HTTP /lab/sample-pipeline."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import SamplePipelineRepository
from .service import SamplePipelineService

router = APIRouter()
get_service = service_provider(SamplePipelineRepository, SamplePipelineService)


@router.get("/lab/sample-pipeline", response_model=schemas.SamplePipeline)
def sample_pipeline(svc: SamplePipelineService = Depends(get_service)):
    """Phễu vòng đời mẫu bệnh phẩm (4 bậc) tại ngày báo cáo — số THẬT từ silver."""
    return svc.sample_pipeline()
