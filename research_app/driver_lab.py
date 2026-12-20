"""Stateless driver search and read-only evaluation of the dated public-data register."""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from . import driver_search as ds

router = APIRouter()


@router.get("/workbench/drivers", include_in_schema=False)
def workbench():
    return FileResponse(Path(__file__).parent / "web" / "drivers.html")


@router.post("/earnings/drivers/table")
def inspect_table(body: ds.Inspect):
    try:
        return ds.inspect(body)
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err


@router.post("/earnings/drivers/excerpt")
def inspect_text(body: ds.Excerpt):
    try:
        return ds.interpret(body)
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err


@router.get("/earnings/drivers/register")
def snapshot():
    from research.hypogen2.forward import freeze, resolve

    try:
        data = resolve.register()
        inputs = freeze.source()
        results = json.loads(
            (freeze.ROOT / "historical.json").read_text(encoding="utf-8")
        )
        return {
            "lock": resolve.LOCK,
            "commit": resolve.COMMIT,
            "registry": data,
            "tables": inputs["tables"],
            "excerpt": inputs["releases"][-1],
            "historical": results["aggregate"],
            "review": resolve.resolve(resolve.Batch()),
        }
    except ValueError as err:
        raise HTTPException(status_code=409, detail=str(err)) from err
