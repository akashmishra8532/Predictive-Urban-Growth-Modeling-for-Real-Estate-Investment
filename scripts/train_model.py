"""
Script to train ML models
"""
import sys
import os
import argparse

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.growth_model import GrowthPredictionModel


def main():
    """Train ML models"""
    parser = argparse.ArgumentParser(description='Train ML models for growth prediction')
    parser.add_argument('--tune', action='store_true', 
                       help='Perform hyperparameter tuning')
    parser.add_argument('--save', action='store_true', default=True,
                       help='Save trained models to disk')
    
    args = parser.parse_args()
    
    print("Training ML models for Growth Velocity prediction")
    if args.tune:
        print("Hyperparameter tuning enabled")
    
    try:
        # Initialize model
        model = GrowthPredictionModel()
        
        # Train model
        print("\nPreparing training data...")
        metrics = model.train(tune_hyperparameters=args.tune)
        
        if not metrics:
            print("⚠ No training data available. Please run data ingestion and GVS calculation first.")
            return
        
        # Display metrics
        print("\n" + "="*70)
        print("TRAINING METRICS")
        print("="*70)
        
        for model_name, model_metrics in metrics.items():
            print(f"\n{model_name.upper()}:")
            print(f"  R² Score: {model_metrics['r2']:.4f}")
            print(f"  RMSE: {model_metrics['rmse']:.4f}")
            print(f"  MAE: {model_metrics['mae']:.4f}")
            print(f"  CV Mean R²: {model_metrics['cv_mean']:.4f} ± {model_metrics['cv_std']:.4f}")
        
        # Save model if requested
        if args.save:
            print("\nSaving trained models...")
            model.save_model()
            print("✓ Models saved successfully")
        
        print("\n✓ Model training completed")
        
    except Exception as e:
        print(f"\n✗ Error training model: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
