from pydantic import BaseModel
from typing import List, Optional
from datetime import date, time

class TicketBase(BaseModel):
    category: str
    price: float
    quantity: int
    status: str = "available"
    section: Optional[str] = "General"
    row: Optional[str] = "1"
    seat_start: Optional[int] = 1
    order_number: Optional[str] = None

class EventCreate(BaseModel):
    marketplace_id: str  
    title: str
    venue: str
    event_date: date
    event_time: time
    poster_url: Optional[str] = None
    status: str = "published"
    ticketing_start: Optional[str] = ""
    distribution_start: Optional[str] = ""
    tickets: List[TicketBase]
