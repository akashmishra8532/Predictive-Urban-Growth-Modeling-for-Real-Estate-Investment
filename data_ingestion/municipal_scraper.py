"""
Municipal data scraper for infrastructure declarations and tenders
"""
import requests
from bs4 import BeautifulSoup
import pdfplumber
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging
import yaml
import os
from database.connection import db_manager
from database.schema import MunicipalDeclaration, IngestionLog

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MunicipalDataScraper:
    """Scrapes municipal corporation websites for infrastructure data"""
    
    def __init__(self, config_path: str = None):
        """
        Initialize municipal scraper
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.municipal_config = self.config['data_sources']['municipal']
        self.base_url = self.municipal_config['base_url']
        self.timeout = self.municipal_config['timeout_seconds']
        self.retry_attempts = self.municipal_config['retry_attempts']
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def scrape_tenders(self, city: str = None, days_back: int = 30) -> List[Dict]:
        """
        Scrape tender announcements from municipal website
        
        Args:
            city: Filter by city (optional)
            days_back: Number of days to look back
            
        Returns:
            List of tender dictionaries
        """
        logger.info(f"Scraping tenders for city: {city}, days back: {days_back}")
        
        tenders = []
        url = f"{self.base_url}{self.municipal_config['tender_section']}"
        
        try:
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse tender listings (adapt selectors based on actual website structure)
            tender_elements = soup.find_all('div', class_='tender-item')  # Example selector
            
            for element in tender_elements:
                tender = self._parse_tender_element(element)
                if tender:
                    tenders.append(tender)
            
            logger.info(f"Scraped {len(tenders)} tenders")
            
        except Exception as e:
            logger.error(f"Error scraping tenders: {str(e)}")
        
        return tenders
    
    def scrape_public_works(self, city: str = None) -> List[Dict]:
        """
        Scrape public works declarations
        
        Args:
            city: Filter by city (optional)
            
        Returns:
            List of public works dictionaries
        """
        logger.info(f"Scraping public works for city: {city}")
        
        public_works = []
        url = f"{self.base_url}{self.municipal_config['public_works']}"
        
        try:
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse public works listings
            work_elements = soup.find_all('div', class_='work-item')  # Example selector
            
            for element in work_elements:
                work = self._parse_public_work_element(element)
                if work:
                    public_works.append(work)
            
            logger.info(f"Scraped {len(public_works)} public works")
            
        except Exception as e:
            logger.error(f"Error scraping public works: {str(e)}")
        
        return public_works
    
    def scrape_clu_policies(self, city: str = None) -> List[Dict]:
        """
        Scrape Change of Land Use (CLU) policy changes
        
        Args:
            city: Filter by city (optional)
            
        Returns:
            List of CLU policy dictionaries
        """
        logger.info(f"Scraping CLU policies for city: {city}")
        
        clu_policies = []
        url = f"{self.base_url}{self.municipal_config['clu_policies']}"
        
        try:
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse CLU policy listings
            clu_elements = soup.find_all('div', class_='clu-item')  # Example selector
            
            for element in clu_elements:
                clu = self._parse_clu_element(element)
                if clu:
                    clu_policies.append(clu)
            
            logger.info(f"Scraped {len(clu_policies)} CLU policies")
            
        except Exception as e:
            logger.error(f"Error scraping CLU policies: {str(e)}")
        
        return clu_policies
    
    def parse_pdf_tenders(self, pdf_url: str) -> List[Dict]:
        """
        Parse tender information from PDF documents
        
        Args:
            pdf_url: URL to PDF document
            
        Returns:
            List of tender dictionaries extracted from PDF
        """
        logger.info(f"Parsing PDF from: {pdf_url}")
        
        tenders = []
        
        try:
            response = self._make_request(pdf_url)
            
            # Save PDF temporarily
            temp_pdf_path = f"/tmp/tender_{datetime.now().timestamp()}.pdf"
            with open(temp_pdf_path, 'wb') as f:
                f.write(response.content)
            
            # Parse PDF
            with pdfplumber.open(temp_pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    tender = self._extract_tender_from_text(text)
                    if tender:
                        tenders.append(tender)
            
            # Clean up
            os.remove(temp_pdf_path)
            
        except Exception as e:
            logger.error(f"Error parsing PDF: {str(e)}")
        
        return tenders
    
    def _parse_tender_element(self, element) -> Optional[Dict]:
        """Parse individual tender HTML element"""
        try:
            title = element.find('h3', class_='title').text.strip()
            description = element.find('p', class_='description').text.strip()
            zone = element.find('span', class_='zone').text.strip()
            cost_text = element.find('span', class_='cost').text.strip()
            
            # Parse cost (remove currency symbols and commas)
            cost = float(cost_text.replace('₹', '').replace(',', '').strip())
            
            return {
                'declaration_id': f"TENDER_{datetime.now().timestamp()}_{hash(title)}",
                'title': title,
                'description': description,
                'declaration_type': 'tender',
                'zone': zone,
                'estimated_cost': cost,
                'impact_score': self._calculate_impact_score(cost, 'tender'),
                'source_url': self.base_url
            }
        except Exception as e:
            logger.error(f"Error parsing tender element: {str(e)}")
            return None
    
    def _parse_public_work_element(self, element) -> Optional[Dict]:
        """Parse individual public work HTML element"""
        try:
            title = element.find('h3', class_='title').text.strip()
            zone = element.find('span', class_='zone').text.strip()
            start_date_str = element.find('span', class_='start-date').text.strip()
            
            return {
                'declaration_id': f"WORK_{datetime.now().timestamp()}_{hash(title)}",
                'title': title,
                'declaration_type': 'public_works',
                'zone': zone,
                'start_date': datetime.strptime(start_date_str, '%Y-%m-%d'),
                'impact_score': self._calculate_impact_score(0, 'public_works'),
                'source_url': self.base_url
            }
        except Exception as e:
            logger.error(f"Error parsing public work element: {str(e)}")
            return None
    
    def _parse_clu_element(self, element) -> Optional[Dict]:
        """Parse individual CLU policy HTML element"""
        try:
            title = element.find('h3', class_='title').text.strip()
            zone = element.find('span', class_='zone').text.strip()
            description = element.find('p', class_='description').text.strip()
            
            return {
                'declaration_id': f"CLU_{datetime.now().timestamp()}_{hash(title)}",
                'title': title,
                'description': description,
                'declaration_type': 'clu_policy',
                'zone': zone,
                'impact_score': self._calculate_impact_score(0, 'clu_policy'),
                'source_url': self.base_url
            }
        except Exception as e:
            logger.error(f"Error parsing CLU element: {str(e)}")
            return None
    
    def _extract_tender_from_text(self, text: str) -> Optional[Dict]:
        """Extract tender information from PDF text"""
        # Implement text parsing logic based on PDF structure
        # This is a placeholder - actual implementation would depend on PDF format
        return None
    
    def _calculate_impact_score(self, cost: float, declaration_type: str) -> float:
        """
        Calculate impact score based on declaration type and cost
        
        Args:
            cost: Estimated cost of project
            declaration_type: Type of declaration
            
        Returns:
            Impact score (0-100)
        """
        base_scores = {
            'tender': 50,
            'public_works': 70,
            'clu_policy': 85,
            'zoning': 90
        }
        
        base_score = base_scores.get(declaration_type, 50)
        
        # Adjust based on cost (higher cost = higher impact)
        if declaration_type == 'tender' and cost > 0:
            cost_factor = min(cost / 100_000_000, 1)  # Normalize by 100 crore
            base_score += cost_factor * 30
        
        return min(base_score, 100)
    
    def _make_request(self, url: str) -> requests.Response:
        """
        Make HTTP request with retry logic
        
        Args:
            url: URL to request
            
        Returns:
            Response object
        """
        for attempt in range(self.retry_attempts):
            try:
                response = self.session.get(url, timeout=self.timeout)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {str(e)}")
                if attempt == self.retry_attempts - 1:
                    raise
                continue
    
    def save_to_database(self, declarations: List[Dict]) -> int:
        """
        Save scraped declarations to database
        
        Args:
            declarations: List of declaration dictionaries
            
        Returns:
            Number of records saved
        """
        session = db_manager.get_session()
        saved_count = 0
        
        try:
            for decl_data in declarations:
                # Check if already exists
                existing = session.query(MunicipalDeclaration).filter_by(
                    declaration_id=decl_data['declaration_id']
                ).first()
                
                if not existing:
                    declaration = MunicipalDeclaration(**decl_data)
                    session.add(declaration)
                    saved_count += 1
            
            session.commit()
            logger.info(f"Saved {saved_count} municipal declarations to database")
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving to database: {str(e)}")
        finally:
            db_manager.close_session(session)
        
        return saved_count
    
    def log_ingestion(self, source: str, operation: str, status: str, 
                     records_processed: int, records_failed: int = 0,
                     error_message: str = None, started_at: datetime = None):
        """
        Log ingestion operation
        
        Args:
            source: Data source
            operation: Operation type
            status: Operation status
            records_processed: Number of records processed
            records_failed: Number of failed records
            error_message: Error message if any
            started_at: Start time of operation
        """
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
    
    def run_full_ingestion(self, city: str = None):
        """
        Run complete municipal data ingestion
        
        Args:
            city: Filter by city (optional)
        """
        logger.info("Starting full municipal data ingestion")
        started_at = datetime.utcnow()
        
        total_processed = 0
        total_failed = 0
        
        try:
            # Scrape all data sources
            tenders = self.scrape_tenders(city)
            public_works = self.scrape_public_works(city)
            clu_policies = self.scrape_clu_policies(city)
            
            all_declarations = tenders + public_works + clu_policies
            total_processed = len(all_declarations)
            
            # Save to database
            saved_count = self.save_to_database(all_declarations)
            total_failed = total_processed - saved_count
            
            # Log success
            self.log_ingestion(
                source='municipal',
                operation='scrape',
                status='success',
                records_processed=total_processed,
                records_failed=total_failed,
                started_at=started_at
            )
            
            logger.info(f"Municipal ingestion completed: {saved_count} records saved")
            
        except Exception as e:
            # Log failure
            self.log_ingestion(
                source='municipal',
                operation='scrape',
                status='failed',
                records_processed=total_processed,
                records_failed=total_failed,
                error_message=str(e),
                started_at=started_at
            )
            logger.error(f"Municipal ingestion failed: {str(e)}")
            raise


if __name__ == '__main__':
    scraper = MunicipalDataScraper()
    scraper.run_full_ingestion()
