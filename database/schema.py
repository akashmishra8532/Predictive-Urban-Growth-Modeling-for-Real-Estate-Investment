"""
Database schema for Urban Growth Predictor
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class MunicipalDeclaration(Base):
    """Municipal infrastructure declarations and tenders"""
    __tablename__ = 'municipal_declarations'
    
    id = Column(Integer, primary_key=True)
    declaration_id = Column(String(100), unique=True, nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    declaration_type = Column(String(50))  # tender, public_works, clu_policy, zoning
    zone = Column(String(100))
    city = Column(String(100))
    state = Column(String(100))
    latitude = Column(Float)
    longitude = Column(Float)
    estimated_cost = Column(Float)
    start_date = Column(DateTime)
    completion_date = Column(DateTime)
    impact_score = Column(Float)  # Calculated impact on area (0-100)
    source_url = Column(String(500))
    scraped_at = Column(DateTime, default=datetime.utcnow)
    processed = Column(Boolean, default=False)
    
    __table_args__ = (
        Index('idx_municipal_zone', 'zone'),
        Index('idx_municipal_city', 'city'),
        Index('idx_municipal_type', 'declaration_type'),
    )


class RealEstateListing(Base):
    """Real estate listings from portals"""
    __tablename__ = 'real_estate_listings'
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(String(100), unique=True, nullable=False)
    portal = Column(String(50))  # 99acres, MagicBricks
    title = Column(String(500))
    property_type = Column(String(50))  # apartment, villa, commercial, plot
    listing_type = Column(String(50))  # ready_to_move, under_construction
    zone = Column(String(100))
    city = Column(String(100))
    state = Column(String(100))
    latitude = Column(Float)
    longitude = Column(Float)
    price = Column(Float)
    price_per_sqft = Column(Float)
    area_sqft = Column(Float)
    bedrooms = Column(Integer)
    bathrooms = Column(Integer)
    year_built = Column(Integer)
    posted_date = Column(DateTime)
    source_url = Column(String(500))
    scraped_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_listings_zone', 'zone'),
        Index('idx_listings_city', 'city'),
        Index('idx_listings_portal', 'portal'),
    )


class MarketActivity(Base):
    """Aggregated market activity metrics by zone"""
    __tablename__ = 'market_activity'
    
    id = Column(Integer, primary_key=True)
    zone = Column(String(100))
    city = Column(String(100))
    date = Column(DateTime)
    listing_density = Column(Float)  # Number of listings per sq km
    avg_price_per_sqft = Column(Float)
    price_velocity = Column(Float)  # Rate of price change
    search_volume = Column(Float)
    rental_yield = Column(Float)
    rental_absorption = Column(Float)
    total_listings = Column(Integer)
    active_listings = Column(Integer)
    calculated_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_market_zone_date', 'zone', 'date'),
        Index('idx_market_city_date', 'city', 'date'),
    )


class GrowthVelocityScore(Base):
    """Growth Velocity Score for zones"""
    __tablename__ = 'growth_velocity_scores'
    
    id = Column(Integer, primary_key=True)
    zone = Column(String(100))
    city = Column(String(100))
    date = Column(DateTime, default=datetime.utcnow)
    municipal_score = Column(Float)  # 0-100
    market_activity_score = Column(Float)  # 0-100
    price_velocity_score = Column(Float)  # 0-100
    rental_absorption_score = Column(Float)  # 0-100
    total_gvs = Column(Float)  # Weighted total 0-100
    growth_category = Column(String(20))  # high, medium, low
    prediction_horizon_months = Column(Integer)
    confidence_score = Column(Float)  # 0-1
    calculated_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_gvs_zone_date', 'zone', 'date'),
        Index('idx_gvs_city_date', 'city', 'date'),
    )


class UndervaluedZone(Base):
    """Identified undervalued zones"""
    __tablename__ = 'undervalued_zones'
    
    id = Column(Integer, primary_key=True)
    zone = Column(String(100))
    city = Column(String(100))
    date = Column(DateTime, default=datetime.utcnow)
    current_avg_price = Column(Float)
    predicted_price_24m = Column(Float)
    predicted_price_36m = Column(Float)
    predicted_price_60m = Column(Float)
    appreciation_potential_24m = Column(Float)  # Percentage
    appreciation_potential_36m = Column(Float)  # Percentage
    appreciation_potential_60m = Column(Float)  # Percentage
    rental_yield_delta = Column(Float)  # Difference from city average
    undervaluation_score = Column(Float)  # 0-100
    risk_level = Column(String(20))  # low, medium, high
    investment_recommendation = Column(String(20))  # strong_buy, buy, hold, avoid
    calculated_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_undervalued_zone_date', 'zone', 'date'),
        Index('idx_undervalued_score', 'undervaluation_score'),
    )


class IngestionLog(Base):
    """Log of data ingestion operations"""
    __tablename__ = 'ingestion_logs'
    
    id = Column(Integer, primary_key=True)
    source = Column(String(50))  # municipal, real_estate
    operation = Column(String(50))  # scrape, parse, store
    status = Column(String(20))  # success, failed, partial
    records_processed = Column(Integer)
    records_failed = Column(Integer)
    error_message = Column(Text)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)
    
    __table_args__ = (
        Index('idx_ingestion_source_status', 'source', 'status'),
        Index('idx_ingestion_date', 'started_at'),
    )


class Prediction(Base):
    """Predictions for future growth"""
    __tablename__ = 'predictions'
    
    id = Column(Integer, primary_key=True)
    zone = Column(String(100))
    city = Column(String(100))
    prediction_date = Column(DateTime, default=datetime.utcnow)
    target_date = Column(DateTime)  # Future date for prediction
    horizon_months = Column(Integer)
    predicted_gvs = Column(Float)
    predicted_price_change = Column(Float)  # Percentage
    predicted_rental_yield = Column(Float)
    model_version = Column(String(50))
    confidence_interval_lower = Column(Float)
    confidence_interval_upper = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_prediction_zone_target', 'zone', 'target_date'),
        Index('idx_prediction_city_target', 'city', 'target_date'),
    )
