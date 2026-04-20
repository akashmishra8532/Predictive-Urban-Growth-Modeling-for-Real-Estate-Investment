"""
Data ingestion modules for Urban Growth Predictor
"""
from .municipal_scraper import MunicipalDataScraper
from .real_estate_scraper import RealEstateScraper

__all__ = ['MunicipalDataScraper', 'RealEstateScraper']
