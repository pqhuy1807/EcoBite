"""AI/ML endpoints (Quick-Post Multimodal Assistant)."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.deps import DBSession, require_roles
from app.models.user import User, UserRole
from app.schemas.nlp import QuickPostExtractionResponse
from app.services.quick_post_service import (
    MAX_AUDIO_BYTES,
    QuickPostInputError,
    QuickPostService,
    QuickPostStoreNotApprovedError,
    QuickPostStoreNotFoundError,
    QuickPostUnavailableError,
    build_quick_post_service,
)


def get_quick_post_service(db: DBSession) -> QuickPostService:
    """Injectable factory for QuickPostService so integration tests can override it."""
    return build_quick_post_service(db)


router = APIRouter()


@router.post(
    "/parse-dish-nlp",
    response_model=QuickPostExtractionResponse,
    status_code=status.HTTP_200_OK,
)
async def parse_dish_nlp(
    current_user: Annotated[User, Depends(require_roles(UserRole.STORE_PARTNER))],
    service: Annotated[QuickPostService, Depends(get_quick_post_service)],
    audio_file: Annotated[UploadFile | None, File()] = None,
    raw_text: Annotated[str | None, Form()] = None,
    current_server_time: Annotated[str | None, Form()] = None,
) -> QuickPostExtractionResponse:
    """Extract surplus-dish drafts from Vietnamese voice or text via Gemini 2.5 Flash."""
    _ = current_server_time
    audio_bytes: bytes | None = None
    audio_mime_type: str | None = None
    audio_filename: str | None = None
    if audio_file is not None:
        audio_mime_type = audio_file.content_type
        audio_filename = audio_file.filename
        audio_bytes = await audio_file.read(MAX_AUDIO_BYTES + 1)
    try:
        return await service.parse_dish_nlp(
            owner_id=current_user.id,
            audio_bytes=audio_bytes,
            audio_mime_type=audio_mime_type,
            audio_filename=audio_filename,
            raw_text=raw_text,
            reference_time=None,
        )
    except QuickPostStoreNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy cửa hàng thuộc tài khoản đối tác này",
        ) from exc
    except QuickPostStoreNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cửa hàng chưa được duyệt chứng nhận ATVSTP (KYC) để sử dụng Quick-Post",
        ) from exc
    except QuickPostInputError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from exc
    except QuickPostUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
