from fastapi import APIRouter, HTTPException
from database import supabase
from schemas import EventCreate

router = APIRouter()

@router.post("/")
async def create_event(payload: EventCreate):
    market_res = supabase.table("marketplaces").select("id").eq("slug", payload.marketplace_id).execute()
    if not market_res.data:
        raise HTTPException(status_code=404, detail="Marketplace not found")
    market_uuid = market_res.data[0]["id"]

    event_data = {
        "marketplace_id": market_uuid,
        "title": payload.title,
        "venue": payload.venue,
        "event_date": payload.event_date.isoformat(),
        "event_time": payload.event_time.isoformat(),
        "poster_url": payload.poster_url,
        "status": payload.status,
        "ticketing_start": payload.ticketing_start or "",
        "distribution_start": payload.distribution_start or ""
    }
    event_res = supabase.table("events").insert(event_data).execute()
    new_event_id = event_res.data[0]["id"]

    tickets_data = []
    if payload.marketplace_id == "ticketmaster":
        default_order = f"TM-{new_event_id[:8].upper()}"
        for t in payload.tickets:
            qty = max(1, int(t.quantity or 1))
            start_seat = int(getattr(t, "seat_start", 1) or 1)
            section = getattr(t, "section", None) or "General"
            row = getattr(t, "row", None) or "1"
            order_num = getattr(t, "order_number", None) or default_order

            for i in range(qty):
                tickets_data.append({
                    "event_id": new_event_id,
                    "marketplace_id": market_uuid,
                    "category": t.category,
                    "price": t.price,
                    "quantity": 1,
                    "status": t.status,
                    "section": section,
                    "row": row,
                    "seat_number": str(start_seat + i),
                    "order_number": order_num
                })
    else:
        for t in payload.tickets:
            tickets_data.append({
                "event_id": new_event_id,
                "marketplace_id": market_uuid,
                "category": t.category,
                "price": t.price,
                "quantity": t.quantity,
                "status": t.status
            })

    supabase.table("tickets").insert(tickets_data).execute()
    return {"status": "success", "event_id": new_event_id}


@router.put("/{event_id}")
async def update_event(event_id: str, payload: EventCreate):
    market_res = supabase.table("marketplaces").select("id").eq("slug", payload.marketplace_id).execute()
    if not market_res.data:
        raise HTTPException(status_code=404, detail="Marketplace not found")
    market_uuid = market_res.data[0]["id"]

    event_data = {
        "marketplace_id": market_uuid,
        "title": payload.title,
        "venue": payload.venue,
        "event_date": payload.event_date.isoformat(),
        "event_time": payload.event_time.isoformat(),
        "status": payload.status,
        "ticketing_start": payload.ticketing_start or "",
        "distribution_start": payload.distribution_start or ""
    }
    # Only overwrite poster if a new image was provided
    if payload.poster_url:
        event_data["poster_url"] = payload.poster_url

    ev_res = supabase.table("events").update(event_data).eq("id", event_id).execute()
    if not ev_res.data:
        raise HTTPException(status_code=404, detail="Event not found")

    if payload.tickets:
        t = payload.tickets[0]
        if payload.marketplace_id == "ticketmaster":
            # Update non-transferred seats without breaking existing transfers
            existing = supabase.table("tickets").select("*").eq("event_id", event_id).neq("status", "transferred").execute().data or []
            qty = max(1, int(t.quantity or 1))
            start_seat = int(getattr(t, "seat_start", 1) or 1)
            section = getattr(t, "section", None) or "General"
            row = getattr(t, "row", None) or "1"
            order_num = getattr(t, "order_number", None) or f"TM-{event_id[:8].upper()}"

            # Update existing available seats
            for i, seat in enumerate(existing[:qty]):
                supabase.table("tickets").update({
                    "marketplace_id": market_uuid,
                    "category": t.category,
                    "price": t.price,
                    "status": t.status,
                    "section": section,
                    "row": row,
                    "seat_number": str(start_seat + i),
                    "order_number": order_num
                }).eq("id", seat["id"]).execute()

            # Add extra seats if quantity increased
            if qty > len(existing):
                extra = []
                for i in range(len(existing), qty):
                    extra.append({
                        "event_id": event_id,
                        "marketplace_id": market_uuid,
                        "category": t.category,
                        "price": t.price,
                        "quantity": 1,
                        "status": t.status,
                        "section": section,
                        "row": row,
                        "seat_number": str(start_seat + i),
                        "order_number": order_num
                    })
                supabase.table("tickets").insert(extra).execute()

            # Remove excess available seats if quantity decreased
            elif qty < len(existing):
                for seat in existing[qty:]:
                    supabase.table("tickets").delete().eq("id", seat["id"]).execute()
        else:
            supabase.table("tickets").update({
                "marketplace_id": market_uuid,
                "category": t.category,
                "price": t.price,
                "quantity": t.quantity,
                "status": t.status
            }).eq("event_id", event_id).execute()

    return {"status": "updated", "event_id": event_id}


@router.get("/marketplace/{slug}")
async def get_marketplace_events(slug: str):
    market_res = supabase.table("marketplaces").select("id").eq("slug", slug).execute()
    if not market_res.data:
        raise HTTPException(status_code=404, detail="Marketplace not found")
    market_uuid = market_res.data[0]["id"]

    events_res = supabase.table("events").select(
        "*, tickets(*)"
    ).eq("marketplace_id", market_uuid).execute()
    return events_res.data


@router.get("/")
async def get_all_events():
    events_res = supabase.table("events").select("*, tickets(*), marketplaces(slug, name)").execute()
    return events_res.data


@router.delete("/{event_id}")
async def delete_event(event_id: str):
    res = supabase.table("events").delete().eq("id", event_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Event not found or already deleted")
    return {"status": "success", "deleted_id": event_id}
