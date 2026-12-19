from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


class ResourceError(Exception):
    """Base class for safe, expected venue resource errors."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class ResourceNotFoundError(ResourceError):
    pass


class DuplicateResourceError(ResourceError):
    pass


class ResourceInUseError(ResourceError):
    pass


class InvalidResourceOperationError(ResourceError):
    pass


class ResourcePersistenceError(ResourceError):
    pass


@dataclass(frozen=True)
class PageResult(Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


def page_result(items: list[T], page: int, page_size: int, total: int) -> PageResult[T]:
    total_pages = (total + page_size - 1) // page_size if total else 0
    return PageResult(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )

