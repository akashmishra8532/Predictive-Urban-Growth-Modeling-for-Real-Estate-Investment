"""
Database connection management
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import QueuePool
import yaml
from dotenv import load_dotenv
from .schema import Base

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '../config/.env'))


class DatabaseManager:
    """Manages database connections and sessions"""
    
    def __init__(self, config_path: str = None):
        """
        Initialize database manager
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        self.config = self._load_config(config_path)
        self.engine = None
        self.SessionLocal = None
        self._initialize_engine()
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file"""
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        return config['database']
    
    def _initialize_engine(self):
        """Initialize SQLAlchemy engine"""
        db_config = self.config
        
        # Construct connection URL
        if db_config['type'] == 'postgresql':
            password = os.getenv('DB_PASSWORD', '')
            connection_url = (
                f"postgresql://{db_config['user']}:{password}@"
                f"{db_config['host']}:{db_config['port']}/{db_config['name']}"
            )
        else:
            # Default to SQLite for development
            connection_url = "sqlite:///./urban_growth.db"
        
        # Create engine with connection pooling
        self.engine = create_engine(
            connection_url,
            poolclass=QueuePool,
            pool_size=db_config.get('pool_size', 20),
            max_overflow=db_config.get('max_overflow', 10),
            pool_pre_ping=True,
            echo=False
        )
        
        # Create session factory
        self.SessionLocal = scoped_session(
            sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        )
    
    def create_tables(self):
        """Create all database tables"""
        Base.metadata.create_all(bind=self.engine)
    
    def drop_tables(self):
        """Drop all database tables"""
        Base.metadata.drop_all(bind=self.engine)
    
    def get_session(self):
        """Get a new database session"""
        return self.SessionLocal()
    
    def close_session(self, session):
        """Close a database session"""
        session.close()
    
    def __del__(self):
        """Cleanup on deletion"""
        if self.SessionLocal:
            self.SessionLocal.remove()
        if self.engine:
            self.engine.dispose()


# Global database manager instance
db_manager = DatabaseManager()


def get_db():
    """Dependency for FastAPI to get database session"""
    session = db_manager.get_session()
    try:
        yield session
    finally:
        db_manager.close_session(session)
