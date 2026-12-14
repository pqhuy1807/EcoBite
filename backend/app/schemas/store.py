"""Pydantic schemas for Store validation and serialization (Pydantic v2)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.store import KycStatus


def _validate_http_url(value: str | None) -> str | None:
    """Allow only absolute http:// or https:// URLs (blocks javascript:, data:, etc.)."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    parsed = urlparse(stripped)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL phải sử dụng giao thức http:// hoặc https:// hợp lệ")
    return stripped


class StoreOnboardRequest(BaseModel):
    name: str = Field(
        ..., min_length=2, max_length=255, examples=["Tiệm Bánh Mì & Cơm Trưa Sài Gòn"]
    )
    description: str | None = None
    address: str = Field(..., min_length=5, max_length=500)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    phone: str | None = Field(default=None, max_length=20)
    avatar_url: str | None = Field(default=None, max_length=500)
    kyc_license_url: str | None = Field(default=None, max_length=500)

    @field_validator("avatar_url", "kyc_license_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_http_url(value)

    model_config = ConfigDict(from_attributes=True)


class StoreOnboardResponse(BaseModel):
    id: uuid.UUID
    name: str
    kyc_status: str
    message: str | None = None

    model_config = ConfigDict(from_attributes=True)


class StoreBase(BaseModel):
    """Base fields shared across store requests and responses."""

    name: str = Field(..., min_length=2, max_length=255, description="Tên cửa hàng")
    description: str | None = Field(default=None, description="Mô tả giới thiệu quán")
    address: str = Field(..., min_length=5, max_length=500, description="Địa chỉ thực tế")
    phone: str | None = Field(default=None, max_length=20, description="Số điện thoại liên hệ")
    avatar_url: str | None = Field(
        default=None, max_length=500, description="Ảnh đại diện hoặc logo"
    )


class StoreCreate(StoreBase):
    """Payload to register a new store partner account."""

    # Tọa độ GPS phục vụ chuyển đổi sang PostGIS Point(longitude, latitude)
    latitude: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Vĩ độ GPS (Latitude)",
        examples=[10.762622],
    )
    longitude: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Kinh độ GPS (Longitude)",
        examples=[106.682333],
    )
    kyc_license_url: str | None = Field(
        default=None,
        max_length=500,
        description="Đường dẫn ảnh Giấy chứng nhận ATVSTP",
    )

    @field_validator("avatar_url", "kyc_license_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_http_url(value)


class StoreUpdate(BaseModel):
    """Payload to partially update store information."""

    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    address: str | None = Field(default=None, min_length=5, max_length=500)
    phone: str | None = Field(default=None, max_length=20)
    avatar_url: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    kyc_license_url: str | None = None

    @field_validator("avatar_url", "kyc_license_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_http_url(value)


class StoreKycReview(BaseModel):
    """Schema for Admin to approve or reject merchant KYC."""

    decision: Literal["APPROVED", "REJECTED"] = Field(
        ...,
        validation_alias=AliasChoices("decision", "kyc_status"),
        description="Quyết định kiểm duyệt: APPROVED hoặc REJECTED",
    )
    reject_reason: str | None = Field(
        default=None,
        validation_alias=AliasChoices("reject_reason", "kyc_reject_reason"),
        description="Lý do từ chối (bắt buộc khi quyết định là REJECTED)",
    )

    @model_validator(mode="after")
    def validate_reject_reason(self) -> Self:
        if self.decision == "REJECTED":
            if self.reject_reason is None or not self.reject_reason.strip():
                raise ValueError("Vui lòng cung cấp lý do từ chối hồ sơ KYC")
            self.reject_reason = self.reject_reason.strip()
        return self


class StoreResponse(StoreBase):
    """Public representation of a store."""

    id: uuid.UUID
    owner_id: uuid.UUID
    kyc_status: KycStatus
    kyc_license_url: str | None = None
    kyc_reject_reason: str | None = None
    rating_avg: Decimal
    rating_count: int
    total_co2_saved_kg: Decimal
    latitude: float | None = None
    longitude: float | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
