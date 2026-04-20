"""
Trend analysis and undervalued zone detection
"""
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
import yaml
import os
import numpy as np
from sqlalchemy.orm import Session
from database.connection import db_manager
from database.schema import MarketActivity, UndervaluedZone, RealEstateListing

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TrendAnalyzer:
    """
    Analyzes market trends to identify undervalued zones
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize trend analyzer
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.thresholds = self.config['thresholds']
        self.horizons = self.config['prediction_horizons']
    
    def calculate_rental_yield(self, zone: str, city: str) -> float:
        """
        Calculate rental yield for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Rental yield percentage
        """
        session = db_manager.get_session()
        
        try:
            # Get latest market activity
            latest_activity = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city
            ).order_by(MarketActivity.date.desc()).first()
            
            if not latest_activity or not latest_activity.rental_yield:
                return 0.0
            
            return latest_activity.rental_yield
            
        except Exception as e:
            logger.error(f"Error calculating rental yield: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def get_city_average_rental_yield(self, city: str) -> float:
        """
        Get average rental yield for a city
        
        Args:
            city: City to analyze
            
        Returns:
            City average rental yield percentage
        """
        session = db_manager.get_session()
        
        try:
            # Get latest activity for all zones in city
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            activities = session.query(MarketActivity).filter(
                MarketActivity.city == city,
                MarketActivity.date >= cutoff_date
            ).all()
            
            if not activities:
                return 0.0
            
            yields = [a.rental_yield for a in activities if a.rental_yield]
            
            if not yields:
                return 0.0
            
            return np.mean(yields)
            
        except Exception as e:
            logger.error(f"Error calculating city average rental yield: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_rental_yield_delta(self, zone: str, city: str) -> float:
        """
        Calculate difference between zone rental yield and city average
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Rental yield delta (percentage points)
        """
        zone_yield = self.calculate_rental_yield(zone, city)
        city_yield = self.get_city_average_rental_yield(city)
        
        return zone_yield - city_yield
    
    def predict_price_appreciation(self, zone: str, city: str, 
                                  months: int) -> float:
        """
        Predict price appreciation for a zone over given time horizon
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            months: Time horizon in months
            
        Returns:
            Predicted appreciation percentage
        """
        session = db_manager.get_session()
        
        try:
            # Get historical price data
            six_months_ago = datetime.utcnow() - timedelta(days=180)
            
            activities = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city,
                MarketActivity.date >= six_months_ago
            ).order_by(MarketActivity.date.asc()).all()
            
            if len(activities) < 2:
                return 0.0
            
            # Calculate recent price velocity
            first_price = activities[0].avg_price_per_sqft
            last_price = activities[-1].avg_price_per_sqft
            
            if first_price == 0:
                return 0.0
            
            six_month_change = ((last_price - first_price) / first_price) * 100
            
            # Project forward (simplified linear projection with adjustment)
            monthly_rate = six_month_change / 6
            predicted_appreciation = monthly_rate * months
            
            # Apply dampening for longer horizons (markets don't grow linearly forever)
            dampening_factor = 1 - (months / 120)  # Reduce by 0.83% per month
            predicted_appreciation *= max(dampening_factor, 0.5)
            
            return predicted_appreciation
            
        except Exception as e:
            logger.error(f"Error predicting price appreciation: {str(e)}")
            return 0.0
        finally:
            db_manager.close_session(session)
    
    def calculate_undervaluation_score(self, zone: str, city: str) -> Dict:
        """
        Calculate comprehensive undervaluation score for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            Dictionary with undervaluation metrics
        """
        logger.info(f"Calculating undervaluation score for {zone}, {city}")
        
        session = db_manager.get_session()
        
        try:
            # Get current price
            latest_activity = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city
            ).order_by(MarketActivity.date.desc()).first()
            
            if not latest_activity:
                return None
            
            current_price = latest_activity.avg_price_per_sqft
            
            # Calculate rental yield delta
            rental_yield_delta = self.calculate_rental_yield_delta(zone, city)
            
            # Calculate price appreciation predictions
            appreciation_24m = self.predict_price_appreciation(zone, city, 24)
            appreciation_36m = self.predict_price_appreciation(zone, city, 36)
            appreciation_60m = self.predict_price_appreciation(zone, city, 60)
            
            # Calculate predicted prices
            predicted_price_24m = current_price * (1 + appreciation_24m / 100)
            predicted_price_36m = current_price * (1 + appreciation_36m / 100)
            predicted_price_60m = current_price * (1 + appreciation_60m / 100)
            
            # Calculate undervaluation score (0-100)
            # Higher rental yield delta + higher appreciation potential = higher score
            rental_score = min(max(rental_yield_delta * 5, 0), 50)  # Max 50 points
            appreciation_score = min(appreciation_36m * 2, 50)  # Max 50 points
            undervaluation_score = rental_score + appreciation_score
            
            # Determine risk level
            risk_level = self._assess_risk(zone, city, undervaluation_score)
            
            # Determine investment recommendation
            recommendation = self._get_investment_recommendation(
                undervaluation_score, risk_level
            )
            
            result = {
                'zone': zone,
                'city': city,
                'current_avg_price': current_price,
                'predicted_price_24m': predicted_price_24m,
                'predicted_price_36m': predicted_price_36m,
                'predicted_price_60m': predicted_price_60m,
                'appreciation_potential_24m': appreciation_24m,
                'appreciation_potential_36m': appreciation_36m,
                'appreciation_potential_60m': appreciation_60m,
                'rental_yield_delta': rental_yield_delta,
                'undervaluation_score': undervaluation_score,
                'risk_level': risk_level,
                'investment_recommendation': recommendation
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating undervaluation score: {str(e)}")
            return None
        finally:
            db_manager.close_session(session)
    
    def identify_undervalued_zones(self, city: str, 
                                  min_score: float = 50) -> List[Dict]:
        """
        Identify all undervalued zones in a city
        
        Args:
            city: City to analyze
            min_score: Minimum undervaluation score threshold
            
        Returns:
            List of undervalued zone dictionaries
        """
        session = db_manager.get_session()
        
        try:
            # Get all zones in the city
            zones = session.query(MarketActivity.zone).filter(
                MarketActivity.city == city
            ).distinct().all()
            
            zone_list = [zone[0] for zone in zones]
            
            undervalued_zones = []
            for zone in zone_list:
                result = self.calculate_undervaluation_score(zone, city)
                if result and result['undervaluation_score'] >= min_score:
                    undervalued_zones.append(result)
            
            # Sort by undervaluation score descending
            undervalued_zones.sort(
                key=lambda x: x['undervaluation_score'], 
                reverse=True
            )
            
            logger.info(f"Found {len(undervalued_zones)} undervalued zones in {city}")
            
            return undervalued_zones
            
        except Exception as e:
            logger.error(f"Error identifying undervalued zones: {str(e)}")
            return []
        finally:
            db_manager.close_session(session)
    
    def save_undervalued_zone_to_database(self, zone_data: Dict) -> bool:
        """
        Save undervalued zone data to database
        
        Args:
            zone_data: Undervalued zone dictionary
            
        Returns:
            Success status
        """
        session = db_manager.get_session()
        
        try:
            record = UndervaluedZone(
                zone=zone_data['zone'],
                city=zone_data['city'],
                current_avg_price=zone_data['current_avg_price'],
                predicted_price_24m=zone_data['predicted_price_24m'],
                predicted_price_36m=zone_data['predicted_price_36m'],
                predicted_price_60m=zone_data['predicted_price_60m'],
                appreciation_potential_24m=zone_data['appreciation_potential_24m'],
                appreciation_potential_36m=zone_data['appreciation_potential_36m'],
                appreciation_potential_60m=zone_data['appreciation_potential_60m'],
                rental_yield_delta=zone_data['rental_yield_delta'],
                undervaluation_score=zone_data['undervaluation_score'],
                risk_level=zone_data['risk_level'],
                investment_recommendation=zone_data['investment_recommendation']
            )
            
            session.add(record)
            session.commit()
            
            logger.info(f"Saved undervalued zone: {zone_data['zone']}")
            return True
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving undervalued zone: {str(e)}")
            return False
        finally:
            db_manager.close_session(session)
    
    def _assess_risk(self, zone: str, city: str, 
                    undervaluation_score: float) -> str:
        """
        Assess risk level for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            undervaluation_score: Calculated undervaluation score
            
        Returns:
            Risk level (low, medium, high)
        """
        # Simple risk assessment based on score
        if undervaluation_score >= 75:
            return 'low'  # High undervaluation = lower risk
        elif undervaluation_score >= 50:
            return 'medium'
        else:
            return 'high'
    
    def _get_investment_recommendation(self, undervaluation_score: float,
                                     risk_level: str) -> str:
        """
        Get investment recommendation based on score and risk
        
        Args:
            undervaluation_score: Calculated undervaluation score
            risk_level: Risk level assessment
            
        Returns:
            Investment recommendation (strong_buy, buy, hold, avoid)
        """
        if undervaluation_score >= 80 and risk_level == 'low':
            return 'strong_buy'
        elif undervaluation_score >= 65:
            return 'buy'
        elif undervaluation_score >= 50:
            return 'hold'
        else:
            return 'avoid'
    
    def get_market_summary(self, city: str) -> Dict:
        """
        Get comprehensive market summary for a city
        
        Args:
            city: City to analyze
            
        Returns:
            Market summary dictionary
        """
        session = db_manager.get_session()
        
        try:
            # Get latest market activity for all zones
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            activities = session.query(MarketActivity).filter(
                MarketActivity.city == city,
                MarketActivity.date >= cutoff_date
            ).all()
            
            if not activities:
                return {}
            
            # Calculate summary statistics
            avg_price = np.mean([a.avg_price_per_sqft for a in activities if a.avg_price_per_sqft])
            avg_rental_yield = np.mean([a.rental_yield for a in activities if a.rental_yield])
            total_listings = sum([a.total_listings for a in activities])
            avg_price_velocity = np.mean([a.price_velocity for a in activities if a.price_velocity])
            
            summary = {
                'city': city,
                'avg_price_per_sqft': avg_price,
                'avg_rental_yield': avg_rental_yield,
                'total_active_listings': total_listings,
                'avg_price_velocity': avg_price_velocity,
                'number_of_zones': len(set([a.zone for a in activities])),
                'date': datetime.utcnow().isoformat()
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Error getting market summary: {str(e)}")
            return {}
        finally:
            db_manager.close_session(session)
