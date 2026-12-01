"""Astrology API router — birth charts, dashas, transits, yoga detection."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from apps.astrology.birth_chart import calculate_birth_chart
from apps.astrology.dasha import calculate_dashas, get_current_dasha
from apps.astrology.transits import calculate_transits
from apps.astrology.yoga import detect_yogas
from apps.astrology.schemas import (
    BirthChartRequest,
    BirthChartResponse,
    DashaRequest,
    DashaResponse,
    DashaPeriod,
    TransitRequest,
    TransitResponse,
    YogaRequest,
    YogaResponse,
    YogaEntry,
    TransitAspect,
)

router = APIRouter(prefix="/astrology", tags=["astrology"])


@router.post("/birth-chart", response_model=BirthChartResponse)
def create_birth_chart(request: BirthChartRequest):
    """Calculate a full birth chart."""
    chart = calculate_birth_chart(
        dt=request.dt,
        lat=request.lat,
        lon=request.lon,
        ayanamsa=request.ayanamsa,
        house_system=request.house_system,
    )
    return BirthChartResponse(
        planets=chart.planets,
        houses=chart.houses,
        aspects=chart.aspects,
        ayanamsa_value=chart.ayanamsa_value,
    )


@router.post("/dasha", response_model=DashaResponse)
def calculate_dasha(request: DashaRequest):
    """Calculate Vimshottari dasha periods."""
    dashas = calculate_dashas(
        dt=request.dt,
        ayanamsa=request.ayanamsa,
        count=10,
    )
    periods = [
        DashaPeriod(
            lord=d.lord,
            start=d.start,
            end=d.end,
            total_years=d.total_years,
        )
        for d in dashas
    ]

    # Find current dasha (based on now)
    current = get_current_dasha(request.dt, datetime.now(), request.ayanamsa)
    current_period = None
    if current:
        current_period = DashaPeriod(
            lord=current.lord,
            start=current.start,
            end=current.end,
            total_years=current.total_years,
        )

    return DashaResponse(
        current_dasha=current_period,
        dashas=periods,
    )


@router.post("/transits", response_model=TransitResponse)
def calculate_transit_route(request: TransitRequest):
    """Calculate active transits."""
    transits = calculate_transits(
        natal_dt=request.natal_dt,
        transit_dt=request.transit_dt,
        ayanamsa=request.ayanamsa,
        orb=request.orb,
    )
    return TransitResponse(
        transits=[
            TransitAspect(
                transit_planet=t.transit_planet,
                natal_planet=t.natal_planet,
                aspect=t.aspect,
                orb=t.orb,
                applying=t.applying,
            )
            for t in transits
        ]
    )


@router.post("/yogas", response_model=YogaResponse)
def detect_yogas_route(request: YogaRequest):
    """Detect yogas for a birth chart."""
    yogas = detect_yogas(
        dt=request.dt,
        lat=request.lat,
        lon=request.lon,
        ayanamsa=request.ayanamsa,
    )
    return YogaResponse(
        yogas=[
            YogaEntry(
                name=y.name,
                description=y.description,
                planets_involved=y.planets_involved,
                category=y.category,
            )
            for y in yogas
        ]
    )