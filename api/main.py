"""
FastAPI endpoints for Urban Growth Predictor
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import yaml
import os
from sqlalchemy.orm import Session
from database.connection import db_manager, get_db
from database.schema import (
    MunicipalDeclaration, 
    RealEstateListing, 
    MarketActivity,
    GrowthVelocityScore,
    UndervaluedZone
)
from data_ingestion.municipal_scraper import MunicipalDataScraper
from data_ingestion.real_estate_scraper import RealEstateScraper
from analytics.growth_velocity import GrowthVelocityCalculator
from analytics.trend_analysis import TrendAnalyzer

# Load configuration
config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
with open(config_path, 'r') as f:
    config = yaml.safe_load(f)

# Initialize FastAPI app
app = FastAPI(
    title="Urban Growth Predictor API",
    description="API for predictive urban growth modeling in real estate",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config['api']['cors_origins'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class MunicipalIngestionRequest(BaseModel):
    city: Optional[str] = None
    days_back: int = Field(default=30, ge=1, le=365)


class RealEstateIngestionRequest(BaseModel):
    city: str
    property_type: str = Field(default="all")
    listing_type: str = Field(default="all")


class GVSCalculationRequest(BaseModel):
    city: str
    zone: Optional[str] = None
    horizon_months: int = Field(default=36, ge=24, le=60)


class UndervaluedZonesRequest(BaseModel):
    city: str
    min_score: float = Field(default=50, ge=0, le=100)


class PredictionRequest(BaseModel):
    city: str
    zone: str
    horizon_months: int = Field(default=36, ge=24, le=60)


class GVSResponse(BaseModel):
    zone: str
    city: str
    municipal_score: float
    market_activity_score: float
    price_velocity_score: float
    rental_absorption_score: float
    total_gvs: float
    growth_category: str
    prediction_horizon_months: int
    confidence_score: float


class UndervaluedZoneResponse(BaseModel):
    zone: str
    city: str
    current_avg_price: float
    predicted_price_36m: float
    appreciation_potential_36m: float
    rental_yield_delta: float
    undervaluation_score: float
    risk_level: str
    investment_recommendation: str


# Background task functions
def run_municipal_ingestion(city: Optional[str], days_back: int):
    """Background task for municipal data ingestion"""
    scraper = MunicipalDataScraper()
    scraper.run_full_ingestion(city=city)


def run_real_estate_ingestion(city: str, property_type: str, listing_type: str):
    """Background task for real estate data ingestion"""
    scraper = RealEstateScraper()
    scraper.run_full_ingestion(city=city)


# API Endpoints

@app.get("/")
def root():
    """Root endpoint"""
    return {
        "message": "Urban Growth Predictor API",
        "version": "1.0.0",
        "status": "operational"
    }


@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


@app.post("/api/v1/ingest/municipal")
def ingest_municipal_data(
    request: MunicipalIngestionRequest,
    background_tasks: BackgroundTasks
):
    """
    Trigger municipal data ingestion
    
    - **city**: Filter by city (optional)
    - **days_back**: Number of days to look back (default: 30)
    """
    try:
        background_tasks.add_task(
            run_municipal_ingestion,
            city=request.city,
            days_back=request.days_back
        )
        return {
            "message": "Municipal data ingestion started",
            "city": request.city,
            "days_back": request.days_back,
            "status": "processing"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/ingest/real-estate")
def ingest_real_estate_data(
    request: RealEstateIngestionRequest,
    background_tasks: BackgroundTasks
):
    """
    Trigger real estate data ingestion
    
    - **city**: City to scrape
    - **property_type**: Property type filter (default: all)
    - **listing_type**: Listing type filter (default: all)
    """
    try:
        background_tasks.add_task(
            run_real_estate_ingestion,
            city=request.city,
            property_type=request.property_type,
            listing_type=request.listing_type
        )
        return {
            "message": "Real estate data ingestion started",
            "city": request.city,
            "property_type": request.property_type,
            "listing_type": request.listing_type,
            "status": "processing"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/scores/zones", response_model=List[GVSResponse])
def get_gvs_scores(
    city: str,
    horizon_months: int = 36
):
    """
    Get Growth Velocity Scores for all zones in a city
    
    - **city**: City to analyze
    - **horizon_months**: Prediction horizon in months (default: 36)
    """
    try:
        calculator = GrowthVelocityCalculator()
        gvs_data = calculator.calculate_gvs_for_all_zones(city, horizon_months)
        return gvs_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/scores/zone/{zone}", response_model=GVSResponse)
def get_zone_gvs(
    zone: str,
    city: str,
    horizon_months: int = 36
):
    """
    Get Growth Velocity Score for a specific zone
    
    - **zone**: Zone to analyze
    - **city**: City of the zone
    - **horizon_months**: Prediction horizon in months (default: 36)
    """
    try:
        calculator = GrowthVelocityCalculator()
        gvs_data = calculator.calculate_gvs(zone, city, horizon_months)
        return gvs_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/analytics/undervalued", response_model=List[UndervaluedZoneResponse])
def get_undervalued_zones(
    city: str,
    min_score: float = 50
):
    """
    Get undervalued zones in a city
    
    - **city**: City to analyze
    - **min_score**: Minimum undervaluation score threshold (default: 50)
    """
    try:
        analyzer = TrendAnalyzer()
        undervalued_zones = analyzer.identify_undervalued_zones(city, min_score)
        return undervalued_zones
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/analytics/market-summary")
def get_market_summary(city: str):
    """
    Get market summary for a city
    
    - **city**: City to analyze
    """
    try:
        analyzer = TrendAnalyzer()
        summary = analyzer.get_market_summary(city)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/predictions/horizon/{months}")
def get_predictions(
    city: str,
    months: int
):
    """
    Get predictions for a specific time horizon
    
    - **city**: City to analyze
    - **months**: Prediction horizon in months
    """
    try:
        calculator = GrowthVelocityCalculator()
        predictions = calculator.calculate_gvs_for_all_zones(city, months)
        return {
            "city": city,
            "horizon_months": months,
            "predictions": predictions,
            "generated_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/data/municipal")
def get_municipal_declarations(
    city: Optional[str] = None,
    declaration_type: Optional[str] = None,
    limit: int = 100
):
    """
    Get municipal declarations from database
    
    - **city**: Filter by city (optional)
    - **declaration_type**: Filter by declaration type (optional)
    - **limit**: Maximum number of records to return (default: 100)
    """
    try:
        session = db_manager.get_session()
        query = session.query(MunicipalDeclaration)
        
        if city:
            query = query.filter(MunicipalDeclaration.city == city)
        if declaration_type:
            query = query.filter(MunicipalDeclaration.declaration_type == declaration_type)
        
        declarations = query.order_by(
            MunicipalDeclaration.scraped_at.desc()
        ).limit(limit).all()
        
        result = []
        for decl in declarations:
            result.append({
                "id": decl.id,
                "declaration_id": decl.declaration_id,
                "title": decl.title,
                "declaration_type": decl.declaration_type,
                "zone": decl.zone,
                "city": decl.city,
                "impact_score": decl.impact_score,
                "scraped_at": decl.scraped_at.isoformat()
            })
        
        db_manager.close_session(session)
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/data/listings")
def get_real_estate_listings(
    city: Optional[str] = None,
    portal: Optional[str] = None,
    limit: int = 100
):
    """
    Get real estate listings from database
    
    - **city**: Filter by city (optional)
    - **portal**: Filter by portal (optional)
    - **limit**: Maximum number of records to return (default: 100)
    """
    try:
        session = db_manager.get_session()
        query = session.query(RealEstateListing)
        
        if city:
            query = query.filter(RealEstateListing.city == city)
        if portal:
            query = query.filter(RealEstateListing.portal == portal)
        
        listings = query.order_by(
            RealEstateListing.scraped_at.desc()
        ).limit(limit).all()
        
        result = []
        for listing in listings:
            result.append({
                "id": listing.id,
                "listing_id": listing.listing_id,
                "portal": listing.portal,
                "title": listing.title,
                "property_type": listing.property_type,
                "zone": listing.zone,
                "city": listing.city,
                "price": listing.price,
                "price_per_sqft": listing.price_per_sqft,
                "area_sqft": listing.area_sqft,
                "scraped_at": listing.scraped_at.isoformat()
            })
        
        db_manager.close_session(session)
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/data/market-activity")
def get_market_activity(
    city: Optional[str] = None,
    zone: Optional[str] = None,
    limit: int = 100
):
    """
    Get market activity data from database
    
    - **city**: Filter by city (optional)
    - **zone**: Filter by zone (optional)
    - **limit**: Maximum number of records to return (default: 100)
    """
    try:
        session = db_manager.get_session()
        query = session.query(MarketActivity)
        
        if city:
            query = query.filter(MarketActivity.city == city)
        if zone:
            query = query.filter(MarketActivity.zone == zone)
        
        activities = query.order_by(
            MarketActivity.date.desc()
        ).limit(limit).all()
        
        result = []
        for activity in activities:
            result.append({
                "id": activity.id,
                "zone": activity.zone,
                "city": activity.city,
                "date": activity.date.isoformat(),
                "listing_density": activity.listing_density,
                "avg_price_per_sqft": activity.avg_price_per_sqft,
                "price_velocity": activity.price_velocity,
                "search_volume": activity.search_volume,
                "rental_yield": activity.rental_yield,
                "rental_absorption": activity.rental_absorption
            })
        
        db_manager.close_session(session)
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/top-growth-zones")
def get_top_growth_zones(
    city: str,
    limit: int = 10,
    horizon_months: int = 36
):
    """
    Get top growth zones in a city
    
    - **city**: City to analyze
    - **limit**: Number of top zones to return (default: 10)
    - **horizon_months**: Prediction horizon in months (default: 36)
    """
    try:
        calculator = GrowthVelocityCalculator()
        top_zones = calculator.get_top_growth_zones(city, limit, horizon_months)
        return top_zones
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(
        app,
        host=config['api']['host'],
        port=config['api']['port']
    )
