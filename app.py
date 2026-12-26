import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi import Path as PathParam
from pydantic import BaseModel, Field


class Store:
    def __init__(self, stock):
        self.stock = stock.copy()
        self.reservations = {}
        self.used_ids = set()

    def reserve(self, id, sku, quantity):
        if id in self.used_ids:
            return "duplicate_id"
        if sku not in self.stock:
            return "unknown_sku"
        if quantity <= 0:
            return "invalid_quantity"
        if quantity > self.stock[sku]:
            return "insufficient_stock"

        self.stock[sku] -= quantity
        self.reservations[id] = sku, quantity
        self.used_ids.add(id)
        return True

    def cancel(self, id):
        if id not in self.reservations:
            return "not_active"

        sku, quantity = self.reservations[id]
        self.stock[sku] += quantity
        del self.reservations[id]
        return True

    def state(self):
        return {
            "available": self.stock.copy(),
            "active_ids": sorted(self.reservations),
        }


class Reservation(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    sku: str
    quantity: int = Field(strict=True)


def create_app():
    app = FastAPI()
    default_path = Path(__file__).parent / "examples" / "config.json"
    config_path = os.environ.get("APP_CONFIG", str(default_path))

    with open(config_path, encoding="utf-8") as file:
        config = json.load(file)

    shop = Store(config["stock"])

    @app.get("/state")
    def get_state():
        return shop.state()

    @app.post("/reservations", status_code=201)
    def create_reservation(data: Reservation):
        result = shop.reserve(data.id, data.sku, data.quantity)

        if result == "duplicate_id":
            raise HTTPException(409, detail=result)
        if result == "unknown_sku":
            raise HTTPException(404, detail=result)
        if result == "invalid_quantity":
            raise HTTPException(422, detail=result)
        if result == "insufficient_stock":
            raise HTTPException(409, detail=result)

        return {"id": data.id}

    @app.delete("/reservations/{id}", status_code=204)
    def cancel_reservation(id: str = PathParam(pattern=r"^[A-Za-z0-9_-]+$")):
        result = shop.cancel(id)
        if result == "not_active":
            raise HTTPException(404, detail=result)

        return Response(status_code=204)

    return app


app = create_app()
