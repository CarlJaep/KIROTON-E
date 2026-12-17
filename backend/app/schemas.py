from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["mock", "real"]


class ProvidersStatus(BaseModel):
    body: Mode
    garment: Mode
    recommend: Mode


class HealthResponse(BaseModel):
    status: str
    version: str
    providers: ProvidersStatus


class SizeChart(BaseModel):
    """cm. All optional."""
    total_length: Optional[float] = Field(default=None, gt=0)
    shoulder_width: Optional[float] = Field(default=None, gt=0)
    chest_width: Optional[float] = Field(default=None, gt=0)
    sleeve_length: Optional[float] = Field(default=None, gt=0)


class Clothing(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    name: str
    category: str
    color: str
    style: str
    fit: str
    occasion: str
    image_url: str
    size_chart: Optional[SizeChart] = None
    source_url: Optional[str] = None
    license_note: Optional[str] = None


class Measurements(BaseModel):
    """cm. Fields the 3D tool cannot measure are null."""
    height: float
    shoulder_width: Optional[float] = None
    chest: Optional[float] = None
    torso_length: Optional[float] = None


class BodyResponse(BaseModel):
    model_url: str
    measurements: Measurements
    source: Literal["generated", "prebaked"]
    elapsed_ms: int
    is_mock: bool
    client_id: str
    fallback_reason: Optional[str] = None  # reason code only, e.g. "blender_not_found"


class GarmentRequest(BaseModel):
    catalog_id: str = Field(min_length=1)
    client_id: Optional[str] = None


class GarmentResponse(BaseModel):
    model_url: str
    size_source: Literal["chart", "default"]
    preview_url: Optional[str] = None
    elapsed_ms: Optional[int] = None
    is_mock: bool
    source: Literal["generated", "prebaked", "catalog"]
    fallback_reason: Optional[str] = None


class Preferences(BaseModel):
    """All optional at the API level; extra keys are passed through to the module."""
    model_config = ConfigDict(extra="allow")
    category: Optional[str] = Field(default=None, examples=["short_sleeve_tee"])
    color: Optional[str] = Field(default=None, examples=["white"])
    style: Optional[str] = Field(default=None, examples=["casual"])
    fit: Optional[str] = Field(default=None, examples=["regular"])
    occasion: Optional[str] = Field(default=None, examples=["daily"])
    height: Optional[float] = Field(default=None, ge=100, le=250, description="cm", examples=[175])


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    name: str
    category: str
    image_url: str
    rank: int
    match_score: float
    component_scores: dict[str, float] = {}
    reasons: list[str] = []


class RecommendResponse(BaseModel):
    items: list[Recommendation]
    is_mock: bool


class ResetRequest(BaseModel):
    client_id: Optional[str] = None


class ResetResponse(BaseModel):
    deleted: bool


JSON = dict[str, Any]
