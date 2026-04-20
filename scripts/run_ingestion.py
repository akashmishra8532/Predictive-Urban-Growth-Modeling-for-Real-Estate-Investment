"""
Script to run full data ingestion
"""
import sys
import os
import argparse

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_ingestion.municipal_scraper import MunicipalDataScraper
from data_ingestion.real_estate_scraper import RealEstateScraper


def main():
    """Run data ingestion for specified sources"""
    parser = argparse.ArgumentParser(description='Run data ingestion for Urban Growth Predictor')
    parser.add_argument('--source', choices=['municipal', 'real-estate', 'all'], 
                       default='all', help='Data source to ingest')
    parser.add_argument('--city', type=str, help='City to ingest data for')
    
    args = parser.parse_args()
    
    print(f"Starting data ingestion: {args.source}")
    if args.city:
        print(f"City: {args.city}")
    
    try:
        if args.source in ['municipal', 'all']:
            print("\n" + "="*50)
            print("Municipal Data Ingestion")
            print("="*50)
            municipal_scraper = MunicipalDataScraper()
            municipal_scraper.run_full_ingestion(city=args.city)
            print("✓ Municipal data ingestion completed")
        
        if args.source in ['real-estate', 'all']:
            if not args.city:
                print("\n⚠ City is required for real estate ingestion")
                print("Use --city argument to specify city")
                return
            
            print("\n" + "="*50)
            print("Real Estate Data Ingestion")
            print("="*50)
            re_scraper = RealEstateScraper()
            re_scraper.run_full_ingestion(city=args.city)
            print("✓ Real estate data ingestion completed")
        
        print("\n" + "="*50)
        print("✓ All ingestion tasks completed successfully")
        print("="*50)
        
    except Exception as e:
        print(f"\n✗ Error during ingestion: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
