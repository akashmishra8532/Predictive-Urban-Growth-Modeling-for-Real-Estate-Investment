"""
Script to calculate Growth Velocity Scores for all zones
"""
import sys
import os
import argparse

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analytics.growth_velocity import GrowthVelocityCalculator
from analytics.trend_analysis import TrendAnalyzer


def main():
    """Calculate GVS for specified city"""
    parser = argparse.ArgumentParser(description='Calculate Growth Velocity Scores')
    parser.add_argument('--city', type=str, required=True, help='City to analyze')
    parser.add_argument('--horizon', type=int, default=36, 
                       help='Prediction horizon in months (default: 36)')
    parser.add_argument('--save', action='store_true', 
                       help='Save results to database')
    
    args = parser.parse_args()
    
    print(f"Calculating Growth Velocity Scores for {args.city}")
    print(f"Prediction horizon: {args.horizon} months")
    
    try:
        # Initialize calculator
        calculator = GrowthVelocityCalculator()
        
        # Calculate GVS for all zones
        print("\nCalculating GVS for all zones...")
        gvs_results = calculator.calculate_gvs_for_all_zones(args.city, args.horizon)
        
        if not gvs_results:
            print("⚠ No zones found. Please run data ingestion first.")
            return
        
        # Display results
        print("\n" + "="*70)
        print("GROWTH VELOCITY SCORES")
        print("="*70)
        print(f"{'Zone':<30} {'GVS':<10} {'Category':<15} {'Confidence':<12}")
        print("-"*70)
        
        for result in gvs_results:
            print(f"{result['zone']:<30} {result['total_gvs']:<10.2f} "
                  f"{result['growth_category']:<15} {result['confidence_score']:<12.2%}")
        
        # Save to database if requested
        if args.save:
            print("\nSaving results to database...")
            saved_count = 0
            for result in gvs_results:
                if calculator.save_gvs_to_database(result):
                    saved_count += 1
            print(f"✓ Saved {saved_count} GVS records to database")
        
        # Identify top zones
        print("\n" + "="*70)
        print(f"TOP 5 GROWTH ZONES IN {args.city.upper()}")
        print("="*70)
        for i, result in enumerate(gvs_results[:5], 1):
            print(f"\n{i}. {result['zone']}")
            print(f"   GVS: {result['total_gvs']:.2f}")
            print(f"   Category: {result['growth_category'].upper()}")
            print(f"   Municipal Score: {result['municipal_score']:.2f}")
            print(f"   Market Activity: {result['market_activity_score']:.2f}")
            print(f"   Price Velocity: {result['price_velocity_score']:.2f}")
            print(f"   Rental Absorption: {result['rental_absorption_score']:.2f}")
        
        print("\n✓ GVS calculation completed")
        
    except Exception as e:
        print(f"\n✗ Error calculating GVS: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
