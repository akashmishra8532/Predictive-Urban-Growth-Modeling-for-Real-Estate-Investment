"""
Database modules for Urban Growth Predictor
"""
from .connection import db_manager, get_db
from .schema import (
    Base,
    MunicipalDeclaration,
    RealEstateListing,
    MarketActivity,
    GrowthVelocityScore,
    UndervaluedZone,
    IngestionLog,
    Prediction
)

__all__ = [
    'db_manager',
    'get_db',
    'Base',
    'MunicipalDeclaration',
    'RealEstateListing',
    'MarketActivity',
    'GrowthVelocityScore',
    'UndervaluedZone',
    'IngestionLog',
    'Prediction'
]
