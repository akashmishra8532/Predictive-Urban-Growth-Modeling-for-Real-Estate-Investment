# Deployment Guide

## Prerequisites

- Python 3.9 or higher
- PostgreSQL 13+ (for production) or SQLite (for development)
- Redis (optional, for caching and task queues)
- Docker and Docker Compose (for containerized deployment)

## Development Setup

### 1. Clone and Navigate

```bash
cd /path/to/urban-growth-predictor
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp config/.env.example config/.env
# Edit config/.env with your settings
```

### 5. Initialize Database

```bash
python scripts/init_db.py
```

### 6. Run Data Ingestion

```bash
# Municipal data
python scripts/run_ingestion.py --source municipal --city Delhi

# Real estate data
python scripts/run_ingestion.py --source real-estate --city Delhi

# Both sources
python scripts/run_ingestion.py --source all --city Delhi
```

### 7. Calculate Growth Velocity Scores

```bash
python scripts/calculate_gvs.py --city Delhi --horizon 36 --save
```

### 8. Train ML Models

```bash
python scripts/train_model.py --tune --save
```

### 9. Launch Dashboard

```bash
streamlit run visualization/dashboard.py
```

Access at: http://localhost:8501

### 10. Start API Server

```bash
uvicorn api.main:app --reload --port 8000
```

API docs at: http://localhost:8000/docs

## Docker Deployment

### Build Docker Image

```bash
docker build -t urban-growth-predictor .
```

### Run with Docker Compose

```bash
docker-compose up -d
```

This will start:
- PostgreSQL database
- Redis cache
- API server
- Streamlit dashboard

### View Logs

```bash
docker-compose logs -f
```

### Stop Services

```bash
docker-compose down
```

## Production Deployment

### Environment Variables

Set the following environment variables in production:

```bash
export ENVIRONMENT=production
export DEBUG=false
export DB_PASSWORD=your_secure_password
export REDIS_PASSWORD=your_redis_password
export NINETY_NINE_ACRES_API_KEY=your_api_key
export MAGIC_BRICKS_API_KEY=your_api_key
export EMAIL_SENDER=your_email@company.com
export EMAIL_PASSWORD=your_app_password
```

### Database Setup

#### PostgreSQL

```bash
# Create database
createdb urban_growth_db

# Create user
createuser urban_growth_user

# Grant privileges
psql -c "GRANT ALL PRIVILEGES ON DATABASE urban_growth_db TO urban_growth_user;"
```

Update `config/config.yaml`:

```yaml
database:
  type: postgresql
  host: your-db-host
  port: 5432
  name: urban_growth_db
  user: urban_growth_user
  password: ${DB_PASSWORD}
```

### API Server Deployment

#### Using Gunicorn

```bash
gunicorn api.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
```

#### Using Systemd

Create `/etc/systemd/system/urban-growth-api.service`:

```ini
[Unit]
Description=Urban Growth Predictor API
After=network.target

[Service]
Type=notify
User=www-data
WorkingDirectory=/path/to/urban-growth-predictor
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/gunicorn api.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl enable urban-growth-api
sudo systemctl start urban-growth-api
```

### Dashboard Deployment

#### Using Streamlit Sharing

1. Push code to GitHub
2. Connect to Streamlit Sharing
3. Configure environment variables

#### Self-Hosted with Nginx

Nginx configuration:

```nginx
server {
    listen 80;
    server_name dashboard.yourdomain.com;

    location / {
        proxy_pass http://localhost:8501;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Scheduled Tasks

#### Using Cron

Add to crontab:

```bash
# Municipal data ingestion daily at 2 AM
0 2 * * * cd /path/to/urban-growth-predictor && /path/to/venv/bin/python scripts/run_ingestion.py --source municipal

# Real estate data ingestion every 6 hours
0 */6 * * * cd /path/to/urban-growth-predictor && /path/to/venv/bin/python scripts/run_ingestion.py --source real-estate --city Delhi

# GVS calculation daily at 3 AM
0 3 * * * cd /path/to/urban-growth-predictor && /path/to/venv/bin/python scripts/calculate_gvs.py --city Delhi --save

# Model training weekly on Sunday at 4 AM
0 4 * * 0 cd /path/to/urban-growth-predictor && /path/to/venv/bin/python scripts/train_model.py --save
```

#### Using Celery

Configure Celery in `config/config.yaml`:

```yaml
celery:
  broker_url: redis://localhost:6379/1
  result_backend: redis://localhost:6379/2
  worker_concurrency: 4
```

Run Celery worker:

```bash
celery -A tasks worker --loglevel=info
```

Run Celery beat (scheduler):

```bash
celery -A tasks beat --loglevel=info
```

## Monitoring

### Health Checks

API health endpoint:

```bash
curl http://your-api-host:8000/health
```

### Log Monitoring

Logs are stored in `logs/urban_growth.log`. Monitor with:

```bash
tail -f logs/urban_growth.log
```

### Database Monitoring

Check database size:

```sql
SELECT pg_size_pretty(pg_database_size('urban_growth_db'));
```

Check table sizes:

```sql
SELECT 
    tablename,
    pg_size_pretty(pg_total_relation_size(tablename::text)) AS size
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(tablename::text) DESC;
```

## Backup & Recovery

### Database Backup

```bash
pg_dump urban_growth_db > backup_$(date +%Y%m%d).sql
```

### Database Restore

```bash
psql urban_growth_db < backup_20240101.sql
```

### Automated Backups

Add to crontab:

```bash
# Daily backup at 1 AM
0 1 * * * pg_dump urban_growth_db > /backups/urban_growth_$(date +\%Y\%m\%d).sql
# Keep last 30 days
0 2 * * * find /backups -name "urban_growth_*.sql" -mtime +30 -delete
```

## Security Hardening

### Firewall Rules

```bash
# Allow only necessary ports
ufw allow 22    # SSH
ufw allow 80    # HTTP
ufw allow 443   # HTTPS
ufw allow 8000  # API
ufw allow 8501  # Dashboard
ufw enable
```

### SSL/TLS

Use Let's Encrypt for free SSL certificates:

```bash
sudo certbot --nginx -d api.yourdomain.com -d dashboard.yourdomain.com
```

### Rate Limiting

Configure in `config/config.yaml`:

```yaml
api:
  rate_limit:
    requests_per_minute: 100
    burst_size: 20
```

## Troubleshooting

### Database Connection Issues

Check PostgreSQL status:

```bash
sudo systemctl status postgresql
```

Check connection:

```bash
psql -h localhost -U urban_growth_user -d urban_growth_db
```

### API Not Starting

Check port availability:

```bash
lsof -i :8000
```

Check logs:

```bash
journalctl -u urban-growth-api -f
```

### Dashboard Not Loading

Check Streamlit logs:

```bash
streamlit logs visualization/dashboard.py
```

Verify configuration:

```bash
streamlit config show
```

## Performance Tuning

### Database Optimization

Add indexes to frequently queried columns (already in schema):

```sql
CREATE INDEX idx_municipal_zone ON municipal_declarations(zone);
CREATE INDEX idx_listings_zone ON real_estate_listings(zone);
CREATE INDEX idx_gvs_zone_date ON growth_velocity_scores(zone, date);
```

### Connection Pooling

Adjust in `config/config.yaml`:

```yaml
database:
  pool_size: 20
  max_overflow: 10
```

### API Workers

Increase based on CPU cores:

```bash
gunicorn api.main:app --workers 8
```

## Scaling

### Horizontal Scaling

Deploy multiple API instances behind a load balancer:

```yaml
# docker-compose.yml
services:
  api:
    image: urban-growth-predictor
    deploy:
      replicas: 4
```

### Vertical Scaling

Increase server resources:
- More CPU cores for ML training
- More RAM for large datasets
- Faster storage for database I/O

## Support

For issues or questions:
- Check logs in `logs/` directory
- Review documentation in `docs/`
- Open an issue on GitHub repository
