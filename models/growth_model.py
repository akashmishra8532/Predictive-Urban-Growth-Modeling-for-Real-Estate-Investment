"""
Machine learning models for growth prediction
"""
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
from sklearn.preprocessing import StandardScaler
import joblib
import logging
import yaml
import os
from datetime import datetime
from database.connection import db_manager
from database.schema import GrowthVelocityScore, MarketActivity, MunicipalDeclaration

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GrowthPredictionModel:
    """
    Ensemble ML model for predicting growth velocity
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize growth prediction model
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.model_config = self.config['model']
        self.models = {}
        self.scalers = {}
        self.feature_names = None
        
        # Initialize base models
        self._initialize_models()
    
    def _initialize_models(self):
        """Initialize base ML models"""
        self.models['random_forest'] = RandomForestRegressor(
            n_estimators=100,
            random_state=self.model_config['random_state'],
            n_jobs=-1
        )
        
        self.models['gradient_boosting'] = GradientBoostingRegressor(
            n_estimators=100,
            random_state=self.model_config['random_state']
        )
        
        # Initialize scaler
        self.scalers['standard'] = StandardScaler()
    
    def prepare_training_data(self) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare training data from database
        
        Returns:
            Tuple of (features DataFrame, target Series)
        """
        session = db_manager.get_session()
        
        try:
            # Query historical GVS data
            gvs_data = session.query(GrowthVelocityScore).all()
            
            if not gvs_data:
                logger.warning("No training data found in database")
                return pd.DataFrame(), pd.Series()
            
            # Convert to DataFrame
            data_list = []
            for gvs in gvs_data:
                row = {
                    'municipal_score': gvs.municipal_score,
                    'market_activity_score': gvs.market_activity_score,
                    'price_velocity_score': gvs.price_velocity_score,
                    'rental_absorption_score': gvs.rental_absorption_score,
                    'total_gvs': gvs.total_gvs
                }
                data_list.append(row)
            
            df = pd.DataFrame(data_list)
            
            # Define features and target
            feature_cols = ['municipal_score', 'market_activity_score', 
                          'price_velocity_score', 'rental_absorption_score']
            X = df[feature_cols]
            y = df['total_gvs']
            
            self.feature_names = feature_cols
            
            logger.info(f"Prepared training data: {len(X)} samples")
            
            return X, y
            
        except Exception as e:
            logger.error(f"Error preparing training data: {str(e)}")
            return pd.DataFrame(), pd.Series()
        finally:
            db_manager.close_session(session)
    
    def train(self, tune_hyperparameters: bool = False) -> Dict:
        """
        Train the ensemble model
        
        Args:
            tune_hyperparameters: Whether to perform hyperparameter tuning
            
        Returns:
            Training metrics dictionary
        """
        logger.info("Starting model training")
        
        # Prepare data
        X, y = self.prepare_training_data()
        
        if X.empty:
            logger.error("No training data available")
            return {}
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=1 - self.model_config['train_test_split'],
            random_state=self.model_config['random_state']
        )
        
        # Scale features
        X_train_scaled = self.scalers['standard'].fit_transform(X_train)
        X_test_scaled = self.scalers['standard'].transform(X_test)
        
        metrics = {}
        
        # Train each model
        for model_name, model in self.models.items():
            logger.info(f"Training {model_name}")
            
            if tune_hyperparameters and model_name == 'random_forest':
                # Perform hyperparameter tuning
                param_grid = {
                    'n_estimators': [50, 100, 200],
                    'max_depth': [10, 20, None],
                    'min_samples_split': [2, 5, 10]
                }
                grid_search = GridSearchCV(
                    model, param_grid, cv=5, scoring='r2', n_jobs=-1
                )
                grid_search.fit(X_train_scaled, y_train)
                self.models[model_name] = grid_search.best_estimator_
                logger.info(f"Best params for {model_name}: {grid_search.best_params_}")
            else:
                model.fit(X_train_scaled, y_train)
            
            # Evaluate model
            y_pred = model.predict(X_test_scaled)
            
            model_metrics = {
                'mse': mean_squared_error(y_test, y_pred),
                'rmse': np.sqrt(mean_squared_error(y_test, y_pred)),
                'mae': mean_absolute_error(y_test, y_pred),
                'r2': r2_score(y_test, y_pred)
            }
            
            # Cross-validation
            cv_scores = cross_val_score(
                model, X_train_scaled, y_train,
                cv=self.model_config['cross_validation_folds'],
                scoring='r2'
            )
            model_metrics['cv_mean'] = cv_scores.mean()
            model_metrics['cv_std'] = cv_scores.std()
            
            metrics[model_name] = model_metrics
            logger.info(f"{model_name} - R2: {model_metrics['r2']:.4f}, "
                       f"RMSE: {model_metrics['rmse']:.4f}")
        
        logger.info("Model training completed")
        return metrics
    
    def predict(self, features: Dict) -> Dict:
        """
        Make prediction using ensemble model
        
        Args:
            features: Dictionary of feature values
            
        Returns:
            Prediction dictionary with ensemble result and individual model results
        """
        if self.feature_names is None:
            logger.error("Model not trained. Feature names not available.")
            return {}
        
        # Prepare feature vector
        feature_vector = np.array([[features.get(name, 0) for name in self.feature_names]])
        
        # Scale features
        feature_vector_scaled = self.scalers['standard'].transform(feature_vector)
        
        # Get predictions from each model
        predictions = {}
        for model_name, model in self.models.items():
            pred = model.predict(feature_vector_scaled)[0]
            predictions[model_name] = pred
        
        # Ensemble prediction (simple average)
        ensemble_pred = np.mean(list(predictions.values()))
        
        # Calculate confidence interval based on model variance
        pred_values = list(predictions.values())
        confidence_interval = 1.96 * np.std(pred_values)  # 95% CI
        
        result = {
            'ensemble_prediction': ensemble_pred,
            'individual_predictions': predictions,
            'confidence_interval_lower': max(0, ensemble_pred - confidence_interval),
            'confidence_interval_upper': min(100, ensemble_pred + confidence_interval),
            'model_variance': np.var(pred_values)
        }
        
        return result
    
    def save_model(self, model_dir: str = None):
        """
        Save trained models to disk
        
        Args:
            model_dir: Directory to save models
        """
        if model_dir is None:
            model_dir = os.path.join(os.path.dirname(__file__), '../models/saved')
        
        os.makedirs(model_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        for model_name, model in self.models.items():
            model_path = os.path.join(model_dir, f"{model_name}_{timestamp}.pkl")
            joblib.dump(model, model_path)
            logger.info(f"Saved {model_name} to {model_path}")
        
        # Save scaler
        scaler_path = os.path.join(model_dir, f"scaler_{timestamp}.pkl")
        joblib.dump(self.scalers['standard'], scaler_path)
        
        # Save feature names
        feature_path = os.path.join(model_dir, f"features_{timestamp}.pkl")
        joblib.dump(self.feature_names, feature_path)
        
        logger.info(f"Models saved to {model_dir}")
    
    def load_model(self, model_dir: str = None, timestamp: str = None):
        """
        Load trained models from disk
        
        Args:
            model_dir: Directory to load models from
            timestamp: Model timestamp to load (latest if None)
        """
        if model_dir is None:
            model_dir = os.path.join(os.path.dirname(__file__), '../models/saved')
        
        # Find latest model if timestamp not provided
        if timestamp is None:
            model_files = [f for f in os.listdir(model_dir) if f.endswith('.pkl')]
            if not model_files:
                logger.error("No saved models found")
                return
            
            # Extract timestamps and find latest
            timestamps = set()
            for f in model_files:
                parts = f.split('_')
                if len(parts) >= 2:
                    timestamps.add('_'.join(parts[-2:]).replace('.pkl', ''))
            
            if not timestamps:
                logger.error("Could not determine model timestamp")
                return
            
            timestamp = max(timestamps)
        
        # Load models
        for model_name in self.models.keys():
            model_path = os.path.join(model_dir, f"{model_name}_{timestamp}.pkl")
            if os.path.exists(model_path):
                self.models[model_name] = joblib.load(model_path)
                logger.info(f"Loaded {model_name} from {model_path}")
        
        # Load scaler
        scaler_path = os.path.join(model_dir, f"scaler_{timestamp}.pkl")
        if os.path.exists(scaler_path):
            self.scalers['standard'] = joblib.load(scaler_path)
        
        # Load feature names
        feature_path = os.path.join(model_dir, f"features_{timestamp}.pkl")
        if os.path.exists(feature_path):
            self.feature_names = joblib.load(feature_path)
        
        logger.info(f"Models loaded from {model_dir} with timestamp {timestamp}")
    
    def optimize_weights(self, historical_data: pd.DataFrame) -> Dict:
        """
        Optimize GVS weights based on historical performance
        
        Args:
            historical_data: DataFrame with historical GVS data
            
        Returns:
            Optimized weights dictionary
        """
        logger.info("Optimizing GVS weights")
        
        # This is a simplified optimization
        # In production, you might use more sophisticated methods
        
        # Calculate correlation of each component with actual growth
        correlations = {}
        for col in ['municipal_score', 'market_activity_score', 
                   'price_velocity_score', 'rental_absorption_score']:
            if col in historical_data.columns:
                corr = historical_data[col].corr(historical_data['total_gvs'])
                correlations[col] = max(0, corr)  # Use only positive correlations
        
        # Normalize correlations to sum to 1
        total_corr = sum(correlations.values())
        if total_corr > 0:
            optimized_weights = {
                k.replace('_score', ''): v / total_corr 
                for k, v in correlations.items()
            }
        else:
            # Fall back to default weights
            optimized_weights = self.config['gvs_weights']
        
        logger.info(f"Optimized weights: {optimized_weights}")
        return optimized_weights


class PricePredictionModel:
    """
    Model for predicting future prices
    """
    
    def __init__(self, config_path: str = None):
        """
        Initialize price prediction model
        
        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), '../config/config.yaml')
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.model = GradientBoostingRegressor(
            n_estimators=100,
            random_state=42
        )
        self.scaler = StandardScaler()
    
    def prepare_price_data(self, zone: str, city: str) -> pd.DataFrame:
        """
        Prepare historical price data for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            
        Returns:
            DataFrame with historical price data
        """
        session = db_manager.get_session()
        
        try:
            activities = session.query(MarketActivity).filter(
                MarketActivity.zone == zone,
                MarketActivity.city == city
            ).order_by(MarketActivity.date.asc()).all()
            
            if not activities:
                return pd.DataFrame()
            
            data_list = []
            for activity in activities:
                row = {
                    'date': activity.date,
                    'avg_price_per_sqft': activity.avg_price_per_sqft,
                    'listing_density': activity.listing_density,
                    'price_velocity': activity.price_velocity,
                    'rental_yield': activity.rental_yield
                }
                data_list.append(row)
            
            df = pd.DataFrame(data_list)
            return df
            
        except Exception as e:
            logger.error(f"Error preparing price data: {str(e)}")
            return pd.DataFrame()
        finally:
            db_manager.close_session(session)
    
    def predict_future_price(self, zone: str, city: str, 
                           months: int) -> Dict:
        """
        Predict future price for a zone
        
        Args:
            zone: Zone to analyze
            city: City of the zone
            months: Months into the future to predict
            
        Returns:
            Prediction dictionary
        """
        # Prepare data
        df = self.prepare_price_data(zone, city)
        
        if df.empty or len(df) < 6:
            logger.warning(f"Insufficient data for price prediction in {zone}")
            return {}
        
        # Create features
        df['month'] = df['date'].dt.month
        df['year'] = df['date'].dt.year
        
        feature_cols = ['listing_density', 'price_velocity', 'rental_yield', 'month', 'year']
        X = df[feature_cols]
        y = df['avg_price_per_sqft']
        
        # Train model
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        
        # Predict future (simplified - would need more sophisticated approach)
        current_price = y.iloc[-1]
        last_features = X.iloc[-1].values.reshape(1, -1)
        last_features_scaled = self.scaler.transform(last_features)
        
        # This is a simplified prediction
        # In production, you would use time series models like ARIMA, Prophet, etc.
        predicted_change = self.model.predict(last_features_scaled)[0] - current_price
        
        future_price = current_price + (predicted_change * (months / 6))
        
        result = {
            'zone': zone,
            'city': city,
            'current_price': current_price,
            'predicted_price': future_price,
            'predicted_change_percent': ((future_price - current_price) / current_price) * 100,
            'horizon_months': months
        }
        
        return result


if __name__ == '__main__':
    # Example usage
    model = GrowthPredictionModel()
    metrics = model.train(tune_hyperparameters=True)
    print("Training metrics:", metrics)
    
    # Save model
    model.save_model()
