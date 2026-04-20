# Architecture Documentation

## System Overview

The Urban Growth Predictor is a comprehensive geospatial analytics engine designed to identify future real estate development hotspots by correlating municipal infrastructure declarations with market activity data.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Data Sources                              │
├──────────────────────┬──────────────────────────────────────────┤
│  Municipal Portals   │  Real Estate Portals                    │
│  - Tenders           │  - 99acres                              │
│  - Public Works      │  - MagicBricks                          │
│  - CLU Policies      │                                         │
└──────────┬───────────┴──────────────────┬───────────────────────┘
           │                              │
           ▼                              ▼
┌──────────────────────┐   ┌──────────────────────────────────────┐
│  Data Ingestion      │   │  Data Ingestion                      │
│  - Municipal Scraper │   │  - Real Estate Scraper              │
│  - PDF Parser        │   │  - API Integration                  │
└──────────┬───────────┘   └──────────────────┬───────────────────┘
           │                                  │
           └──────────────┬───────────────────┘
                          ▼
              ┌───────────────────────┐
              │    Database (SQL)     │
              │  - PostgreSQL/SQLite  │
              │  - Schema Definitions │
              └───────────┬───────────┘
                          │
           ┌──────────────┼──────────────┐
           │              │              │
           ▼              ▼              ▼
┌──────────────────┐ ┌──────────────┐ ┌──────────────┐
│  Analytics       │ │  ML Models    │ │  API Layer    │
│  - GVS Calculator│ │  - Ensemble   │ │  - FastAPI    │
│  - Trend Analyzer│ │  - RF, GB, XGB│ │  - Endpoints  │
└────────┬─────────┘ └──────┬───────┘ └──────┬───────┘
         │                  │                │
         └──────────────────┼────────────────┘
                          ▼
              ┌───────────────────────┐
              │  Visualization        │
              │  - Streamlit Dashboard│
              │  - Heat Maps          │
              │  - Charts             │
              └───────────────────────┘
```

## Component Details

### 1. Data Ingestion Layer

**Municipal Scraper** (`data_ingestion/municipal_scraper.py`)
- Scrapes municipal corporation websites for infrastructure declarations
- Parses PDF tender documents
- Extracts metadata: project type, cost, location, impact score
- Supports retry logic and error handling

**Real Estate Scraper** (`data_ingestion/real_estate_scraper.py`)
- Integrates with 99acres and MagicBricks APIs
- Scrapes listing data: price, area, location, property type
- Aggregates market activity metrics
- Calculates rental yields and absorption rates

### 2. Database Layer

**Schema** (`database/schema.py`)
- `MunicipalDeclaration`: Infrastructure project data
- `RealEstateListing`: Property listings
- `MarketActivity`: Aggregated market metrics
- `GrowthVelocityScore`: Calculated GVS records
- `UndervaluedZone`: Identified investment opportunities
- `IngestionLog`: Data ingestion tracking
- `Prediction`: Future growth predictions

**Connection** (`database/connection.py`)
- SQLAlchemy ORM configuration
- Connection pooling
- Session management
- Support for PostgreSQL and SQLite

### 3. Analytics Layer

**Growth Velocity Calculator** (`analytics/growth_velocity.py`)
- Calculates municipal infrastructure impact score
- Computes market activity score
- Derives price velocity score
- Determines rental absorption score
- Combines scores using weighted formula:
  ```
  GVS = (W1 × Municipal) + (W2 × Market) + (W3 × Price) + (W4 × Rental)
  ```

**Trend Analyzer** (`analytics/trend_analysis.py`)
- Identifies undervalued zones
- Calculates rental yield deltas
- Predicts price appreciation
- Assesses risk levels
- Generates investment recommendations

### 4. ML Models Layer

**Growth Prediction Model** (`models/growth_model.py`)
- Ensemble approach: Random Forest + Gradient Boosting
- Hyperparameter tuning with GridSearchCV
- Cross-validation for robustness
- Feature scaling and normalization
- Model persistence with joblib

**Price Prediction Model** (`models/growth_model.py`)
- Time series forecasting
- Feature engineering from historical data
- Future price projections for 24-60 month horizons

### 5. API Layer

**FastAPI** (`api/main.py`)
- RESTful endpoints for all operations
- Background task support for ingestion
- CORS configuration
- Request validation with Pydantic
- Comprehensive error handling

### 6. Visualization Layer

**Streamlit Dashboard** (`visualization/dashboard.py`)
- Interactive geospatial heat maps
- Growth velocity charts
- Undervalued zone analysis
- Market trend visualizations
- Zone-specific detailed views

## Data Flow

### Ingestion Pipeline
1. Scrapers fetch data from external sources
2. Data is parsed and validated
3. Records are stored in database
4. Ingestion logs are created for tracking

### Analysis Pipeline
1. Raw data is queried from database
2. Component scores are calculated
3. GVS is computed using weighted formula
4. ML models generate predictions
5. Results are stored back to database

### Visualization Pipeline
1. Dashboard queries aggregated data
2. Data is transformed for visualization
3. Interactive charts and maps are rendered
4. User interactions trigger new queries

## Configuration

All configuration is centralized in `config/config.yaml`:
- Database connection settings
- Data source URLs and API keys
- GVS weights and thresholds
- Model hyperparameters
- API and dashboard settings

Environment variables are managed in `config/.env`:
- Database credentials
- API keys for external services
- Email and notification settings

## Scalability Considerations

### Horizontal Scaling
- API server can be run with multiple workers (uvicorn --workers)
- Database connection pooling handles concurrent requests
- Redis can be added for caching and task queuing

### Vertical Scaling
- ML model training can be distributed
- Large datasets can be processed in batches
- Database indexes optimize query performance

### Performance Optimization
- Streamlit caching reduces database queries
- Background tasks prevent API blocking
- Connection pooling reduces overhead
- Database indexes on frequently queried columns

## Security Considerations

- API keys stored in environment variables
- SQL injection prevention via ORM
- Rate limiting on API endpoints
- CORS configuration for web access
- Input validation on all endpoints

## Monitoring & Logging

- Structured logging with timestamps
- Ingestion logs track data quality
- Error logging for debugging
- Performance metrics can be added

## Deployment Options

### Development
- SQLite database
- Single API worker
- Local Streamlit dashboard

### Production
- PostgreSQL database
- Multiple API workers behind load balancer
- Redis for caching
- Docker containerization
- Kubernetes orchestration (optional)

## Future Enhancements

1. **Advanced ML Models**
   - LSTM for time series prediction
   - Graph neural networks for spatial relationships
   - Transfer learning from similar markets

2. **Real-time Updates**
   - WebSocket support for live data
   - Push notifications for alerts
   - Automated re-scraping schedules

3. **Expanded Data Sources**
   - Satellite imagery analysis
   - Social media sentiment
   - Economic indicators
   - Transportation data

4. **Advanced Visualizations**
   - 3D city models
   - Augmented reality views
   - Mobile app interface
