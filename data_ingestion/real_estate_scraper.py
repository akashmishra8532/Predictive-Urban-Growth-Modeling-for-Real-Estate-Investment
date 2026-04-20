"""
Real estate portal scraper for market intelligence data
"""
import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging
import yaml
import os
import json
from database.connection import db_manager
from database.schema import RealEstateListing, MarketActivity, IngestionLog

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RealEstateScraper:
    """Scrapes real estate portals for market data"""
    
    def __init__(self, config_path: str = None):
        """
        Initialize real estate scraper
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.re_config = self.config['data_sources']['real_estate']
        self.timeout = self.re_config['timeout_seconds']
        self.retry_attempts = self.re_config['retry_attempts']
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def scrape_99acres(self, city: str, property_type: str = 'all', 
                      listing_type: str = 'all') -> List[Dict]:
        """
        Scrape listings from 99acres
        
        Args:
            city: City to scrape
            property_type: Property type filter
            listing_type: Listing type filter (ready_to_move, under_construction)
            
        Returns:
            List of listing dictionaries
        """
        logger.info(f"Scraping 99acres for {city}, type: {property_type}")
        
        listings = []
        portal_config = next(p for p in self.re_config['portals'] if p['name'] == '99acres')
        base_url = portal_config['base_url']
        api_key = os.getenv('NINETY_NINE_ACRES_API_KEY', '')
        
        try:
            # Construct API URL (example - adjust based on actual API)
            url = f"{base_url}/api/v1/search"
            params = {
                'city': city,
                'property_type': property_type,
                'listing_type': listing_type,
                'api_key': api_key
            }
            
            response = self._make_request(url, params=params)
            data = response.json()
            
            # Parse listings from API response
            for item in data.get('listings', []):
                listing = self._parse_99acres_listing(item)
                if listing:
                    listings.append(listing)
            
            logger.info(f"Scraped {len(listings)} listings from 99acres")
            
        except Exception as e:
            logger.error(f"Error scraping 99acres: {str(e)}")
        
        return listings
    
    def scrape_magicbricks(self, city: str, property_type: str = 'all',
                          listing_type: str = 'all') -> List[Dict]:
        """
        Scrape listings from MagicBricks
        
        Args:
            city: City to scrape
            property_type: Property type filter
            listing_type: Listing type filter
            
        Returns:
            List of listing dictionaries
        """
        logger.info(f"Scraping MagicBricks for {city}, type: {property_type}")
        
        listings = []
        portal_config = next(p for p in self.re_config['portals'] if p['name'] == 'MagicBricks')
        base_url = portal_config['base_url']
        api_key = os.getenv('MAGIC_BRICKS_API_KEY', '')
        
        try:
            # Construct API URL (example - adjust based on actual API)
            url = f"{base_url}/api/v1/properties"
            params = {
                'city': city,
                'property_type': property_type,
                'listing_type': listing_type,
                'api_key': api_key
            }
            
            response = self._make_request(url, params=params)
            data = response.json()
            
            # Parse listings from API response
            for item in data.get('properties', []):
                listing = self._parse_magicbricks_listing(item)
                if listing:
                    listings.append(listing)
            
            logger.info(f"Scraped {len(listings)} listings from MagicBricks")
            
        except Exception as e:
            logger.error(f"Error scraping MagicBricks: {str(e)}")
        
        return listings
    
    def scrape_market_trends(self, city: str, zone: str = None) -> Dict:
        """
        Scrape market trends and analytics data
        
        Args:
            city: City to analyze
            zone: Specific zone (optional)
            
        Returns:
            Dictionary of market trends
        """
        logger.info(f"Scraping market trends for {city}, zone: {zone}")
        
        trends = {}
        
        try:
            # Scrape from both portals
            trends_99acres = self._get_99acres_trends(city, zone)
            trends_magicbricks = self._get_magicbricks_trends(city, zone)
            
            # Combine trends
            trends = {
                'city': city,
                'zone': zone,
                'listing_density': self._average_metric(
                    trends_99acres.get('listing_density'),
                    trends_magicbricks.get('listing_density')
                ),
                'avg_price_per_sqft': self._average_metric(
                    trends_99acres.get('avg_price_per_sqft'),
                    trends_magicbricks.get('avg_price_per_sqft')
                ),
                'price_velocity': self._average_metric(
                    trends_99acres.get('price_velocity'),
                    trends_magicbricks.get('price_velocity')
                ),
                'search_volume': self._average_metric(
                    trends_99acres.get('search_volume'),
                    trends_magicbricks.get('search_volume')
                ),
                'rental_yield': self._average_metric(
                    trends_99acres.get('rental_yield'),
                    trends_magicbricks.get('rental_yield')
                ),
                'rental_absorption': self._average_metric(
                    trends_99acres.get('rental_absorption'),
                    trends_magicbricks.get('rental_absorption')
                ),
                'total_listings': trends_99acres.get('total_listings', 0) + 
                                  trends_magicbricks.get('total_listings', 0),
                'active_listings': trends_99acres.get('active_listings', 0) + 
                                   trends_magicbricks.get('active_listings', 0)
            }
            
            logger.info(f"Scraped market trends for {city}")
            
        except Exception as e:
            logger.error(f"Error scraping market trends: {str(e)}")
        
        return trends
    
    def _parse_99acres_listing(self, item: Dict) -> Optional[Dict]:
        """Parse individual 99acres listing"""
        try:
            return {
                'listing_id': f"99ACRES_{item.get('id')}",
                'portal': '99acres',
                'title': item.get('title'),
                'property_type': item.get('property_type'),
                'listing_type': item.get('listing_type'),
                'zone': item.get('locality'),
                'city': item.get('city'),
                'latitude': item.get('latitude'),
                'longitude': item.get('longitude'),
                'price': item.get('price'),
                'price_per_sqft': item.get('price_per_sqft'),
                'area_sqft': item.get('area'),
                'bedrooms': item.get('bedrooms'),
                'bathrooms': item.get('bathrooms'),
                'year_built': item.get('year_built'),
                'posted_date': datetime.fromisoformat(item.get('posted_date')) if item.get('posted_date') else None,
                'source_url': item.get('url')
            }
        except Exception as e:
            logger.error(f"Error parsing 99acres listing: {str(e)}")
            return None
    
    def _parse_magicbricks_listing(self, item: Dict) -> Optional[Dict]:
        """Parse individual MagicBricks listing"""
        try:
            return {
                'listing_id': f"MB_{item.get('property_id')}",
                'portal': 'MagicBricks',
                'title': item.get('property_name'),
                'property_type': item.get('property_type'),
                'listing_type': item.get('status'),
                'zone': item.get('locality'),
                'city': item.get('city'),
                'latitude': item.get('latitude'),
                'longitude': item.get('longitude'),
                'price': item.get('price'),
                'price_per_sqft': item.get('price_per_unit_area'),
                'area_sqft': item.get('area'),
                'bedrooms': item.get('bedroom'),
                'bathrooms': item.get('bathroom'),
                'year_built': item.get('completion_year'),
                'posted_date': datetime.fromisoformat(item.get('posted_date')) if item.get('posted_date') else None,
                'source_url': item.get('url')
            }
        except Exception as e:
            logger.error(f"Error parsing MagicBricks listing: {str(e)}")
            return None
    
    def _get_99acres_trends(self, city: str, zone: str = None) -> Dict:
        """Get market trends from 99acres"""
        # Placeholder - implement based on actual API
        return {
            'listing_density': 50,
            'avg_price_per_sqft': 8000,
            'price_velocity': 5.2,
            'search_volume': 1000,
            'rental_yield': 3.5,
            'rental_absorption': 70,
            'total_listings': 500,
            'active_listings': 450
        }
    
    def _get_magicbricks_trends(self, city: str, zone: str = None) -> Dict:
        """Get market trends from MagicBricks"""
        # Placeholder - implement based on actual API
        return {
            'listing_density': 45,
            'avg_price_per_sqft': 8200,
            'price_velocity': 5.5,
            'search_volume': 950,
            'rental_yield': 3.6,
            'rental_absorption': 68,
            'total_listings': 480,
            'active_listings': 430
        }
    
    def _average_metric(self, val1: Optional[float], val2: Optional[float]) -> Optional[float]:
        """Calculate average of two metrics"""
        if val1 is None and val2 is None:
            return None
        if val1 is None:
            return val2
        if val2 is None:
            return val1
        return (val1 + val2) / 2
    
    def _make_request(self, url: str, params: Dict = None) -> requests.Response:
        """
        Make HTTP request with retry logic
        
        Args:
            url: URL to request
            params: Query parameters
            
        Returns:
            Response object
        """
        for attempt in range(self.retry_attempts):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {str(e)}")
                if attempt == self.retry_attempts - 1:
                    raise
                continue
    
    def save_listings_to_database(self, listings: List[Dict]) -> int:
        """
        Save scraped listings to database
        
        Args:
            listings: List of listing dictionaries
            
        Returns:
            Number of records saved
        """
        session = db_manager.get_session()
        saved_count = 0
        
        try:
            for listing_data in listings:
                # Check if already exists
                existing = session.query(RealEstateListing).filter_by(
                    listing_id=listing_data['listing_id']
                ).first()
                
                if not existing:
                    listing = RealEstateListing(**listing_data)
                    session.add(listing)
                    saved_count += 1
            
            session.commit()
            logger.info(f"Saved {saved_count} listings to database")
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving listings to database: {str(e)}")
        finally:
            db_manager.close_session(session)
        
        return saved_count
    
    def save_market_activity_to_database(self, trends: Dict) -> bool:
        """
        Save market activity data to database
        
        Args:
            trends: Market trends dictionary
            
        Returns:
            Success status
        """
        session = db_manager.get_session()
        
        try:
            market_activity = MarketActivity(
                zone=trends.get('zone'),
                city=trends.get('city'),
                date=datetime.utcnow(),
                listing_density=trends.get('listing_density'),
                avg_price_per_sqft=trends.get('avg_price_per_sqft'),
                price_velocity=trends.get('price_velocity'),
                search_volume=trends.get('search_volume'),
                rental_yield=trends.get('rental_yield'),
                rental_absorption=trends.get('rental_absorption'),
                total_listings=trends.get('total_listings'),
                active_listings=trends.get('active_listings')
            )
            
            session.add(market_activity)
            session.commit()
            logger.info("Saved market activity to database")
            return True
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving market activity: {str(e)}")
            return False
        finally:
            db_manager.close_session(session)
    
    def log_ingestion(self, source: str, operation: str, status: str,
                     records_processed: int, records_failed: int = 0,
                     error_message: str = None, started_at: datetime = None):
        """Log ingestion operation"""
        session = db_manager.get_session()
        
        try:
            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds() if started_at else 0
            
            log = IngestionLog(
                source=source,
                operation=operation,
                status=status,
                records_processed=records_processed,
                records_failed=records_failed,
                error_message=error_message,
                started_at=started_at,
                completed_at=completed_at,
                duration_seconds=duration
            )
            
            session.add(log)
            session.commit()
            
        except Exception as e:
            logger.error(f"Error logging ingestion: {str(e)}")
            session.rollback()
        finally:
            db_manager.close_session(session)
    
    def run_full_ingestion(self, city: str):
        """
        Run complete real estate data ingestion for a city
        
        Args:
            city: City to scrape
        """
        logger.info(f"Starting full real estate ingestion for {city}")
        started_at = datetime.utcnow()
        
        total_processed = 0
        total_failed = 0
        
        try:
            # Scrape listings from both portals
            listings_99acres = self.scrape_99acres(city)
            listings_magicbricks = self.scrape_magicbricks(city)
            
            all_listings = listings_99acres + listings_magicbricks
            total_processed = len(all_listings)
            
            # Save listings to database
            saved_count = self.save_listings_to_database(all_listings)
            total_failed = total_processed - saved_count
            
            # Scrape and save market trends
            trends = self.scrape_market_trends(city)
            self.save_market_activity_to_database(trends)
            
            # Log success
            self.log_ingestion(
                source='real_estate',
                operation='scrape',
                status='success',
                records_processed=total_processed,
                records_failed=total_failed,
                started_at=started_at
            )
            
            logger.info(f"Real estate ingestion completed: {saved_count} listings saved")
            
        except Exception as e:
            # Log failure
            self.log_ingestion(
                source='real_estate',
                operation='scrape',
                status='failed',
                records_processed=total_processed,
                records_failed=total_failed,
                error_message=str(e),
                started_at=started_at
            )
            logger.error(f"Real estate ingestion failed: {str(e)}")
            raise


if __name__ == '__main__':
    scraper = RealEstateScraper()
    scraper.run_full_ingestion(city='Delhi')
