from fastapi import FastAPI 
from app import repository
from datetime import datetime
from pydantic import BaseModel, Field
from datetime import datetime, date
from fastapi import FastAPI, HTTPException
app = FastAPI()

@app.get("/roads")
def get_roads() :
    return repository.get_all_roads()

@app.get("/roads/{road_id}/readings")
def get_road_readings(road_id: str, day: date):
    return repository.get_readings_by_road_day(road_id, day)

class Reading(BaseModel):
    road_id: str
    ts: datetime
    vehicle_count: int = Field(ge=0)
    avg_speed: float = Field(ge=0)
    occupancy: float = Field(ge=0, le=1)
    congestion_level: str

@app.post("/readings")
def post_reading(reading: Reading):
    repository.insert_reading(reading)
    return {"status": "ok"}

@app.get("/readings")
def get_readings(day: date):
    return repository.get_readings_by_day(day)