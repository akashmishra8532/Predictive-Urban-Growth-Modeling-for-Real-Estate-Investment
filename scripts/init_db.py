"""
Initialize database with tables
"""
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import db_manager


def main():
    """Initialize database tables"""
    print("Initializing database...")
    
    try:
        # Create all tables
        db_manager.create_tables()
        print("✓ Database tables created successfully")
        
        # List created tables
        from database.schema import Base
        print("\nCreated tables:")
        for table_name in Base.metadata.tables.keys():
            print(f"  - {table_name}")
        
        print("\n✓ Database initialization completed")
        
    except Exception as e:
        print(f"✗ Error initializing database: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
