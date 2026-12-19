from pydantic import BaseModel


class UserOverview(BaseModel):
    total: int
    active: int


class VenueOverview(BaseModel):
    total: int
    open: int


class ReservationOverview(BaseModel):
    total: int
    pending: int
    approved: int
    rejected: int
    cancelled: int
    completed: int


class AdminOverviewResponse(BaseModel):
    users: UserOverview
    venues: VenueOverview
    reservations: ReservationOverview


class ReservationTrendPoint(BaseModel):
    month: str
    submitted: int
    approved: int
    rejected: int


class ReservationStatisticsResponse(BaseModel):
    months: int
    trend: list[ReservationTrendPoint]


class PopularVenueItem(BaseModel):
    venue_id: int
    venue_name: str
    category_name: str
    reservation_count: int
    completed_count: int


class CategoryUsageItem(BaseModel):
    category_id: int
    category_name: str
    venue_count: int
    reservation_count: int


class VenueStatisticsResponse(BaseModel):
    usage_definition: str
    popular_venues: list[PopularVenueItem]
    categories: list[CategoryUsageItem]


class PersonalStatisticsResponse(BaseModel):
    total: int
    pending: int
    approved: int
    rejected: int
    cancelled: int
    completed: int
    reviewed: int

