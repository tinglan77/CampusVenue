from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.assistant import (
    CancelDraftResponse,
    ConfirmReservationResponse,
    ConversationResponse,
    ConversationSummary,
    CreateDraftRequest,
    DraftResponse,
    SendMessageRequest,
)
from app.schemas.venue import PageResponse
from app.services import assistant_service

router = APIRouter(prefix="/assistant", tags=["AI 预约助手"])


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    summary="创建 AI 预约对话",
)
def create_conversation(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    return assistant_service.create_conversation(session, current_user)


@router.get(
    "/conversations",
    response_model=PageResponse[ConversationSummary],
    summary="查询本人的 AI 对话列表",
)
def read_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PageResponse[ConversationSummary]:
    result = assistant_service.list_conversations(
        session,
        current_user.id,
        page=page,
        page_size=page_size,
    )
    return PageResponse[ConversationSummary](
        items=[ConversationSummary.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="查看本人对话详情",
)
def read_conversation(
    conversation_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    return assistant_service.get_conversation(
        session,
        current_user.id,
        conversation_id,
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationResponse,
    summary="发送自然语言预约需求或修改条件",
)
def send_message(
    conversation_id: int,
    payload: SendMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ConversationResponse:
    return assistant_service.send_message(
        session,
        current_user,
        conversation_id,
        payload,
    )


@router.post(
    "/conversations/{conversation_id}/draft",
    response_model=DraftResponse,
    summary="从当前有效推荐生成预约草稿",
)
def create_draft(
    conversation_id: int,
    payload: CreateDraftRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> DraftResponse:
    return assistant_service.create_draft(
        session,
        current_user,
        conversation_id,
        payload,
    )


@router.post(
    "/conversations/{conversation_id}/confirm",
    response_model=ConfirmReservationResponse,
    summary="确认草稿并调用普通预约 Service 创建预约",
)
def confirm_draft(
    conversation_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ConfirmReservationResponse:
    return assistant_service.confirm_draft(
        session,
        current_user,
        conversation_id,
    )


@router.post(
    "/conversations/{conversation_id}/cancel-draft",
    response_model=CancelDraftResponse,
    summary="取消尚未确认的预约草稿",
)
def cancel_draft(
    conversation_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> CancelDraftResponse:
    result = assistant_service.cancel_draft(
        session,
        current_user,
        conversation_id,
    )
    return CancelDraftResponse(**result)

