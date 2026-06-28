"""
Announcement management endpoints
"""

from fastapi import APIRouter, HTTPException, Body
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson.objectid import ObjectId

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


def _ensure_teacher(username: str):
    if not username:
        raise HTTPException(status_code=401, detail="Teacher username required")
    teacher = teachers_collection.find_one({"_id": username})
    if not teacher:
        raise HTTPException(status_code=403, detail="Invalid teacher")
    return teacher


@router.get("")
def list_announcements(all: Optional[bool] = False) -> List[Dict[str, Any]]:
    """List announcements. By default returns only active announcements."""
    now = datetime.utcnow()
    results = []
    if all:
        cursor = announcements_collection.find({}).sort("_id", 1)
    else:
        # active: expiration_date >= now and (start_date is None or start_date <= now)
        cursor = announcements_collection.find({
            "expiration_date": {"$gte": now.isoformat()},
            "$or": [{"start_date": None}, {"start_date": {"$lte": now.isoformat()}}]
        })

    for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        results.append(doc)
    return results


@router.post("")
def create_announcement(
    message: str = Body(..., embed=True),
    expiration_date: str = Body(..., embed=True),
    start_date: Optional[str] = Body(None, embed=True),
    teacher_username: str = Body(..., embed=True),
) -> Dict[str, Any]:
    _ensure_teacher(teacher_username)

    try:
        # validate dates (store as ISO strings)
        _ = datetime.fromisoformat(expiration_date.replace("Z", "+00:00"))
        if start_date:
            _ = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format, use ISO8601")

    doc = {
        "message": message,
        "start_date": start_date,
        "expiration_date": expiration_date,
    }
    res = announcements_collection.insert_one(doc)
    return {"id": str(res.inserted_id), **doc}


@router.put("/{announcement_id}")
def update_announcement(
    announcement_id: str,
    message: Optional[str] = Body(None, embed=True),
    expiration_date: Optional[str] = Body(None, embed=True),
    start_date: Optional[str] = Body(None, embed=True),
    teacher_username: str = Body(..., embed=True),
) -> Dict[str, Any]:
    _ensure_teacher(teacher_username)

    update = {}
    if message is not None:
        update["message"] = message
    if expiration_date is not None:
        try:
            _ = datetime.fromisoformat(expiration_date.replace("Z", "+00:00"))
            update["expiration_date"] = expiration_date
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid expiration_date format")
    if start_date is not None:
        try:
            if start_date:
                _ = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            update["start_date"] = start_date
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid start_date format")

    result = announcements_collection.update_one({"_id": ObjectId(announcement_id)}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    doc = announcements_collection.find_one({"_id": ObjectId(announcement_id)})
    doc["id"] = str(doc.pop("_id"))
    return doc


@router.delete("/{announcement_id}")
def delete_announcement(announcement_id: str, teacher_username: str) -> Dict[str, Any]:
    _ensure_teacher(teacher_username)

    result = announcements_collection.delete_one({"_id": ObjectId(announcement_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted"}
