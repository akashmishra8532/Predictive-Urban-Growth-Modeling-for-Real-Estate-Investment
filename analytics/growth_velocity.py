"""
Growth Velocity Score (GVS) calculation algorithm
"""
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
import yaml
import os
from sqlalchemy.orm import Session
from database.connection import db_manager
from database.schema import (
    MunicipalDeclaration, 
    MarketActivity, 
    GrowthVelocityScore,
    RealEstateListing
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GrowthVelocityCalculator:
    """
    Calculates Growth Velocity Score for zones based on multi-dimensional analysis
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize GVS calculator
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.weights = self.config['gvs_weights']
        self.thresholds = self.config['thresholds']
        self.horizons = self.config['prediction_horizons']
    
    def calculate_municipal_score(self, zone: str, city: str, 
                                lookback_days: int = 365) -> float:
        """
        Calculate municipal infrastructure impact score
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            lookback_days: Number of days to look back for declarations
            
        Returns:
            Municipal score (0-100)
        """
        session = db_manager.get_session()
        
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=lookback_days)
            
            # Query municipal declarations for the zone
            declarations = session.query(MunicipalDeclaration).filter(
                MunicipalDeclaration.zone == zone,
                MunicipalDeclaration.city == city,
                MunicipalDeclaration.scraped_at >= cutoff_date
            ).all()
            
            if not declarations:
                return 0.0
            
            # Calculate weighted score based on impact scores
            total_score = 0.0
            for decl in declarations:
                # Weight recent declarations higher
                days_old = (datetime.utcnow() - decl.scraped_at).days
                recency_weight = max(0, 1 - (days_old / lookback_days))
                
                total_score += decl.impact_score * recency_weight
            
            # Normalize to 0-100
            normalized_score = min(total_score / len(declarations), 100)
            
            return normalized_score
            
        except Exception as e:
            logger.error(f"Error calculating municipal score: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_market_activity_score(self, zone: str, city: str) -> float:
        """
        Calculate market activity score based on listing density and search volume
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Market activity score (0-100)
        """
        session = db_manager.get_session()
        
        try:
            # Get latest market activity data
            latest_activity = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city
            ).order_by(MarketActivity.date.desc()).first()
            
            if not latest_activity:
                return 0.0
            
            # Calculate score based on multiple metrics
            listing_density_score = self._normalize_metric(
                latest_activity.listing_density, 0, 100
            )
            search_volume_score = self._normalize_metric(
                latest_activity.search_volume, 0, 5000
            )
            active_listings_score = self._normalize_metric(
                latest_activity.active_listings, 0, 1000
            )
            
            # Weighted average
            market_score = (
                listing_density_score * 0.4 +
                search_volume_score * 0.4 +
                active_listings_score * 0.2
            )
            
            return min(market_score, 100)
            
        except Exception as e:
            logger.error(f"Error calculating market activity score: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_price_velocity_score(self, zone: str, city: str) -> float:
        """
        Calculate price velocity score based on rate of appreciation
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Price velocity score (0-100)
        """
        session = db_manager.get_session()
        
        try:
            # Get market activity data for the last 6 months
            six_months_ago = datetime.utcnow() - timedelta(days=180)
            
            activities = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city,
                MarketActivity.date >= six_months_ago
            ).order_by(MarketActivity.date.asc()).all()
            
            if len(activities) < 2:
                return 0.0
            
            # Calculate price velocity
            first_price = activities[0].avg_price_per_sqft
            last_price = activities[-1].avg_price_per_sqft
            
            if first_price == 0:
                return 0.0
            
            price_change_percent = ((last_price - first_price) / first_price) * 100
            
            # Normalize to 0-100 (assuming 20% annual growth is excellent)
            velocity_score = self._normalize_metric(price_change_percent, 0, 20)
            
            return min(velocity_score, 100)
            
        except Exception as e:
            logger.error(f"Error calculating price velocity score: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_rental_absorption_score(self, zone: str, city: str) -> float:
        """
        Calculate rental absorption score based on demand indicators
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Rental absorption score (0-100)
        """
        session = db_manager.get_session()
        
        try:
            # Get latest market activity data
            latest_activity = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city
            ).order_by(MarketActivity.date.desc()).first()
            
            if not latest_activity:
                return 0.0
            
            # Calculate score based on rental metrics
            rental_absorption_score = self._normalize_metric(
                latest_activity.rental_absorption, 0, 100
            )
            rental_yield_score = self._normalize_metric(
                latest_activity.rental_yield, 0, 8
            )
            
            # Weighted average
            rental_score = (rental_absorption_score * 0.7 + rental_yield_score * 0.3)
            
            return min(rental_score, 100)
            
        except Exception as e:
            logger.error(f"Error calculating rental absorption score: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_gvs(self, zone: str, city: str, 
                      horizon_months: int = 36) -> Dict:
        """
        Calculate complete Growth Velocity Score for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            horizon_months: Prediction horizon in months
            
        Returns:
            Dictionary with all scores and total GVS
        """
        logger.info(f"Calculating GVS for {zone}, {city}")
        
        # Calculate individual component scores
        municipal_score = self.calculate_municipal_score(zone, city)
        market_activity_score = self.calculate_market_activity_score(zone, city)
        price_velocity_score = self.calculate_price_velocity_score(zone, city)
        rental_absorption_score = self.calculate_rental_absorption_score(zone, city)
        
        # Calculate weighted total GVS
        total_gvs = (
            municipal_score * self.weights['municipal_score'] +
            market_activity_score * self.weights['market_activity'] +
            price_velocity_score * self.weights['price_velocity'] +
            rental_absorption_score * self.weights['rental_absorption']
        )
        
        # Determine growth category
        growth_category = self._categorize_growth(total_gvs)
        
        # Calculate confidence score based on data availability
        confidence_score = self._calculate_confidence(
            municipal_score, market_activity_score, 
            price_velocity_score, rental_absorption_score
        )
        
        result = {
            'zone': zone,
            'city': city,
            'municipal_score': municipal_score,
            'market_activity_score': market_activity_score,
            'price_velocity_score': price_velocity_score,
            'rental_absorption_score': rental_absorption_score,
            'total_gvs': total_gvs,
            'growth_category': growth_category,
            'prediction_horizon_months': horizon_months,
            'confidence_score': confidence_score
        }
        
        return result
    
    def calculate_gvs_for_all_zones(self, city: str, 
                                   horizon_months: int = 36) -> List[Dict]:
        """
        Calculate GVS for all zones in a city
        
        Args:
            city: City to analyze
            horizon_months: Prediction horizon in months
            
        Returns:
            List of GVS dictionaries for all zones
        """
        session = db_manager.get_session()
        
        try:
            # Get all unique zones in the city
            zones = session.query(MunicipalDeclaration.zone).filter(
                MunicipalDeclaration.city == city
            ).distinct().all()
            
            zone_list = [zone[0] for zone in zones]
            
            results = []
            for zone in zone_list:
                gvs_result = self.calculate_gvs(zone, city, horizon_months)
                results.append(gvs_result)
            
            # Sort by total GVS descending
            results.sort(key=lambda x: x['total_gvs'], reverse=True)
            
            return results
            
        except Exception as e:
            logger.error(f"Error calculating GVS for all zones: {str(e)}")
            return []
        finally:
            db_manager.close_session(session)
    
    def save_gvs_to_database(self, gvs_result: Dict) -> bool:
        """
        Save GVS result to database
        
        Args:
            gvs_result: GVS calculation result dictionary
            
        Returns:
            Success status
        """
        session = db_manager.get_session()
        
        try:
            gvs_record = GrowthVelocityScore(
                zone=gvs_result['zone'],
                city=gvs_result['city'],
                municipal_score=gvs_result['municipal_score'],
                market_activity_score=gvs_result['market_activity_score'],
                price_velocity_score=gvs_result['price_velocity_score'],
                rental_absorption_score=gvs_result['rental_absorption_score'],
                total_gvs=gvs_result['total_gvs'],
                growth_category=gvs_result['growth_category'],
                prediction_horizon_months=gvs_result['prediction_horizon_months'],
                confidence_score=gvs_result['confidence_score']
            )
            
            session.add(gvs_record)
            session.commit()
            
            logger.info(f"Saved GVS for {gvs_result['zone']}")
            return True
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving GVS to database: {str(e)}")
            return False
        finally:
            db_manager.close_session(session)
    
    def _normalize_metric(self, value: float, min_val: float, max_val: float) -> float:
        """
        Normalize a metric to 0-100 scale
        
        Args:
            value: Value to normalize
            min_val: Minimum expected value
            max_val: Maximum expected value
            
        Returns:
            Normalized value (0-100)
        """
        if value is None:
            return 0.0
        
        if max_val == min_val:
            return 50.0
        
        normalized = ((value - min_val) / (max_val - min_val)) * 100
        return max(0, min(normalized, 100))
    
    def _categorize_growth(self, gvs: float) -> str:
        """
        Categorize growth based on GVS threshold
        
        Args:
            gvs: Growth Velocity Score
            
        Returns:
            Growth category (high, medium, low)
        """
        if gvs >= self.thresholds['high_growth_zone']:
            return 'high'
        elif gvs >= self.thresholds['medium_growth_zone']:
            return 'medium'
        else:
            return 'low'
    
    def _calculate_confidence(self, *scores) -> float:
        """
        Calculate confidence score based on data availability
        
        Args:
            *scores: Component scores
            
        Returns:
            Confidence score (0-1)
        """
        # Count non-zero scores
        non_zero_count = sum(1 for score in scores if score > 0)
        total_count = len(scores)
        
        # Calculate confidence based on data availability
        confidence = non_zero_count / total_count
        
        # Adjust if all scores are present but low
        if non_zero_count == total_count:
            avg_score = sum(scores) / total_count
            confidence = min(confidence + (avg_score / 200), 1.0)
        
        return confidence
    
    def get_top_growth_zones(self, city: str, limit: int = 10,
                            horizon_months: int = 36) -> List[Dict]:
        """
        Get top growth zones in a city
        
        Args:
            city: City to analyze
            limit: Number of top zones to return
            horizon_months: Prediction horizon in months
            
        Returns:
            List of top growth zones
        """
        all_zones = self.calculate_gvs_for_all_zones(city, horizon_months)
        return all_zones[:limit]
